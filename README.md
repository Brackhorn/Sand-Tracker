# Sand-Tracker

A one-page phone app for frac sand coordinating: silos, trucks and wells.

- **Silos:** drawn filling with sand, 8 trucks to a silo, with trucks on the way striped and a warning past 8. Each truck can have a PO, weight and driver. Sandmax sites start with silos A1, A2, B1 and B2; Solaris sites with 1 to 6 or 7 to 12.
- **Wells:** current stage, stages left, pounds pumped against plan by mesh, start and end times. Works when the stage number or the total isn't known; either can be filled in later.
- **Trucks:** a searchable log of every truck.
- **Shift report:** one tap copies silo levels, well stages and the last 12 hours as text.

## Files

- `index.html`: the whole app.
- `test.py`: runs it in Chromium against a stand-in database (`python3 test.py`, needs Playwright).

## How it saves

It runs as a claude.ai artifact and saves to that artifact's database: `sites/<id>` and `sites/<id>/items/<id>`, where `kind` is silo, well, stage, load or draw. Edits that haven't saved yet wait in the browser and retry. Opened on its own as a plain web page, it shows but can't save.

No site data is kept in this repo.
