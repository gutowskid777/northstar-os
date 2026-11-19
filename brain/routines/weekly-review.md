# Routine: weekly review
# STATUS: ACTIVE
# Trigger: "run the weekly review", /weekly-review, or the due nudge (config.json weekly_review).
# Writes: brain/queue.json, brain/routines/config.json, dashboard/data/runs.json (through runlog.py).
# Proposes only, never applies: changes to brain/goals.md and brain/rules.md.

The one recurring ritual in the core. Ideas pile up faster than they get resolved, rules drift away
from what actually goes wrong, and a season's ranking goes stale. This is the pass that catches all
three, in about ten minutes, with the user deciding every change that matters.

## Steps

1. **Is it due?** `python3 brain/tools/runlog.py due weekly-review 144` (six days). If it prints
   `not due` and the user did not ask for it, stop. If they asked, run it anyway.
2. **Re-read the goals.** `brain/goals.md`, both layers. If the season's re-cut date has passed, note
   it for step 7.
3. **Rank the queue.** `python3 brain/tools/queue-rank.py`. This is the list every step below works from.
4. **Kill list (propose).** Every open row scoring 2 or less, plus every `decision` row past its
   `expires` date. One line each: the row, and why it is dead (no goal attached, parked goal, stale).
   Ask the user which to kill. Killed rows keep their place in the file with `status: killed`;
   expired decisions get `status: expired`. Nothing is removed.
5. **Promote, stingily.** Parked ideas that now out-rank something in progress may be promoted to
   `task`. If nothing out-ranks the live move, promote nothing. That is the system working.
6. **One rule change at most (propose).** Run `python3 brain/tools/chat-friction.py --days 7`. Look
   for friction that happened twice or more (the same correction, the same repeated ask). Propose at
   most ONE change: to `brain/rules.local.md` (the user's style), to `brain/rules.md` (generic), or
   better, a mechanism (a hook line, a guard check). Quote the evidence by date. If nothing repeats,
   say "no rule change this week". `--judge` asks `claude -p` for a draft when it is installed.
   Before adding a rule, look for one to cut: a line the model follows unprompted is a cut.
7. **Re-rank "This season" (propose).** If the ranking no longer matches what the queue and the week
   show, or the re-cut date passed, propose a new 1 to 3 in one block, with the reason. Never edit
   `goals.md` yourself; the user says yes first.
8. **Rotate on pressure only.** If `queue.json` is at 90% of its 250-row cap, move closed rows dated
   before this month to `brain/history/queue-closed-YYYY-MM.json`, and stage both files in the same
   commit (the guard reads that as a rotation, not a mass erase).
9. **Folder check.** `python3 brain/tools/tree-check.py --all`. Report problems with the fix the tool
   prints; fix the ones the user okays.
10. **Stamp the watermark.** In `brain/routines/config.json` set `weekly_review.last_review` to
    today and `last_run_summary` to one line. Re-read the file first and change only those two keys.
11. **Log the run.** `python3 brain/tools/runlog.py log weekly-review ok "<one line: killed N, promoted
    N, rule proposed or not>" --label "Weekly review" --cadence weekly`
    (use `partial` if the user stopped halfway).

## Report

Five lines at most: killed, promoted, held; the one rule proposal (or none); the re-rank proposal
(or none); folder problems (or clean). Then what waits on the user.

## What this routine must not do

- Apply a re-rank, a goal change or a rule change without the user's yes.
- Promote more than the user can start this week.
- Turn into a recap of the week. It is a pruning pass.
