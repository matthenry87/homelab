#!/bin/bash
# Run by CI inside the built image, as the image's own user.
set -euo pipefail
[ "$(id -u)" = 1000 ]
sudo -n true

check() { printf '%-12s ' "$1"; "$@" 2>&1 | head -1; }
check kubectl version --client
check helm version --short
check argocd version --client --short
check kubeseal --version
check terraform version
check gh --version
check aws --version
check gcx --version
check adb version
check fastboot --version
check node --version
check npm --version
check uv --version
check python3 --version
check go version
check cargo --version
check rustc --version
check cmake --version
check meson --version
check java -version
check mvn --version
check kafka-topics.sh --version
command -v jmeter
check git --version
check tmux -V
check rg --version
check claude --version

# A login shell must still find everything (see profile.sh).
zsh -lc 'command -v claude go java mvn kafka-topics.sh cargo'

jq -e . /etc/claude-code/managed-settings.json >/dev/null

playwright screenshot --browser chromium 'data:text/html,<h1>ok</h1>' /tmp/shot.png
file /tmp/shot.png | grep -q 'PNG image'
echo "smoke test passed"
