# Packs: how one is shaped, and how to write your own
# STATUS: CANONICAL

A pack is an opt-in folder under `packs/<name>/` that adds one area to the core: school, connectors,
the knowledge brain. The core never depends on a pack. A pack depends on the core only through five
contracts: the manifest, the installer, the folder law, the run log, and (if it shows anything on the
dashboard) the Today pieces or the tracker. The three real packs are the worked examples:
`packs/student/`, `packs/connect/`, `packs/footprint/`.

## The files

```
packs/<name>/
  README.md     what it does, what it reads, what it never does, what is tested only on fixtures
  pack.json     the manifest
  install.py    idempotent installer, with --check and --remove
  routines/     one markdown file per job: numbered steps Claude follows in a chat
  tools/        Python 3 standard library only
  fixtures/     made-up data and a run-tests.sh that runs in a scratch copy of the repo
.claude/commands/<command>.md    the slash command that installs and walks it
```

## pack.json

```json
{
  "name": "reading",
  "title": "Reading pack",
  "summary": "One or two sentences a person can read.",
  "needs": ["claude-in-chrome"],
  "jobs": [
    {"id": "reading-sync", "label": "Reading sync", "cadence": "daily",
     "routine": "packs/reading/routines/reading-sync.md", "due_hours": 24}
  ],
  "tiles": ["bots"]
}
```

- `needs`: what it cannot work without, such as `claude-in-chrome`, `macos`, `claude-cli`, or
  `connector:gmail`. Say what still works without each in the README.
- `jobs`: `cadence` is `daily`, `weekly`, `on-open` or `manual`. `due.py` offers a job at chat start
  when its last ok run is older than `due_hours`. A job that never ran is not offered: the pack's own
  command runs it the first time. Two keys change that. `"autostart": true` offers it before its
  first run. `"starts_after": "<job id>"` counts from another job's last ok run, so a daily sync
  starts the day after the first scan. Manual jobs are never offered; the user asks for them by
  name or with `/sync <id>`. A job with `"connector": "gmail"` is skipped while that connector is
  not `on` in `brain/connectors.md`.
- `tiles`: the HQ widgets its data feeds (ids in `.claude/commands/dashboard.md`).

`due.py` reads every pack listed under `packs` in `brain/routines/config.json`, so a pack that is not
installed never nags.

## install.py

`python3 packs/<name>/install.py` must be safe to run twice. It:
1. creates the pack's folders, copying templates only when the file is missing;
2. registers new folders with the folder law: `python3 brain/tools/tree-check.py add-root <name>` for a
   new top folder (the student pack adds `school`), or `allow-brain <name>/` for a folder inside
   `brain/` (the footprint pack adds `knowledge/`);
3. records itself in `brain/routines/config.json` as `{"packs": {"<name>": {"installed": "<date>", ...}}}`,
   merging, never overwriting other keys.

`--check` prints what is installed and what is missing, one line each. `--remove` unregisters the pack
and moves nothing: the user's files stay.

A new top folder needs a `context.md` with a `## Folders` list, one line per allowed folder pattern, or
the folder law reports it. `packs/student/templates/context.md` is a full example.

## A routine

A markdown file of numbered steps that Claude follows inside a chat. Rules every routine keeps:
- Start with a charter: the job, what it never does, when it stays quiet, what it reads.
- Step 1 is always the due check: `python3 brain/tools/runlog.py due <job-id> <hours>`. Not due, and
  nobody asked: stop and say nothing.
- The last step is always the log line:
  `python3 brain/tools/runlog.py log <job-id> <ok|partial|failed|skipped> "<one line>" --label "<Label>" --pack <name> --cadence <cadence>`.
- Read only toward the outside world. Nothing submits, sends, marks read or types a password. A login
  page means stop and ask the user to sign in.
- Explain a step in one or two plain sentences before it asks for anything, and let the user skip it.

The run log is `dashboard/data/runs.json`. HQ's Bots widget draws one bar per job from it (the last 30 days), and
`python3 brain/tools/runlog.py show` prints it as a table.

## Showing something on the dashboard

**Today pieces.** Each source writes its own file, `dashboard/data/today/<source>.json`, so no two
writers share one:
```json
{"source": "gmail", "updated": "2026-11-18T08:02:00",
 "needs_you": [{"id": "gm-18c2", "who": "Prof. Lee", "line": "Wants your topic by Friday", "url": null, "at": "2026-11-18T07:40:00"}],
 "calendar": [{"start": "2026-11-18T10:10:00", "end": "2026-11-18T11:00:00", "title": "BIO 1010", "where": "Hall 120"}],
 "school_news": [{"class": "BIO", "kind": "file", "line": "Lab 4 handout posted", "at": "2026-11-18T07:00:00", "url": null}]}
```
Any list may be left out. Never store a message body: who and one line. `kind` is `grade`, `file`,
`announcement` or `due-change`. Save through `python3 packs/connect/tools/today.py save <source> <file | ->`,
which refuses unknown keys and cuts long text. The folder is gitignored.

**The tracker.** `dashboard/data/tracker.json`, for dated items:
```json
{"_meta": {"term": "fa26", "updated": "2026-11-18T08:02:00"},
 "classes": [{"code": "BIO", "name": "BIO 1010 Intro Biology", "color": 1}],
 "items": [{"id": "bio-ps3", "class": "BIO", "title": "Problem Set 3", "type": "homework",
            "due": "2026-11-21", "due_time": "23:59", "status": "todo", "starred": false,
            "source": "canvas", "url": null, "note": "", "user_touched": false}]}
```
`type` is homework, exam, quiz, reading, project or other. `status` is todo, submitted, graded or
missing. A sync never changes a row whose `user_touched` is true except to move its date, and never
removes a row. No grades. Write it only through `packs/student/tools/tracker.py` (`add`,
`upsert --from <file>`, `set-status`, `star`, `list`).

## Writing your own, in order

1. Copy the shape of the smallest real pack (`packs/connect/`).
2. Write the README first: what it reads, what it never does, what works without each `needs`.
3. Write `pack.json` and `install.py`. Run `install.py`, then `install.py --check`, then
   `python3 brain/tools/tree-check.py --all`.
4. Write one routine with the due check first and the log line last.
5. Write the slash command in `.claude/commands/`: say what it is in a few lines, install, then walk
   the routine.
6. Make fixtures with made-up data only, and a `fixtures/run-tests.sh` that copies the repo to a
   scratch folder and runs every tool there. Never test on your real mail, messages or school.
7. `python3 brain/tools/due.py` should list your job once it is installed and due.
