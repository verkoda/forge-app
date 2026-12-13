# Hardware and touch calibration

The installed board is marked ESP32-2432S028. The 2.8-inch panel is mounted in flipped landscape under the monitor. The display settings below come from working build 301. Build 302 keeps LCD rotation 3 and inversion off. Coordinates start at the visible top left, x = 0…319 and y = 0…239.

| Connection | GPIO or setting | Evidence |
| --- | --- | --- |
| LCD | ST7789, TFT_eSPI, HSPI, 40 MHz | Working build 301 |
| LCD SCLK / MOSI / MISO | 14 / 13 / 12 | Working build 301 |
| LCD CS / DC / reset | 15 / 2 / no dedicated reset | Working build 301 |
| Backlight | 21, active high | Full brightness verified on 301. Test 5 kHz, 8-bit LEDC duty 255 and 30 on 302. |
| Resistive XPT2046 SCLK / MOSI / MISO | 25 / 32 / 39, VSPI | Candidate mapping, physical check pending |
| Touch CS / active-low IRQ | 33 / 36 | Candidate mapping, physical check pending |

The touch connections follow the [CYD pin table](https://github.com/khanhj/ESP32_2432S028/blob/main/PINS.md) and [separate touch bus reference](https://github.com/JamesDavid/cyd-GridBot/blob/main/CYD-ESP32-2432S028R.md). Board markings alone cannot confirm the controller on a particular revision. Check the installed board's controller and traces against the mapping before bench use. Correct differences in [touch.h](src/touch.h) and rebuild. The TFT_eSPI warning about TOUCH_CS is expected. The dedicated XPT2046 driver uses its own bus.

## Calibration gate

Use the installed board after an approved USB bench flash. Do not offer OTA before this check. A blank calibration slot allows passive viewing only. No default raw endpoints are assumed.

1. Use the final physical orientation and a blunt resistive stylus. During **Hold to calibrate** at startup, hold steady for about one second, then lift. If the prompt expires after 3.2 seconds, power cycle and retry.
2. Hold each crosshair for about a quarter second and lift completely. The board averages stable pressure samples. It uses top left, top right and bottom left to fit a two-axis affine transform.
3. The remaining targets check bottom right, center, top, right, bottom and left. Each must land within 12 pixels on each axis. A degenerate fit, timeout after 20 seconds per target or bad check rejects the new mapping. Only a passing fit replaces the device-local NVS entry `forge/cal3`.
4. Confirm **Calibration saved**, restart without touching the screen and check all three bottom targets plus the version at far right. Verify both horizontal directions, diagonal rejection, page wrap, vertical paging, detail Back, Refresh now, and a hold on the clock area. Check short contact bounce and edge taps. Recalibrate on any mismatch. A failed calibration keeps the previous valid mapping if present.
5. Record date, board revision, candidate digest, checks and result in the release log. No physical calibration has been claimed for build 302.

## Interaction map

| Region | Action |
| --- | --- |
| Overview y 32–97, 98–163, 164–201 | Current mission, Codex, A1 detail respectively |
| Footer y 202–239 | Three 70-pixel primary page targets, then version/device at x 210–319 |
| Back | Top left 88 × 44 on a detail. Returns to the originating page and list position. |
| Refresh now | Top right 120 × 44 on System. Requests only a display frame. |
| Swipe | Horizontal wraps through Overview, Loose ends and System. Vertical on Loose ends or mission pages moves one list page. |
| Hold | Hold a non-control area such as the clock for 750 ms. Toggles dim mode without a release tap. |
| Idle | After 60 seconds the display returns to Overview. The brightness selection survives navigation and idle return. |

The Pi renders content above row 202. The ESP32 paints the footer, active indicator, System and device metrics locally. During a connection loss it clears old content after about 45 seconds and keeps its version and connection status visible.
