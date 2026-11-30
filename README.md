# northstar-os

[![license](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![no dependencies](https://img.shields.io/badge/dependencies-none-success)](https://github.com/gutowskid777/northstar-os)

**A ready-made setup for Claude Code that knows your goals and your full context, and tells you when
you are drifting.** For founders, students and operators who are not engineers.

![A Claude Code chat that knows the day and flags a detour, then the HQ page, in the demo](docs/img/demo.gif)

<table>
<tr>
<td width="50%" rowspan="2" valign="top"><img src="docs/img/gallery/hq-full.png" alt="The whole HQ page"><br><sub><b>HQ at a glance.</b> What to do now, who is waiting, the week, school, today's read and every job's status on one page.</sub></td>
<td width="50%" valign="top"><img src="docs/img/gallery/bots.png" alt="The Bots widget"><br><sub><b>Bots.</b> One 30-day bar per job, the uptime, and a Retry for anything red.</sub></td>
</tr>
<tr>
<td valign="top"><img src="docs/img/gallery/school.png" alt="The School widget"><br><sub><b>School.</b> A bar per class, then missing work, new grades and exams this week.</sub></td>
</tr>
<tr>
<td valign="top"><img src="docs/img/gallery/oracle.png" alt="The Oracle tab"><br><sub><b>Oracle.</b> One thing to look into each week, and the network of what your sources say.</sub></td>
<td valign="top"><img src="docs/img/gallery/tracker.png" alt="The Tracker tab"><br><sub><b>Tracker.</b> Every due date in one place, as a list or a month.</sub></td>
</tr>
<tr>
<td colspan="2"><img src="docs/img/gallery/dark.png" alt="HQ in dark mode"><br><sub><b>Dark mode</b> follows your system setting.</sub></td>
</tr>
</table>

All made-up data, from <code>python3 serve.py --demo</code>.

## What I was looking for

An AI that already knows me when a chat starts: my goals for this week and for the year, my projects,
my school files, how I like to work. No pasting context, no re-explaining.

One that steers me back the moment I drift into a rabbit hole, and offers something better to do right
then. But it has to know me well enough to tell a bad detour from a good one. A side build that looks
like drift can be the best use of my week, and a plain goal checker can't see that.

And zero upkeep. It files things itself, learns how I work as I use it, and tells me what I need to
hear and no more.

I built that for myself in Claude Code and use it every day. This is the version anyone can set up in
five minutes. Everyone works differently, so it learns your style instead of forcing mine.

## Who it is for

People starting on Claude Code who are not engineers: founders, students, operators. You talk to it
in plain English. You never edit a config file. Setup is a short interview.

## How it works

- **All your context lives in a tree of small markdown files.** Goals, facts about you, your working
  style, one queue of tasks, one `context.md` per project. A few short rules tell each new chat which
  files to read and which to skip, so Claude starts every chat knowing you without loading everything.
- **Goals are ranked and can change.** A long-term goal in your own words, how your kinds of work feed
  it (a project becomes a portfolio, the portfolio gets interviews), and this season's top three,
  re-cut at a date you pick.
- **A rabbit-hole check on every message.** A hook (a small script Claude Code runs on its own) puts
  your goal and your next move beside everything you type. When an ask drifts, Claude says so in one
  line, judges it, and names what to focus on instead. It is a flag, not a wall: you decide, and it
  does not nag twice. Work that feeds the goal through the chain counts as on-goal.
- **Zero upkeep after setup.** A 5-minute interview writes your files. After that the files keep
  themselves: state is capped and rotates into history, a guard checks every commit (a git save
  point), and nothing is ever deleted.
- **It gets better as you use it, and adapts to how you work.** Your own style lives in
  `rules.local.md`. When you give the same correction twice, the weekly review proposes one new rule
  from it. A method you explain twice gets saved to `workflows/`.
- **Fewer rules over time.** As models get smarter, they need less hand-holding, so the core rules
  stay short on purpose. Anything that must hold no matter what is a small script, not a paragraph.

## Quick start

Needs [Claude Code](https://claude.com/claude-code), git and python3. No npm, no accounts, no API keys.

```bash
# 1. Get it
git clone https://github.com/gutowskid777/northstar-os && cd northstar-os

# 2. Install the guards (a few seconds)
bash brain/tools/install.sh

# 3. Start Claude Code, then type /setup
claude
```

`/setup` asks how far you want to go today (about 5 minutes for the core) and interviews you.
The first time, Claude Code asks you to approve this folder's two hooks (`.claude/settings.json`);
both only read your files and print a few lines.

**See it first, with made-up data:** `python3 serve.py --demo`, then open http://127.0.0.1:8000.
Demo mode writes nothing.

The dashboard is HQ, the page I open every morning, with the same code and a made-up student's week
in place of mine: what to do now, the week, school, and a status bar for every job. Tabs for
Oracle (one thing to look into each week) and the assignment tracker.

![HQ, in the demo](docs/img/hq.png)

## Optional packs

The core works alone. Each pack installs in its own step, says what it will read first, and can be
added any time.

| Pack | What it does | Command |
|---|---|---|
| Student | Reads your Canvas and Gradescope once, in your own signed-in Chrome, and files every class: lecture files, homework, readings, every due date on one tracker. Files your Voice Memos lecture recordings and their transcripts under the right class, with short notes, and helps you study for exams | `/school` |
| Connect | Uses the Gmail, Google Calendar and Slack you already linked to Claude: who is waiting on you, your week with clashes, school notices, and an optional voice profile from your sent mail so drafts sound like you | `/connect` |
| Footprint | A knowledge brain of people, projects, decisions and a timeline, built from your own files, Claude chats and, on a Mac, Notes and iMessage. Stays on your machine | `/footprint` |
| Dashboard | HQ, a local page with your day, your week, school and every job's status, plus the tracker. You pick what sits on top | `/dashboard` |

Nothing ever submits, sends, clicks a submit button or types a password. Reading is the only standing
permission. Exactly what each pack reads: [docs/privacy.md](docs/privacy.md).

![The tracker, in the demo](docs/img/tracker.png)

## What's inside

```
CLAUDE.md             The boot map: which files each new chat reads first
brain/
  goals.md            Where you are going, how your work feeds it, this season's top three
  your-move.md        The one thing to do next
  queue.json          The queue: every task, idea and decision
  facts-core.md       Facts about you, so nothing gets invented
  rules.md            How it behaves. rules.local.md is your own style
  tools/              The hook, the guards, the folder check, the run log
packs/                student, connect, footprint
projects/<name>/      Your projects, each with a context.md
dashboard/  serve.py  HQ, the local dashboard (one page, filled from your files on each load)
example/              A made-up user's filled-in brain, to see what good looks like
```

## What enforces it

Rules in a prompt get buried by turn forty, so every rule that matters is backed by a check.

| The rule | What enforces it |
|---|---|
| Stay on your goals | `turn-hook.sh` runs on every message with your goal, this season's #1 and your move |
| Keep the folders clean | `tree-check.py` blocks a stray file or a project without a `context.md` at every commit |
| Keep state small | The commit guard caps live state at 150 lines and the queue at 250 rows |
| Never lose work | Overflow rotates into `brain/history/`; nothing is deleted, retired files move to `_trash/` |
| Never commit a secret | Every staged line is scanned for key-shaped text |
| Keep your brain private | The push guard blocks pushing a filled-in brain to a public repo |
| Run what is due, no cron | Jobs log their runs; at chat start, `due.py` offers what is due in one line |

`install.sh` trips the guard on purpose, so you watch it block a bad commit before you trust it.
More: [how it works](docs/how-it-works.md), [customizing](docs/customizing.md),
[writing a pack](docs/packs.md).

## Honest limits

- The Canvas scan has run for real at one school: six classes, about 300 files and 54 due dates filed
  in under a minute. Gradescope, the Canvas token path and other school sites have only run on
  made-up data. Schools set Canvas up differently, and yours may need a fix.
- Lecture transcripts, Notes and iMessage are macOS only and tested on made-up data.
- The Connect routines run inside your own chat with your real connectors, so they are not covered by
  the automated tests.
- Nothing runs in the background. Jobs run when you open a chat and they are due, or when you ask.

Once you run `/setup`, this folder holds your goals and maybe your classes and messages. Keep it in
your own private repo; `/setup` gives you the commands.

---

MIT. Built by [Dylan Gutowski](https://github.com/gutowskid777).
Issues welcome, especially "this broke on my machine."
