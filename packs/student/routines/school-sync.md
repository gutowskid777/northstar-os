# School sync (every day)

Job id `school-sync`, daily. It runs when a chat opens and the job is due, or when the user says
"sync school". It is the first scan again, made short: only new or changed files get a link, and
the tracker only changes where the school sites changed. The user does nothing.

Same rules as the first scan (`school-scan.md`): read only, never type a password, stop on a
login page, links only inside the downloaded file.

## Steps

1. `python3 brain/tools/runlog.py due school-sync 24`. Exit 1 (not due): stop, say nothing,
   unless the user asked for it. Exit 0: go on, and say one line: "Running the school sync."

2. Term check. If today's term code (`python3 -c "import sys; sys.path.insert(0, 'packs/student/tools'); import studentlib; print(studentlib.term_code())"`)
   is not `packs.student.term` in `brain/routines/config.json`, a new term has started. Ask the
   user before anything else: "New term (<code>). Move <old> to school/archive/ and scan the new
   classes?" On yes: move `school/<old>/` to `school/archive/<old>/`, run
   `python3 packs/student/install.py --term <new>`, and run `school-scan.md` instead of this file.

3. No Claude in Chrome in this chat (`tabs_context_mcp` missing or no browser): skip to step 7.

4. Canvas, if `canvas` is in `packs.student.sites`. Open a tab to the user's Canvas address. Login
   page: log `skipped` in step 9 with "Canvas login" and go on. Otherwise paste the output of
   `python3 packs/student/tools/canvas-ingest.py js` into `javascript_tool`, poll
   `window.__northstarScan.state` every 20 seconds until `done`, then run
   `python3 packs/student/tools/canvas-ingest.py ingest`.

5. Gradescope, if it is in the sites. Same as the first scan, step 6.

6. Read the new announcements the ingest printed (and `announcements/announcements.md` for that
   class). Anything that moves a date, a room or a time, or adds a requirement: put the new date
   on the tracker with `tracker.py add` (same title as the existing row, so it matches and moves)
   and mention it in the final line. A lecture slide or an announcement beats the syllabus.

7. No Chrome: use the next rung that is set up. `CANVAS_TOKEN` in `brain/credentials.md`: run
   `canvas-ingest.py token-scan --host <the Canvas address>`. `CANVAS_ICS`: run
   `tracker.py from-ics CANVAS_ICS`. Gmail connector allowed: the "Notice emails" section of
   `school-scan.md`. Nothing set up: log `skipped` with "no Chrome and no fallback set up".

8. Files in `school/<term>/_inbox/`: handle them as in "Dropped syllabus files" in `school-scan.md`.

9. Final line, one sentence: new files, new announcements, moved dates, newly graded, missing
   work, from the ingest printouts. Nothing new: "School sync: nothing new." Then log:
   `python3 brain/tools/runlog.py log school-sync ok "<the same sentence>" --label "School sync" --pack student --cadence daily`.
   Use `partial` when one site was skipped (say which), `failed` when nothing could be read.

## What it never does
Submit, click, upload, mark read, change a setting, type a password, put a score in any file,
or change a tracker row the user starred or set by hand (only that row's date moves).
