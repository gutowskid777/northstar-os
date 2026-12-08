# Customizing
# STATUS: ACTIVE

Everything here is a file you own. Nothing is compiled or hidden behind a package.

## Your working style

`brain/rules.local.md` is the file worth investing in. `rules.md` is generic and can be updated from
upstream; `rules.local.md` is yours and is never overwritten. The best entries come from one habit:
when you catch yourself giving the same correction twice, write it down there.
`python3 brain/tools/chat-friction.py` finds those corrections for you in your recent chats.

## The reply contract

The three or four lines between `<!-- reply-contract:start -->` and `<!-- reply-contract:end -->` in
`brain/rules.local.md` ride on every message through the turn hook. Keep them short (the hook keeps
about 500 characters) and soft. A hard limit like "three bullets maximum" clips exactly the answers
that needed room. With nothing between the markers, the hook uses a plain default: lead with the
answer, short by default.

## Drift strictness

`drift.mode` in `brain/routines/config.json`: `flag` (one line, once per chat, then your pick) or
`gate` (a SHIP, UPKEEP or RABBIT verdict before any work; RABBIT waits for `override`).
`drift.tell_phrases` is the list of detour phrases the hook listens for. Add your own.

Turn the hook off: remove the `UserPromptSubmit` block from `.claude/settings.json`. The chat-start
due check is the `SessionStart` block in the same file.

## Goals

Edit `brain/goals.md` any time, keeping the five headings as written:
`## Where I'm going`, `## How it feeds itself`, `## This season (re-cut by YYYY-MM-DD)`,
`## Maintain only`, `## Parked`. The hook and `queue-rank.py` find them by name. When the re-cut date
passes, the hook reminds the assistant to propose a new season. It never applies one.

## Changing the caps

| Cap | Set in |
|---|---|
| State: 150 lines / 12,000 bytes | `brain/tools/brain-guard.sh` check 2 |
| Queue: 250 rows / 300,000 bytes | `brain/tools/brain-guard.sh` check 3 |
| Facts: 50 content lines | `brain/facts-core.md` header, by convention |
| Knowledge index: 80 lines | `packs/footprint/tools/index.py` |

Raising a cap is usually the wrong move. The read cost is paid at the start of every chat. If the
queue keeps hitting its limit on open rows, the answer is a kill pass at the weekly review.

## Turning a guard off

`brain/tools/brain-guard.sh` is a plain bash script with numbered blocks; remove the one you do not
want. The secret scan in check 4 is the one worth extending: add your own providers' key prefixes.
Bypass once in a real emergency: `git commit --no-verify`, then fix what it caught.

The pre-push guard is `.git/hooks/pre-push`, which calls `brain/tools/push-guard.sh`. Remove that
hook file to turn it off.

## The folder law

Never edit `brain/tree.json` by hand. Use the tool, so people and packs change it the same way:
- `python3 brain/tools/tree-check.py add-root <name>`: a new top folder
- `python3 brain/tools/tree-check.py allow-brain <name>`: a new file or folder directly in `brain/`
- `python3 brain/tools/tree-check.py show`: the law in plain words

Inside a project, add a line to its `context.md` `## Folders` list before you make the folder.

## Adding a routine

Two files, and the split matters:
1. The spec in `brain/routines/<name>.md`: trigger, steps, what it writes. All the logic lives here.
   Step 1 is the due check and the last step is the log line, as in [packs.md](packs.md).
2. The command in `.claude/commands/<name>.md`: front matter plus a few lines that point at the spec.

A command that restates its routine drifts from it, and then nobody knows which one ran. To give a core
routine a cadence, add it as a pack job, or add it to `packs.<name>.extra_jobs` in
`brain/routines/config.json` in the same shape as a `pack.json` job; `due.py` reads both.

## Adding a slash command

Drop a markdown file in `.claude/commands/`. The file name is the command name.

```markdown
---
description: One line, shown in the command list
argument-hint: (what arguments it takes)
---

# /yourcommand

What you want done.
```

## The dashboard

The dashboard is HQ, the author's own daily page: three tabs (HQ, Oracle, Tracker), no framework, no
build step. `dashboard/hq/template.html` is the page; `dashboard/hq/build.py` fills it from your files
on every load. Arrange widgets on the page itself (drag, pin, archive), or run `/dashboard`, which
writes the same layout to `dashboard/data/state/state--layout.json`. Two pins at most; Priorities always
sits on top. Priorities is built by a rule from your tracker, calendar and queue (exams and work due soon,
then replies owed, then applications and outreach, then projects); give a queue row `copy` (the exact
message) and `url` and the row gets a Copy and open button. Widgets the core cannot feed
(HQ learned, reach out, outreach, LinkedIn, money alerts, the bots that act, grade bars, the line
beside the date, the headline under it) read
`dashboard/data/hq/extras.json`, and the Oracle
tab reads `dashboard/data/hq/oracle.json` (its `weekly.current` edge and essay become ACTION and THOUGHTS;
nothing in this repo writes that file, so the tab stays empty until a routine of your own does); the demo's copies in `dashboard/demo/hq/` and `dashboard/hq/extras.example.json` show each shape.
The first time a new week's Oracle arrives, the tab plays a short show of how it came together (`dashboard/oracle-show/`, three.js r169, MIT); Replay next to the intro line plays it again.
`serve.py` is Python standard library only. A new write route keeps the three guards the others use:
the same-origin check, the `Content-Type` requirement, and the atomic save with a backup. Another
port: `python3 serve.py --port 8123`.

![The Bots widget: one bar per job, 30 days](img/status.png)

![The Oracle tab, in the demo](img/oracle.png)

## Updating from upstream

If you kept the original project as a remote named `upstream` (setup suggests this), you can pull its
changes to the generic files: `git fetch upstream`, then merge the branch you want. Your own files
(`goals.md`, `rules.local.md`, `queue.json`, `facts-core.md`) are placeholders upstream, so a merge
conflict there means: keep yours.

## Other agents

`AGENTS.md` is the same contract for anything that reads it (Codex, Cursor and others). If you edit
one, edit both. The slash commands and the hooks are Claude Code only; everything else is plain files.
