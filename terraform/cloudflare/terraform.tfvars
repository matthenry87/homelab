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

  # Everything below is reachable from the public internet, with only the app's
  # own login in front of it. Cloudflare Access would be the second factor, but
  # the `homelab` API token has no Access scope, so adding it means re-scoping
  # the token first. Until then: these three apps' passwords ARE the perimeter.

  "argocd" = {
    # argocd-server runs with `server.insecure: true` (argocd-cmd-params-cm), so
    # it serves plain HTTP on :80 and does NOT 301 to HTTPS. That matters here:
    # Cloudflare terminates TLS and forwards HTTP, so a TLS-enabled argocd-server
    # would redirect to https://, get re-forwarded as HTTP, and loop forever.
    service = "http://argocd-server.argocd.svc.cluster.local"
    comment = "Argo CD UI (tunnel) - cluster admin, treat the password accordingly"
  }

  "frigate" = {
    # :8971 is Frigate's AUTHENTICATED port and the ONLY one that may face the
    # internet. Port 5000 serves the same UI and API with auth bypassed
    # completely - verified on 0.18.3: /api/config returns 200 on 5000 and 401
    # on 8971 - so it stays on the LAN LoadBalancer (192.168.50.223:5000) where
    # the HA integration uses it. 8971 is TLS with a cert Frigate self-signs at
    # startup, which no CA can verify, hence no_tls_verify on the hop that is
    # already inside the cluster.
    service        = "https://frigate.frigate.svc.cluster.local:8971"
    comment        = "Frigate UI (tunnel) - authenticated port 8971, never 5000"
    origin_request = { no_tls_verify = true }
  }

  "grafana" = {
    # Service port 80 -> container 3000.
    service = "http://grafana.home.svc.cluster.local"
    comment = "Grafana (tunnel)"
  }
}
