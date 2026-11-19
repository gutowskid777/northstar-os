# Routine: footprint refresh (job id `footprint-refresh`, weekly)
# Pack: footprint. Keeps the knowledge brain fresh: only what is new since the last refresh.

## Charter (read first; it wins over anything below)
- Job: read what is new in the sources you turned on, pull out the facts, and update the tree.
- Never: turns on a source you did not turn on, goes past the call budget, or writes a held-back line into the tree.
- Quiet when: nothing new. The tool says "nothing new", spends no model calls, and the chat says nothing.

## Steps
1. Due check: `python3 brain/tools/runlog.py due footprint-refresh 168`. If it says `not due` and the user did not
   ask for this run, stop here and say nothing.
2. Run it: `python3 packs/footprint/tools/refresh.py`. It dumps each source that is on (only new or changed text),
   extracts within the budget (`--max-calls`, default 25), merges, writes the index and logs the run itself
   (`runlog.py log footprint-refresh ...`).
3. If it printed a problem (for example the Full Disk Access message for iMessage), tell the user that one line and
   how to fix it. Nothing else.
4. If it says pieces are left, say in one line: "N pieces left; it keeps going next week, or say 'keep building'."
5. If the connectors source is on and `python3 brain/tools/runlog.py due footprint-connectors 720` says due, offer
   `packs/footprint/routines/footprint-connectors.md` in one line.
6. Log: `refresh.py` already wrote the line for `footprint-refresh`. If you stopped it before it finished, log
   `python3 brain/tools/runlog.py log footprint-refresh partial "<why>" --label "Footprint refresh" --pack footprint --cadence weekly`.
