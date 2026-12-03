#!/usr/bin/env bash
# Regenerate controlplane.yaml + talosconfig from secrets.yaml and patches/. Outputs are gitignored.
set -euo pipefail
cd "$(dirname "$0")"
NODE_IP=192.168.50.10
args=(); for p in patches/*.yaml; do args+=(--config-patch "@$p"); done
talosctl gen config home "https://${NODE_IP}:6443" --with-secrets secrets.yaml \
  --talos-version v1.14 "${args[@]}" --output-types controlplane,talosconfig --force
talosctl --talosconfig talosconfig config endpoint "$NODE_IP"
talosctl --talosconfig talosconfig config node "$NODE_IP"
chmod 600 secrets.yaml talosconfig controlplane.yaml
talosctl validate --config controlplane.yaml --mode metal --strict
