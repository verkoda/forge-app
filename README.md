# FORGE — Personal workshop operations

Pi-hosted workspace service and phone-first companion. See [server staging instructions](server/README.md) before running. Do not deploy this branch through GitHub Pages or change the working kiosk yet.

- Five-tab mobile interface with quick capture, shared tasks/projects, print queue, purchasing, calendar and control center.
- TV header weather and authenticated live Pi system status, retaining the approved layout and two-event agenda.
- SQLite with authenticated role tokens, revision checks, local cache and pending edit recovery.
- Version-gated Pi release updater with rollback and backup tooling.
- Existing Google Calendar and weather integration preserved; pairing remains per browser origin.

Run `python3 -m unittest discover -s server -v` before deployment. The current production release remains separate; live printer, CYD, Codex allowance and full project memory are not connected yet. Do not commit credentials or personal data.

## Ecosystem

FORGE is the garage dashboard; FORGE Mobile is the companion; FORGE Core is the Raspberry Pi backend; STRAY × FORGE is the purchase-capture integration. FORGE Mini is the planned CYD desk device, not yet implemented. Created by Dakoda Baker.

The v0.5.7 rebrand intentionally preserves existing repository and branch names, systemd units, local storage keys, API routes and service identifiers, configuration paths, Tailscale hostname, and Mac capture helper to avoid breaking existing installations.
