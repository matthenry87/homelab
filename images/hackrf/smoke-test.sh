#!/bin/bash
# Run by CI inside the built image. There is no HackRF there, so getting as far as "not
# found" is the pass: it means the binary, libhackrf, libusb and fftw all load.
set -euo pipefail
python3 --version
out="$(hackrf_sweep -B -a 0 -p 0 -f 80:1000 -w 100000 2>&1 || true)"
echo "$out" | head -1
grep -q 'HackRF not found' <<<"$out"

# The decoding tools. rtl_433 has to load and decode nothing from a second of silence.
python3 -c 'import numpy; print("numpy", numpy.__version__)'
rtl_433 -V 2>&1 | head -1
ls /usr/lib/*/SoapySDR/modules*/libHackRFSupport.so
head -c 4000000 /dev/zero > /tmp/silence_433.5M_2000k.cs8
rtl_433 -r /tmp/silence_433.5M_2000k.cs8
hackrf_transfer -h 2>&1 | grep -q 'Receive data into file'
