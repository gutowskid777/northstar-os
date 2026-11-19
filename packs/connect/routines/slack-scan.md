# Routine: Slack scan (job id `slack-scan`, daily)
# Pack: connect. Writes `dashboard/data/today/slack.json` (contract C5) through `packs/connect/tools/today.py`.

## Charter (read first; it wins over anything below)
- Job: find the direct messages and mentions where a person is waiting on you, and say who and what in one line.
- Never: posts, replies, reacts, schedules a message, drafts one, joins or leaves a channel, or marks anything read.
  Never copies a message's text anywhere.
- Quiet when: nobody is waiting on you. It saves an empty list and logs one line.
- Reads: direct messages and @-mentions of you, the last 2 days (up to 5 if the last good run was longer ago).

## What counts as "needs you"
- A person asked you something directly (a DM, or a message that @-mentions you by name), and
- you have not answered after it, and nobody else answered it for you, and
- it is a question, a request, a decision or a date, not a "thanks" or an FYI.

## What is NOT "needs you"
- Bots, apps and workflow messages. Channel-wide @here, @channel and @everyone posts, unless they also name you.
- Threads someone else already answered, or where you replied last.
- Reactions, joins, topic changes, file shares with nothing asked.
- Busy channels you are only a member of. This routine does not read channels for news.

## Steps
1. Due check: `python3 brain/tools/runlog.py due slack-scan 20`. If it says `not due` and you did not ask for this
   run, stop here and say nothing.
2. Registry check: `python3 packs/connect/tools/connectors.py on slack`. If it exits 1, log
   `python3 brain/tools/runlog.py log slack-scan skipped "slack not on" --label "Slack scan" --pack connect --cadence daily`,
   say so in one line, and stop.
3. Find the Slack tools in this session: tool names that contain `slack` (a message search, a thread read, a user
   profile read). Search for messages to you and mentions of you in the window. Open each thread to its newest
   message before deciding.
4. One row per thread that needs you: `who` = the person's display name, `line` = what you have to do in one
   sentence of at most 140 characters, `url` = the message link if the tool gives one, `at` = the time of their
   message, `id` = `sl-` plus the channel and message id. At most 15 rows.
5. Save (an empty list is fine):
   ```
   python3 packs/connect/tools/today.py save slack - <<'EOF'
   {"needs_you": [ ...rows... ]}
   EOF
   ```
6. Tell the user only if a row was found, or they asked.
7. Log: `python3 brain/tools/runlog.py log slack-scan ok "<N> need you" --label "Slack scan" --pack connect --cadence daily`.
