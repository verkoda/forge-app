# HOMESTEAD v0.1.1
Home command center

A lightweight touchscreen family dashboard. No build step or external dependencies.

## Run locally

Clone this repository and run `python3 -m http.server 8080` in the project folder. Open `http://localhost:8080`.

## Features

Monthly calendar and event editing, task lists, individual notes, bulletin board, groceries, meal planning, light/dark themes, responsive layout, fullscreen control and JSON backup export.

All initial events are sample data. Edits are stored in the current browser only. Google Calendar integration, authentication and cross-device sync are not implemented. Never commit personal schedules or credentials. A GitHub Pages site may expose its contents publicly even when the source repository is private.

## Deployment

GitHub Pages can serve `index.html` from the root of `main` when enabled on a supported repository/plan. Alternatively serve the app locally from a Raspberry Pi and launch Chromium kiosk mode. Actual Pi hardware and iOS testing remain pending.
