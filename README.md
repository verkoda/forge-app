# SHOP BRAIN — v0.4.0 (staging)

Pi-hosted workspace service and phone-first companion. See [server staging instructions](server/README.md) before running. Do not deploy this branch through GitHub Pages or change the working kiosk yet.

- Five-tab mobile interface with quick capture, shared tasks/projects, print queue, purchasing, calendar and control center.
- TV header weather and authenticated live Pi system status, retaining the approved layout and two-event agenda.
- SQLite with authenticated role tokens, revision checks, local cache and pending edit recovery.
- Version-gated Pi release updater with rollback and backup tooling.
- Existing Google Calendar and weather integration preserved; pairing remains per browser origin.

Run `python3 -m unittest discover -s server -v` before deployment. The current production release remains separate; live printer, CYD, Codex allowance and full project memory are not connected yet. Do not commit credentials or personal data.
