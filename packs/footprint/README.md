# Footprint pack: the knowledge brain

A second brain built from your own digital footprint. It knows the people in your life, your projects, the
decisions you made, facts about you, and what happened when, so a chat can brief you before a call or remember why
you dropped an idea last spring. It lives in `brain/knowledge/` and is depth, not boot: the core files stay short.

Start it with `/footprint` in a chat. It explains itself, shows a privacy section, and turns sources on one at a
time, each with a size estimate first.

## The law of the tree
- A chat loads `brain/knowledge/INDEX.md` (80 lines at most) and opens only the one file it needs.
- Every line ends with its source and date, like `[imessage sam-rivera 2026-03-02]`. No source, no line.
- One fact per line, plain English. Nothing in the tree is a task.
- Raw dumps (`_raw/`) and build files (`_build/`) are private: `brain/knowledge/.gitignore` keeps them out of commits.
- Text you write between `<!-- keep -->` and `<!-- /keep -->` is never changed by a rebuild.

## Sources, cheapest and safest first
| Tier | Source | What it reads | Where |
|---|---|---|---|
| 1 | written | the brain's own files and your project `context.md` files | any computer |
| 2 | chats | this project's Claude Code chats: what you typed and the final reply per turn | any computer |
| 3 | notes | Apple Notes, read only, locked notes skipped | Mac |
| 4 | imessage | one-to-one texts, top 40 people, last 12 months, read only; group chats off | Mac, needs Full Disk Access |
| 5 | connectors | mail, calendar and Slack, through a routine in a chat | needs the connect pack |

## Privacy
- Everything stays on this computer and in your own private repo. Raw dumps are never committed.
- Text is sent to Claude for extraction through your own subscription (the `claude` command), and nowhere else.
  No API key is used or asked for.
- Other people's messages are in here. Never make this repo public.
- `privacy.py` holds back, before anything is written into the tree: passwords, tokens, card and ID numbers (cut out
  as [redacted]; they are also cut before text is sent to the model); explicit sexual content and anything about a
  minor (always); and the topics you chose. "romance" ships ON by default (dating, crushes, exes, who likes whom).
  Ready-made topics: romance, health, money, religion, politics, or any word you add. Doubtful lines are held back
  too, unless you turn on the optional model check (`settings.py set privacy_model_check true`).

## Budget
Extraction runs through `claude -p` on your plan's usage. Every run stops at 25 model calls (change it with
`settings.py set max_calls N`) and says how much is left, so a big footprint builds over several sessions instead
of eating a week of usage at once. Each source's `--estimate` shows the size and a rough call count first.

## Tools (all Python 3 standard library)
| Command | What it does |
|---|---|
| `python3 packs/footprint/install.py [--check, --remove]` | creates `brain/knowledge/`, registers it, records settings |
| `python3 packs/footprint/tools/settings.py show / on <src> / off <src> / leave-out add <topic> / set <key> <value>` | settings |
| `python3 packs/footprint/tools/dump_written.py [--estimate]` | tier 1 |
| `python3 packs/footprint/tools/dump_chats.py [--estimate]` | tier 2 |
| `python3 packs/footprint/tools/dump_notes.py [--estimate]` | tier 3, Mac |
| `python3 packs/footprint/tools/dump_imessage.py [--estimate] [--pick] [--top 40] [--since 12] [--groups]` | tier 4, Mac |
| `python3 packs/footprint/tools/dump_connectors.py since <id> / add <id> <file or ->` | tier 5, called by the routine |
| `python3 packs/footprint/tools/extract.py <source or all> [--max-calls 25] [--dry-run]` | facts from the dumps |
| `python3 packs/footprint/tools/merge.py [--people-min 1]` | rebuilds the tree, free, idempotent |
| `python3 packs/footprint/tools/index.py` | writes `INDEX.md` within 80 lines |
| `python3 packs/footprint/tools/refresh.py [--max-calls N] [--force] [--only <source>]` | the weekly pass, job `footprint-refresh` |
| `python3 packs/footprint/tools/selftest.py` | PASS or FAIL per health check |
| `python3 packs/footprint/tools/privacy.py check "<line>" / topics` | what would happen to a line |
| `python3 packs/footprint/tools/llm.py check / ask "<prompt>" [--json] [--dry-run]` | the `claude -p` wrapper |

Jobs: `footprint-refresh` (weekly, due after 168 hours, `routines/footprint-refresh.md`) and `footprint-connectors`
(manual, monthly, `routines/footprint-connectors.md`). The first build is `routines/footprint-build.md`.

## Tests
`bash packs/footprint/fixtures/run-tests.sh` runs the whole pipeline offline on an invented footprint (a chat
transcript, three notes and a locked one, a tiny fake Messages database, canned model answers) in a scratch copy of
the repo, with `NORTHSTAR_FAKE_LLM` so no model is called. PASS or FAIL per step.

## Tested only on fixtures
The Notes export (osascript) and the real Messages database across macOS versions have not been run by these
tests; the dump tools read them with care (read only, the newer text format decoded best effort) but check yours
with `--estimate` first. The connector routine runs only in a chat.
