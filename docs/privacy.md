# Privacy: what each part reads, and what leaves your computer
# STATUS: CANONICAL

The short version. Everything lives in this folder on your computer. The only thing that leaves it is
text sent to Claude through your own Claude account, the same way anything you type in Claude Code
does. This project has no server, no analytics and no account of its own.

## What leaves your computer

- **Text sent to Claude.** When Claude reads a file, a web page or an email for you, that text goes to
  Claude as part of the chat, through your own Claude account. The footprint pack's extraction does
  the same through the `claude` command (`claude -p`), on your own subscription. No API key is used.
- **The sites you already use.** The school scan reads your school's pages in your own Chrome. With a
  Canvas token or a calendar feed, the tools call your school's Canvas directly. Nothing is sent back
  to the school except those reads.
- **One check with GitHub.** If you have the GitHub CLI (`gh`), the pre-push guard asks GitHub whether
  the repo you are pushing to is public. That sends the repo address, nothing else.
- **Your own pushes.** Nothing is pushed unless you push. Setup never pushes for you.

That is the whole list. The dashboard (`serve.py`) listens on `127.0.0.1` only, so nothing else on
your network can reach it.

## What each part reads

| Part | Reads | Writes |
|---|---|---|
| Core | the files in this folder | `brain/`, `projects/`, `dashboard/data/` |
| Turn hook (every message) | `brain/goals.md`, `brain/your-move.md`, `brain/rules.local.md`, `brain/routines/config.json` | nothing, it only prints a few lines into the chat |
| Due check (chat start) | `brain/routines/config.json`, `packs/*/pack.json`, `dashboard/data/runs.json`, `brain/connectors.md` | nothing |
| `chat-friction.py` | your own Claude Code chat logs for this folder, in `~/.claude/projects/` | nothing, unless you pass `--out` |
| Student pack | the school sites you name, in your signed-in Chrome; your Voice Memos recordings, on a Mac, when you ask | `school/`, `dashboard/data/tracker.json`, `dashboard/data/today/school.json` |
| Connect pack | Gmail: inbox, last 3 to 7 days, plus your own sent mail for the voice profile (once, then monthly, if you say yes). Calendar: the next 7 days. Slack: DMs and mentions of you, last 2 days | `brain/connectors.md`, `dashboard/data/today/*.json`, `brain/docs/voice.md` |
| Footprint pack | only the sources you turn on: this folder's files, your Claude Code chats, Apple Notes, iMessage (one-to-one, top 40 people, 12 months), connectors | `brain/knowledge/` |

Every read is read only. Nothing in this project submits, sends, replies, marks read, deletes or
types a password. Connectors carry one standing permission, reading, and any send needs your yes in
that chat (`brain/connectors.md` says so on every row).

The school scan keeps no grades or scores. Notes and iMessage are opt-in, Mac only, and each shows a
size estimate before anything is read. iMessage needs Full Disk Access, which macOS asks you to grant
yourself.

## What is kept out of git

`.gitignore` keeps these on your computer only, never in a commit:
- `brain/credentials.md`, `.env` files and key files. The pre-commit guard also blocks
  `credentials.md` and any staged line that looks like an API key.
- every `_raw/` folder, and `brain/knowledge/_build/`: the raw dumps of your chats, notes and
  messages, and the lines the privacy filter held back.
- `dashboard/data/today/`: the needs-you lines, your week, and school news.
- `_trash/`, and backup and temp files.

Tracked in your repo, because they are your own working files: your goals, queue and facts, your
projects, `school/` (class files, announcements, overviews and lecture transcripts and notes), the
tracker, the run log, the voice profile and the knowledge tree. That is why the repo must be private.

## The knowledge brain's filter

Before a line is written into `brain/knowledge/`, `packs/footprint/tools/privacy.py` holds it back if
it is a password, code, card or ID number (these are also cut before text is sent to Claude),
explicit sexual content, or about a minor. Romance is held back by default too. You can add topics
(health, money, religion, politics, any word) with
`python3 packs/footprint/tools/settings.py leave-out add "<topic>"`. Check what would happen to a
line with `python3 packs/footprint/tools/privacy.py check "<line>"`.

## The pre-push guard

`brain/tools/push-guard.sh`, installed by `install.sh` as a git pre-push hook (a script git runs
before every push). Once your brain is filled in, it blocks a push when the remote is the public
northstar-os project itself, or when `gh` says the remote is public. Anything else goes through, with
a reminder line when school files or the knowledge brain are in it. A brain that was never set up
holds nothing private, so the guard stays out of the way.

To keep a copy on GitHub, make your own private repo. From this folder, with `gh`:
```
git remote rename origin upstream
gh repo create my-brain --private --source . --remote origin
git push -u origin HEAD
```
Meant to publish a brain on purpose (a demo, a template)? `NORTHSTAR_ALLOW_PUBLIC=1 git push`.

## Making a fork public

If you ever make a copy public, blank `brain/facts-core.md` and every real name first, leave out
`school/` and `brain/knowledge/`, and read `git log -p` before you push. The guards only check commits
made after you installed them, and git history keeps everything.
