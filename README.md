# Forklift pre-start check (Concrete Hire)

Daily NFC forklift checklist. One check a day, signed with a saved signature, with a register and a PDF for WorkSafe.

**Live:** https://dewetjnr1-lgtm.github.io/forklift-checks/

## Write the NFC tag
1. Install any free NFC tag app on a phone (NFC Tools works on iPhone and Android).
2. Write a **URL / link** record with the live address above.
3. Stick the tag on the forklift, then tap it with a phone to test.

## First-time setup (5 minutes)
1. Open the link, scroll down, tap **Supervisor**, and choose a password. Do this before sharing the link.
2. Supervisor → **Details**: set Branch, Forklift ID, Brad's name, and draw his signature once.
3. Supervisor → **People**: type the operators' names, one per line.
4. Each operator signs once on their first check: they draw a signature and pick a 4-digit PIN. The phone then offers Face ID.

## Daily use
- Tap tag → pick your name → **All OK** → flag anything wrong → **Sign & submit**.
- A second tap the same day shows **Already checked today** and the name.
- Failed checks show as an open fault for everyone, and as a red number on Supervisor, until a supervisor marks them returned to service.
- Supervisor → **Register**: pick dates, **Sign off week**, **Download PDF** (one page per week, like the paper form) or **Download all records** (JSON backup).

## How it is built
- One static page (`index.html`) on GitHub Pages. No build step.
- Backend: Supabase project `lzjbfxjqalnrpurttbld`, schema `forklift`, functions `fl_*`, edge function `fl-passkey` (Face ID). It shares the Supabase project with the workshop app but touches none of its tables.
- All rules (the daily lock, passwords, PINs, tokens) are enforced in the database, not in the page.

## Tests (`tests/`)
- `attacks.py`: planted attacks on the live API as an anonymous caller. Needs an empty `forklift` schema.
- `e2e.py`: phone-size run in Chrome with a virtual Face ID device. Needs an empty `forklift` schema; the page under test is the local `index.html`.
- Both leave test data behind. Wipe it with the SQL in `tests/wipe.sql` (the supervisor password is also removed).

## Moving to Cloudflare (or any new address)
1. Upload the same files.
2. Edit `ORIGINS` at the top of the `fl-passkey` edge function to include the new `https://` address and redeploy it.
3. Everyone sets Face ID up again (it is tied to the address). PINs and signatures are kept.
4. Re-write the NFC tag with the new link.

## Records and backups
- Check records are kept in Supabase indefinitely. Nothing deletes them.
- This project is on the Supabase **Pro** plan (organisation "Blaze Point"), which takes daily backups and keeps them for 7 days. Point-in-time recovery is a paid add-on; it was **not** checked, so do not assume it. WorkSafe records often need to be kept for years, so use **Download all records** and the PDF register regularly and store the files somewhere safe.

## Not covered
- Submitting with no signal (the page says so and keeps your entries).
- Face ID on a real iPhone (tested with a virtual authenticator in Chrome). Try it once on the first phone.
- Email alerts and weekly summaries.
- Printing or viewing one single day as its own page (the Register expands a day on screen; the PDF is per week).
- A shared supervisor lockout: eight wrong passwords in 10 minutes lock the supervisor for 10 minutes, and anyone with the link could trigger that. If it happens, wait 10 minutes.
- Names not yet signed ("new") can be claimed by whoever signs first. Supervisor → People → Reset fixes it.
- Install to the home screen on a real phone (the service worker and offline start-up were proven on the live page in Chrome).
