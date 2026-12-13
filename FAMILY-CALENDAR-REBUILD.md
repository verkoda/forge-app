# Family command center — reuse and deployment guide

Preserved 2026-12-12 when FORGE moved away from calendars. This branch is a reference snapshot of the last full calendar-enabled Pi application (FORGE v0.5.11), not an active deployment. The original touchscreen Skylight-style prototype is separately preserved in [family-command-center](https://github.com/verkoda/homestead/tree/family-command-center).

## What to reuse

- Original family UI: month view, family notes, chores, groceries, meals, event editing and light/dark themes from the original branch.
- Working calendar integration source: [google-calendar/Code.gs](google-calendar/Code.gs), [manifest](google-calendar/appsscript.json), and [original setup instructions](google-calendar/README.md).
- Calendar client examples in index.html: renderCalendar, loadGoogle, calendar colors, browser-local credential storage, event date/time parsing, and private device pairing.
- Pi kiosk and synchronized companion architecture: [server/README.md](server/README.md). Do not run this reference branch's updater against the live FORGE installation.

## Recreate the calendar bridge

1. Use a Google account authorized to read the intended family calendars. Create a new Apps Script project, paste Code.gs and the manifest, and retain the calendar.readonly scope and America/Chicago timezone (or change it deliberately).
2. Generate a fresh 64-character hexadecimal secret locally with openssl rand -hex 32. In Script Properties set SHOP_BRAIN_KEY, CALENDAR_IDS (comma-separated IDs, primary is allowed) and optionally CALENDAR_LABELS (matching order). Never paste actual keys, calendar IDs, URLs or family events into the public repository.
3. Run authorizeCalendar and grant read-only access. Deploy as a Web app, execute as the owner, access Anyone only if account policy permits; the script authenticates each request by secret. Keep the /exec URL private. For a new family product prefer putting the bridge secret on the private backend instead of distributing it to browser clients.
4. For the historical client, open the companion, choose Calendar > Connect, enter the deployment URL and key privately, and verify Google synced. Pair the TV using the private one-time setup mechanism described in the original documentation. Never share the pairing link or put it in shell history.
5. Test an event on each calendar, recurring events, all-day and multi-day events, private events (Busy), denied requests, refresh after an edit, stale network state and kiosk restart. Google events are read-only through the bridge; editing happens in Google Calendar. The original prototype's local events are a different data source.

## Recommended next build: separate household app

Start a separate repository and independent database/service, not a fork that deploys over FORGE. Combine the original household layout with the calendar integration and lessons from FORGE Core. Use a private host/tailnet, independent secrets, role tokens, backup path, deployment service and URL. Make the family calendar the primary screen with clear member colors and month/week views. Add chores, shopping and meal planning only after the calendar and touchscreen experience work. Do not import workshop records or deploy real family data to GitHub Pages.

The old Google deployment is outside GitHub and is not revoked by removing calendar code from FORGE. If unused, disable it or rotate its secret in Apps Script; create fresh credentials for the family app. No live data or credentials are included here. This guide records the prior architecture, not a newly deployed or tested household app.
