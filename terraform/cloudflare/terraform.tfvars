account_id = "2e26ee5f4ece53d3943bac506b07abf2"
zone_name  = "matthenry87.com"
zone_id    = "d5e331274d4b10b236df4febad009bdb"
tunnel_id  = "db909c3c-f143-44f2-be8d-38c6e7825177"

# ---------------------------------------------------------------------------
# Published apps. Add a subdomain = add an entry here, then `terraform apply`.
# Terraform creates the proxied CNAME *and* the tunnel ingress rule together.
# ---------------------------------------------------------------------------
public_apps = {
  "ha" = {
    # Home Assistant runs with hostNetwork, so there is no Service to target.
    service = "http://192.168.50.10:8123"
  }

  "ha-mobile" = {
    service = "http://192.168.50.10:8123"
  }

  # Ready to uncomment. Anything exposed here is reachable from the public
  # internet, so put Cloudflare Access in front of apps whose own login you
  # don't want to be the only thing standing there - or keep them on Tailscale.
  #
  # "grafana" = { service = "http://grafana.home.svc.cluster.local" }
  # "frigate" = { service = "http://frigate.frigate.svc.cluster.local:5000" }
}

# (CI smoke test: this comment proves plan-on-PR works. Safe to keep or drop.)
