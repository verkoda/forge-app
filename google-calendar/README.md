# SHOP BRAIN v0.2.5 — Google Calendar setup

The TV and companion use a private-key-protected, read-only Google Apps Script bridge. This keeps Google authorization off the unattended TV and leaves the existing GitHub Pages update system in place. The bridge is not a shared task database.

## 1. Create and authorize the bridge

1. Open https://script.google.com/home/projects/create while signed into the Google account whose calendar you want to display.
2. Name the project SHOP BRAIN Calendar. Replace Code.gs with the contents of this repository's google-calendar/Code.gs.
3. Under Project Settings, enable "Show appsscript.json manifest file in editor". Replace the manifest with google-calendar/appsscript.json from this repository. Its only OAuth scope is calendar.readonly, and its default time zone is America/Chicago.
4. Generate a 256-bit random key locally: `openssl rand -hex 32`. Keep the result private, never put it in the repository or chat. Under Project Settings > Script Properties, add SHOP_BRAIN_KEY with that value. Optionally add CALENDAR_IDS with comma-separated Google Calendar IDs (default primary). Only explicitly configured calendars are read.
5. Select authorizeCalendar in the Apps Script editor, run it, and grant read-only calendar access. Verify you are authorizing your own script.
6. Deploy > New deployment > Web app. Execute as Me; Who has access: Anyone (anonymous). This is required for unattended clients; the script rejects calendar requests without the secret key. If this option is unavailable due to account policy, do not weaken account controls; a different backend will be needed. Deploy and copy the /exec URL.

## 2. Connect companion

Open the SHOP BRAIN companion URL, select Connect on the Calendar panel, enter the /exec URL and the private key, then Save. Confirm "Google synced" and check events against Google Calendar. The companion uses a simple text/plain POST over HTTPS, follows Google's ContentService redirect, and sends no browser credentials. No calendar data or key is stored in GitHub. Verify this request works on your actual browsers; CORS and deployment permissions have not been live-tested.

## 3. Pair the headless TV

After the companion connects successfully, reopen Connect and choose Copy TV setup link. This link is sensitive: it contains the private key in its fragment. Transfer it privately to the Pi's kiosk browser, not through chat, GitHub, a shell history, or a permanent kiosk startup argument. For example use an existing trusted remote administration session and one-time browser navigation. The app removes the fragment immediately, saves the key in that browser profile, and automatically reads events every two minutes. Keep the normal kiosk startup URL unchanged. A browser-profile reset requires re-pairing. Pair only trusted devices; anyone with the key can read the configured calendar titles and times. The bridge is not public calendar publishing: unauthorized requests return no calendar data.

## 4. Verify

- Companion and TV show Google synced, and a known appointment appears.
- Create or edit a test event in Google Calendar and confirm it appears on both clients after a refresh cycle.
- Reload the TV and confirm it reconnects without Google sign-in.
- Check that an invalid key returns an unauthorized response.
- If a request fails, check Apps Script execution/deployment permissions, calendar IDs, network/CORS, and the project time zone. Google titles marked private are displayed as Busy. No event descriptions, locations, attendee lists, or Google access tokens are returned. The TV keeps the last successful events in memory if a refresh fails, explicitly marking the last sync time.
- To revoke access, change the SHOP_BRAIN_KEY script property and re-pair trusted clients, or disable the deployment.

## Scope

Read-only Google Calendar, including recurring instances and multi-day events. Editing Google events remains in Google Calendar. Local SHOP BRAIN tasks/projects/settings still do not synchronize across devices. This bridge is source code ready to deploy, not an already-authorized live service.

## Shared calendar colors (v0.2.7)

In private Script Properties set CALENDAR_IDS to primary followed by the shared calendar ID, separated by a comma. Set CALENDAR_LABELS to the corresponding comma-separated display names in the same order. The first calendar is orange and the second purple. Unlabeled calendars show Google. All paired devices can read the configured calendars. Keep IDs and labels out of the repository. For an existing deployment update Code.gs and deploy a new version under the existing deployment to retain its URL.
