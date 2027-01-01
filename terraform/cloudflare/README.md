# Cloudflare (Terraform)

DNS for `matthenry87.com` and the ingress rules of the `cloudflared` tunnel that
publishes cluster apps. State is in S3: `matthenry87-homelab-tfstate`, key
`cloudflare/terraform.tfstate`, AWS profile `sounds-of-craig`.

## Add a subdomain

1. Edit `public_apps` in `terraform.tfvars`:

   ```hcl
   "grafana" = { service = "http://grafana.home.svc.cluster.local" }
   ```

2. `terraform plan` then `terraform apply`.

That one entry creates the proxied `grafana.matthenry87.com` CNAME to the tunnel
*and* the ingress rule telling cloudflared where to proxy. No dashboard clicking,
and no repeat of the CNAME that silently kept pointing at the old tunnel.

`service` is resolved from inside the `cloudflared` pods in namespace `home`:

| app shape                  | service value                                      |
| -------------------------- | -------------------------------------------------- |
| normal ClusterIP/LB Service | `http://<svc>.<namespace>.svc.cluster.local:<port>` |
| hostNetwork (Home Assistant) | `http://192.168.50.10:<port>`                     |
| HTTPS origin, self-signed  | add `origin_request = { no_tls_verify = true }`     |

### Point at the app's authenticated port, not just any open one

An app can serve the same UI on two ports with different auth. Frigate is the
trap: `:5000` and `:8971` both render the full UI, but 5000 skips authentication
by design — on 0.18.3, `/api/config` answers `200` on 5000 and `401` on 8971.
Publishing 5000 would have put the cameras and recordings online with no login,
so the tunnel targets `https://…:8971` (self-signed, `no_tls_verify`) and 5000
stays on the LAN LoadBalancer for the Home Assistant integration.

Before adding an entry, check what the port you chose actually requires:

```sh
kubectl -n <ns> exec deploy/<app> -- curl -sk -o /dev/null -w '%{http_code}\n' \
  http://127.0.0.1:<port>/<an-endpoint-that-should-need-a-login>
```

A `200` where you expected `401` means that port is not the one to publish.

## Cloudflare Access (the login in front of the login)

**A tunnel authenticates nothing.** It publishes a hostname to the whole
internet and only saves you a port forward. Measured from a machine with no
cookies, before Access existed here:

```
$ curl -s -o /dev/null -w '%{http_code} %{redirect_url}\n' https://ha.matthenry87.com/
200
```

Straight through to Home Assistant — no `*.cloudflareaccess.com` redirect, no
`cf-access-*` headers. The account-level Gmail/OTP sign-in you may be thinking
of is how you log in to **dash.cloudflare.com**, and Tailscale's SSO is how you
join the tailnet. Neither puts anything in front of a published app.

`access.tf` fixes that: Cloudflare emails a one-time PIN to an address in
`access_emails` and will not proxy the request into the cluster until it is
entered. The app's own password still applies afterwards — this is a second
factor, not a replacement.

It defaults to **on** (`access = optional(bool, true)`), so a subdomain added in
a hurry is protected without anyone remembering this file. Opting out is the
thing you have to write down:

```hcl
"ha-mobile" = {
  service = "https://traefik.traefik.svc.cluster.local"
  access  = false   # the companion app can't complete a browser sign-in
}
```

`terraform output access_unprotected` lists everything currently naked on the
internet. An unexpected name in that list is a finding.

### Letting someone into one app

`access_emails` opens **every** protected app, Argo CD included. For someone who
should only see one, set `access_guests = true` on that app and add their address
to the `TF_VAR_ACCESS_GUEST_EMAILS` repo secret. Every guest can reach every app
with that flag. Changing a secret does not start a run: dispatch the Terraform
workflow on `main` afterwards to apply it.

### Holes in the gate, narrower than a whole hostname

Opting a hostname out entirely is the blunt option. Two finer ones exist, both
used by `ha`:

- `access_bypass_paths = ["/api/google_assistant", …]` creates a second Access
  application on the same hostname, scoped to those paths, with a Bypass-for-
  everyone policy. Access matches the most specific application, so those paths
  never see a PIN. This is what lets Google's servers reach HA's fulfillment and
  OAuth endpoints while a browser on `/` still has to sign in.
  `terraform output access_bypassed_paths` lists every such path.
- `access_bypass_home = true` adds a Bypass policy for `access_bypass_ips` - the
  home WAN address, so a LAN device that reaches the app by its public name (a TV
  casting a stream) is not stopped at a login it cannot complete. The address is
  the `TF_VAR_ACCESS_BYPASS_IPS` repo secret (`TF_VAR_access_bypass_ips` locally),
  sensitive and kept out of this public repo like `access_emails`. It is a
  residential IP and can change: if casting starts hitting the login page, check
  it first.

A consequence worth knowing: testing a gated hostname **from home** proves
nothing, because the home address bypasses it. Test from a phone on cellular.

Access gates **browsers**. The `argocd` CLI, a Grafana API token or a webhook
cannot answer an OTP prompt and will receive the sign-in page instead of the
app. Give those a [service
token](https://developers.cloudflare.com/cloudflare-one/identity/service-tokens/)
via a `service_token` selector in the policy's `include`, or point them at the
LAN/Tailscale address, which never touches Cloudflare.

The token needs **Account → Access: Apps and Policies → Edit** on top of the
scopes below. One manual prerequisite Terraform does not cover: One-time PIN has
to be an enabled login method under Zero Trust → Settings → Authentication.

## Running it

Normally you don't - GitHub Actions does. Edit `terraform.tfvars` (the github.com
web editor works fine from a phone), open a PR, and `.github/workflows/terraform.yml`
posts the plan as a PR comment. Merging to `main` applies it. Pushing straight to
`main` also applies, just without a plan to read first.

CI authenticates to AWS with OIDC (roles in `../aws-ci/`, no stored keys) and to
Cloudflare with the `CLOUDFLARE_API_TOKEN` repo secret.

Locally:

```sh
export AWS_PROFILE=sounds-of-craig          # state bucket
export CLOUDFLARE_API_TOKEN=...             # see below
export TF_VAR_access_emails='["you@example.com","you@work.example"]'
export TF_VAR_access_guest_emails='["guest@example.com"]'
export TF_VAR_access_bypass_ips='["203.0.113.7/32"]'   # the home WAN address
terraform plan
terraform apply
```

`TF_VAR_access_emails` is deliberately not in `terraform.tfvars`: this repo is
public and that list names exactly which accounts can authenticate to the
cluster. It lives in the `TF_VAR_ACCESS_EMAILS` repo secret, and the variable is
marked `sensitive` so the plan CI posts to a public PR shows `(sensitive value)`
instead of the addresses. There is no default — a missing value fails the run
rather than silently emptying the allow list.

The `homelab` token needs, scoped to this account and the `matthenry87.com` zone:

- Account → Cloudflare Tunnel → Edit
- Zone → DNS → Edit
- Zone → Zone → Read *(only if you swap `zone_id` back for a `cloudflare_zones`
  lookup — the ID is pinned in `terraform.tfvars` to keep plan output quiet)*

Create it at <https://dash.cloudflare.com/profile/api-tokens>. It is not stored in
this repo. To keep it out of your shell history, put it in the login keychain:

```sh
security add-generic-password -a "$USER" -s cloudflare-homelab -w   # prompts
export CLOUDFLARE_API_TOKEN=$(security find-generic-password -a "$USER" -s cloudflare-homelab -w)
```

## What Terraform owns

- every DNS record in the zone (`dns.tf` for tunnel apps, `dns_email.tf` for
  Email Routing's MX/SPF/DKIM)
- the tunnel's public hostname / ingress list (`tunnel.tf`) — **applying replaces
  the dashboard's list**, so the dashboard is now read-only for this tunnel
- the Access applications and the reusable email-OTP policy behind them
  (`access.tf`), one application per protected hostname

## What it deliberately does not own

- **The tunnel itself.** The API never hands back a tunnel's secret, so a managed
  `cloudflare_zero_trust_tunnel_cloudflared` would plan a replacement, invalidate
  the `TUNNEL_TOKEN` in the `cloudflared-token` sealed secret, and drop remote
  access to Home Assistant. The UUID is pinned in `terraform.tfvars` instead.
- **The cloudflared Deployment**, which stays with Argo CD in `apps/cloudflared/`.
