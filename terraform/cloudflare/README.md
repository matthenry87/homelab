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
terraform plan
terraform apply
```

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

## What it deliberately does not own

- **The tunnel itself.** The API never hands back a tunnel's secret, so a managed
  `cloudflare_zero_trust_tunnel_cloudflared` would plan a replacement, invalidate
  the `TUNNEL_TOKEN` in the `cloudflared-token` sealed secret, and drop remote
  access to Home Assistant. The UUID is pinned in `terraform.tfvars` instead.
- **The cloudflared Deployment**, which stays with Argo CD in `apps/cloudflared/`.
