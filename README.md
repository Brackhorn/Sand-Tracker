# Sand-Tracker

A one-page phone app for frac sand coordinating: silos, trucks and wells.

- **Silos:** drawn filling with sand, 8 trucks to a silo, with trucks on the way striped and a warning past 8. Each truck can have a PO, weight and driver. Sandmax sites start with silos A1, A2, B1 and B2; Solaris sites with 1 to 6 or 7 to 12.
- **Wells:** current stage, stages left, pounds pumped against plan by mesh, start and end times. Works when the stage number or the total isn't known; either can be filled in later. Start a stage picks the next well in order, or any other one when a well is skipped. With no sand schematic saved, starting a stage asks which silos they're pulling from, in order, and splits the plan across them. A schematic put in later takes over.
- **Trucks:** a searchable log of every truck.
- **Tickets:** take a picture of the sand ticket and it fills in the weight, ticket, PO, truck number and driver for you to check. The photo is saved with the truck and can be found by any of those, the silo or the date.
- **From a screenshot:** reads silo weights and truck orders off a screenshot of another silo or trucking system. Silos are matched by name. Each truck is matched to one that's already here, fills in one that was ordered without details, or is added as new. Everything is checked before it saves, and the screenshot isn't kept.
- **Totals:** total trucks and total stages done, on every page.
- **Stage post:** after a stage ends, makes the update ready to send or copy: stage, start and end, each silo out of 8, trucks at location, and trucks on the way by sand. Trucks can be marked at location. Stage numbers can count the whole pad or each well.
- **Stays current:** an open app checks for changes every 8 seconds and for a new version every minute. A new version loads itself once nothing is open or being typed, and comes back to the same page. Pull down from the top to check right away.
- **Ask:** a chat on every page of a pad for questions like "How much 100 mesh is left?", "Enough sand for Black?" or "How do I finish a stage?". The AI (`askIt` in `src/worker.js`) only sorts what the question is about; the app works out every number itself, and an answer in the AI's own words is dropped if it has a number the pad doesn't. It can't change anything, questions aren't kept, and it takes 100 a day for the whole site.
- **Shift report:** one tap copies silo levels, well stages and the last 12 hours as text.

## Files

- `public/`: the app. `index.html` is all of it, `web.js` does sign-in and saving, `sw.js` opens it with no signal.
- `src/worker.js`: the Cloudflare Worker behind it: accounts, sign-ins, and the saved data (a D1 database).
- `wrangler.jsonc`: the Cloudflare setup. Every 5 minutes it runs `endDue`, which ends a stage that was set to end by itself (`autoEnd` on the stage), unless anything on the pad changed after that was set.
- `test/post.py`, `test/ask.py`, `test/swap.py`, `test/plan.py`, `test/dust.py` and `test/pics.py` test the app; `test/alerts.py` tests phone alerts; `test/web.py` runs the whole site locally and tests sign-in, saving, two devices and no signal. Both need Playwright.
- `claude-copy.py`: makes the version that runs inside Claude.

## Where it runs

Live at https://sandtracker.bid: the Cloudflare Worker `sand-tracker` with the database `sand-tracker-db`. Pushing here doesn't update it by itself yet; deploy with `npx wrangler deploy`, or connect this repo to the Worker in Cloudflare (Settings, Build).

## Accounts

Anyone can make an account on the site with a username and password, and sees only their own data and the pads they're invited to. There's no email: a recovery code, shown once, is the way back in after a forgotten password. If that's lost too, an admin (an account id in the `admins` table, added by hand in the database) can make a one-time reset link in the app; the person picks their own new password with it.

- The phone turns the password into a key (PBKDF2, 600,000 rounds) and sends only that; the server keeps a salted hash of it.
- 10 sign-in tries per 15 minutes from one place, 10 new accounts a day from one place, 200 accounts in all, 5,000 saves a day per account (`src/worker.js`).
- A new password signs every other device out. Deleting an account deletes its data.

## People on a pad

Whoever makes a pad can invite people with a link (`/#join=<secret>`, good for a week). Operators, Solaris techs and Sandmax techs can see everything on it, engineers can also put in the sand schematic and start and end stages (`engineerMay` in `src/worker.js` checks every save), coordinators can change everything on it, and management can also invite, change roles and remove people. Those links work for up to 50 people, engineer, coordinator and management links for one. The server checks the role on every request (`where` in `src/worker.js`); the app only hides what it would refuse.

Joining a pad takes a name, and the person's job is set to the role they were invited as. It follows along if management changes that role, unless they picked a different job themselves. Anyone who joined without a name is asked for it the next time they open the app.

A shared pad shows up for the person as a site named by their share's id (`shr_...`). Profiles (name, job, shift, phone) are shown to people on the same pad.

## Days off

A board for a crew's days off (a site of type `Crew`, with its own invites, separate from pads): who's off now, week by week, a calendar, people and a log of changes. Breaks run Wednesday to Tuesday with at least 4 work weeks between them. Everyone on the board can ask for days and cancel their own (`daysOff` in `src/worker.js`); only management confirms, denies, adds and removes. No names or dates are kept in this repo.

## How it saves

Documents at `sites/<id>` and `sites/<id>/items/<id>`, where `kind` is silo, well, stage, load or draw. Edits show at once, wait on the phone until they're saved, and retry. Devices check for each other's changes every 15 seconds.

Ticket photos go to a private R2 bucket, `sand-tracker-tickets`, under the pad owner's account; with no signal they wait on the phone. Workers AI reads them (`READERS` in `src/worker.js`), 150 a day per account.

No site data is kept in this repo.

## License

© 2026 Hearth Organization. All rights reserved. Not open source; see `LICENSE`.
