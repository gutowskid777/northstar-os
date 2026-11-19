---
description: Prune the queue, propose one rule change and a season re-rank, stamp the watermark
argument-hint: (no arguments)
---

# /weekly-review

Execute `brain/routines/weekly-review.md` exactly as written.

The spec is the single source of truth. This command is a pointer, so the routine can be edited in
one place and never drift from the thing that runs it.

The parts most often skipped:

- **Propose, never apply.** The kill list, the one rule change and the "This season" re-rank are
  proposals. The user says yes before any of them lands.
- **Be stingy.** If nothing out-ranks the live move, promote nothing.
- **Finish the bookkeeping.** Stamp `weekly_review.last_review` in `brain/routines/config.json`, then
  `python3 brain/tools/runlog.py log weekly-review ok "<one line>" --label "Weekly review" --cadence weekly`.
