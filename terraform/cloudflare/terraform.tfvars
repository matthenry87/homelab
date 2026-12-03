account_id = "2e26ee5f4ece53d3943bac506b07abf2"
zone_name  = "matthenry87.com"
zone_id    = "d5e331274d4b10b236df4febad009bdb"
tunnel_id  = "db909c3c-f143-44f2-be8d-38c6e7825177"

# NOTE: `access_emails` is intentionally absent from this file. It is the list of
# accounts that can get a one-time PIN at the Access sign-in page - i.e. exactly
# who to phish to reach this cluster - and this repo is public. It comes from the
# TF_VAR_ACCESS_EMAILS repo secret in CI, or TF_VAR_access_emails locally. See
# variables.tf and README.md.

# ---------------------------------------------------------------------------
# Published apps. Add a subdomain = add an entry here, then `terraform apply`.
# Terraform creates the proxied CNAME *and* the tunnel ingress rule together.
# ---------------------------------------------------------------------------
public_apps = {
  "ha" = {
    # Home Assistant runs with hostNetwork, so there is no Service to target.
    service = "http://192.168.50.10:8123"

    # No Access here, and this one is load-bearing, not a preference. The
    # Google Assistant smart-home Action (project homeassistant-lab-045c8,
    # `google_assistant:` in configuration.yaml) has its fulfillment URL
    # pointed at this tunnel, and Google's servers POST to it unattended:
    #
    #   POST /api/google_assistant HTTP/1.1" 200
    #   user-agent: Google-Cloud-Functions/2.1  (via the cloudflared pods)
    #
    # A one-time-PIN gate would answer that POST with a login page instead of
    # HA, and every voice command would stop working. Same for the companion
    # app's login and any other webhook. HA's own auth plus its ip_ban /
    # login_attempts_threshold settings are what guards this hostname.
    access = false
  }

  "ha-mobile" = {
    service = "http://192.168.50.10:8123"

    # Same reasoning, and more so - this hostname exists FOR the companion app,
    # which cannot complete a browser sign-in flow.
    access = false
  }

  # Everything below gets Cloudflare Access (email OTP) by default, so the
  # edge demands a PIN before the request is proxied into the cluster. That is
  # `access = optional(bool, true)` in variables.tf - opting out is the thing
  # you have to write down, not opting in.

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
