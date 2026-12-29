#!/bin/bash
# Runs one Remote Control server per directory, each in its own tmux window.
#
# tmux because `claude remote-control` needs a terminal for its first-run questions (sign in,
# trust the folder, enable Remote Control). Answer them with:
#   kubectl -n claude exec -it deploy/claude-workstation -- tmux -u attach
set -euo pipefail

dirs_file=~/.config/claude-rc/dirs
repo=~/workspace/homelab

# local-path creates the volume as root with mode 0777.
sudo chown claude:claude "$HOME"
chmod 0755 "$HOME"

mkdir -p ~/workspace "$(dirname "$dirs_file")"
[ -e ~/.zshrc ] || cp /usr/local/share/workstation/zshrc ~/.zshrc
[ -e ~/.tmux.conf ] || cp /usr/local/share/workstation/tmux.conf ~/.tmux.conf
[ -e "$dirs_file" ] || echo "$repo" > "$dirs_file"
# Not fatal: with no network at boot the window below says the directory is missing, and
# retries.
[ -e "$repo" ] || git clone https://github.com/matthenry87/homelab.git "$repo" || true

# A shell to land in, then a window per directory.
tmux new-session -d -s main -n shell -c "$HOME"
while IFS= read -r dir; do
  case $dir in ''|'#'*) continue ;; esac
  tmux new-window -d -t main: -n "rc-$(basename "$dir")" run-rc.sh "$dir"
  echo "Remote Control window started for $dir"
done < "$dirs_file"

# Ctrl+C is the clean way to stop a server: its sessions can then be resumed after a restart.
# shellcheck disable=SC2329  # called by the trap
stop() {
  tmux list-windows -t main -F '#{window_id} #{window_name}' | while read -r id name; do
    case $name in rc-*) tmux send-keys -t "$id" C-c ;; esac
  done
  sleep 5
  exit 0
}
trap stop TERM INT

while tmux has-session -t main 2>/dev/null; do
  sleep 10 & wait $! || true
done
echo "tmux exited" >&2
exit 1
