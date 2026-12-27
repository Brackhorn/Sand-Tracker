# Sand-Tracker

A one-page phone app for frac sand coordinating: silos, trucks and wells.

- **Silos:** drawn filling with sand, 8 trucks to a silo, with trucks on the way striped and a warning past 8. Each truck can have a PO, weight and driver. Sandmax sites start with silos A1, A2, B1 and B2; Solaris sites with 1 to 6 or 7 to 12.
- **Wells:** current stage, stages left, pounds pumped against plan by mesh, start and end times. Works when the stage number or the total isn't known; either can be filled in later.
- **Trucks:** a searchable log of every truck.
- **Shift report:** one tap copies silo levels, well stages and the last 12 hours as text.

## Files

- `public/`: the app. `index.html` is all of it, `web.js` does sign-in and saving, `sw.js` opens it with no signal.
- `src/worker.js`: the Cloudflare Worker behind it: one password, sessions, and the saved data (a D1 database).
- `wrangler.jsonc`: the Cloudflare setup.
- `test/app.py` tests the app; `test/web.py` runs the whole site locally and tests sign-in, saving, two devices and no signal. Both need Playwright.
- `claude-copy.py`: makes the version that runs inside Claude.

## Where it runs

Live at https://sandtracker.bid: the Cloudflare Worker `sand-tracker` with the database `sand-tracker-db`. Pushing here doesn't update it by itself yet; deploy with `npx wrangler deploy`, or connect this repo to the Worker in Cloudflare (Settings, Build).

The password is the Worker's **Secret** `APP_PASSWORD` (Settings, Variables and Secrets), 12 characters or more. The site stays locked without it. Changing it signs every device out.

## How it saves

Documents at `sites/<id>` and `sites/<id>/items/<id>`, where `kind` is silo, well, stage, load or draw. Edits show at once, wait on the phone until they're saved, and retry. Devices check for each other's changes every 15 seconds.

No site data and no password is kept in this repo.
