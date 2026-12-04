locals {
  zone_id = var.zone_id

  # Adding a public hostname in the dashboard does NOT repoint an existing CNAME,
  # which is how ha/ha-mobile ended up pointing at the old tunnel by hand.
  # Terraform owns the record, so the target is always correct.
  #
  # 2026-12-03: shutting the old Pi down took ha/ha-mobile offline with it --
  # they answered 530 / error 1033 while the cluster's cloudflared was healthy
  # (`readyConnections: 4` on its --metrics /ready endpoint) and was serving
  # other hostnames on the same tunnel. So those two were still being served by
  # the Pi's cloudflared add-on, not by this tunnel, even though the state file
  # already recorded both the CNAMEs and the ingress rules pointing here.
  # In other words the live Cloudflare config had drifted away from this state;
  # re-applying is what re-asserts it. Note the drift was invisible from the
  # outside: every other hostname has Access in front, and a gated hostname
  # answers 302 at the edge without ever reaching the tunnel, so only an
  # `access = false` hostname can reveal that routing is broken.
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
