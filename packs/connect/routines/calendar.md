# Routine: the week (job id `calendar`, daily)
# Pack: connect. Writes `dashboard/data/today/calendar.json` (contract C5) through `packs/connect/tools/today.py`.

## Charter (read first; it wins over anything below)
- Job: put the next 7 days of your calendar on the Today page, and flag clashes: two things at once, or an exam or
  due date on a day that is already packed.
- Never: creates, moves, deletes, accepts, declines or replies to an event. Never copies an event's description,
  notes or attendee list.
- Quiet when: no clash. It saves the week and logs one line. It speaks only to name a clash, or when you asked.
- Reads: events from now to 7 days ahead, on the calendars you picked in /connect (default: your main calendar).

## Steps
1. Due check: `python3 brain/tools/runlog.py due calendar 20`. If it says `not due` and you did not ask for this run,
   stop here and say nothing.
2. Registry check: `python3 packs/connect/tools/connectors.py on google-calendar` (or the id /connect gave your
   calendar, see `python3 packs/connect/tools/connectors.py list`). If it exits 1, log
   `python3 brain/tools/runlog.py log calendar skipped "calendar not on" --label "The week" --pack connect --cadence daily`,
   say so in one line, and stop.
3. Find the calendar tools in this session: tool names that contain `calendar` (an event list or search). List the
   events from now to 7 days ahead. Skip events you declined and events marked free or cancelled.
4. One row per event: `start` and `end` as local date-times like `2026-11-18T10:10:00` (an all-day event: the date
   alone, `2026-11-20`, and no end), `title` (at most 100 characters, the event's own title), `where` (the room or
   place in a few words; a video link becomes `video call`). At most 60 rows.
5. Clash check and save, in one line:
   ```
   python3 packs/connect/tools/clash.py - <<'EOF' | python3 packs/connect/tools/today.py save calendar -
   {"calendar": [ ...rows... ]}
   EOF
   ```
   `clash.py` adds a `needs_you` line for every overlap of two timed events, and, when the student pack's tracker
   (`dashboard/data/tracker.json`) exists, for every exam or due date on a packed day (4 or more events, or 5 or
   more hours booked). If `today.py` says `refused`, fix the piece and run it again.
6. Tell the user only if there is a clash, or they asked: one line per clash, nothing else.
7. Log: `python3 brain/tools/runlog.py log calendar ok "<N> events, <C> clashes" --label "The week" --pack connect --cadence daily`.
