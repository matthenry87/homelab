# aws-ci (Terraform)

The two IAM roles GitHub Actions assumes via OIDC to run `terraform/cloudflare/`:

| role | trusted for | can do |
| --- | --- | --- |
| `homelab-terraform-plan` | `pull_request` runs only | read the state object |
| `homelab-terraform-apply` | pushes to `refs/heads/main` only | read + write the state object |

Neither role can touch anything in AWS beyond the `cloudflare/` prefix of the
`matthenry87-homelab-tfstate` bucket. The account-level OIDC provider is shared
with sounds-of-craig and read here as a data source, not managed.

## Bootstrap-only

Apply this from a laptop, never from CI - that is the point of keeping it in its
own root module. CI holds no IAM permissions, so a compromised workflow cannot
widen its own access.

```sh
export AWS_PROFILE=sounds-of-craig
terraform init
terraform apply
```

Then publish the ARNs as repo *variables* (not secrets - role ARNs aren't secret):

```sh
gh variable set AWS_TERRAFORM_PLAN_ROLE_ARN  -R matthenry87/homelab -b "$(terraform output -raw plan_role_arn)"
gh variable set AWS_TERRAFORM_APPLY_ROLE_ARN -R matthenry87/homelab -b "$(terraform output -raw apply_role_arn)"
```

The Cloudflare token stays a repo *secret* (`CLOUDFLARE_API_TOKEN`); Cloudflare
has no OIDC federation, so that one credential is unavoidably static.
