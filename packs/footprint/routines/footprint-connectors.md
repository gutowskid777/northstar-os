# Routine: footprint from connectors (job id `footprint-connectors`, manual, monthly)
# Pack: footprint. Source tier 5. Reads mail, calendar and Slack history through the connectors and saves it as raw
# dumps for the knowledge brain. Only a chat can call a connector, so this is a routine, not a script.

## Charter (read first; it wins over anything below)
- Job: add what your mail, calendar and Slack say about the people and projects in your life to the knowledge brain.
- Never: sends, replies, drafts, marks read, labels, archives, accepts or declines anything. Never reads a connector
  that is not `on` in `brain/connectors.md`. Never reads automated mail.
- Quiet when: nothing new since the last run. It says so in one line.
- Reads: from the watermark (`dump_connectors.py since <id>`, a year back on the first run) to today. On a first
  run, start with the last 3 months and offer the rest later, so one run stays small.

## Steps
1. Due check: `python3 brain/tools/runlog.py due footprint-connectors 720`. If it says `not due` and the user did not
   ask for this run, stop here.
2. Check the source is on: `python3 packs/footprint/tools/settings.py show` must list `connectors` as on. If not,
   ask once whether to turn it on (`settings.py on connectors`), and stop if the answer is no.
3. For each of `gmail`, `google-calendar` and `slack` (and any other id in `brain/connectors.md` the user wants read):
   `python3 packs/connect/tools/connectors.py on <id>`. Skip the ones that are off.
4. Get the start date: `python3 packs/footprint/tools/dump_connectors.py since <id>`.
5. Read, one month at a time so no tool result is cut off:
   - mail: threads with real people only (skip newsletters, receipts, automated notices and mailing lists, the
     same lists as `packs/connect/routines/inbox-scan.md`). Include sent mail. Per message keep: when, from, to,
     subject, and the text with quoted replies and signatures cut.
   - calendar: events with other people in them. Keep when, the title, and who (names only). No descriptions.
   - Slack: direct messages and threads you took part in. Keep when, from, to (the channel or person), the text.
6. Save each batch (a JSON list), then go on to the next month:
   ```
   python3 packs/footprint/tools/dump_connectors.py add <id> - <<'EOF'
   [{"at": "2026-10-02T14:00:00", "from": "Dana Wells", "to": "me", "subject": "Lease", "text": "..."}]
   EOF
   ```
   Adding the same items twice changes nothing.
7. Show the size before spending usage: `python3 packs/footprint/tools/extract.py connectors --dry-run`, and say
   how many model calls it would take. Ask before going past the cap.
8. Build: `python3 packs/footprint/tools/extract.py connectors`, then `python3 packs/footprint/tools/merge.py`, then
   `python3 packs/footprint/tools/index.py`.
9. Tell the user in two lines: how many items were read, how many new facts landed in the tree.
10. Log: `python3 brain/tools/runlog.py log footprint-connectors ok "<N> items, <F> new facts" --label "Footprint from connectors" --pack footprint --cadence manual`.
