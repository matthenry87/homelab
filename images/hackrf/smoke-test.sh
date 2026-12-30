#!/bin/bash
# Run by CI inside the built image. There is no HackRF there, so getting as far as "not
# found" is the pass: it means the binary, libhackrf, libusb and fftw all load.
set -euo pipefail
python3 --version
out="$(hackrf_sweep -B -a 0 -p 0 -f 80:1000 -w 100000 2>&1 || true)"
echo "$out" | head -1
grep -q 'HackRF not found' <<<"$out"
