# The HackRF tools, rtl_433 and Python with numpy. Built by .github/workflows/hackrf.yml and
# used by apps/hackrf/: the sweep (hackrf.yaml) and the decoding workbench (decoder.yaml).
#
# The exporter script is not in here: it is mounted from a ConfigMap, so changing it needs no
# rebuild.
#
# trixie-20261123-slim
FROM debian@sha256:8aa5a7bf5a1955bddbe7d74fcdd0b91ab30e74362a8b73af672b0481b35b44a0

RUN apt-get update \
 && apt-get install -y --no-install-recommends \
      hackrf=2024.02.1-3 \
      rtl-433=25.02-1+deb13u1 \
      soapysdr0.8-module-hackrf=0.3.4-2 \
      python3 \
      python3-numpy=1:2.2.4+ds-1 \
 && rm -rf /var/lib/apt/lists/*
