# brain/

This is the whole system. Everything else in the repo either reads these files or protects them.

| File | What it is |
|---|---|
| `brain-state.md` | Live state and the YOUR MOVE block. Capped at 150 lines; overflow rotates to `history/`. |
| `goals.md` | Two layers: where you are going (and how the work feeds it), and this season's 1 to 3. |
| `your-move.md` | The one thing to do next. Line `1. ` is the live move the hook and dashboard read. |
| `rules.md` | How the brain behaves. Generic, safe to update from upstream. |
| `rules.local.md` | Your working style and reply contract. Yours, never overwritten. |
| `facts-core.md` | Atomic facts, so nothing about you gets invented. Capped at 50 lines. |
| `queue.json` | THE queue. Every task, idea and open decision. Capped at 250 rows. |
| `connectors.md` | Which connectors (Gmail, Calendar, Slack...) may be read and for what. Written by `/connect`. |
| `tree.json` | The folder law as data. Change it with `tools/tree-check.py`, not by hand. |
| `doc-structure.md` | The folder law and doc rules in detail. |
| `credentials.md` | Gitignored, never committed. Created by you, if you want it. |
| `docs/` | Standing docs not read every chat (self-improve, focus mode, your own). |
| `history/` | Rotated state, closed queue rows, dated decisions. Nothing is ever deleted. |
| `routines/` | The recurring jobs (weekly review, retire, your move), plus `config.json`. |
| `tools/` | The scripts that make the rules real. |
| `workflows/` | Your own methods, one file each, saved the second time you explain one. |
| `knowledge/` | Only with the footprint pack: people, projects, decisions from your own files. |

## The tools

| Tool | What it does |
|---|---|
| `tools/turn-hook.sh` | Rides on every message: the long-term goal, the season's #1, the move, the reply contract, the drift check. |
| `tools/brain-guard.sh` | The pre-commit guard: caps, queue schema, mass-erase, secrets, big files, the folder law. |
| `tools/tree-check.py` | The folder law. `--all` checks the working tree; `add-root` and `allow-brain` register new folders. |
| `tools/runlog.py` | The run log every recurring job writes (`log`, `due`, `show`). |
| `tools/due.py` | What is due right now: the weekly review and every installed pack's jobs. Runs at the start of each chat. |
| `tools/push-guard.sh` | The pre-push guard: a filled-in brain never goes to a public repo. |
| `tools/queue-rank.py` | Scores open queue rows 0 to 10 against the goals. No model call. |
| `tools/chat-friction.py` | Your own corrections from recent chats, so rule changes come from evidence. |
| `tools/install.sh` | Run once after cloning: installs the guard and trips it on purpose. |

## The four files that load at the start of a chat

`brain-state.md`, `goals.md`, `rules.md` (with `rules.local.md`), `facts-core.md`. Everything else is
pulled on demand. The caps are not tidiness: a brain that grows without limit spends its whole
context budget booting up. Rotation is how it stays fast at month twelve.

## The one rule worth internalizing

Every ask becomes a row in `queue.json` immediately. If it is not a row, it did not happen.
