---
description: Set up your OS step by step - quick (core only), student (core + school) or full (everything)
argument-hint: (optional) quick | student | full
---

# /setup: the ladder

You are setting up northstar-os for the person in this chat. Read `brain/rules.md` first so you know
what you are configuring. Every message you send them: short, plain words, no jargon without a
few-word explanation the first time (a hook is a script that runs on its own at a set moment; a repo
is the folder git tracks; a connector is an app linked to their Claude account).

## 0. Before anything

1. Is this brain already filled in? It is fresh when `head -3 brain/goals.md` says `PLACEHOLDER` and
   `brain/queue.json` has no rows, or only rows whose id starts with `example-`. If it is filled in,
   say so and offer: fill in only what is still a placeholder, add a rung they skipped (the list in
   step 5), redo the core (copy their current core files to `_trash/setup/<date>-old-brain/` first,
   then rewrite them in place), or stop. Never silently
   overwrite a filled-in brain. Wait for the answer.
2. Is the guard installed? `grep -qs brain-guard.sh "$(git rev-parse --git-path hooks)/pre-commit"`
   exits 0 when it is. If not, run
   `bash brain/tools/install.sh` now and show the user its last lines: it trips the guard on
   purpose, so they watch it block a bad commit. If it says python3 is missing, stop and give its fix.

## 1. Say what this is, then let them pick (one message)

Say, in about these words:

"This is your personal AI OS. It keeps your goals, your queue of tasks and your working style in plain
files, and checks every message against your goals so a side quest gets named before it eats the day.
Packs add school, your mail and calendar, and a knowledge brain, each in its own step.

How far do you want to go today? You can add the rest any time."

Then ask (AskUserQuestion), unless the argument already picked one:
- Quick, about 5 minutes: the core only. Goals, working style, your first tasks, your next move.
- Student, about 20 minutes: the core, then your classes filed from your school sites.
- Full, 30 to 45 minutes: everything, one step at a time, each one skippable.

Remember which rungs they skip or never reach: step 5 lists them at the end.

## 2. The core (every rung)

How to run it: a conversation, not a form. Two or three questions at a time, react to what they say.
- One follow-up when an answer is vague. "Do better in school" is a mood; ask what would have to be
  true in a few months for them to say it worked. One follow-up, not an interrogation.
- Do not over-ask. If you can infer something reasonable, infer it and say what you assumed.
- Re-read each file right before you write it. Keep every heading and marker named below exactly.
- In every file you fill, change the header line `# STATUS: PLACEHOLDER ...` to `# STATUS: ACTIVE`.
  The tools and the push guard read that word.

### 2a. About them: `brain/facts-core.md`
Name, what they do (school and year, job, or both), where they are (time zone), what they are working
on. One atomic fact per line under the existing headings; replace each `_Not set yet._`. Say once:
"No passwords or keys here. If you ever need one stored, it goes in `brain/credentials.md`, which
never leaves this computer." Keep it under the 50-line cap.

### 2b. Goals in two layers: `brain/goals.md`
Explain in one line first: "Two layers. Where you are going, which rarely changes, and this season's
top three, which you re-cut at a date you pick. The drift check reads both."

1. Long-term goal, in their own words: "Where are you trying to get to in the next year or two?"
   Push for something they could tell had happened. Write their words under `## Where I'm going`.
2. The chain: "What kinds of work feed that, and how do they feed each other?" Let them answer first.
   Only if they are stuck, offer one example shape: for many students it is projects, which become a
   portfolio, which helps the resume, which gets the internship. Never put the words in their mouth.
   Write it under `## How it feeds itself` as one line per link ("A feeds B"). This is what lets the
   drift check see that a side project feeding the portfolio is on-goal.
3. This season's top 3, ranked: "The three things that matter most right now, in order, and how you
   would know each one moved." If they give more or fewer than three, push back once: "A list of six
   is not a ranking, and every tie downstream breaks on this order. Which three?" Then take what they
   give. Ask when they want to re-cut it (default: the end of their term or about 8 weeks out).
   Write the heading exactly as `## This season (re-cut by YYYY-MM-DD)` and the rows as `1. `,
   `2. `, `3. `.
4. Anything they keep alive but do not push (`## Maintain only`) and anything deliberately not now
   (`## Parked`). Say why parked matters: written down, it stops leaking back in as a quick win.

Keep the five headings exactly as written and the "How this file is used" footer. Delete only the
`Not set yet` lines you replaced, and leave the comments.

### 2c. Drift mode: `brain/routines/config.json` `drift.mode`
Ask in plain words: "When you drift off your goals, how should I tell you? A one-line heads-up once a
chat, then I do what you pick (the default), or a hard stop that waits until you type override?"
Write `flag` or `gate` to `drift.mode` (re-read the file, change only that key).

### 2d. Working style: `brain/rules.local.md`
Ask it properly, it matters more than it sounds:
- How do you want replies? Length, tone, how blunt.
- Where should I just act, and where must I stop and ask?
- Anything you have corrected an AI on more than once? (This tends to give the best line in setup.)
- Any house style for writing under your name?
Put their three or four most important reply rules, as `- ` lines, between
`<!-- reply-contract:start -->` and `<!-- reply-contract:end -->`, replacing `Not set yet.`. Those
lines ride on every message, so keep them under about 400 characters. The rest goes under
`## Autonomy`, `## Writing and design` and `## Things I've had to say more than once`.

### 2e. Projects and the first queue rows
1. "What are you working on right now? Projects, classes aside." For each: a name, a short code
   (2 to 5 letters), one line of status, and the next concrete action. For each project make
   `projects/<slug>/context.md` (the folder law needs it) with this shape:
   ```
   # <Name>: context
   # STATUS: ACTIVE · Created: <today>
   **What:** <one line>
   **Next:** <the next action>
   ```
   Then replace `dashboard/data/projects.json` (the dashboard's projects tile) with their projects,
   same field shape as the rows already there (`id`, `code`, `name`, `status` active|queue|paused|done,
   `phase`, `priority`, `stack`, `collaborators`, `next_actions`, `notes`, `last_updated`). No projects
   yet is fine: write `[]` and make no folders.
2. "What is on your plate right now? Dump it, unsorted." Classify every item and show the list in one
   compact block before writing: something to do is `task`/`todo`; a someday impulse is
   `idea`/`parked` (always parked); a call only they can make is `decision`/`open`; a dated thing gets
   `due: YYYY-MM-DD`.
3. Write `brain/queue.json`: remove every `example-` row, keep `_meta` but delete `_meta.seed`, set
   `_meta.updated` to today. Each row: a short slug `id`, `code` as `<PROJECTCODE>-N` (or `GEN-N`),
   `type`, `status`, `project_id`, `text`, `created` today, their own words in `verbatim` where they
   said something worth keeping, `goal` when the row serves one (`season:1`, `season:2`, `season:3`,
   `long-term` or `chain`: you know which goal a row serves, the ranking tool can only match words),
   and `starred: true` only on the two or three they call most important. Set `_meta.count` to the real row count: the guard blocks the commit when it is wrong.

### 2f. The move: `brain/your-move.md` and `brain/brain-state.md`
Run `python3 brain/tools/queue-rank.py --top 5`. Pick the single best next action (usually the top row,
unless a due date says otherwise) and say why in one line. Write `brain/your-move.md` keeping its
shape: line `1. <the move>`, `Why now:`, `Next:` with two or three more, and `Drift flag:` (what they
are most at risk of over-investing in, or "none"). Then fill `brain/brain-state.md`: the YOUR MOVE
block (the same move), the project snapshot table, one Timeline line ("<today> set up the OS"). Keep
it short; the cap is 150 lines.

### 2g. Check your own work, then commit
1. Stamp `weekly_review.last_review` in `brain/routines/config.json` to today, so the first review
   lands in a week, not now.
2. Run each and fix anything wrong before going on:
   - `python3 -c "import json; q=json.load(open('brain/queue.json')); assert q['_meta']['count']==len(q['items'])"`
   - `echo '{"prompt":""}' | bash brain/tools/turn-hook.sh` must print their long-term goal, the
     season's #1 and the move. If it still says "Goals are not set yet", a heading is wrong.
   - `python3 brain/tools/queue-rank.py --top 3` should attach their top rows to a goal.
   - `python3 brain/tools/tree-check.py --all` must be clean.
   - `python3 brain/tools/due.py` should say "Nothing is due."
3. Show them the guard. If install.sh ran in step 0, they already saw it trip. If it ran before this
   chat, point at it in one line ("the guard you saw block a bad commit in the terminal now checks
   every commit here").
4. Commit, naming every file you wrote (never `git add -A`, never `git commit -am`):
   `git add brain/facts-core.md brain/goals.md brain/rules.local.md brain/routines/config.json brain/queue.json brain/your-move.md brain/brain-state.md dashboard/data/projects.json projects/<each>/context.md`
   then `git commit -m "My brain: goals, style, first queue"`. If the guard blocks it, fix the cause
   and tell them in one line what it caught. That is the system working.
   Then `git status --short`. install.sh moves the dates in the dashboard's sample files to today on
   its first run, so a sample file such as `dashboard/data/life-data.json` may show as changed:
   commit any changed file under `dashboard/data/` by name too. Anything else changed that you did not
   write, leave alone.

### 2h. Tell them where this lives now (do not skip)
Say plainly: "This folder is yours now. It holds your goals and tasks, and later maybe your school
files and messages, so it belongs in your own private repo on GitHub, not the public project you
copied. A pre-push guard (`brain/tools/push-guard.sh`) blocks pushing a filled-in brain back to the
public project." Then give the commands for them to run themselves, if they want a backup on GitHub
and have the GitHub CLI (`gh`):
```
git remote rename origin upstream
gh repo create my-brain --private --source . --remote origin
```
Then `git push -u origin HEAD` whenever they choose. Without `gh`: make an empty private repo on
github.com, then `git remote rename origin upstream` and `git remote add origin <its url>`. Keeping
`upstream` means they can still pull updates to the generic files later. Never push for them, and
never run these yourself unless they ask in this chat.

Quick rung: go to step 5.

## 3. The student pack (Student and Full)

Full rung: first ask "Are you a student?" No: skip this step silently (it is not a skip to list).

Before asking for anything, say: "Next is school. I read the class sites you already use, in your own
signed-in Chrome, and file every class: files, announcements, an overview, every due date on one
tracker. It only reads, it never submits. About 15 minutes. Say skip to leave it for later."

Yes: follow `.claude/commands/school.md` from its step 2 (you already said what it is). It hands back
here at its last step. Skip: note it for step 5. Student rung: go on to step 4b, then step 5.

## 4. The rest (Full only), one step at a time

For each step: say what it is, what it reads and roughly how long, then ask. One word ("skip") skips
it. Never chain two without asking.

1. Connectors. "Next, your mail, calendar and Slack, if you linked them to Claude. I would read your
   inbox for the few threads where someone is waiting on you, show your week with clashes, and pass on
   school notices. Nothing is ever sent without your yes. About 5 minutes." Yes: follow
   `.claude/commands/connect.md`.
2. The knowledge brain. "Next, a second brain built from your own footprint: people, projects,
   decisions, a timeline, from your files, your Claude chats, and on a Mac, Notes and iMessage. It
   stays on this computer and in your private repo, and each source shows a size estimate before you
   turn it on. The first batch takes about 15 minutes and uses your Claude plan, and a big footprint
   keeps building over later sessions." Yes: follow `.claude/commands/footprint.md`.
3. Your dashboard. "Last, your HQ page: what to do now, your week, school and your jobs' status on
   one local page, with a Tracker tab. You pick what sits on top. About 2 minutes." Yes: if `.claude/commands/dashboard.md` exists,
   follow it; if it does not, say the dashboard interview is not in this copy yet and that
   `python3 serve.py` shows the default page.

## 4b. Commit what the packs wrote (Student and Full)

Run `python3 brain/tools/tree-check.py --all` (must be clean), then commit by name only the pack
paths that exist and changed: `brain/routines/config.json`, `brain/tree.json`, `school/`,
`dashboard/data/tracker.json`, `dashboard/data/runs.json`, `brain/connectors.md`, `brain/docs/voice.md`,
`brain/knowledge/`, `dashboard/data/state/`. Raw text and the Today pieces are gitignored on
purpose (`_raw/`, `brain/knowledge/_build/`, `dashboard/data/today/`): never force-add them.

## 5. Close

Print, short:
- What was set up, one line per rung, and every file you wrote, one line each.
- Their move, from `brain/your-move.md` line `1. `.
- Every rung they skipped or did not reach, with its one command:
  `/school` (the student pack), `/connect` (mail, calendar, Slack), `/footprint` (the knowledge
  brain), `/dashboard` (your page). Leave out any that were done, and leave out `/school` if they
  said they are not a student.
- Two habits: say "what's my day" in any new chat for the move and a short list; `python3 serve.py`
  in a terminal opens the dashboard at http://127.0.0.1:8000.

Last line, once, and only if every step above succeeded:

> If this turns out to be useful, starring the repo is the only thing I'd ask:
> https://github.com/gutowskid777/northstar-os

Say it once and never again in later chats. If any step failed, leave it out.

Then stop. Do not start on their first task in the same turn.
