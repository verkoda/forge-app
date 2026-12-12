# SHOP BRAIN — v0.2.4

Personal operations dashboard for a non-touch TV driven by a Raspberry Pi. The original household command center is preserved on `family-command-center`.

## Interfaces

- TV: `index.html` (default). Passive dashboard, no editing controls; run in Chromium kiosk mode.
- Companion: `index.html?view=companion`. Mobile-first editing and setup, including Google Calendar configuration, weather location, tasks, focus, projects, print queue, purchases and backups.

## Current features and limits

EXPO's graphite/amber palette; current focus; now/next/later task queue; brain dump; manually managed print station; active projects; purchase estimates and target dates; local calendar; Open-Meteo weather forecast; Google Calendar read-only OAuth client integration in companion mode (requires Google Cloud configuration, not yet tested against an account). Google access tokens are kept in memory and expire. TV Google display synchronization and permanent authorization are pending.

State is stored in browser localStorage; two tabs on the same origin/browser profile can share local edits. A phone and a Pi cannot yet synchronize. An authenticated shared backend/device pairing and secure Google refresh-token handling are the next deployment milestones. Printer telemetry is not integrated. Do not commit personal appointments, credentials or tokens. Weather defaults to approximate Cabot, AR coordinates, configurable from companion.

## Run

Serve the repository root through a static HTTP server or GitHub Pages when enabled. For a Pi, launch Chromium with `--kiosk` and the TV URL. The actual TV layout and iOS companion still need hardware/browser acceptance tests. No build step or external JavaScript dependencies except Google Identity Services when connecting Google.

The existing repository URL is retained for kiosk continuity. The TV automatically checks `version.json` every five seconds during testing and reloads when a newer release is available. Existing browser data is read from the previous storage key when necessary.
