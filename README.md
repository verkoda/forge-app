# FORGE — Personal workshop operations

## Open FORGE

- [FORGE Mobile — open the app](https://shopbrain.tail214663.ts.net/?view=companion)
- [FORGE — garage dashboard](https://shopbrain.tail214663.ts.net/)

These are private Tailscale links. Connect to your authorized tailnet first. On iPhone, open FORGE Mobile in Safari and choose Share → Add to Home Screen. No authentication keys are included in these links.

Pi-hosted workspace service and phone-first companion. See [server instructions](server/README.md). Do not deploy the Pi-hosted application through GitHub Pages.

- Five-tab mobile interface with quick capture, shared tasks/projects, print queue, purchasing, calendar and control center.
- TV header weather and authenticated live Pi system status, retaining the approved layout and two-event agenda.
- SQLite with authenticated role tokens, revision checks, local cache and pending edit recovery.
- Version-gated Pi release updater with rollback and backup tooling.
- Existing Google Calendar and weather integration preserved; pairing remains per browser origin.

Run `python3 -m unittest discover -s server -v` before deployment. Live Bambu telemetry, Codex usage and STRAY capture are integrated; FORGE Mini (CYD) and project memory remain planned. Do not commit credentials or personal data.

## Ecosystem

FORGE is the garage dashboard; FORGE Mobile is the companion; FORGE Core is the Raspberry Pi backend; STRAY × FORGE is the purchase-capture integration. FORGE Mini is the planned CYD desk device, not yet implemented. Created by Dakoda Baker.

The v0.5.7 rebrand intentionally preserves existing repository and branch names, systemd units, local storage keys, API routes and service identifiers, configuration paths, Tailscale hostname, and Mac capture helper to avoid breaking existing installations.
