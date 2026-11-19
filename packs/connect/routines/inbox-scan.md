# Routine: inbox scan (job id `inbox-scan`, daily)
# Pack: connect. Writes `dashboard/data/today/gmail.json` (contract C5) through `packs/connect/tools/today.py`.

## Charter (read first; it wins over anything below)
- Job: find the few mail threads where you are the blocker, and say who and what in one line each. When the student
  pack is installed, also pass on school notices (grade posted, file added, announcement, due date changed).
- Never: sends, replies, forwards, drafts into the mailbox, archives, labels, stars, marks read, trashes or
  unsubscribes. Never copies a message body anywhere. Never records a score or a grade.
- Quiet when: nothing needs you. It saves an empty list, logs one line and says nothing else, unless you asked.
- Reads: the inbox, the last 3 days (up to 7 if the last good run was longer ago). Nothing older.

## What counts as "needs you"
A thread needs you only when all of these are true:
1. A real person wrote it to you. Not a no-reply address, not a mailing list, not a company or app sending
   notices.
2. They are waiting on you: a question for you, a reply, a decision only you can make, a form only you can send,
   or a date addressed to you.
3. The newest message in the thread is not from you, and it does not close the question. A "thanks, all set", a
   confirmation, a rejection or a "no action needed" means the thread is done.
4. You are in the To line or named in the text.

## What is NOT "needs you" (skip all of these)
- Newsletters, digests, marketing, promotions, "we miss you", product updates.
- Receipts, orders, shipping, invoices that are paid automatically, subscription renewals.
- Automated notices: sign-in alerts, security codes, password resets, app and social notifications, calendar
  invites and their replies (the calendar routine owns events), "your report is ready".
- Threads where you are only in cc, and nobody names you.
- Mailing lists and group announcements (a List-Unsubscribe header, or a list or group address in To).
- Threads where the ball is in the other person's court, or someone else already answered.
- FYIs with nothing asked of you.
- School assignment due dates: the student pack's tracker owns those. They are school notices, below.

## Steps
1. Due check: `python3 brain/tools/runlog.py due inbox-scan 20`. If it says `not due` and you did not ask for this
   run, stop here and say nothing.
2. Registry check: `python3 packs/connect/tools/connectors.py on gmail`. If it exits 1, run
   `python3 brain/tools/runlog.py log inbox-scan skipped "gmail not on" --label "Inbox scan" --pack connect --cadence daily`,
   say "Gmail is not turned on. Run /connect to add it." in one line, and stop.
3. Find the mail tools in this session: tool names that contain `gmail` (for example a thread search and a thread
   read). Search the inbox for the window: `in:inbox newer_than:3d` (use `newer_than:7d` if the last ok run in
   `python3 brain/tools/runlog.py show` is more than 3 days old). If the result looks cut off, page through it or
   split the window by day, so nothing is missed.
4. For every thread that might pass the test above, read it to its newest message before deciding. Use the lists
   above. When unsure, leave it out: a false alarm costs more than a quiet day.
5. For each thread that needs you, write one row: `who` = the person's name as they sign it (or their display
   name), `line` = what you have to do, in one plain sentence of at most 140 characters ("Wants your topic by
   Friday"), `url` = the thread's web link if the tool gives one (else null), `at` = the time of the newest message,
   `id` = `gm-` plus the thread id. Never paste their words in. At most 15 rows, most urgent first.
6. School notices, only if `brain/routines/config.json` has `packs.student`: search `newer_than:3d` for mail from the
   school's learning sites (for example Canvas notification mail, Gradescope, or the school's own LMS). For each
   notice write one `school_news` row: `class` = the course code from the subject (match it to a `code` in
   `dashboard/data/tracker.json` classes when that file exists), `kind` = one of `grade` (a grade or feedback was
   posted; never the score), `file` (a file was added), `announcement`, `due-change` (a due date was set or moved:
   put the new date in the line), `line` = one sentence, `at`, `url`. At most 20 rows. The student pack's routine
   reads this list from `dashboard/data/today/gmail.json`; this routine does not touch the tracker.
7. Save, all in one piece (an empty list is fine):
   ```
   python3 packs/connect/tools/today.py save gmail - <<'EOF'
   {"needs_you": [ ...rows... ], "school_news": [ ...rows, or leave the key out... ]}
   EOF
   ```
   If it says `refused`, fix the piece (it names the bad key or field) and save again. Read its `note:` lines: a
   cut line means you wrote too much.
8. Tell the user, only if a row was found or they asked: "N threads need you:" and the who and line of each. No more.
9. Log: `python3 brain/tools/runlog.py log inbox-scan ok "<N> need you, <M> school notices" --label "Inbox scan" --pack connect --cadence daily`
   (use `partial` if the search was cut off, `failed` if the tools errored).
