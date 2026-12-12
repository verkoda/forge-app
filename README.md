# SHOP BRAIN — v0.3.0 (staging)

This branch introduces the Pi-hosted workspace service, with the approved v0.2.6 TV layout and production v0.2.7 calendar colors preserved. See [server staging instructions](server/README.md) before running. Do not deploy this branch through GitHub Pages or change the working kiosk yet.

- Python standard-library HTTP API, SQLite WAL database, separate read/write pairing tokens.
- Revision-checked updates, local cache and pending edit recovery, daily backup service templates.
- TV polls every five seconds; companion every ten seconds; local server must be running.
- Existing Google Calendar and weather integration preserved; calendar pairing is per browser origin.
- Future: safe automatic release deployment, authenticated remote access deployment, live Bambu telemetry, CYD API, full companion redesign and searchable project history.

Run `python3 -m unittest discover -s server -v` from the checkout before deployment. See staging guide for acceptance tests and rollback. No credentials or personal workspace data belong in the repository.
