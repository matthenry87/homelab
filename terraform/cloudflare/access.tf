# Cloudflare Access - a login at Cloudflare's edge, in front of the app's own.
#
# Why this file exists: a tunnel authenticates NOTHING. It publishes a hostname
# to the entire internet and only saves you a port forward. Measured before this
# file existed, from a machine holding no cookies:
#
#   https://ha.matthenry87.com/  ->  200, served straight from Home Assistant
#
# No redirect to a *.cloudflareaccess.com sign-in page, no cf-access-* headers.
# Without Access, each app's own password is the whole perimeter - and Argo CD's
# password is effectively cluster admin.
#
# With Access, Cloudflare emails a one-time PIN to an address on the list in
# terraform.tfvars and refuses to proxy the request into the cluster until it is
# entered. The app's own login still happens afterwards, so this is a second
# factor rather than a replacement.
#
# Note this protects BROWSERS. A non-interactive client (the `argocd` CLI, a
# Grafana API token, a webhook) cannot answer an OTP prompt and will get the
# Access login page instead of your app. Those need a service token - add a
# `service_token` selector to the include list - or should use the LAN/Tailscale
# address, which bypasses Cloudflare entirely.

locals {
  # Safe by default: an app is protected unless it explicitly opts out, so a
  # subdomain added in a hurry from a phone gets the OTP gate without anyone
  # having to remember this file.
  access_apps = { for name, app in var.public_apps : name => app if app.access }
}

# One reusable account-level policy shared by every protected app: adding or
# removing an address is then a one-line edit in tfvars, not a change per app.
resource "cloudflare_zero_trust_access_policy" "homelab" {
  account_id = var.account_id
  name       = "homelab - owner email OTP"
  decision   = "allow"

  # `include` is a set, so the order of var.access_emails never shows as a diff.
  include = [for email in var.access_emails : { email = { email = email } }]
}

# People who may reach only the apps that set `access_guests = true`. Separate from
# the policy above because that one opens every protected app, Argo CD included.
resource "cloudflare_zero_trust_access_policy" "guests" {
  account_id = var.account_id
  name       = "homelab - guest email OTP"
  decision   = "allow"
  include    = [for email in var.access_guest_emails : { email = { email = email } }]
}

resource "cloudflare_zero_trust_access_application" "app" {
  for_each = local.access_apps

  account_id = var.account_id
  name       = "${each.key}.${var.zone_name}"
  domain     = "${each.key}.${var.zone_name}"
  type       = "self_hosted"

  # How long a successful PIN is good for before Cloudflare asks again.
  session_duration = var.access_session_duration

  # `allowed_idps` is deliberately unset, which means "every login method the
  # account offers". With only One-time PIN configured that is the OTP flow.
  # Pinning an IdP ID here would break the moment you add or replace one.

  policies = concat(
    [{
      id         = cloudflare_zero_trust_access_policy.homelab.id
      precedence = 1
    }],
    each.value.access_bypass_home ? [{
      id         = cloudflare_zero_trust_access_policy.home_network_bypass.id
      precedence = 2
    }] : [],
    each.value.access_guests ? [{
      id         = cloudflare_zero_trust_access_policy.guests.id
      precedence = 3
    }] : [],
  )
}

# ---------------------------------------------------------------------------
# Exceptions. Both of these were first built by hand in the dashboard for Home
# Assistant and imported (imports.tf), so the gate never dropped.
# ---------------------------------------------------------------------------

# Requests from the home WAN address skip the PIN. A device on the LAN that
# reaches an app by its PUBLIC hostname - a TV casting a camera stream that HA
# handed it an ha.<zone> URL for - cannot complete an OTP sign-in.
resource "cloudflare_zero_trust_access_policy" "home_network_bypass" {
  account_id = var.account_id
  name       = "Bypass home network - TV casting"
  decision   = "bypass"
  include    = [for cidr in var.access_bypass_ips : { ip = { ip = cidr } }]
}

resource "cloudflare_zero_trust_access_policy" "bypass_everyone" {
  account_id = var.account_id
  name       = "Bypass"
  decision   = "bypass"
  include    = [{ everyone = {} }]
}

# Paths that must stay open to everyone, as a second application on the same
# hostname. Access matches the MOST SPECIFIC application, so a path-scoped app
# wins over the hostname-wide one above and these paths never see a PIN.
#
# Each of these is a hole in the gate on purpose: the app's own auth is the only
# thing in front of it. `terraform output access_bypassed_paths` lists them.
locals {
  bypass_path_apps = { for name, app in local.access_apps : name => app if length(app.access_bypass_paths) > 0 }
}

resource "cloudflare_zero_trust_access_application" "bypass_paths" {
  for_each = local.bypass_path_apps

  account_id       = var.account_id
  name             = "${each.key}.${var.zone_name} - public paths"
  type             = "self_hosted"
  session_duration = var.access_session_duration

  destinations = [for p in each.value.access_bypass_paths : {
    type = "public"
    uri  = "${each.key}.${var.zone_name}${p}"
  }]

  policies = [{
    id         = cloudflare_zero_trust_access_policy.bypass_everyone.id
    precedence = 1
  }]
}
