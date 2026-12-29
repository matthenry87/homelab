#!/bin/bash
# fetch URL HASH FILE - download, then verify against a sha256 or sha512 (told apart by length).
set -euo pipefail
curl -fsSL --retry 5 --retry-all-errors -o "$3" "$1"
algo=256; [ "${#2}" -eq 128 ] && algo=512
echo "$2  $3" | "sha${algo}sum" -c -
