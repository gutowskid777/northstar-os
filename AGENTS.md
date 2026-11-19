# northstar-os: the boot map for non-Claude agents
# The same contract as CLAUDE.md, for Codex, Cursor and anything else that reads AGENTS.md.
# If you change one, change both. A drifted copy teaches two systems two different rules.

Your personal AI OS. The brain is `brain/`; each project lives at `projects/<name>/` with a mandatory
`context.md`. The folder law is enforced at every commit (`brain/tools/tree-check.py`, detail in
`brain/doc-structure.md`).

If `brain/goals.md` still says PLACEHOLDER, this brain was never set up. Say so in one line and point
the user at `/setup` in Claude Code. Do not guess at goals.

## Start of a chat
1. Read four files, nothing else until needed: `brain/brain-state.md`, `brain/goals.md`,
   `brain/rules.md` (plus `brain/rules.local.md`), `brain/facts-core.md`.
2. A general chat: the live move (`brain/your-move.md` line `1. `) and a short ranked list. A project
   chat: that project's `context.md`, open on its next move.
3. The first reply is short.

## The drift check (Claude Code runs it per message; you run it yourself)
`brain/goals.md` has two layers: the long-term goal with its chain, and this season's 1 to 3.
On-goal = serves the long-term goal directly, or through the chain, or a this-season priority, or a
dated real-world obligation. Drift = none of those. `drift.mode` in `brain/routines/config.json`:
`flag` (one line, judged, then the user's pick, once per chat) or `gate` (a SHIP / UPKEEP / RABBIT
line before any work; RABBIT waits for "override"). You can print the same reminder Claude Code gets:
`echo '{"prompt":""}' | bash brain/tools/turn-hook.sh`.

## Packs are opt-in
The core works alone. The student, connect and footprint packs live in `packs/<name>/` and install
with their own command in Claude Code (`/school`, `/connect`, `/footprint`; `/dashboard` for the page).
Installed packs are listed under `packs` in `brain/routines/config.json`.

## Hard limits
- Every ask becomes a row in `brain/queue.json`. Re-read it and merge by `id`; never write it whole
  from memory. `_meta.count` must equal the row count.
- Never delete: move to `_trash/<project>/<date>-<what>/`.
- Ask first before anything other people can see: sends, deploys, pushes, money.
- Secrets live in `brain/credentials.md` and `.env*`, never in a commit.
- Stage your own paths by name, never `git commit -am`. Parallel chats share one working tree.
- The user asked a question: answer it and stop.

How to behave: `brain/rules.md`. Every file's job: `brain/README.md`. Why it works: `docs/how-it-works.md`.
