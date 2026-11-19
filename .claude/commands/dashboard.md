---
description: Build your own dashboard page in about two minutes
argument-hint: (no arguments, or a change in plain words like "drop the queue")
---

# /dashboard

A short interview that picks which tiles your page shows and in what order, then writes
`dashboard/data/layout.json`. Less is usually more: the page should hold what you look at every day
and nothing else.

If the user typed a change after the command ("add the week", "put status first"), skip to step 4
with that change.

## 1. Look before asking

Read these, quietly:
- `brain/routines/config.json`, the `packs` key: which packs are installed.
- Which data files exist: `dashboard/data/tracker.json`, `dashboard/data/runs.json`, every
  `dashboard/data/today/*.json` (open each and note which of `needs_you`, `calendar`, `school_news`
  it has), `dashboard/data/projects.json`, and `brain/queue.json`.
- `dashboard/data/layout.json` if it exists: the current page.

## 2. The tiles, and what each needs

| Tile | Shows | Shows up only when |
|---|---|---|
| `move` | Your move (line 1 of `brain/your-move.md`) and your long-term goal | always |
| `due` | What is due in the next 7 days and anything missing, one tap to mark it submitted | `tracker.json` exists (student pack) |
| `week` | The next 7 days of your calendar, due dates on the same strip, clashes marked | a today file has `calendar` (connect pack) |
| `needs_you` | People waiting on you: who, one line, where | a today file has `needs_you` (connect pack) |
| `school_news` | Grades posted, new files, announcements, moved due dates | a today file has `school_news` (student or connect pack) |
| `queue` | The top of your queue, starred first, with done and park | `brain/queue.json` has open rows |
| `projects` | Your projects by status | `dashboard/data/projects.json` has projects |
| `status` | One row per recurring job, one box per week for 8 weeks | `runs.json` exists (any job has run once) |

A tile with no data is never drawn, so listing one early does no harm. It just appears the day its
data does.

## 3. Propose the smallest page that fits

Default to three or four tiles. Pick from what is installed:
- Core only: `move`, `queue`, `projects`.
- Student pack: `move`, `due`, `queue`, and `week` if the calendar is connected.
- Connect pack without school: `move`, `needs_you`, `week`, `queue`.
- Everything: `move`, `due`, `needs_you`, `week`. Offer `status` as the fifth if they run jobs often.

Say it in one short block, one line per tile, in order, with what it shows in plain words. Then ask
one question: "Add, drop or move anything?"

## 4. Change it in plain words

The user answers like "drop projects", "put the week first", "add status at the bottom". Apply each
change, keep `move` first unless they ask otherwise, and show the new list. Repeat until they say it
is good. Do not argue for a tile they dropped.

## 5. Write it

Write `dashboard/data/layout.json`:

```json
{"tiles": ["move", "due", "week", "queue"], "updated": "2026-11-18T09:00:00"}
```

Only the tile ids in the table above are allowed; `serve.py` refuses anything else. If the server
is running you can also post it: `POST /api/layout` with `{"tiles": [...]}`.

## 6. Tell them how to open it

One line:

```
python3 serve.py
```

then open http://127.0.0.1:8000/ (add `--port 8123` if 8000 is taken). To see every tile full of
made-up data before anything is set up: `python3 serve.py --demo`.

## "I want a tile that does not exist"

Be honest: there is no such tile yet, and the page cannot invent one. It can be added in three small
steps, which the comment at the top of the script in `dashboard/index.html` spells out:
1. Something writes the data as a JSON file under `dashboard/data/` (a routine, a script, or by hand).
2. `serve.py` gets the tile id added to `TILES`, and a GET route if it is a new file.
3. `dashboard/index.html` gets one render function in `TILES` that returns the tile, or `null`
   when there is nothing to show.

Offer to build it now if it is small. Otherwise add a row to `brain/queue.json` with their words in
`verbatim`, and leave the layout as it is.
