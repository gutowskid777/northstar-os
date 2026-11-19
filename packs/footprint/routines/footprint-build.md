# Routine: build the knowledge brain (run by /footprint; logs as job `footprint-refresh`)
# Pack: footprint. The first build, one source at a time, and adding a source later.

## Charter (read first; it wins over anything below)
- Job: build a second brain from the user's own footprint, with their yes at every step.
- Never: turns on a source without a yes, runs past the call budget without asking, writes a held-back line into
  the tree, commits `_raw/` or `_build/`, or makes anything public.
- Quiet when: not asked. This routine only runs from /footprint or when the user asks to add a source.

## Steps
1. Due check: `python3 brain/tools/runlog.py due footprint-refresh 168`. If it says `not due`, the brain was built or
   refreshed this week: say so, and offer to add a source (step 5) instead of starting over.
2. Install if needed: `python3 packs/footprint/install.py --check`, and `python3 packs/footprint/install.py` if it
   reports MISSING. If the check says the `claude` command is missing, stop and say how to install it (the extract
   step needs it). Prove it works with one tiny call: `python3 packs/footprint/tools/llm.py check`.
3. Explain, in plain words, before asking for anything:
   "This builds a second brain from your own digital footprint: the people in your life, your projects, the
   decisions you made, facts about you, and a timeline. A chat never loads it whole: it reads a short index and
   opens the one file it needs. Every line says where it came from and when."
4. Show the privacy section and wait for a yes. Say it as written:
   - Everything stays on this computer and in your own private repo. Raw dumps are never committed.
   - To pull facts out, text is sent to Claude through your own Claude subscription (the `claude` command), and
     nowhere else. It uses your plan's usage, so each run has a cap.
   - Other people's messages are in there. Never make this repo public.
   - Always held back: passwords, codes, card and ID numbers (cut out), explicit sexual content, and anything about
     a minor.
   - Also held back by default: romance about anyone (dating, crushes, exes, who likes whom). You can turn that
     off, and add any topic or word you want left out.
   Then ask (AskUserQuestion, more than one allowed): "Anything else to leave out?" with options: health, money,
   religion, politics, "I will type my own", none. Save each with
   `python3 packs/footprint/tools/settings.py leave-out add "<topic>"`. If they want romance kept, run
   `settings.py leave-out remove romance`.
5. The sources, cheapest and safest first. For each one, in this order, show its estimate, say what it reads, and
   ask "Turn this on?" before anything is dumped:
   1. written: `python3 packs/footprint/tools/dump_written.py --estimate`. The brain's own files and your project
      context files. Free to dump.
   2. chats: `python3 packs/footprint/tools/dump_chats.py --estimate`. This project's Claude Code chats: what you
      typed and the final reply per turn. Tool output is skipped.
   3. notes (Mac only): `python3 packs/footprint/tools/dump_notes.py --estimate`. Apple Notes, read only. Locked
      notes are skipped. The Mac may ask once to let this app control Notes.
   4. imessage (Mac only): `python3 packs/footprint/tools/dump_imessage.py --estimate`. One-to-one texts with your
      top 40 people, last 12 months, read only. Group chats stay off. If it prints the Full Disk Access message,
      read it to the user and wait. Before dumping, run `dump_imessage.py --pick` and tell them they can untick
      anyone or add names in `brain/knowledge/_build/imessage-pick.md`.
   5. connectors: mail, calendar and Slack through `packs/footprint/routines/footprint-connectors.md`. Offer it last,
      and only if `/connect` has turned something on.
   A yes: `python3 packs/footprint/tools/settings.py on <source>`, then its dump command without `--estimate`.
   A no: leave it off and go on. Never turn on two at once.
6. Build within the budget, after each source that was turned on:
   `python3 packs/footprint/tools/extract.py <source>` (it stops at 25 model calls and says how much is left), then
   `python3 packs/footprint/tools/merge.py`, then `python3 packs/footprint/tools/index.py`. If extract stopped at the
   cap, say how many pieces are left and ask whether to run another batch now or let the weekly refresh continue.
7. Check it: `python3 packs/footprint/tools/selftest.py` must print no FAIL.
8. Show three example lines it learned, from different files in the tree (open `brain/knowledge/INDEX.md`, then one
   file each), with their [source date] tags, and ask: "Is this right?" Fix what they correct: a wrong fact gets a
   corrected line inside that file's keep block, and the wrong one is noted in the queue as a row if it came from a
   bad source.
9. Say how it stays fresh, in two lines: "Once a week, when a chat opens and the refresh is due, it reads only what
   is new, within the same cap. Add or drop a source any time with /footprint."
10. Log: `python3 brain/tools/runlog.py log footprint-refresh ok "first build: <sources>, <N> lines" --label "Footprint refresh" --pack footprint --cadence weekly`
    (`partial` if pieces are left).
