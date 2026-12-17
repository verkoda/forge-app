# FORGE — Personal workshop operations

[Report an issue](https://github.com/verkoda/homestead/issues/new/choose) · [Development and recovery rules](AGENTS.md)

`main` publishes the historical Pages site. `pi-production` supplies the live server. Start work from the matching branch and keep the two histories separate. Mini updates require independent approval.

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

Run `python3 -m unittest discover -s server -v` before deployment. Live Bambu telemetry, Codex usage and STRAY capture are integrated. Do not commit credentials or personal data.

## FORGE Mini · deployed v0.3.1

[FORGE Mini](mini/README.md) is the passive ESP32-2432S028 desk display. It runs on independent USB power and receives a new screen from FORGE Core over Wi-Fi about every 15 seconds. It shows the clock, main quest, next action, Codex allowances and Bambu A1 status. Core collects Codex usage directly. The Mini works with the Mac off.

Build 301 was verified on December 13, 2026 after a wireless update and reboot. See the [deployment record and troubleshooting guide](mini/README.md) for the architecture and health checks.

## Ecosystem

FORGE is the garage dashboard; FORGE Mobile is the companion; FORGE Core is the Raspberry Pi backend; STRAY × FORGE is the purchase-capture integration. FORGE Mini is the deployed Wi-Fi desk display. Created by Dakoda Baker.

The v0.5.7 rebrand intentionally preserves existing repository and branch names, systemd units, local storage keys, API routes and service identifiers, configuration paths, Tailscale hostname, and Mac capture helper to avoid breaking existing installations.

## Household calendar reference

The family dashboard is a separate future project. See [family calendar rebuild guide](https://github.com/verkoda/homestead/blob/archive/family-calendar-reference/FAMILY-CALENDAR-REBUILD.md) and [original family prototype](https://github.com/verkoda/homestead/tree/archive/family-command-center). Calendar client code and Apps Script files are removed from this production branch. Legacy workspace events and the pairing protocol are retained for compatibility; do not delete historical data or backups during deployment. The old Apps Script deployment must be revoked or rotated separately if unused.

## Quest hierarchy (v0.6.0)

A quest is a hobby or project. The active hyperfixation is the main quest; other quests have the same mission/task structure. A mission belongs to one quest; tasks may be assigned to a mission, or live independently as loose ends. Existing linked tasks appear under Unsorted tasks until filed. Brain-dump items can be filed directly into any destination. Completion and notes are preserved; deleting a mission moves its tasks into Unsorted tasks, and deleting a quest moves its tasks into Loose ends after confirmation.

For rollback compatibility, the existing version-2 workspace and collection names remain unchanged. A quest's `missions` field is a JSON-encoded string catalog, and tasks reference its mission ID in an optional `mission` string. The backend already accepts scalar record fields. No migration writes or example data are needed. Legacy clients can read the records but cannot manage missions; refresh them before editing.

## Desktop Guide

The desktop sidebar includes a read-only Guide: organizational hierarchy, glossary, hardware/component inventory, architecture map and operating notes. It is part of the released interface, not the editable workspace. Mobile and TV retain their existing navigation. The Guide lists FORGE Mini as deployed. The native Swift Mac app remains a prototype.

## Companion journal and Home (v0.7.2)

Mobile and Desktop use single-line task capture, an expandable quest journal with mission checklists, contextual action menus and collapsed completed mission tasks. Home derives the current mission and next unfinished task from the main quest, and shows compact loose-end and parked-quest previews. Paused and failed printer progress bars turn red across all three interfaces. FORGE Link remains the scoped Sheets-based Supply capture bridge. Workspace records and legacy metadata remain compatible.

Release maintenance: update the read-only Desktop Guide in the same change set whenever user-facing behavior, architecture, hardware, or integration scope changes. Verify the Guide against implementation before publishing, and keep its version aligned with the release.

## Core independence (v0.7.3)

FORGE Usage now runs directly on the Pi using the native ARM64 Codex executable, a five-minute systemd timer, and the existing scoped localhost usage API. The Pi retains its 32-bit Raspberry Pi OS userspace with a 64-bit kernel. No Mac is required for usage collection; retire the legacy Mac publisher after confirming recurring Pi updates. The release tracks the working collector and unit files, installation, verification and rollback instructions in [FORGE Usage](server/FORGE-USAGE.md). OTA does not install system units or credentials automatically. No workspace migration or companion behavior changes.

## Quick rabbit-hole capture (v0.7.4)

Home on Mobile and Desktop has a + Add control in Rabbit holes. Enter a name and save directly to a parked quest (`Planned`) without creating tasks or changing the current hyperfixation. The form returns to Home after saving, ready for another capture. Home and TV display parked entries in reverse creation order; Quests retains the full journal. Uses the existing authenticated workspace save path and schema.

## Glanceable weather (v0.7.5)

TV header and companion More weather use four readings: temperature/condition, feels-like, wind direction/speed, and estimated next precipitation start/end. Open-Meteo current, 15-minute and hourly forecasts refresh every five minutes. Precipitation uses the beginning of accumulation intervals, a 24-hour lookahead, local forecast timezone and explicit unavailable/stale states. Hourly fallback is labeled. These are model estimates, not radar nowcasts. No new provider, credentials or workspace schema changes.

TV layout: Loose ends now occupy the widest full-height lower panel with larger wrapped task titles, an open-task count and overflow indicator. Side quests and rabbit holes share the left column, Supply remains on the right, and the full-width hyperfixation and printer strip are retained. TV remains read-only; companion layouts are unchanged.

## Organic Craftsmanship (v0.7.6)

Mobile introduces deeper forest enamel panels, fine aged-brass edges and controls, a restrained walnut grain in the sync strip and navigation, and static topographic contours on the current hyperfixation. Controls use short CSS transitions and respect reduced motion. The walnut material is a small embedded WebP from the design reference; contours are embedded static SVG. No external asset requests, animation loops, or new dependencies. Desktop and TV keep their existing styling; Mini firmware, data, APIs, synchronization and telemetry are unchanged. Verify iOS safe areas, narrow widths, task menus, contrast and printer error states on the deployed device.

## Walnut Pass (v0.7.7)

Mobile-only material refinement: use a higher-visibility horizontal walnut crop from the approved material reference in the sync strip and bottom navigation; introduce a fine static satin enamel texture, richer brass reflections, and more defined active navigation edging. Preserve existing topographic contours, layout, controls, printer error states and reduced-motion behavior. All assets are embedded; no external dependencies or continuous animations. Desktop, TV, Mini, workspace data and APIs are unchanged. Verify actual iOS rendering and scrolling performance after rollout.

## Organic Craftsmanship — Wall Edition (v0.7.8)

TV adopts layered forest enamel, fine brass framing, a dark walnut status strip and static topographic contours on the full-width hyperfixation panel. The existing large clock, four weather readings, wide Loose ends panel, full-width printer strip and overflow behavior retain their geometry and functionality. The palette keeps warm ivory text, lighter secondary labels and red printer fault states. Materials are static embedded assets and CSS; no new dependencies, animation, or runtime work loops. Mobile, Desktop, Mini, Core APIs and workspace data retain existing behavior. Verify legibility, overscan and actual kiosk rendering at the deployed resolution.

## New FORGE emblem (v0.7.9)

Approved forest enamel, engraved topography, brass anvil and gear, flame and walnut artwork replaces the existing application icons. The original artwork is resized for the 180px Apple touch icon and 192px/512px PWA icons; a small raster version is embedded in the existing SVG favicon. Versioned asset URLs refresh browser caches without changing installation IDs, routes or workspace storage. Existing iOS Home Screen installations may require removing the shortcut and adding it again; verify pairing before doing so. No interface layout, APIs, or Mini firmware changes.

## Built. Not Bought. (v0.7.10)

Mobile and Desktop use a branded cold-start panel inspired by RESERVE: the approved FORGE emblem, forest enamel, topographic contours, walnut trim, aged brass and the credit Dakoda Baker × OpenAI. The shell exits after the initial workspace read settles (650ms minimum for normal motion), or at a 3.5-second fail-open deadline so cached workspaces, pairing and offline recovery remain accessible. Reduced motion skips the minimum display time, animation and fade. Wall display/TV previews and Mini remain unchanged. No new requests beyond the existing icon, no dependencies, no backend or storage changes. Verify fast, offline, unpaired and reduced-motion launches on actual devices.

## Startup visibility correction (v0.7.11)

Companion startup preloads the emblem and holds the branded panel for 1.2 seconds after the emblem load (or error) and a double requestAnimationFrame paint opportunity, as well as waiting for the initial workspace read to settle. A 4.5-second independent deadline releases the shell regardless of asset or server availability; reduced motion skips the intentional hold and fade. The TV does not request the startup emblem. The iOS-controlled initial launch screen before HTML is available is outside this web shell's control. No changes to data, pairing, or dashboard layout.

## Private remote pairing (v0.7.12)

More → Pair another device creates a private 128-bit, single-use setup code valid for ten minutes, returned only to the authenticated write-capable initiating request. Copy it or manually select it; on a trusted destination on the private network open More → Scan to sync and enter the code. Remote tickets are never returned by the TV status endpoint, including for a write-capable TV. Existing TV pairing remains available. One pending ticket per Core: generating either kind replaces the previous one; Cancel pending pairing revokes only the unused ticket, not existing device authorization. The current shared write-token model, local storage keys, pending drafts, workspace schema and database are unchanged; this is not per-device credential revocation. Tickets remain in server memory, expire on use, timeout, replacement, cancellation or server restart, and are not stored in backups. The companion clears its displayed code when closed or expired. Verify copy/paste and private pairing between trusted devices before deleting any existing Home Screen installation. Added regression tests for authorization, TV privacy, single use, expiry, cancellation, replacement and workspace preservation.

## Public application cache (v0.7.13)

Mobile and Desktop register a same-origin service worker on secure origins. Explicit companion navigation uses one locally cached public HTML shell (inline styling and textures) immediately, while the worker checks Core for a valid current shell in the background. Versioned public icon images are cached; the startup emblem is warmed during installation. All API requests, writes, authorization headers, version markers, manifests, unknown routes, and TV navigation bypass the worker cache. The worker never reads or clears localStorage or the existing pairing token, pending draft, or workspace. Existing local workspace rendering can finish startup while the normal live read is pending; edits still require ready synchronization. The first visit must download the app and install the cache. The shell continues to show the deliberate splash hold; iOS launch behavior before web content and storage eviction are outside the app's control.

More → Reload latest app uses a network-first navigation with a cached fallback and does not reinstall the shortcut. It is blocked while editing/saving or holding a pending draft. A background refresh or foreground return can discover a new shell even when the service worker script has not changed; the next launch uses it, or the user can reload explicitly. No forced reload during edits. A server rollback can also replace the cached shell. The worker only fetches allowlisted public content without credentials. No new dependencies. Verify first and repeated launches, network loss, recovery, update/rollback, iOS installation behavior, pairing and TV on real devices.

## Application maintenance (v0.7.14)

More → Application shows the running release, the live Core version, and the actual cached shell version and startup icon status. Check for updates reads the uncached public version endpoint; Install Core release uses a network-first companion navigation, with the existing offline fallback. No automatic restarts; reload is blocked during pending edits, saves or open dialogs. Refresh application cache asks the active service worker to fetch and validate the public HTML and emblem before replacing their individual cached entries, including when the release number is unchanged. It does not delete existing cache entries, localStorage, credentials, pending drafts, or database content. Partial refreshes are reported if the shell succeeds but the emblem does not. The existing cache name, icon version URLs, install IDs and TV behavior are retained. iOS launcher icons remain OS-managed. The update manager supports server rollback as well as upgrades. Verify actual device cache status, successful refresh, offline failure, update discovery and guarded reload.

## Walnut HD (v0.7.15)

A separately served, 1536 × 492, 175,948-byte WebP walnut crop replaces the visibly soft mobile sync strip and bottom navigation texture, and sharpens the splash trim. The earlier inline wood remains under the new layer as a network/offline fallback. The mobile brass uses a fine static CSS brush pattern. Existing layout, typography, enamel, topography, app icon and TV/dashboard styling are unchanged; Desktop receives the shared splash trim only. The immutable texture filename is allowlisted by Core and cached by the existing public-shell worker, warmed on install/background update, and included in cache repair and readiness checks. No new dependencies, continuous animation, workspace schema or pairing changes. Initial HD loading requires the additional asset once; later launches use the local cache. Verify actual Retina rendering and contrast after deployment.

## Fixed mobile viewport (v0.7.16)

FORGE Mobile locks the intended page scale to 100%, suppresses WebKit page-scale gestures and multi-touch zoom, and prevents automatic text magnification. Normal one-finger scrolling and responsive rotation remain available. Touch form controls use a minimum 16px font to avoid focus zoom. Desktop, TV and Mini retain their existing behavior. No changes to storage keys, workspace schema, pairing, API, or service-worker cache policy. The existing version-aware shell refresh handles this release. Verify on physical iOS and Android devices.
