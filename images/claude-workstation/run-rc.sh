#!/bin/bash
# run-rc.sh DIR - keep a Remote Control server running in DIR.
set -uo pipefail
trap : INT   # Ctrl+C stops the server, not this loop

until cd "$1" 2>/dev/null; do
  echo "$1 does not exist yet. Create or clone it; trying again in 30s."
  sleep 30
done

# Each session gets its own worktree, so two sessions cannot edit the same files.
spawn=same-dir
git rev-parse --is-inside-work-tree >/dev/null 2>&1 && spawn=worktree

while true; do
  # Remote Control needs a claude.ai login. API keys and setup-token do not work.
  if claude auth status >/dev/null 2>&1; then
    claude remote-control --spawn "$spawn" --permission-mode auto
    # It exits by itself after about 10 minutes without network.
    echo "Remote Control stopped (exit $?). Restarting in 30s."
    sleep 30
  else
    claude auth login --claudeai || sleep 30
  fi
done
