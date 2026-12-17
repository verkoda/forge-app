# FORGE — Personal workshop operations

Created by Dakoda Baker. The active application runs on FORGE Core, the Raspberry Pi server.

[Report an issue](https://github.com/verkoda/homestead/issues/new/choose) · [Development and recovery rules](AGENTS.md)

`main` publishes the historical Pages site. `pi-production` supplies the live server. Start work from the matching branch and keep the two histories separate. Mini updates require independent approval.

## Open FORGE

- [FORGE Mobile — open the app](https://shopbrain.tail214663.ts.net/?view=companion)
- [FORGE — garage dashboard](https://shopbrain.tail214663.ts.net/)

These are private Tailscale links. Connect to your authorized tailnet first. On iPhone, open FORGE Mobile in Safari and choose Share → Add to Home Screen. No authentication keys are included in these links.

## FORGE Mini · deployed v0.3.1

[FORGE Mini](mini/README.md) is the passive ESP32-2432S028 desk display. It runs on independent USB power and receives a new screen from FORGE Core over Wi-Fi about every 15 seconds. It shows the clock, main quest, next action, Codex allowances and Bambu A1 status. Core collects Codex usage directly. The Mini works with the Mac off.

Build 301 was verified on December 13, 2026 after a wireless update and reboot. See the [deployment record and troubleshooting guide](mini/README.md) for the architecture and health checks.

Current application code and server documentation live on [pi-production](https://github.com/verkoda/homestead/tree/pi-production). The sections below cover the historical static site.

## Legacy GitHub Pages fallback

The documentation below describes the older SHOP BRAIN static dashboard, preserved for fallback only. It is not the current synchronized application.

Personal operations dashboard for a non-touch TV driven by a Raspberry Pi. The original household command center is preserved at [the family prototype tag](https://github.com/verkoda/homestead/tree/archive/family-command-center).

## Interfaces

- TV: `index.html` (default). Passive dashboard, no editing controls; run in Chromium kiosk mode.
- Companion: `index.html?view=companion`. Mobile-first editing and setup, including Google Calendar configuration, weather location, tasks, focus, projects, print queue, purchases and backups.

## Current features and limits

EXPO's graphite/amber palette; current focus; now/next/later task queue; brain dump; manually managed print station; active projects; purchase estimates and target dates; local calendar; Open-Meteo weather forecast; Google Calendar read-only Apps Script bridge for companion and unattended TV (requires one-time Google authorization and deployment; live account/browser test pending). See [calendar setup](google-calendar/README.md). Pairing credentials are stored separately in each browser, outside workspace backups.

State is stored in browser localStorage; two tabs on the same origin/browser profile can share local edits. A phone and a Pi cannot yet synchronize. An authenticated shared backend for workspace data is the next deployment milestone. Printer telemetry is not integrated. Do not commit personal appointments, credentials or tokens. Weather defaults to approximate Cabot, AR coordinates, configurable from companion.

## Run

Serve the repository root through a static HTTP server or GitHub Pages when enabled. For a Pi, launch Chromium with `--kiosk` and the TV URL. The actual TV layout and iOS companion still need hardware/browser acceptance tests. No build step or external JavaScript dependencies.

The existing repository URL is retained for kiosk continuity. The TV automatically checks `version.json` every five seconds during testing and reloads when a newer release is available. Existing browser data is read from the previous storage key when necessary.

TV v0.2.6: fixed landscape card layout, no scrolling, next two upcoming calendar entries only, compact manual print strip, and capped task/project/purchase previews. The full lists and month calendar remain in companion mode. Actual TV viewport acceptance test pending. The planned Pi-hosted Python/SQLite architecture is not part of this UI-only release.
