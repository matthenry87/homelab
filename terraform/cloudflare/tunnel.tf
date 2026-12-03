locals {
  # cloudflared evaluates ingress rules in order and the catch-all must be last.
  # Entries are emitted in lexical key order, which is fine because each rule is
  # keyed on a distinct hostname - if you ever add two rules for the SAME hostname
  # (via `path`), move to an explicit list here so the specific one comes first.
  tunnel_ingress = concat(
    [for name, app in var.public_apps : {
      hostname       = "${name}.${var.zone_name}"
      service        = app.service
      path           = app.path
      origin_request = app.origin_request
    }],
    [{
      hostname       = null
      service        = "http_status:404"
      path           = null
      origin_request = null
    }]
  )
}

# The tunnel's ingress rules - the dashboard's "Public hostnames" list.
# Applying this REPLACES that list, so the dashboard becomes read-only: add
# hostnames here, not there.
resource "cloudflare_zero_trust_tunnel_cloudflared_config" "home" {
  account_id = var.account_id
  tunnel_id  = var.tunnel_id
  source     = "cloudflare"

  config = {
    ingress = local.tunnel_ingress
  }
}
