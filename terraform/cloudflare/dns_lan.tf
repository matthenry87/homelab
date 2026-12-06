# LAN hostnames for the apps behind the Traefik Gateway.
#
# Traefik routes by Host, so reaching an app on the LAN needs a NAME, not an IP - there is
# no longer one VIP per app to bookmark. The ASUS router has no local-DNS-record UI, so
# these live in the public zone as DNS-only (unproxied) A records instead:
#
#   grafana.home.matthenry87.com  A  192.168.50.221   (the Traefik VIP)
#
# which means no router config, no per-device hosts file, and - because the wildcard
# certificate covers *.home.matthenry87.com - real browser-trusted HTTPS on the LAN for the
# first time.
#
# Why a separate `.home.` level rather than pointing grafana.matthenry87.com here: that
# name has to stay a proxied CNAME to the tunnel so it keeps working away from the house and
# keeps its Cloudflare Access gate. The two names resolve differently and meet again at the
# same HTTPRoute.
#
# These records publish RFC1918 addresses in public DNS. Anyone can look them up and learn
# that this LAN is 192.168.50.0/24 and that .221 runs a proxy. That is already true of this
# repo, which records the whole subnet, and the addresses are unroutable from outside - but
# it is a deliberate trade for not having to run split-horizon DNS.
#
# `proxied = false` is the load-bearing field. Proxying one of these would publish a private
# address to Cloudflare's edge, which cannot reach it, and the hostname would simply fail.
resource "cloudflare_dns_record" "lan_app" {
  for_each = toset(var.lan_apps)

  zone_id = local.zone_id
  name    = "${each.value}.home.${var.zone_name}"
  type    = "A"
  content = var.lan_vip
  proxied = false
  ttl     = 300 # unproxied records need a real TTL; 1 ("automatic") is only for proxied ones
  comment = "LAN access via the Traefik Gateway (managed by terraform)"
}
