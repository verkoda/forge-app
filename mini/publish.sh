#!/bin/bash
# Only offer the exact tested binary, via the Mini service. Never part of Core deploy.
set -euo pipefail
cd "$(dirname "$0")"
: "${MINI_PI:?Set MINI_PI to your Pi SSH host alias}"
opts=(-oBatchMode=yes -oStrictHostKeyChecking=yes)
dir=.local/share/forge-mini
if [[ ${1:-} == --withdraw ]]; then
  ssh "${opts[@]}" "$MINI_PI" "cd $dir && rm -f release"
  exit
fi
build=$(sed -nE 's/^constexpr unsigned BUILD *= *([0-9]+);$/\1/p' src/main.cpp)
[[ "$build" =~ ^[0-9]{1,9}$ && ${1:-} == --offer && ${2:-} == "$build" ]] || {
  echo 'Usage: bash publish.sh --offer BUILD TESTED_SHA256 | --withdraw' >&2; exit 2; }
"${PIO:-pio}" run
bin=.pio/build/cyd/firmware.bin
digest=$(shasum -a 256 "$bin" | awk '{print $1}')
[[ ${3:-} == "$digest" ]] || { echo 'Tested image digest required'; exit 1; }
scp -q "${opts[@]}" "$bin" "$MINI_PI:$dir/firmware-$build.part"
ssh "${opts[@]}" "$MINI_PI" bash -s -- "$build" "$digest" <<'REMOTE'
set -euo pipefail
umask 077
cd ~/.local/share/forge-mini
exec 9>.offer.lock
flock -n 9
test -s screens.py
systemctl --user is-active --quiet forge-mini
read -r stamp current kind <last-frame.txt
[[ $kind == frame && $stamp -gt $(stat -c %Y bridge.py) && $(date +%s) -lt $((stamp+60)) ]] || { echo 'Need fresh renderer acknowledgement'; exit 1; }
previous=0
if [[ -e release ]]; then previous=$(cat release); fi
[[ $previous =~ ^[0-9]{1,9}$ && $current =~ ^[0-9]{1,9}$ && $1 -gt $current && $1 -gt $previous ]] || { echo 'Build must increase'; exit 1; }
file=firmware-$1
echo "$2  $file.part" | sha256sum -c -
test "$(wc -c <"$file.part")" -le 1310720
if [[ -e $file.bin ]]; then cmp "$file.bin" "$file.part"; fi
mv "$file.part" "$file.bin"
printf '%s\n' "$1" >release.tmp
mv release.tmp release
echo "Offering Mini build $1"
REMOTE
