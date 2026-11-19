# northstar-os

[![stars](https://img.shields.io/github/stars/gutowskid777/northstar-os?style=flat&color=e0a06a)](https://github.com/gutowskid777/northstar-os/stargazers)
[![license](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![no dependencies](https://img.shields.io/badge/dependencies-none-success)](https://github.com/gutowskid777/northstar-os)

**A personal AI OS for Claude Code. It knows your goals, keeps one queue, and tells you when you drift.**

Your goals, tasks and working style live in plain files in one folder. A hook (a small script Claude
Code runs on every message) puts your goal and your next move next to everything you type, so a side
quest gets named before it eats the afternoon. Packs add school, your mail and calendar, and a
knowledge brain, each in its own step.

```bash
git clone https://github.com/gutowskid777/northstar-os
cd northstar-os
bash brain/tools/install.sh
claude          # then type /setup
```

Copy and paste those four lines into a terminal. `/setup` asks how far you want to go today and
interviews you. Nothing to fill in by hand. Needs [Claude Code](https://claude.com/claude-code), git
and python3. No npm, no accounts, no API keys.

**See it before you set anything up:** `python3 serve.py --demo`, then open http://127.0.0.1:8000.
It is a full made-up student's dashboard, and demo mode writes nothing.

![Today, in the demo](docs/img/today.png)

---

## Who it is for

- **Anyone who works with Claude Code.** The core: goals in two layers, a drift check on every
  message, one queue, a folder layout that enforces itself, and guards that hold without anyone
  remembering them.
- **Students.** The student pack reads your school sites once, files every class, and puts every due
  date on one tracker. Then a short daily sync keeps it current.

## Setup is a ladder

Go as far as you want today. Every rung you skip has its own command for later.

| Rung | What you get | Command | Time |
|---|---|---|---|
| Quick | The core: goals, working style, first tasks, your next move | `/setup` | about 5 min |
| Student | The core, then every class filed from your school sites | `/setup`, or `/school` later | about 20 min |
| Full | Everything, one step at a time, each one skippable | `/setup` | 30 to 45 min |
| Connect | Gmail, Google Calendar, Slack: who is waiting on you, your week | `/connect` | about 5 min |
| Footprint | The knowledge brain, from your own files, chats, Notes and texts | `/footprint` | 15 min to start |
| Dashboard | Your own page, built from the tiles you pick | `/dashboard` | about 2 min |

Each step says what it is, what it will read and how long it takes before it asks for anything.
After setup, `/sync` runs every job that is due, `/move` shows your next move, `/weekly-review`
prunes the queue, and `/retire` closes a chat so the files hold what it learned.

---

## What makes it different

Every "AI second brain" ships rules. Rules get read once at the start of a chat and are buried by
turn forty. So here, every rule is backed by a mechanism: a hook, a cap, a schema check or a guard.

| The rule | What enforces it |
|---|---|
| Stay on your goals | `brain/tools/turn-hook.sh` runs on every message with your long-term goal, this season's #1 and your move |
| Drift means off both goal layers | The check counts work as on-goal when it serves the long-term goal, its chain, a season priority or a dated obligation. Two modes: a one-line heads-up once per chat (default), or a hard stop until you type `override` |
| Keep the folders clean | `brain/tree.json` is the folder law and `tree-check.py` judges it at every commit. A new top folder, a stray file in `brain/` or a project without a `context.md` is blocked |
| Keep state small | The pre-commit guard blocks `brain-state.md` over 150 lines and the queue over 250 rows |
| Do not corrupt the queue | Schema check: unique ids, required fields, a row count that must match |
| Do not lose a session's work | The guard blocks a commit that drops more than 10 queue rows without a rotation file |
| Never commit a secret | A scan of every staged line for key-shaped text, and a hard block on `brain/credentials.md` |
| Run what is due, with no cron | Every job writes to a run log. At chat start, `due.py` lists what is due and offers it in one line |
| Keep your brain private | The pre-push guard blocks pushing a filled-in brain to the public project, or to any repo GitHub says is public |
| Change rules from evidence | `chat-friction.py` lists your own corrections from recent chats. The weekly review proposes at most one rule change from them |

`install.sh` trips the guard on purpose, so you watch it block a bad commit before you trust it.
Nothing is ever deleted: overflow rotates into `brain/history/`, and retired files move to `_trash/`.

**Goals in two layers.** `brain/goals.md` holds where you are going in your own words, and how your
kinds of work feed it and each other (projects become a portfolio, the portfolio gets interviews).
Then this season's top three, re-cut at a date you pick. A side project that feeds your portfolio is
on-goal. Rebuilding your notes app for the third time is not.

---

## The student pack

One scan in your own signed-in Chrome files every class. It uses Claude in Chrome (the browser
extension that lets Claude read pages you are signed in to) to read Canvas and Gradescope, then
builds `school/<term>/<class>/` with the files sorted by kind, the announcements, an overview made
from the syllabus, and every dated assignment on the tracker. No typing in due dates. It also lists
the parts of your grade that have no due date (participation, weekly labs), so you know what the
tracker cannot warn you about.

No Chrome extension, or a school that is not on Canvas? It steps down a ladder: a Canvas access token,
the Canvas calendar feed, notice emails through Gmail, or syllabus files you drop in a folder.

**The tracker** is every assignment, quiz and exam with its date and status. Stars and statuses you
set are yours: a sync only moves their dates and never removes a row. It holds no grades.

![The tracker, in the demo](docs/img/tracker.png)

**Lecture transcripts.** Record class with the Voice Memos app and your Mac writes the transcript on
its own, on the device. Say "file my lectures" and Claude files each one under the right class by its
time slot and writes short notes beside it. `/school` walks you through it the first time.

**What it never does.** It never submits, uploads, clicks a submit button or types a password. It
does not write your coursework. It organizes your classes and helps you study, and the work you hand
in is yours. Check your school's rules before recording a class.

---

## Connect and Footprint

**Connect** (`/connect`) uses the connectors you already linked to your Claude account (Settings,
then Connectors). Gmail: the few threads where a real person is waiting on you, plus school notices.
Google Calendar: your next 7 days with a clash check. Slack: direct messages and mentions waiting on
you. Optionally, a voice profile learned from 30 to 50 emails you sent, so drafts sound like you; you
approve five examples first. It stores who and one line, never message bodies. Reading is the only
standing permission: nothing is sent, replied to or marked read without your yes in that chat.

**Footprint** (`/footprint`) builds a knowledge brain in `brain/knowledge/`: people, projects,
decisions, facts and a timeline, from your own written files, your Claude Code chats, and on a Mac,
Apple Notes and iMessage. Sources turn on one at a time, each with a size estimate first.
- It stays on your machine and in your own private repo. Raw text is never committed.
- Extraction runs through your own Claude subscription (the `claude` command). No API key.
- Each run stops at 25 model calls, so a big footprint builds over several sessions.
- Passwords, codes and card numbers are always held back, and so is romance by default. Add any topic
  you want left out.

Exactly what each part reads and what leaves your computer: [docs/privacy.md](docs/privacy.md).

---

## The dashboard

`python3 serve.py`, then http://127.0.0.1:8000. `/dashboard` builds your own page from tiles in a
two-minute interview: your move, what
is due, your week, who needs you, school news, the queue, projects, and job status. Less is more:
pick the three or four you will look at, and a tile with no data is not shown at all. The Tracker
tab holds every school item.

The status tile has one row per recurring job and one box per week for the last 8 weeks. Each run is
a bar in its week's box, so a weekly job reads as one fat bar, and a second run that week splits the
box in two. A daily or weekly job that missed a week shows a dashed empty box.

![Weekly status bars, in the demo](docs/img/status.png)

One HTML file and one Python file, both with no dependencies, on your machine only.

---

## Requirements and honest limits

- Claude Code, git and python3. That is all the core needs.
- The school scan needs the Claude in Chrome extension. The ladder works without it, with less.
- Lecture transcripts, Apple Notes and iMessage are macOS only. Everything else runs anywhere.
- The Canvas scan has run for real at one school so far: six classes, about 300 files and 54 dated
  assignments found and sorted in under a minute. The Gradescope scan, the token path and the
  read of other school sites have only run against made-up data. Schools set Canvas up
  differently, and yours may need a fix. Issues are welcome.
- The Notes and iMessage readers are tested on made-up data, not yet on many real Macs. Run their
  size estimate first, as `/footprint` does.
- Connect routines run inside a chat with your real connectors. Tool names differ between installs,
  so the routines find tools by the connector's name.
- There is no cron and nothing runs in the background. Jobs run when you open a chat and they are
  due, or when you ask. Close your laptop for a week and nothing happens.

---

## Security

`serve.py` binds `127.0.0.1` only, refuses cross-origin writes, requires `Content-Type:
application/json`, serves nothing outside `dashboard/`, and writes atomically with a backup. It has no
login by design, because it is a single-user local tool. Do not port-forward it or run it on a shared
machine.

Once you run `/setup`, this folder holds your goals and tasks, and maybe your classes and other
people's messages. It belongs in your own private repo. `/setup` gives you the commands, and the
pre-push guard blocks the public project as a target. `brain/credentials.md` is gitignored and
guard-blocked, but git history is forever, and the guard only checks commits made after you install
it.

On first launch Claude Code asks you to approve the project hooks in `.claude/settings.json`. There
are two: `brain/tools/turn-hook.sh` (reads your goals and prints a few lines) and
`brain/tools/due.py --hook` (reads the run log and prints what is due). Read both before you say yes.

---

## Layout

```
CLAUDE.md  AGENTS.md     The boot map. No live data. Names the four files to read at chat start.
brain/                   The core. Its root is a closed list of files.
  goals.md               Two layers: where you are going, and this season's top three
  your-move.md           The one thing to do next
  queue.json             THE queue. Every task, idea and decision. Capped at 250 rows
  brain-state.md         Live state. Capped at 150 lines
  rules.md  rules.local.md   How it behaves (generic), and your own style (never overwritten)
  facts-core.md          Facts about you, so nothing gets invented. Capped at 50 lines
  tree.json              The folder law as data
  tools/                 turn-hook.sh, brain-guard.sh, push-guard.sh, tree-check.py, due.py, runlog.py ...
  routines/              Weekly review, retire, your move, plus config.json
  workflows/             Your own methods, saved the second time you explain one
  knowledge/             Only with the footprint pack
packs/                   student, connect, footprint. Each: README, pack.json, install.py, routines
school/                  Only with the student pack: term, then class, then kind
projects/<name>/         Your projects. Each has a context.md
dashboard/  serve.py     The local dashboard and its data. dashboard/demo/ is the made-up data set
.claude/                 settings.json (the two hooks) and the slash commands
docs/  example/          How it works, and a fictional user's filled-in brain
_trash/                  Gitignored. Retired things move here; nothing is ever deleted
```

That tree is enforced, not suggested. A new top folder goes through
`python3 brain/tools/tree-check.py add-root <name>`, which is what the pack installers use.

---

## Make it yours

`rules.md` is generic and `rules.local.md` is yours, so you can pull updates without losing your
preferences. Add a line to `rules.local.md` whenever you catch yourself giving the same correction
twice. `example/` holds a fictional user's filled-in brain, so you can see what good looks like.

More: [how it works](docs/how-it-works.md), [customizing](docs/customizing.md),
[writing a pack](docs/packs.md), [privacy](docs/privacy.md).

---

MIT. Built by [Dylan Gutowski](https://github.com/gutowskid777).
Issues and PRs welcome, especially "this broke on my machine."
