# brain/knowledge/: the knowledge brain (made by the footprint pack)

A second brain built from your own digital footprint: the people in your life, your projects, the decisions you
made, facts about you, and what happened when. It is depth, not boot: the boot files stay short and this folder
holds the rest.

## The law of this folder
- A chat never loads this folder whole. It loads `INDEX.md` (80 lines at most), which says what is here and where,
  then opens the one file it needs.
- Every line carries its source and date in brackets, like `[imessage sam-rivera 2026-03-02]`,
  `[notes "Trip plan" 2026-05-10]` or `[chats 1a2b3c4d 2026-06-01]`. No source, no line.
- One fact per line, plain English. A person's file is written so a stranger could brief you before a call.
- Nothing here is a task. Anything you still have to do goes in `brain/queue.json`; this folder only records the fact.
- Raw dumps live in `_raw/` and the build files in `_build/`. Both are private: `brain/knowledge/.gitignore` keeps
  them out of every commit. The tree itself (people, projects, decisions, facts, timeline) is committed to your own
  private repo.
- Your own words survive: anything you write between `<!-- keep -->` and `<!-- /keep -->` in a file is never changed.

## The tree
```
INDEX.md                 what is here, counts, last refresh, how to use it (the only file a chat loads first)
people/<name>.md         one file per person: who they are, what is owed, every dated line
people/_index.md         everyone, one line each
projects/<name>.md       the history of each build, job or idea, dead ones too
decisions/<yyyy-mm>.md   what you decided and why, by month
facts/<topic>.md         facts about you, by topic (never secrets)
timeline/<yyyy>.md       what happened, by month, one line per event
_raw/                    private dumps per source (written, chats, notes, imessage, connectors)
_build/                  private: extracted facts, state files, held-back lines, the weekly report
```

## Privacy
- Everything stays on this computer and in your own private repo. Raw dumps are never committed.
- Text is sent to Claude for extraction through your own Claude subscription (the `claude` command), and nowhere else.
- Other people's messages are in here. Never make this repo public.
- Always held back: passwords, codes, card and ID numbers (cut out as [redacted]), explicit sexual content, and
  anything about a minor. Also held back: the topics you chose to leave out (`brain/routines/config.json`,
  `packs.footprint.leave_out`). "romance" is on by default. Held-back lines are listed in `_build/held.json`.

## How it stays fresh
`python3 packs/footprint/tools/refresh.py` reads only what is new since the last run. It is job `footprint-refresh`
(weekly): a chat runs it when `brain/tools/runlog.py due footprint-refresh 168` says it is due.
