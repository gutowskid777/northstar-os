---
description: Run every job that is due now (or one job by id), then say what ran in a few lines
argument-hint: (optional) one job id, such as school-sync or inbox-scan
---

# /sync: run what is due

There is no cron in this system. Jobs run when a chat opens and they are due, or when the user asks.
This command is the asking.

## With no argument: everything that is due

1. Run `python3 brain/tools/due.py`. It lists each due job with its pack and its routine file (the
   weekly review and every installed pack's jobs; manual jobs are never listed). "Nothing is due."
   means say exactly that in one line and stop.
2. Run the jobs in the order listed, one at a time. For each one, open its routine file and follow its
   steps exactly as written. The weekly review's routine is `brain/routines/weekly-review.md`.
3. A job that cannot run in this chat gets one plain line and is skipped. For example:
   - its connector is not in this chat: "Skipped the inbox scan: Gmail is not connected in this chat."
   - Claude in Chrome is not available: "Skipped the Chrome part of the school sync: no browser
     connected." (The school sync routine has its own fallback steps; follow them first.)
   - not a Mac, for a Mac-only source: "Skipped iMessage: it needs a Mac."
   Log each skip the way the routine's last step logs, with status `skipped` and that one line as the
   note, for example
   `python3 brain/tools/runlog.py log inbox-scan skipped "gmail not in this chat" --label "Inbox scan" --pack connect --cadence daily`.
   Most routines already do this in their own first steps. Do not log twice.
4. The weekly review asks the user for yes or no on its proposals. Wait for those answers; do not
   skip ahead to the next job until it is done.

## With one job id

`/sync school-sync` runs just that job: find it in the `jobs` list of `packs/*/pack.json` (or
`weekly-review`, which is `brain/routines/weekly-review.md`) and follow its routine, even when it is
not due and even when its cadence is manual. The user asked for it, so a routine's "not due and
nobody asked: stop" first step does not apply. An id that is not there: say so and list the ids that
are, from `python3 brain/tools/due.py --json` and the pack files.

## End with a short summary

Three to six lines, no more:
- one line per job: ran, skipped (and why), or failed (and the one fix);
- anything that now waits on the user, as the last line.

`python3 brain/tools/runlog.py show` prints the table if they want to see every job's last run.
Then stop. Do not start on the queue in the same turn.
