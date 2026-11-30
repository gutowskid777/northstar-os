# How it works
# STATUS: CANONICAL

Ten mechanisms. Each is listed with the failure it prevents, because a rule without its failure is
just an opinion. The thesis behind all of them is the last section: prose relapses, checks hold.

---

## 1. The boot map is thin on purpose

`CLAUDE.md` (and `AGENTS.md`, the same contract for other agents) holds no live data. Its job is to
name the four files to read at the start of a chat.

**The failure it prevents:** a boot file that holds live facts has to be edited constantly, and it
loads into every chat, so one bad edit poisons every future chat at once. Instructions that never
change live apart from facts that change daily. That is why editing `CLAUDE.md` is the one operation
with a mandatory backup step.

## 2. The core is four capped files

`brain-state.md` (live state), `goals.md` (the ranking), `rules.md` plus `rules.local.md` (how it
behaves), `facts-core.md` (facts, so nothing about you gets invented).

**The failure it prevents:** a brain that grows without limit spends its context budget booting up.
State is capped at 150 lines and 12 KB, facts at 50 lines, where adding one means cutting one. The
cap is the feature: it forces the list to stay the things that matter.

## 3. One queue, and every ask becomes a row

`brain/queue.json` is `{_meta, items[]}`. Types: `task`, `bug`, `idea`, `decision`, `reference`.

**The failure it prevents:** things people say they will track, then do not. "Noted" without a row
means not noted. Ideas park by default and graduate only at the weekly review, so an impulse does
not turn into a commitment. `id` is the only safe key: `code` (`PREFIX-N`) is a display label that
can be reissued. `queue-rank.py` scores open rows 0 to 10 against your goals with a fixed rubric
written at the top of the file, so anyone can see why a row ranks where it does. No model call.

## 4. Caps plus rotation, never deletion

State overflows to `brain/history/decisions-YYYY-MM.md`. Closed queue rows rotate to
`brain/history/queue-closed-YYYY-MM.json` at 90% of the cap, not on a schedule. Retired files move to
`_trash/`, which git ignores.

**The failure it prevents:** a tidy-up ritual every session is upkeep, and upkeep is what this system
exists to avoid. Rotating under pressure means most chats touch nothing. And the reasoning behind a
decision six weeks ago is exactly what you want when the question comes back, so overflow moves out
of the boot path but stays on disk.

## 5. Two goal layers, and a hook on every message

`brain/goals.md` has two layers. `## Where I'm going` is the long-term goal in your words, and
`## How it feeds itself` is the chain: which kinds of work feed it and each other. `## This season
(re-cut by YYYY-MM-DD)` is the ranked top three. `## Maintain only` and `## Parked` hold the rest.

`brain/tools/turn-hook.sh` is a `UserPromptSubmit` hook: Claude Code runs it every time you send a
message and adds what it prints next to your message. It prints the long-term goal, the season's #1,
your move (line `1. ` of `brain/your-move.md`), your reply contract (the lines between the
`reply-contract` markers in `rules.local.md`) and the drift check.

On-goal means the ask serves the long-term goal directly, or through the chain, or a season
priority, or a dated obligation. Drift means none of those. So a portfolio project is on-goal even
when it is not this season's #1, and a third rewrite of your notes app is not. Two strengths, set by
`drift.mode` in `brain/routines/config.json`:
- `flag` (default): one line, judged, then the assistant does what you pick. Once per chat.
- `gate`: every reply opens with `Gate: SHIP`, `Gate: UPKEEP` or `Gate: RABBIT`. RABBIT files a queue
  row and stops until you type `override`.

It also trips on the phrases people type while talking themselves into a detour ("real quick", "while
I'm here", the list is in `config.json`), tightens replies when you type "tldr", and reminds the
assistant to close the chat once the move it was opened for has shipped.

**The failure it prevents:** a rule read once at chat start is buried by turn forty. The same words,
next to the newest message, hold. The hook never fails a turn: every path exits 0, and it has a
plainer fallback when python3 is missing.

## 6. The pre-commit guard

`brain/tools/brain-guard.sh`, linked into `.git/hooks/pre-commit` by `install.sh` (git does not
clone hooks, which is the one thing install has to do for you). Six checks:

1. `brain/credentials.md` can never be staged, even with `git add -f`.
2. `brain-state.md` over 150 lines or 12 KB is blocked, with the rotation fix in the message.
3. The queue must be valid: every row has `id`, `type` and `status`, ids are unique, `_meta.count`
   equals the real row count, and it stays under 250 rows. A commit that drops more than 10 row ids
   without a rotation file is blocked: that is a stale chat writing over newer work, and it is silent.
4. Any staged line that looks like an API key is blocked.
5. Any file over 5 MB is blocked.
6. The folder law (section 7).

`install.sh` trips the guard on purpose, so you watch it block a bad commit. A guard nobody has seen
fire is a guard nobody trusts. Emergency bypass: `git commit --no-verify`, then fix what it caught.

## 7. The folder law

`brain/tree.json` is the law as data, and `brain/tools/tree-check.py` is the only thing that reads it.
The top of the repo holds only the folders in `roots`. `brain/` holds only a closed list of files plus
named subfolders. Every project is `projects/<name>/` with a `context.md`, and once it has subfolders,
that file lists each one under `## Folders` (`*` matches one name, a trailing `/**` means free inside).

- `python3 brain/tools/tree-check.py --all` checks everything on disk.
- `python3 brain/tools/tree-check.py show` prints the law in plain words.
- `python3 brain/tools/tree-check.py add-root <name>` and `allow-brain <name>` are how a pack
  registers `school/` or `brain/knowledge/`.

The commit check judges only folders that are new in that commit, so old drift never blocks you.

**The failure it prevents:** a layout written down in a document is true the week you write it and
false three months later, once several chats have each invented a place to put a file.

## 8. No cron: a run log and a due check

Every recurring job, in the core or a pack, writes one line to `dashboard/data/runs.json` through
`python3 brain/tools/runlog.py log <job-id> <ok|partial|failed|skipped> "<note>"`. At the start of
each chat a `SessionStart` hook runs `python3 brain/tools/due.py --hook`, which prints the jobs that
are due (the weekly review and every installed pack's jobs) and nothing at all when none are. The
assistant offers them in one line. `/sync` runs them all.

**Why not a scheduler:** a cloud cron sees only what you last pushed, so it forces constant pushing.
A local cron fires while the laptop is shut. The start of a chat is the one moment when the files are
fresh and you are present. HQ's Bots widget draws a 30-day status bar per job from the same log.

## 9. The pre-push privacy guard

`brain/tools/push-guard.sh`, linked into `.git/hooks/pre-push`. Once your brain is filled in, it
blocks a push to the public northstar-os project itself, and to any remote the GitHub CLI (`gh`) says
is public. A brain that was never set up passes, which is how the project itself is developed.

**The failure it prevents:** a clone's `origin` points at the public project. One habitual
`git push` would publish your goals, your classes and other people's messages. Detail:
[privacy.md](privacy.md).

## 10. Rules from evidence

`python3 brain/tools/chat-friction.py` reads your own Claude Code transcripts for this folder (last 7
days by default) and lists the messages where you corrected the assistant, repeated an ask or told it
to stop. The weekly review proposes at most one rule change from that list. You say yes or no.

**The failure it prevents:** rules written from imagination. A rule nobody broke is a guess, and a
line the model would follow unprompted is a cut.

---

## Also worth knowing

**Autonomy by kind of task.** `rules.md` section 4 maps task kinds to defaults: reversible local edits
just happen, anything other people will see waits for a yes, and when you ask a question it answers
and stops.

**Retire.** When the move a chat was opened for has shipped, `brain/routines/retire.md` flips the
queue rows that chat touched, files rows for anything asked but never rowed, writes one dated line to
history and commits the named paths. The assistant does it unprompted, so you never have to.

**Your own methods.** The second time you explain how you like something done, it is saved as one
file in `brain/workflows/` (or `school/workflows/` for study methods) and followed from then on.

**Packs.** Student, connect and footprint each install with their own command, register their
folders through the folder law and log their jobs through the run log. How a pack is built:
[packs.md](packs.md).

## Mechanisms over prose

When the same friction shows up twice, the fix is not another paragraph in `rules.md`. Name the cause
in one line, then put the smallest durable fix in one place, ranked by how well it holds: a hook or
script, then a schema check or cap, then a routine, and only last a rule.

The test: if everyone forgot this rule tomorrow, would it still work? If yes, it is a mechanism. If
no, it is a reminder.
