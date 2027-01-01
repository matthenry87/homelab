variable "account_id" {
  description = "Cloudflare account ID."
  type        = string
}

variable "zone_name" {
  description = "The DNS zone these records live in."
  type        = string
}

variable "zone_id" {
  description = <<-EOT
    Zone ID for `zone_name`. Pinned rather than looked up with the
    `cloudflare_zones` data source, because that data source reads a deprecated
    `plan` attribute and prints a 10-line warning on every single plan.
    Find it on the zone's Overview page in the dashboard, bottom right.
  EOT
  type        = string
}

variable "tunnel_id" {
  description = <<-EOT
    UUID of the remotely-managed cloudflared tunnel that serves the apps below.

    The tunnel itself is deliberately NOT a Terraform resource: the API never
    returns a tunnel's secret, so an imported `cloudflare_zero_trust_tunnel_cloudflared`
    would want to replace it on the next apply - which would invalidate the
    TUNNEL_TOKEN in the `cloudflared-token` sealed secret and drop remote access
    to Home Assistant. Terraform owns the tunnel's *configuration* (ingress rules)
    and its DNS, which is where all the day-to-day churn is.
  EOT
  type        = string
}

variable "public_apps" {
  description = <<-EOT
    Apps published through the tunnel. This is the only thing you normally edit.

    Map key = the subdomain label, so "grafana" publishes grafana.<zone_name>.
    Each entry produces two things: a proxied CNAME to the tunnel, and an ingress
    rule telling cloudflared where to send the request from inside the cluster.

      service        where cloudflared proxies to. Use a cluster DNS name
                     (http://svc.namespace.svc.cluster.local:port) when the app has
                     a ClusterIP Service; use the node IP for hostNetwork apps.
      path           optional regex to match only part of a hostname's traffic.
      origin_request optional per-app origin tweaks (self-signed TLS, host header).
      comment        optional note on the DNS record.
      access         put Cloudflare Access (email OTP) in front. DEFAULTS TO TRUE:
                     a tunnel authenticates nothing, so opting out means the app's
                     own password is the only thing on the public internet in front
                     of it. Set it to false deliberately and say why.
      access_bypass_paths
                     paths on this hostname that skip Access for EVERYONE, e.g.
                     "/api/google_assistant". For machine clients that cannot
                     answer an OTP prompt. Each one is a hole in the gate - the
                     app's own auth is all that guards it. Only with access = true.
      access_bypass_home
                     also let requests from `access_bypass_ips` (the home WAN
                     address) through without a PIN. Only with access = true.
      access_guests  also let the addresses in `access_guest_emails` sign in to
                     this app. Only with access = true.
  EOT

  type = map(object({
    service             = string
    path                = optional(string)
    comment             = optional(string)
    access              = optional(bool, true)
    access_bypass_paths = optional(list(string), [])
    access_bypass_home  = optional(bool, false)
    access_guests       = optional(bool, false)
    origin_request = optional(object({
      http_host_header   = optional(string)
      no_tls_verify      = optional(bool)
      connect_timeout    = optional(number)
      origin_server_name = optional(string)
    }))
  }))

  validation {
    condition     = alltrue([for name, app in var.public_apps : app.access || (length(app.access_bypass_paths) == 0 && !app.access_bypass_home && !app.access_guests)])
    error_message = "access_bypass_paths / access_bypass_home / access_guests only mean something on an app with access = true."
  }

  validation {
    condition     = alltrue(flatten([for name, app in var.public_apps : [for p in app.access_bypass_paths : startswith(p, "/")]]))
    error_message = "Every access_bypass_paths entry must start with \"/\"."
  }
}

variable "access_bypass_ips" {
  description = <<-EOT
    Source addresses (CIDR) that skip the Access PIN on apps with
    `access_bypass_home = true`. This is the home WAN address, so devices on the
    LAN that reach an app through its PUBLIC hostname - a TV casting a camera
    stream, say - are not stopped at a login page they cannot complete.

    DELIBERATELY NOT IN terraform.tfvars, for the same reason as access_emails:
    this repo is public, and a home IP is a location and a target. Supplied as

      CI     the TF_VAR_ACCESS_BYPASS_IPS repo secret, mapped to TF_VAR_access_bypass_ips
      local  export TF_VAR_access_bypass_ips='["203.0.113.7/32"]'

    It is a residential address and can change. If casting suddenly lands on the
    Access login page, check this first.
  EOT
  type        = list(string)
  sensitive   = true

  validation {
    condition     = length(var.access_bypass_ips) > 0 && alltrue([for c in var.access_bypass_ips : can(cidrhost(c, 0))])
    error_message = "Must be a non-empty list of CIDRs, e.g. [\"203.0.113.7/32\"]."
  }
}

variable "access_emails" {
  description = <<-EOT
    Addresses allowed through Cloudflare Access. Each one can request a one-time
    PIN at the sign-in page; anything else is refused at the edge.

    These are the only accounts that can reach a protected app from outside the
    LAN, so this list is the perimeter - keep it short.

    DELIBERATELY NOT IN terraform.tfvars. This repo is public, and the list is a
    naming of exactly which accounts to phish to reach the cluster. It is
    supplied out of band:

      CI     the TF_VAR_ACCESS_EMAILS repo secret, mapped to TF_VAR_access_emails
      local  export TF_VAR_access_emails='["you@example.com"]'

    There is no default on purpose: an apply with the value missing fails loudly
    rather than quietly rewriting the policy to allow nobody.
  EOT
  type        = list(string)

  # Keeps the addresses out of plan output, which CI posts to a public PR.
  sensitive = true

  validation {
    condition     = length(var.access_emails) > 0
    error_message = "At least one address is required, or no one can get in."
  }

  validation {
    condition     = alltrue([for e in var.access_emails : can(regex("^[^@\\s]+@[^@\\s]+\\.[^@\\s]+$", e))])
    error_message = "Every entry must be a plain email address (Access matches these exactly)."
  }
}

variable "access_guest_emails" {
  description = <<-EOT
    Addresses that can get a one-time PIN ONLY on apps with `access_guests = true`.
    Use this, not access_emails, for anyone who should not reach the whole cluster.

    Not in terraform.tfvars, for the same reason as access_emails. Supplied as

      CI     the TF_VAR_ACCESS_GUEST_EMAILS repo secret, mapped to TF_VAR_access_guest_emails
      local  export TF_VAR_access_guest_emails='["guest@example.com"]'
  EOT
  type        = list(string)
  sensitive   = true

  validation {
    condition     = length(var.access_guest_emails) > 0 && alltrue([for e in var.access_guest_emails : can(regex("^[^@\\s]+@[^@\\s]+\\.[^@\\s]+$", e))])
    error_message = "Must be a non-empty list of plain email addresses."
  }
}

variable "access_session_duration" {
  description = <<-EOT
    How long an Access session lasts before Cloudflare asks for a new PIN.
    Accepts Go-style durations: "30m", "8h", "24h", "168h". Not unlimited -
    this is the window in which a stolen laptop still has your cluster.
  EOT
  type        = string
  default     = "24h"
}

variable "lan_vip" {
  description = <<-EOT
    The MetalLB address the Traefik Gateway answers on, which every LAN hostname in
    `lan_apps` points at. 192.168.50.221 - argocd-server's old address, taken over rather
    than freed, so an old bookmark to that IP still connects (it just gets a 404, because
    Traefik routes by Host).

    Must stay in step with the `metallb.io/loadBalancerIPs` annotation in
    apps/traefik/values.yaml. Nothing checks that for you.
  EOT
  type        = string

  validation {
    condition     = can(regex("^192\\.168\\.50\\.[0-9]{1,3}$", var.lan_vip))
    error_message = "Must be an address on the LAN, 192.168.50.x - a public IP here would publish a routable host."
  }
}

variable "lan_apps" {
  description = <<-EOT
    Apps to give a LAN hostname to. Each entry "foo" creates an unproxied A record
    foo.home.<zone_name> pointing at `lan_vip`, so the app is reachable on the LAN by name
    through the Traefik Gateway.

    Only list apps that actually have an HTTPRoute. A name here with no matching route
    resolves fine and then answers 404 from Traefik, which looks like a DNS problem and
    is not.

    Home Assistant is deliberately absent: it runs with hostNetwork and is reached directly
    at 192.168.50.10:8123, not through the Gateway.
  EOT
  type        = list(string)
  default     = []
}
