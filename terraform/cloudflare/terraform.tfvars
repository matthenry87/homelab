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
#
# Three of these now point at Traefik rather than at the app's own Service.
# That is deliberate: it puts public and LAN traffic on one routing layer, so
# Traefik's metrics and traces cover both. Pointing cloudflared straight at a
# Service would mean tracing only ever saw LAN hits.
#
# Two things about that hop are load-bearing:
#
#   https://, not http://  Traefik redirects :80 -> :443 at the entrypoint, with
#       no per-host exceptions. An HTTP origin would send the client back to the
#       public hostname -> Cloudflare -> tunnel -> :80 -> redirect, forever. It
#       is the same loop the argocd note below describes, one layer out.
#
#   origin_server_name     cloudflared takes SNI and the name it verifies from
#       the service URL, which is the in-cluster Service DNS name - not on the
#       certificate. This pins the expected name to the public hostname instead,
#       which the wildcard does cover. Without it the origin leg fails TLS
#       verification; with no_tls_verify instead, it would succeed unverified.
#
# cloudflared forwards the original Host header untouched, which is what the
# HTTPRoutes match on, so nothing needs http_host_header.
# ---------------------------------------------------------------------------
public_apps = {
  "ha" = {
    # There IS a Service to target now: apps/home-assistant/service.yaml is a ClusterIP
    # Service selecting the hostNetwork pod, whose podIP is the node IP. HA still runs on
    # the host network - the Service did not change that - so nothing about its discovery
    # integrations depends on this entry.
    #
    # Moving off http://192.168.50.10:8123 is what finally gives HA what every other app
    # already had: Traefik's per-route metrics, one span per request, and the Let's Encrypt
    # wildcard on the origin leg instead of plain HTTP to a bare node IP.
    #
    # ROLLBACK, and expect to need it less than you think but to want it quickly: set this
    # back to "http://192.168.50.10:8123" and drop origin_request. The hostPort is still
    # there, so that path never stopped working.
    service        = "https://traefik.traefik.svc.cluster.local"
    comment        = "Home Assistant (tunnel) - via the Traefik Gateway"
    origin_request = { origin_server_name = "ha.matthenry87.com" }

    # Access is ON for this hostname, with holes punched for the clients that
    # cannot answer a PIN. The Google Assistant smart-home Action (project
    # homeassistant-lab-045c8, `google_assistant:` in configuration.yaml) has its
    # fulfillment URL pointed here, and Google's servers call it unattended:
    #
    #   POST /api/google_assistant HTTP/1.1" 200
    #   user-agent: Google-Cloud-Functions/2.1  (via the cloudflared pods)
    #
    # A PIN gate would answer that with a login page and every voice command
    # would stop. So these paths bypass Access for everyone, and HA's own auth
    # (plus ip_ban / login_attempts_threshold) is what guards them:
    #
    #   /api/google_assistant   Google's fulfillment POST
    #   /auth/*                 OAuth account linking (authorize + token)
    #   /frontend_latest/*      the HA login page Google's linking flow renders
    #   /static/*               ...and its assets
    #   /api/hls/*              camera streams handed to cast devices
    #
    # access_bypass_home lets the home WAN address straight through (TV casting).
    # The address itself is the TF_VAR_ACCESS_BYPASS_IPS secret, not in this repo.
    #
    # The companion app uses ha-mobile below, which has no Access at all.
    access_bypass_home = true
    access_bypass_paths = [
      "/api/google_assistant",
      "/auth/*",
      "/frontend_latest/*",
      "/static/*",
      "/api/hls/*",
    ]
  }

  "ha-mobile" = {
    # Its own origin_server_name, not `ha`'s: cloudflared verifies the name it is given,
    # and the wildcard covers this label too. Both hostnames land on the same HTTPRoute.
    service        = "https://traefik.traefik.svc.cluster.local"
    comment        = "Home Assistant for the companion app (tunnel) - via the Traefik Gateway"
    origin_request = { origin_server_name = "ha-mobile.matthenry87.com" }

    # No Access. This hostname exists FOR the companion app, which cannot
    # complete a browser sign-in flow, and it calls far more paths than the
    # Google exceptions on `ha` would cover. HA's own auth guards it.
    access = false
  }

  # Everything below gets Cloudflare Access (email OTP) by default, so the
  # edge demands a PIN before the request is proxied into the cluster. That is
  # `access = optional(bool, true)` in variables.tf - opting out is the thing
  # you have to write down, not opting in.

  "argocd" = {
    service        = "https://traefik.traefik.svc.cluster.local"
    comment        = "Argo CD UI (tunnel) - cluster admin, treat the password accordingly"
    origin_request = { origin_server_name = "argocd.matthenry87.com" }
  }

  "frigate" = {
    # Still lands on Frigate's AUTHENTICATED port - the HTTPRoute in
    # apps/frigate/httproute.yaml targets 8971, never 5000. Port 5000 serves the
    # same UI and API with auth bypassed completely (verified on 0.18.3:
    # /api/config returns 200 on 5000 and 401 on 8971), and it is now
    # ClusterIP-only, so it is off the LAN as well as off the internet.
    #
    # no_tls_verify is gone: the self-signed cert it existed for is gone too.
    # Frigate's `tls.enabled: false` makes 8971 plain HTTP inside the cluster and
    # Traefik presents the real Let's Encrypt wildcard on this hop.
    service        = "https://traefik.traefik.svc.cluster.local"
    comment        = "Frigate UI (tunnel) - authenticated port 8971, never 5000"
    origin_request = { origin_server_name = "frigate.matthenry87.com" }
  }

  "grafana" = {
    service        = "https://traefik.traefik.svc.cluster.local"
    comment        = "Grafana (tunnel)"
    origin_request = { origin_server_name = "grafana.matthenry87.com" }

    # Guests get a PIN here and nowhere else. Give each one a Viewer account in Grafana.
    access_guests = true
  }

  "clock" = {
    # The Ulanzi clock: a device on the LAN, not a pod, so there is no Service for an
    # HTTPRoute to target. Going through Traefik would need a hand-written EndpointSlice,
    # which Argo CD excludes by default and would never apply. So cloudflared goes
    # straight to it. The address must stay a DHCP reservation in UniFi.
    service = "http://192.168.50.171"
    comment = "AWTRIX clock UI (tunnel) - direct to the device"
  }

  "kubernetes" = {
    # Headlamp. Its login is a cluster-admin service account token, so never set
    # `access = false` here: that token would be the only thing in front of the cluster.
    service        = "https://traefik.traefik.svc.cluster.local"
    comment        = "Headlamp, the Kubernetes UI (tunnel) - cluster admin"
    origin_request = { origin_server_name = "kubernetes.matthenry87.com" }
  }
}

# ---------------------------------------------------------------------------
# LAN hostnames. One unproxied A record each, pointing at the Traefik Gateway,
# so the apps are reachable by name on the LAN instead of one VIP per app.
# See dns_lan.tf for why these are in the public zone.
# ---------------------------------------------------------------------------
#
# `ha` is additive and safe to apply before anything else changes: it creates
# ha.home.matthenry87.com -> the Gateway, which is the hostname that verifies Home
# Assistant through Traefik WITHOUT touching the two tunnel entries above, which the
# companion app and Google's fulfillment depend on. Those flip in a follow-up, once this
# path is proven.
lan_vip  = "192.168.50.221"
lan_apps = ["argocd", "frigate", "grafana", "ha", "kubernetes", "obico", "printer-cam"]
