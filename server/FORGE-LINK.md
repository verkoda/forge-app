# FORGE Link — phase 1 (not deployed)

Private Google Sheets mailbox between STRAY and the Raspberry Pi, independent of the Mac. This branch does not change the production version marker or enable the worker. No product data or test commands have been placed into the live mailbox.

## Contract: forge-link/1

Private sheet: https://docs.google.com/spreadsheets/d/1uem4ZMwk-CSJIaJ3BOkz5ENYb2aKjhffekRhSWP2ocE/edit

Commands headers (A:H): request_id, action, title, cost_usd, retailer, product_url, quest_id, notes.

- Append a single complete row as RAW values after an explicit owner request. Use a fresh canonical UUID, action add_purchase, literal product name, confirmed numeric USD total (no invented zero), retailer, original URL, optional actual quest ID, optional notes. If price is unavailable ask owner or use manual entry; never guess. Leave quest ID blank if unknown. No formulas.
- Do not edit or duplicate submitted rows. Never reuse a UUID for a different command. No purchases are placed; Core saves Need to buy. Retailer and URL are preserved in notes (not dedicated fields yet).
- Receipts A:F: request_id, result, revision, record_id, processed_utc, message. Only Core writes receipts. saved/duplicate means the local scoped API returned a confirmed revision and purchase ID. rejected means inspect and submit a corrected new UUID. No receipt means pending, not confirmed. The existing Core capture API handles replay atomically, including a lost sheet receipt.
- Status records connection heartbeat. A stale heartbeat means unavailable, not permission to use the Mac. Only Core writes Status.
- Maximum 2,000 command/receipt rows in this initial mailbox; stop near capacity and reconcile/archive before continuing. No deletes or arbitrary commands supported. The Sheet is not the database.

## Setup (requires owner authorization, not done)

1. In a Google Cloud project, enable Google Sheets API and create a dedicated service account. Share only this spreadsheet with its service account email as Editor. Do not enable public link sharing or grant broad Drive access. STRAY must be authorized to edit the sheet independently; verify with a harmless read/write test before activation.
2. Install python3-google-auth and python3-requests on the Pi. Use a service-account credential file provisioned securely to /etc/shopbrain/forge-link-google.json, readable only by the shopbrain service account (0600). Never paste or commit the key. No user Google password or broad OAuth token is required.
3. Provision /etc/shopbrain/forge-link.env with FORGE_LINK_CREDENTIALS=/etc/shopbrain/forge-link-google.json, FORGE_LINK_SHEET_ID=1uem4ZMwk-CSJIaJ3BOkz5ENYb2aKjhffekRhSWP2ocE, and SHOPBRAIN_CAPTURE_TOKEN set to the existing scoped capture token from the local service configuration. Restrict file permissions; do not disclose credentials.
4. Review code and run python3 -m unittest discover -s server -v. Verify the Core capture endpoint is enabled and the sheet is accessible. Deploy the reviewed release containing the worker, then install the included systemd unit separately and enable it only after approval. No change to the main service or public inbound endpoints.
5. Test with an explicitly requested real item, confirm one receipt and one Supply entry; replay same UUID through the local API to verify idempotency without creating a duplicate. Disable the old Mac capture workflow after the new path succeeds. Keep manual Supply entry available.

Next: Link health in More/Guide, additional narrowly scoped commands and a credential rotation/revocation procedure. No autonomous research or reverse polling required from STRAY.
