# FORGE Mini · 301 deployed, 302 staged

**v0.3.1 (build 301) · verified December 13, 2026.** FORGE Mini is the working, read-only desk display under the monitor. It runs on USB power and connects directly to the Raspberry Pi over Wi-Fi. The Mac can be off, including for Codex usage updates.

The Mini has its own firmware version. The [FORGE application](https://github.com/verkoda/homestead/tree/pi-production) and Mini ship separately. Older snapshots that describe a planned CYD or a USB serial display predate this installation.

**Staged December 13, 2026 · v0.3.2 (build 302).** The candidate compiled and passed software tests. The Pi service and physical board still run the verified installation. No 302 firmware offer, board flash or production merge has occurred.

## Staged source

| Location | Responsibility |
| --- | --- |
| [main.cpp](src/main.cpp), [ui.h](src/ui.h), [touch.h](src/touch.h) | ESP32 polling, OTA, display overlays, gestures and measured touch calibration |
| [platformio.ini](platformio.ini), [requirements.txt](requirements.txt) | Pinned firmware platform, display and touch libraries, host tools |
| [mini.py](mini.py), [screens.py](screens.py), [bridge.py](bridge.py) | Fixed Core GET routes, legacy renderer, new Pillow screens and authenticated TLS service |
| [Unit](forge-mini.service), [installer](deploy-pi.sh), [provisioning](provision.py), [OTA publisher](publish.sh) | Independent service installation, USB pairing and controlled firmware offers |
| [Hardware](HARDWARE.md), [operations](OPERATIONS.md), [approved spec](v0.3.2-SPEC.md) | Pin evidence, calibration, acceptance, deployment and rollback |
| [301 source baseline](https://github.com/verkoda/homestead/tree/319d29a31d89038809248dd20695b57aab06989c/mini) | Sanitized recovery reference. Use the privately saved, verified binary for exact rollback. |

### What changes in 302

- Overview retains the main quest, next action, Codex bars and A1 progress. It uses local 24-hour time and shows a finish time. Tap the focus area, Codex or printer to see the current mission and unfinished tasks, remaining allowances and resets, or printer progress, ETA and layers.
- Swipe horizontally or tap a bottom indicator to switch between Overview, Loose ends and System. Loose ends follows Core's open-task rule, including orphaned project references, and orders Now, Next, Later, then other stages. Swipe vertically through overflow. The mission page uses a virtual Unsorted group when needed.
- System shows Core health and Pi temperature. The ESP32 draws signal strength, elapsed seconds since its last displayed frame, and the running firmware version and build. Tap the footer for device details. Refresh now only requests a screen. Back restores the originating page.
- Hold a non-control area to dim or restore. After 60 seconds without interaction the screen returns to Overview at the chosen brightness. Navigation stays read-only. There are no workspace writes, task controls, model calls or printer commands.
- The board paints its compiled version and page indicators locally in rows 202–239. The desired OTA build is never a screen label. The Wi-Fi worker and display loop share a single frame buffer with an acknowledgement handshake. Responses from older navigation revisions are discarded.

### Protocol and rollout

TLS 1.2 with the existing device PSK protects both modes. Build 301 sends `MINI 301` and receives the original `FRAME` header and 77,312-byte payload (256 little-endian RGB565 entries plus 320 × 240 indices). Build 302 sends `MINI 302 <page> <zero-based index>` with an optional trailing `poll` for scheduled refreshes. The bridge accepts only overview, loose, system, codex, quest, printer and device. It returns `FRAME <clamped index> <page count>` and the same payload format. Each header ends with a newline. The device acknowledges a displayed frame with `OK`. Only scheduled polls or legacy requests can receive an approved `UPDATE <length>` response. A tap never initiates an update.

### Release log

| Check | December 13 result |
| --- | --- |
| Baseline | Live release selector and acknowledgements read 301. The Pi firmware matched the local binary by SHA-256. The original firmware, source, renderer, unit and release marker were backed up privately and checksummed. |
| Candidate | ESP32 build 302 compiled. Static RAM 52,268 bytes, flash 1,073,783 bytes of the 1,310,720-byte slot. Image checksum and validation hash passed. |
| Software | Nine Python tests passed on the Mac and in an isolated directory on the Pi. Six synthetic 301 frame payloads matched the installed renderer byte for byte. The local PSK test exercised both wire formats, invalid authentication, page restrictions, upgrade and withdrawal behavior. |
| Interaction | Host C++ tests passed for simulated swapped/inverted touch axes, rejected calibration, debounce, holds, swipe wrap, indicators, details, Back, list paging, refresh, superseded selections and idle return. Synthetic 320 × 240 previews were inspected. The OTA tool passed a local mock digest, offer, replay and withdrawal test. |
| **Pending** | Verify touch controller wiring, physical nine-target calibration, orientation, actual LEDC brightness, responsiveness under load, stale clearing, network recovery, upgrade, cold reboot and rollback on hardware. Check live 301 acknowledgements with the new renderer before OTA. Record actual results here and promote the Guide status only after verification. |

## Verified build 301 display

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

Keep Wi-Fi credentials, pairing keys, workspace tokens, firmware binaries and live screen captures out of GitHub.
