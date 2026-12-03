locals {
  zone_id = var.zone_id

  # Adding a public hostname in the dashboard does NOT repoint an existing CNAME,
  # which is how ha/ha-mobile ended up pointing at the old tunnel by hand.
  # Terraform owns the record, so the target is always correct.
  tunnel_target = "${var.tunnel_id}.cfargotunnel.com"
}

resource "cloudflare_dns_record" "app" {
  for_each = var.public_apps

  zone_id = local.zone_id
  name    = "${each.key}.${var.zone_name}"
  type    = "CNAME"
  content = local.tunnel_target
  proxied = true
  ttl     = 1 # required by the API; 1 means "automatic", which is what proxied records use
  comment = coalesce(each.value.comment, "cloudflared tunnel (managed by terraform)")
}
