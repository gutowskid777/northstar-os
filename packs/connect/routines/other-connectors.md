# Routine pattern: any other connector as a source
# Pack: connect. How to add a connector this pack does not ship a routine for (Linear, Notion, Drive, GitHub,
# Asana, a CRM, a second mailbox), so the system grows with whatever the user connects.

## Charter (every new routine copies this block and fills it in)
- Job: one sentence. What it finds and where that shows up.
- Never: the same list as the other routines. No sending, posting, commenting, editing, moving, assigning,
  closing, deleting or marking anything. Reading only. A yes in the chat covers one action, never the next one.
- Quiet when: nothing needs the user. Save an empty piece, log one line, say nothing.
- Reads: the narrowest window that works (a few days of activity, or what is assigned to the user).

## How to add one
1. Register it: run /connect. It finds the new tools, asks what this connector is for, and adds a row to
   `brain/connectors.md` with an id (short, lowercase, dashes: `linear`, `notion`, `drive-work`).
2. Decide what counts as needs-you for it, in two short lists, the same way `inbox-scan.md` does:
   - needs you: a person is waiting on the user (an issue assigned to them with a date, a comment that asks them
     a question, a doc where they were asked to review, a request only they can approve)
   - not needs you: bots and automations, status changes nobody asked them about, things they only watch,
     anything already answered or closed
3. Decide where it writes. Almost always: `dashboard/data/today/<id>.json` with a `needs_you` list, saved through
   `python3 packs/connect/tools/today.py save <id> -`. A source with dated items can also fill `calendar` (the
   week). Only a school site fills `school_news`. No new keys: `today.py` refuses them.
4. Write the routine as `packs/connect/routines/<id>.md` (or in your own `brain/workflows/` if you prefer to keep it
   out of the pack). Copy the shape of `slack-scan.md`:
   - step 1: `python3 brain/tools/runlog.py due <id> 20` and stop quietly when not due
   - step 2: `python3 packs/connect/tools/connectors.py on <id>`, and log `skipped` and stop when it is off
   - the middle: find the tools (names that contain the connector's name), read the window, apply the two lists,
     one row per item: `who`, `line` (one sentence, at most 140 characters, never their text), `url`, `at`, `id`
   - save through `today.py`, tell the user only when a row was found
   - last step: `python3 brain/tools/runlog.py log <id> ok "<N> need you" --label "<Name> scan" --pack connect --cadence daily`
5. Tell the chat when to run it: add the job to the user's own list in `brain/routines/config.json` under
   `packs.connect.extra_jobs` as `{"id", "label", "cadence", "routine", "due_hours"}`, so the session-start due
   check picks it up the same way as the shipped jobs.
6. Optional: feed it to the knowledge brain too. `packs/footprint/routines/footprint-connectors.md` shows how a
   connector's history becomes dated facts.
