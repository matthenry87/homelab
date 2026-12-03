# homelab

Single-node Talos Kubernetes cluster on a Lenovo ThinkCentre M920q (`talos-m920q`, 192.168.50.10).
Runs Home Assistant, Frigate and supporting services, managed by Argo CD.

- `talos/`: Image Factory schematic, config patches, and `gen.sh` to regenerate machine config.
  `secrets.yaml`, `talosconfig` and `controlplane.yaml` are gitignored. Keep `secrets.yaml` backed up offline.
- `argocd/`: Argo CD bootstrap (app-of-apps).
- `apps/`: one folder per app.
- `terraform/cloudflare/`: DNS and the cloudflared tunnel's public hostnames.
  Publishing an app = one entry in `terraform.tfvars`, merged to `main`. Plan runs
  on the PR, apply runs on merge. State is in S3, not here.
- `terraform/aws-ci/`: the OIDC roles those workflows assume. Applied from a laptop.
