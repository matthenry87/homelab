# hackrf_sweep plus Python. Deployed by apps/hackrf/, built by .github/workflows/hackrf.yml.
#
# The exporter script is not in here: it is mounted from a ConfigMap, so changing it needs no
# rebuild.
#
# trixie-20261123-slim
FROM debian@sha256:8aa5a7bf5a1955bddbe7d74fcdd0b91ab30e74362a8b73af672b0481b35b44a0

RUN apt-get update \
 && apt-get install -y --no-install-recommends hackrf=2024.02.1-3 python3 \
 && rm -rf /var/lib/apt/lists/*
