# FORGE — Personal workshop operations

## Open FORGE

- [FORGE Mobile — open the app](https://shopbrain.tail214663.ts.net/?view=companion)
- [FORGE — garage dashboard](https://shopbrain.tail214663.ts.net/)

These are private Tailscale links. Connect to your authorized tailnet first. On iPhone, open FORGE Mobile in Safari and choose Share → Add to Home Screen. No authentication keys are included in these links.

Pi-hosted workspace service and phone-first companion. See [server instructions](server/README.md). Do not deploy the Pi-hosted application through GitHub Pages.

- Four-tab mobile companion: Home, Quests, Supply, More; quick capture, project memory and live printing.
- Passive green wall display: hyperfixation, next action, side quests, blockers, weather and live printer status.
- SQLite with authenticated role tokens, revision checks, local cache and pending edit recovery.
- Version-gated Pi release updater with rollback and backup tooling.
- Weather integration remains; device pairing remains per browser origin. Calendar functionality has been retired.

Run `python3 -m unittest discover -s server -v` before deployment. Live Bambu telemetry, Codex usage and STRAY capture are integrated; FORGE Mini (CYD) remains planned. Do not commit credentials or personal data.

## Ecosystem

FORGE is the garage dashboard; FORGE Mobile is the companion; FORGE Core is the Raspberry Pi backend; STRAY × FORGE is the purchase-capture integration. FORGE Mini is the planned CYD desk device, not yet implemented. Created by Dakoda Baker.

The v0.5.7 rebrand intentionally preserves existing repository and branch names, systemd units, local storage keys, API routes and service identifiers, configuration paths, Tailscale hostname, and Mac capture helper to avoid breaking existing installations.

## Household calendar reference

The family dashboard is a separate future project. See [family calendar rebuild guide](https://github.com/verkoda/homestead/blob/family-calendar-reference/FAMILY-CALENDAR-REBUILD.md) and [original family prototype](https://github.com/verkoda/homestead/tree/family-command-center). Calendar client code and Apps Script files are removed from this production branch. Legacy workspace events and the pairing protocol are retained for compatibility; do not delete historical data or backups during deployment. The old Apps Script deployment must be revoked or rotated separately if unused.
