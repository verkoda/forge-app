# FORGE Core — Raspberry Pi server

## FORGE Mini · deployed v0.3.1

The [desk display](../mini/README.md) uses a separate Pi user service, `forge-mini.service`. It reads the existing loopback workspace, printer and system APIs and sends rendered frames over authenticated Wi-Fi. The ESP32 is independently powered. [FORGE Usage](FORGE-USAGE.md) supplies Codex readings directly from the Pi. Mini firmware updates and the Core web updater have separate release cycles.

## Current deployment

The independently installed Pi updater fetches only `pi-production` without tags. It extracts changed commits before checking for a strictly higher version. The installed test account can differ from the source template. Never overwrite installed services during repository work. See [repository instructions](../AGENTS.md).

## Historical staging notes

The original installation and cutover steps below are historical context. Do not repeat them on an existing system.

This development branch must not be deployed via GitHub Pages. Keep the existing v0.2.7 kiosk and Google Calendar service in production until the new service passes acceptance tests. The original calendar bridge is unchanged.

## Architecture

The Pi serves the HTML and same-origin JSON API on loopback port 8765. Python's standard library and SQLite are the only backend dependencies. The browser reads or writes an authenticated workspace snapshot. SQLite stores one authoritative workspace plus the last 100 successful revisions. This is bounded recovery history, not the future searchable project journal.

TV: GET only with a read token. Companion: GET/PUT with a distinct write token. Both use the same API; TV polls every five seconds and companion every ten seconds. A revision mismatch returns HTTP 409 rather than overwriting newer data. A failed or conflicting write remains a local pending draft; use Settings > Export backup before discarding it. No offline editing while disconnected; cached data is displayed with a status warning. A single companion tab per browser profile is recommended during staging.

Google Calendar and Open-Meteo continue to be read by the frontend. Calendar pairing credentials live separately in browser storage. The database does not contain the calendar bridge key or API tokens.

## Stage with Codex

1. Record Pi model, OS, RAM, free storage, actual kiosk service/launch command, current origin and backup status. Run df -h /, free -h and python3 --version. Leave the live browser untouched.
2. For historical reproduction only, check out tag `archive/pi-server-v0.3` using an authorized GitHub connection. Never commit data, secrets, or deploy keys. Run from the repository: python3 -m unittest discover -s server -v. Do not continue if tests fail.
3. Start a temporary test instance with a fresh database in a private directory, distinct 64-character lowercase hex tokens generated using secrets.token_hex(32), and a free loopback port. Store keys in a mode 0600 file outside the checkout. Avoid echoing them in logs, chat, screenshots or shell history.
4. Check /api/health and verify an unauthorized /api/workspace returns 401. Open the staged page via a separate browser profile or an SSH tunnel from the Mac. A normal TV URL is /; companion is /?view=companion. For tests only, pair by entering the write token in Companion > Server connection. For TV read-only pairing, use one-time URL fragment #shopKey=<read-token> via private browser navigation; the app removes it immediately. Never persist it in kiosk arguments, shell history, or shared links.
5. From the companion, optionally import an existing FORGE JSON backup through Settings > Import backup, then explicitly select Initialize database. Use the intended authoritative device backup, not an accidental empty/seed copy. If phone and TV have different local edits, reconcile before initializing. Test adding/completing a task, changing focus and cost, persistence after refresh, and TV update within one poll. Test conflicts with two separate companion profiles; export a pending draft before discarding.
6. Run a database backup using python3 server/shopbrain.py --db /path/to/workspace.sqlite3 --backup /private/path/to/backup.sqlite3. Test restoring to a separate test database. Copy a verified backup off the SD card to a private Mac or approved encrypted backup location. Local SD backups alone are not disaster recovery.
7. For production, the supplied systemd templates assume a dedicated shopbrain user/group, a release checkout at /opt/shopbrain/current, a root-owned mode 0600 /etc/shopbrain/server.env holding SHOPBRAIN_READ_TOKEN and SHOPBRAIN_WRITE_TOKEN, and /var/lib/shopbrain for state. Review and adapt paths to the actual system. The service only listens on 127.0.0.1; never bind it to a public interface or open router ports. Use Tailscale Serve with HTTPS restricted to the owner's tailnet for mobile remote access, not Funnel. Review existing Tailscale configuration before changing anything. Do not send credentials over ordinary LAN HTTP.
8. When ready for controlled cutover, use the approved branch checkout and test the local kiosk URL on the actual TV. A different origin means the current Google Calendar browser pairing is not automatically inherited. Privately re-pair or migrate it using the existing companion pairing mechanism; preserve the old browser profile and calendar deployment. Confirm Google events/weather, kiosk reboot recovery, API reconnect and TV layout. The old GitHub Pages kiosk launch command is the rollback path.
9. Do not switch permanent kiosk startup, promote the branch, or remove the old working setup before the owner approves the staging report. The existing browser version checker will read version.json from the local server, but it cannot download new code by itself. A version-gated release updater and rollback test suite are now provided; see below. Installation and real update/rollback testing are required before cutover. Keep the existing production OTA pipeline intact until then.

## Known limits

First cut uses whole-workspace optimistic concurrency with a 1 MiB request cap, not a per-record database API. This early build predates the Bambu integration and the separate Mini display service. Separate read/write tokens provide device-level access but not individual accounts; browser tokens are sensitive. Use only trusted devices and a private network. The companion design itself is unchanged other than server controls. Tests are provided; run them on the Pi before deployment. Physical TV, mobile and remote-network behavior have not been verified from this development session.

## v0.3.1 — synchronization and release updater

Background reads no longer block companion edits. Starting an edit invalidates in-flight reads so a stale response cannot overwrite the edit. Writes remain serialized and revision checked. A second edit during an actual write displays a saving message; conflicts retain the local draft.

### Release updater installation and acceptance

- The updater is deliberately independent of the running checkout. Install reviewed server/deploy.py as root-owned /usr/local/lib/shopbrain/deploy.py and the provided deploy service/timer as root-owned systemd units. Keep the updater and its unit changes subject to explicit administrator review.
- Use the root-owned /opt/shopbrain/repository.git bare repository with a read-only GitHub credential, non-interactive access and pinned/verified SSH host keys if applicable. Do not place secrets in Git URLs, release files or shell logs. Restrict access to the trusted repository and protect the pi-production branch against unauthorized changes. The development branch is never auto-deployed.
- The original installation created `pi-production` from an accepted staging commit. Set up root-owned /opt/shopbrain/releases/<commit-sha> and /opt/shopbrain/current as an atomic symlink to that initial release. Ensure the service account can traverse/read the release directories but cannot write to them. The production service must use the matching paths/port in the supplied unit or the updater must be adapted to the actual paths.
- Install production API service and review the existing database and tokens; keep the data directory outside releases. Never overwrite or initialize a production workspace without explicit reconciliation. Use a separate temporary test environment to exercise deployment and rollback before enabling the production timer.
- Run python3 -m unittest discover -s server -v (now 12 tests). Verify a higher-version test release passes, an equal-version commit is ignored, a failing candidate does not activate, and a post-switch failed health check restores the previous release. Test the journal recovery path. The updater checks once per minute after its previous run finishes. The TV reloads when its local version marker increases. Companion refresh remains manual.
- The installer runs repository tests as the unprivileged shopbrain service account, without inherited credentials. It checks the local health endpoint, version marker and authenticated workspace read after restart. It keeps the previous code release and quarantines a rejected commit until a different commit is promoted. Only backward-compatible schema changes are supported by automatic rollback; future schema migrations need separate backup and recovery planning. Release directory cleanup must be done deliberately, retaining current and rollback versions.
- Before production cutover, have the owner perform a clean shutdown and replace the Pi wall charger/cable. Verify power stability (vcgencmd get_throttled if supported) under sustained kiosk + backend workload after boot. Do not restart or shut down the Pi without coordinating the physical swap.
- Keep existing GitHub Pages v0.2.7 and the current calendar authorization available as the rollback option until physical TV, reboot, Tailscale cellular access, workspace migration and off-device backup tests pass.

## v0.4.0 — Mobile companion and TV system status

The companion opens to Today, with persistent five-tab navigation: Today, Work, Shop, Calendar, More. The header Capture button jumps to the brain dump input; More includes private server and calendar pairing, recovery, settings and system status. Full calendar and weather remain available in the Calendar tab. Workspace edits still require a connected server, and pending drafts can be exported or retried. This release is not an offline-first editing implementation.

TV weather moves into the header beside the clock, displaying current temperature, conditions and daily high/low. The former weather card shows live Pi metrics: CPU 1-minute load average (not CPU percent), RAM utilization, available storage, temperature, current/historical power flags, database revision, calendar connection and Codex usage (see v0.5.4). GET /api/system requires either role token. Clients refresh metrics every 30 seconds. Unsupported measurements are null; a failed poll shows last measurements as stale. Raspberry Pi temperature and vcgencmd permissions need to be checked under the actual service user. 

Acceptance: test all 12 Python tests; verify the five mobile tabs at 320–430px widths on Safari/Chrome, one-tap capture, task completion and project edits, pending-draft recovery, navigation while syncing, and safe-area padding in Home Screen mode. Verify TV header and status card fit the physical display, calendar still shows only two events, and undervoltage flags clear after the coordinated charger replacement and reboot. Test the updater and Tailscale before promotion. Production remains unchanged.

## v0.5.0 — Bambu A1 read-only integration

Optional printer monitoring uses Paho MQTT 2.x (install from trusted OS packages, or a dedicated Python venv using `paho-mqtt>=2,<3`; if a venv is used, adapt the service interpreter). Core backend still runs without this dependency when printer monitoring is disabled. No new broker, cloud login, control commands, print starts, firmware changes or Developer Mode are needed by the implementation. Actual subscription access in current printer configuration must be verified on the Pi. The client subscribes to `device/<serial>/report` and, after successful subscription, sends a single read-only `pushing.pushall` status request to `device/<serial>/request` per connection. No printer control commands are sent. Partial reports are merged in RAM, with a 45-second freshness threshold. The initial snapshot request was verified manually on the A1 during an active print. The automated reconnect path still requires device acceptance testing.

Private configuration (never commit actual values): store `SHOPBRAIN_BAMBU_HOST`, `SHOPBRAIN_BAMBU_SERIAL`, `SHOPBRAIN_BAMBU_CODE`, and `SHOPBRAIN_BAMBU_CERT` in the root-owned mode 0600 service environment file. Use a static DHCP reservation if practical. Cert path must be readable by the service user. Acquire and independently verify the exact printer certificate over a trusted local network (confirm fingerprint/identity with the owner); use that certificate as the sole trusted TLS anchor, not an arbitrary broad CA bundle. The implementation permits IP/hostname mismatch for this private anchor but requires certificate validation. If validation fails, diagnose certificate chain/device identity; do not disable verification or transmit the access code to an unverified endpoint. Do not expose or record credentials in logs, screenshots, GitHub or test fixtures. Printer parameters are provided privately by the owner.

GET /api/printer requires either workspace access token, returns sanitized telemetry without printer credentials or serial. TV displays a compact live print strip while preserving the manual queue; mobile Shop displays progress, time remaining, estimated finish, layer, temperatures, error number and AMS slot material/color when provided. Unknown values show a dash. Offline/stale reports suppress active progress. Print history, automatic queue matching and CYD alerts are deliberately deferred until real printer job transitions are verified.

Run all 17 Python tests (previous 12 plus five new tests). Stage with synthetic data first. On the real A1, verify successful TLS authentication, report freshness while idle and printing, partial updates, AMS slot mapping, pause/finish, disconnect/reconnect, and Bambu Studio/Handy continuing to work normally. Check actual screen fit and that the manual queue remains available. Do not alter printer security settings or cut over the production kiosk merely to test this feature.

## v0.5.1 — Physical printer placement

The TV printer tile is anchored in the bottom-left grid cell directly above the A1. It prioritizes state, job name, large progress percentage, progress bar, remaining time, estimated finish and a compact next-queued-job line. Detailed temperatures, layer count and AMS remain in the mobile Shop tab. The brain dump spans the remaining bottom-row columns. Verify physical TV fit, especially at 720p and with long print names; no production deployment performed.

## v0.5.4 — Codex usage (legacy Mac publisher)

The preferred collector as of v0.7.3 runs on Core; see [FORGE Usage](FORGE-USAGE.md). The Mac instructions below are retained for rollback only.

The Mac periodically runs publish_usage.py with codex_usage.py alongside it. It reads the signed-in Codex app-server account/rateLimits/read method over stdio without starting a model turn. Only 5-hour and weekly remaining percentages and Unix reset times are sent via private HTTPS. The publisher reads ~/.config/shopbrain/usage.json (0600) with origin, codex (absolute executable path) and key (codex_usage.upload_key derived once from the workspace write token). Rotate that derived key when rotating the workspace write token. Never put account credentials or workspace keys in the publisher configuration.

POST /api/system/codex accepts only the derived upload key. The Pi timestamps the sample in a private .codex.json file next to the DB. GET /api/system retains its existing read/write role requirements. Samples older than 15 minutes show as stale. Expired windows show a dash until the next successful sample. The companion shows reset times in local time. A sleeping or signed-out Mac cannot refresh account data. The dashboard and workspace remain independent of this optional feed.

## v0.5.7 — FORGE branding

FORGE Core retains all existing shopbrain machine identifiers and installed paths. No migration or re-pairing is required for this branding-only backend change. Existing capture, telemetry, backup, update, and workspace contracts remain unchanged. FORGE Mobile removes the AMS slot display while retaining printer telemetry and prioritizes active projects above the work queue. The TV footer credits Dakoda Baker; 2.5% overscan and panel placement are preserved.
