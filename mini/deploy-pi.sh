#!/bin/bash
# Renderer only. Pairing material and release selection stay on the Pi.
set -euo pipefail
cd "$(dirname "$0")"
: "${MINI_PI:?Set MINI_PI to your Pi SSH host alias}"
opts=(-oBatchMode=yes -oStrictHostKeyChecking=yes)
stage=$(ssh "${opts[@]}" "$MINI_PI" 'umask 077; mkdir -p ~/.local/share; mktemp -d ~/.local/share/mini-stage.XXXXXXXX')
[[ "$stage" =~ ^/[A-Za-z0-9/_.-]+/mini-stage\.[A-Za-z0-9]+$ ]]
scp -q "${opts[@]}" mini.py screens.py bridge.py test_mini.py test_pages.py forge-mini.service "$MINI_PI:$stage/"
ssh "${opts[@]}" "$MINI_PI" bash -s -- "$stage" <<'REMOTE'
set -euo pipefail
umask 077
stage=$1
cd "$stage"
python3 -m unittest -v
live=$HOME/.local/share/forge-mini
unit=$HOME/.config/systemd/user
mkdir -p "$unit"
cd "$live"
test -s read.key && test -s mini.psk || { echo 'Install private keys first'; exit 1; }
# Test local read access without replacing or printing credentials.
python3 -I - "$stage" <<'PY'
import sys
from pathlib import Path
sys.path.insert(0,sys.argv[1])
import bridge,mini
bridge.context(bytes.fromhex(Path('mini.psk').read_text().strip()))
for route in ('workspace','system','printer'): mini.fetch(route)
PY
backup=$(mktemp -d "$HOME/.local/share/mini-backup.XXXXXXXX")
for f in mini.py bridge.py screens.py test*.py forge-mini.service firmware-*.bin release; do
  if [[ -f $f ]]; then cp "$f" "$backup/"; fi
done
if [[ -f $unit/forge-mini.service ]]; then cp "$unit/forge-mini.service" "$backup/"; fi
echo "Renderer backup: $backup"
restore() {
  if [[ -f $backup/bridge.py ]]; then
    cp "$backup/"*.py .
    cp "$backup/forge-mini.service" .
    cp forge-mini.service "$unit/"
    systemctl --user daemon-reload
    systemctl --user restart forge-mini
  fi
}
if systemctl --user is-active --quiet forge-mini; then systemctl --user stop forge-mini; fi
trap restore ERR
cp "$stage/"*.py "$stage/forge-mini.service" .
cp forge-mini.service "$unit/"
systemctl --user daemon-reload
systemctl --user enable --now forge-mini
sleep 3
systemctl --user is-active --quiet forge-mini
trap - ERR
echo 'Renderer installed. Check consecutive frame acknowledgements before any OTA offer.'
REMOTE
