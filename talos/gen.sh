#!/usr/bin/env bash
# Regenerate controlplane.yaml, worker.yaml + talosconfig from secrets.yaml and the patches.
# Outputs are gitignored.
#
# patches/          the control plane (talos-m920q): every file.
# patches-worker/   the worker's own files, layered over the two that describe hardware
#                   and install rather than role - the installer image (02) and the disk
#                   layout (04). The rest of patches/ is control-plane-only: its node label,
#                   hostname, control-plane metrics and a NUT client that targets loopback.
set -euo pipefail
cd "$(dirname "$0")"
NODE_IP=192.168.50.10
# Gitignored, so absent from a fresh clone. Without this check the globs below would skip
# them silently and render a valid config with no UPS shutdown.
for p in patches/90-nut-client.local.yaml patches-worker/90-nut-client.local.yaml; do
  [[ -f $p ]] || { echo "gen.sh: missing talos/$p - see talos/nut-client.example.yaml" >&2; exit 1; }
done
args=()
for p in patches/*.yaml; do args+=(--config-patch-control-plane "@$p"); done
for p in patches/02-install.yaml patches/04-volumes.yaml patches-worker/*.yaml; do
  args+=(--config-patch-worker "@$p")
done
talosctl gen config home "https://${NODE_IP}:6443" --with-secrets secrets.yaml \
  --talos-version v1.14 "${args[@]}" --output-types controlplane,worker,talosconfig --force
talosctl --talosconfig talosconfig config endpoint "$NODE_IP"
talosctl --talosconfig talosconfig config node "$NODE_IP"
chmod 600 secrets.yaml talosconfig controlplane.yaml worker.yaml
talosctl validate --config controlplane.yaml --mode metal --strict
talosctl validate --config worker.yaml --mode metal --strict
