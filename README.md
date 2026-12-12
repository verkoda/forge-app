# SHOP BRAIN — v0.2.6

Personal operations dashboard for a non-touch TV driven by a Raspberry Pi. The original household command center is preserved on `family-command-center`.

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
