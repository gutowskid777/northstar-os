---
description: Set up your HQ page in about two minutes
argument-hint: (no arguments, or a change in plain words like "hide outreach")
---

# /dashboard

The dashboard is HQ: one local page with three tabs, HQ, Oracle and Tracker. It is the author's own
daily page, the same code he uses, filled with your files. This short interview picks which HQ
widgets you want on top and which to hide, then writes the layout. Less is usually more.

If the user typed a change after the command ("hide outreach", "put school first"), skip to step 4.

## 1. Look before asking

Read these, quietly:
- `brain/routines/config.json`, the `packs` key: which packs are installed.
- Which data files exist: `dashboard/data/tracker.json`, `dashboard/data/runs.json`, every
  `dashboard/data/today/*.json` (note which of `needs_you`, `calendar`, `school_news` each has),
  `dashboard/data/hq/extras.json`, `dashboard/data/hq/oracle.json`, and `brain/queue.json`.
- `dashboard/data/state/state--layout.json` if it exists: the current layout.

## 2. The widgets, and what each needs

| Widget id | Shows | Comes from |
|---|---|---|
| `do` | At most five things to do now, one button each (Reply, Open, Done, Answer) | people waiting on you, tracker rows due today, tomorrow or late, your top open decision |
| `today` | Today's calendar as a thin strip of times | `calendar` in a Today piece (connect pack), plus tracker exams |
| `week` | The next seven days; Friday noon to Sunday it becomes "Weekend and next week" | calendar plus tracker due dates |
| `tom` | From 5pm: tomorrow's exams, dues and meetings | the same |
| `school` | Grade bars (if you feed them), missing work, new grades, exams this week | tracker plus `school_news` (student pack) |
| `bots` | A status page: one 30-day bar per job, uptime, a Retry for anything red | `dashboard/data/runs.json` |
| `reach` | One person to get back in touch with; Skip fills the next | `reachout` in `extras.json` |
| `outreach` | Everyone you wrote to: waiting on you, waiting on them, done | `outreach` in `extras.json` |
| `learn` | A rule learned from your corrections, Keep or Drop | `learned` in `extras.json` |
| `read` | Today's read, a news pick, one thing to try this week | `daily_read`, `tenpoint_pick`, `news`, `edge_e` in `extras.json` |
| `money`, `li` | Price alerts, LinkedIn messages | `invest_alerts`, `linkedin_e` in `extras.json` |

A widget with no data is never drawn, so keeping one does no harm: it appears the day its data does.
`extras.json` is optional. Its shapes are the ones in `dashboard/demo/hq/extras.json` and
`dashboard/hq/extras.example.json` (the news pick, scanners and bot lights the demo leaves out); a routine of
the user's own can write it. The Oracle tab reads `dashboard/data/hq/oracle.json` (shape:
`dashboard/demo/hq/oracle.json`) and says it is empty until then. The Tracker tab is
`dashboard/data/tracker.json`; edits on the page save straight back into it.

## 3. Propose the smallest page that fits

Default to the widgets their installed packs feed, in this order: `do`, `today`, `week`, `school`,
`bots`. Core only: `do` and `bots`. Say it in one short block, one line per widget with what it shows
in plain words. Then ask one question: "Pin, hide or move anything?"

## 4. Change it in plain words

"Hide outreach", "put school first", "pin do". Apply each change, show the new list, and repeat until
they say it is good. Do not argue for a widget they hid.

## 5. Write it

Write `dashboard/data/state/state--layout.json` (the page reads it on load and saves to it whenever
widgets are dragged, pinned or archived on the page itself):

```json
{"layout": {"order": ["do", "today", "week", "school", "bots", "reach", "outreach", "learn", "read", "tom", "money", "li"],
            "pinned": [], "archived": ["outreach", "money", "li"], "col": {}, "at": "2026-11-29T09:00:00"},
 "updated": "2026-11-29T09:00:00"}
```

`order` lists every widget id once. `archived` ones wait in a tray at the bottom of the page, where
one tap brings them back. `col` can pin a widget to the left (`"L"`) or right (`"R"`) column on a wide
screen. Set `at` to now.

## 6. Tell them how to open it

One line:

```
python3 serve.py
```

then open http://127.0.0.1:8000/ (add `--port 8123` if 8000 is taken). Everything else is done on
the page: drag a widget by its handle, or use its three-dot menu to pin, move or archive it. To see
every widget full of made-up data first: `python3 serve.py --demo`.

## "I want a widget that does not exist"

Be honest: there is no such widget yet. If its data fits an existing widget (a person to reach, a
thing to read), write it into `dashboard/data/hq/extras.json` in that widget's shape. A brand new
widget is code in `dashboard/hq/template.html` (one function in the `WIDGETS` list) plus a field in
`dashboard/hq/build.py`. Offer to build it now if it is small. Otherwise add a row to
`brain/queue.json` with their words in `verbatim`.
