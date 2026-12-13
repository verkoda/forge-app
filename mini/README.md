# FORGE Mini · deployed

**v0.3.1 (build 301) · verified December 13, 2026.** FORGE Mini is the working, read-only desk display under the monitor. It runs on USB power and connects directly to the Raspberry Pi over Wi-Fi. The Mac can be off, including for Codex usage updates.

The Mini has its own firmware version. The [FORGE application](https://github.com/verkoda/homestead/tree/pi-production) and Mini ship separately. Older snapshots that describe a planned CYD or a USB serial display predate this installation.

## What appears on screen

The ESP32-2432S028 uses a 2.8-inch Cheap Yellow Display (CYD) in 320 × 240 landscape, flipped 180° for its desk mount. It shows a single passive screen with mint and white text on a dark background. No taps or page changes are needed.

| Area | Live information |
| --- | --- |
| Header | Local time on the Pi |
| Focus | Active main quest and next unfinished action |
| Codex | Five-hour and weekly percentages **remaining**, bars and local reset times. Amber means 25% or less and coral means 10% or less. |
| Bambu Lab A1 | Printer state, plus progress and estimated time left during a print |

## How it works

1. The separate `forge-mini.service` user service on the Pi reads the local Core API with read-only access. It uses `/api/workspace`, `/api/printer` and `/api/system`. The [Core-native usage collector](https://github.com/verkoda/homestead/blob/pi-production/server/FORGE-USAGE.md) refreshes Codex data about every five minutes.
2. The Pi renders the screen with Python and Pillow. The Mini requests an image about every 15 seconds over a device-authenticated TLS connection on the local Wi-Fi network. It receives pixels, never the workspace token. The display has no editing or capture controls.
3. The same authenticated connection delivers newer firmware over the air. The Mini reboots and resumes polling. A normal Core web release does not install the Mini service or flash the board.

## Verification and troubleshooting

The Pi recorded a wireless upgrade from build 300 to 301. After reboot, the board acknowledged successive build 301 frames while disconnected from the Mac USB port. The Pi service was enabled and active. A later check confirmed a successful scheduled Core usage collection and a fresh sample.

On the Pi, run these checks as the kiosk user. They do not print credentials.

```sh
systemctl --user is-active forge-mini.service
cat ~/.local/share/forge-mini/last-frame.txt
systemctl is-active forge-usage.timer
```

The status file contains a Unix timestamp, firmware build and acknowledgement type. Check it again after 20–30 seconds. A healthy display advances the timestamp with `301 frame` or a newer build.

- **Joining Wi-Fi** — Check network availability and the saved Wi-Fi settings.
- **Connecting to Core** — Check the Pi user service and local network. After roughly 45 seconds without a fresh screen, the board clears the old image and shows connection status.
- **Core offline** — The display feed is running but could not read the workspace. Check Core and the bridge's read access.
- **Stale or Updating** — Codex samples older than 15 minutes are hidden. After a reset, each window waits for a fresh reading. Check the Pi collector if this persists. Stale printer data appears as unavailable.
- **Waiting for Mac** — This belongs to the superseded v0.2 USB firmware. Verify the installed build before troubleshooting Mac software.

This is a deployment record. The firmware, provisioning tools and Pi renderer are maintained separately from this documentation. Keep Wi-Fi credentials, pairing keys, workspace tokens and live screen captures out of GitHub.

## Next firmware release — staged specification

[Mini v0.3.2 interaction specification](v0.3.2-SPEC.md) is approved for implementation: running firmware version footer, read-only touch navigation, loose ends, system and detail screens. No task editing or workspace writes. The deployed version remains v0.3.1 until a new build is verified on the board.
