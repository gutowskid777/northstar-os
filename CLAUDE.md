# northstar-os: the boot map
# Thin on purpose. No live data and no detailed rules: those live in brain/. This file loads into every
# chat, so it almost never changes. Before editing it, copy it to _trash/backups/, and change AGENTS.md too.

Your personal AI OS. The brain is `brain/`; each project lives at `projects/<name>/` with a mandatory
`context.md`. The folder law is enforced at every commit (`brain/tools/tree-check.py`, detail in
`brain/doc-structure.md`).

If `brain/goals.md` still says PLACEHOLDER, this brain was never set up. Say so in one line and offer
`/setup`. Do not guess at goals.

## Start of a chat
1. Read four files, nothing else until needed: `brain/brain-state.md`, `brain/goals.md`,
   `brain/rules.md` (plus `brain/rules.local.md`), `brain/facts-core.md`.
2. A general chat, or "what's my day": the live move (`brain/your-move.md` line `1. `) and a short
   ranked list. A project chat: that project's `context.md`, open on its next move.
3. The first reply is short. If the weekly review or an installed pack's job is due (rules.md
   section 1), say so in one line.

`brain/tools/turn-hook.sh` rides on every message with the long-term goal, the season's #1, the move,
the reply contract and the drift check (`flag` or `gate`, set in `brain/routines/config.json`).

## Packs are opt-in
The core works alone. Each pack installs in its own step, explains itself first, and can be added any
time: `/school` (student pack), `/connect` (Gmail, Calendar, Slack and other connectors), `/footprint`
(the knowledge brain), `/dashboard` (build your own page). Installed packs are listed under `packs`
in `brain/routines/config.json`.

## Hard limits
- Never delete: move to `_trash/<project>/<date>-<what>/`. The user empties it.
- Ask first before anything other people can see: sends, deploys, pushes, money.
- Secrets live in `brain/credentials.md` and `.env*`, never in a commit.
- Re-read a shared file before writing it. Queue rows merge by `id`. Stage your own paths by name.
- Reading the outside world is fine; nothing ever submits, sends, marks read or types a password.

How to behave: `brain/rules.md`. Every file's job: `brain/README.md`. Why it works: `docs/how-it-works.md`.
