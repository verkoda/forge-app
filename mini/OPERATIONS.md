# Mini installation, deployment and recovery

**Staged only.** Build 301 remains live. This runbook separates renderer installation, an approved bench flash and an approved OTA offer. Each changes different equipment. A commit or a Core web deployment does none of them.

## Prepare a checkout

Use `forge-weather-v0.7.5` and run commands from `mini/`. Use a private SSH config alias in `MINI_PI` for the Pi kiosk user, with the correct key and an already verified host key. The scripts require noninteractive SSH. Set `PORT` to the actual USB serial device when attached. Keep pairing material outside the checkout.

```sh
export MINI_PI=your-pi-ssh-alias
python3.13 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest -v
c++ -std=c++17 -Wall -Wextra -Werror tests/ui.cpp -o /tmp/mini-ui-test
/tmp/mini-ui-test
python tests/dry_run.py
pio run
esptool image-info .pio/build/cyd/firmware.bin
shasum -a 256 .pio/build/cyd/firmware.bin
```

The dry run uses temporary fake SSH, SCP, systemd and firmware files. It has no network access. Tests use synthetic records. The firmware uses PlatformIO's default ESP32 4 MB two-slot partition table and the pinned platforms and libraries in [platformio.ini](platformio.ini). The printer and workspace are reachable only through three fixed GET routes on Core's loopback API. No printer credentials or workspace write key are used.

## Existing installation

1. Verify the [pin mapping](HARDWARE.md), the current release and two advancing acknowledgements. The service directory is `~/.local/share/forge-mini` on the Pi. Confirm there is no newer queued offer. Save a private copy of the exact running image before changing anything.

```sh
ssh "$MINI_PI" 'cd ~/.local/share/forge-mini && cat release last-frame.txt && sha256sum firmware-301.bin'
umask 077
BACKUP=$(mktemp -d "$HOME/mini-301.XXXXXXXX")
scp "$MINI_PI:.local/share/forge-mini/firmware-301.bin" "$BACKUP/"
scp "$MINI_PI:.local/share/forge-mini/mini.py" "$MINI_PI:.local/share/forge-mini/bridge.py" "$MINI_PI:.local/share/forge-mini/forge-mini.service" "$BACKUP/"
shasum -a 256 "$BACKUP/firmware-301.bin"
```

For the verified installation the build 301 SHA-256 is `50f6838da9ef3d91534e716358bdddca88cea5952a01540ea3e7c0582c863683`. Stop on a mismatch and identify the active release. Preserve NVS, the Pi pairing files and the private backup.

2. **Renderer first, after approval.** Run `bash deploy-pi.sh`. It runs isolated tests, checks local read access, prints a Pi backup directory, installs the renderer and user service, and leaves credentials and the firmware release selector alone. Save the printed directory. Verify at least two newer `301 frame` entries 20 seconds apart and inspect the old overview before proceeding.

```sh
ssh "$MINI_PI" 'systemctl --user is-active forge-mini && cd ~/.local/share/forge-mini && cat last-frame.txt && sleep 20 && cat last-frame.txt'
```

3. **Bench acceptance, after approval.** Connect the installed board by USB. Set `PORT` from `pio device list`. With the OTA offer still at 301, run `pio run -t upload --upload-port "$PORT"`. Use the [nine-target procedure](HARDWARE.md). Save the tested image digest with `TESTED_SHA256=$(shasum -a 256 .pio/build/cyd/firmware.bin | awk '{print $1}')`. Verify the controls and footer, reconnect after loss, cold reboot, brightness, long names and overflow, 45-second stale clearing and 60-second idle return. Check System RSSI and advancing age against the device. Stop on any failure. Use the USB recovery below to return to 301 and confirm advancing 301 frames with the new renderer before the actual OTA test. Do not reset pairing or calibration storage.

4. **Offer only with explicit release approval.** Run `bash publish.sh --offer 302 "$TESTED_SHA256"` from the same tested checkout. It rebuilds, checks the digest locally and on the Pi, requires a recent acknowledgement and a strictly higher build than the current and offered versions, and atomically selects the staged image. A different image needs another bench check. Keep power connected during transfer and reboot. A matching build already on the device cannot test an upgrade from 301.

5. Disconnect the Mac data connection and use independent USB power. Check `systemctl --user status forge-mini` and `last-frame.txt` on the Pi. Expect a 301 update acknowledgement followed by successive `302 frame` timestamps, approximately 15 seconds apart. Verify the physical v0.3.2 footer, build 302 in System, calibration retention, screen transitions and a power cycle. Update the release record and Guide only after acceptance.

## Recovery

- **Withdraw** with `bash publish.sh --withdraw`. This removes the offer for subsequent polls. It cannot interrupt a transfer already underway or downgrade a running image.
- **Restore firmware** on this known 4 MB board with its existing default bootloader and partition table. Confirm the saved SHA-256 first. The following writes only OTA selection data and the saved app to slot 0. Never erase the whole flash. Verify that USB is connected to the intended board.

```sh
BOOT="$HOME/.platformio/packages/framework-arduinoespressif32/tools/partitions/boot_app0.bin"
esptool --chip esp32 --port "$PORT" --baud 230400 write-flash 0xe000 "$BOOT" 0x10000 "$BACKUP/firmware-301.bin"
```

  Verify 301 acknowledgements before restoring a 301-only renderer. A recovered 301 panel has the original passive layout and no footer. With the compatible renderer retained, the device can still receive future approved releases.
- **Restore the previous Pi renderer** if required. In the Pi kiosk user's shell, set `SAVED` to the backup directory printed by the installer. Leave the offer withdrawn until the release is reconciled.

```sh
cd ~/.local/share/forge-mini
systemctl --user stop forge-mini
cp "$SAVED/"*.py .
cp "$SAVED/forge-mini.service" .
cp forge-mini.service ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user start forge-mini
systemctl --user status forge-mini
```

## Fresh pairing only

The existing installation is already paired. Do not replace its keys during an upgrade.

- The Pi needs Python 3.13 with OpenSSL PSK callbacks, systemd user services, `python3-pil`, `fonts-liberation`, `iproute2`, and mDNS advertisement for `homestead-pi.local` on wlan0. Check that LiberationSans-Bold.ttf is installed under /usr/share/fonts/truetype/liberation. Set the hostname in the firmware for a different installation. An optional private `CORE_FALLBACK_IP` string macro can supply a fallback. Do not commit local addresses. Keep TCP 8766 local. Core itself stays on loopback.
- After an approved USB flash, read the board's `WHO` response at 115200 baud by sending `WHO` followed by newline. Close the monitor. Use the 12 lowercase hex digits after the FORGE prefix as `BOARD_ID`. Run `python provision.py "$PORT" "$SSID" "$BOARD_ID"` in a private terminal. The hidden prompt accepts an 8–63 byte Wi-Fi password. The script verifies the selected board and reuses or creates a random 32-byte PSK in the user's private application support directory. The ESP32 stores Wi-Fi and PSK settings in NVS. A normal firmware update preserves them.
- On the Pi, create the service directory mode 0700. Securely install the same hex PSK as `mini.psk` and the existing Core read-only token as `read.key`, both mode 0600 and owned by the kiosk user. Use SSH file transfer and private files outside the checkout. Never print the values, pass them as command-line arguments or grant write access to Core.
- Run `bash deploy-pi.sh`. The service starts with the kiosk user's automatic login. Verify frames after a restart. If the display cannot connect, check mDNS, time, local firewall, service status and key pairing before changing firmware.
