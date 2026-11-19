---
description: Build your knowledge brain from your own footprint (written files, Claude chats, Notes, iMessage, connectors), one source at a time
argument-hint: (optional) a source to add, such as chats or imessage
---

# /footprint: the knowledge brain

The footprint pack builds a second brain from your own digital footprint: the people in your life, your projects,
the decisions you made, facts about you, and a timeline. It lives in `brain/knowledge/`. A chat never loads it
whole: it reads `brain/knowledge/INDEX.md` (80 lines at most) and opens the one file it needs. Every line says
where it came from and when.

## What to do

Follow `packs/footprint/routines/footprint-build.md`, step by step. It:
1. installs the pack if needed and checks the `claude` command works (one tiny call)
2. explains what this is, in plain words
3. shows the privacy section and waits for a yes, then asks what else to leave out ("romance" is left out by default)
4. goes through the sources one at a time, cheapest and safest first (written files, Claude chats, Apple Notes,
   iMessage, then connectors), showing each one's size estimate before asking to turn it on
5. builds within the call budget (25 model calls a run by default), and says how much is left
6. shows three example lines it learned and asks "Is this right?"
7. ends with how the weekly refresh works

If the user named a source (`/footprint imessage`), skip to that source in step 5 of the routine, after the privacy
section if they have not seen it yet.

## The privacy section (always shown before the first yes)
- Everything stays on this computer and in your own private repo. Raw dumps are never committed.
- Text is sent to Claude for extraction through your own Claude subscription, and nowhere else.
- Other people's messages are in there, so never make this repo public.
- Always held back: passwords, codes, card and ID numbers, explicit sexual content, anything about a minor. Romance
  about anyone is held back by default too, and you can add your own topics.

## Plain commands, for later
- What is on: `python3 packs/footprint/tools/settings.py show`
- Refresh now: `python3 packs/footprint/tools/refresh.py`
- Is it healthy: `python3 packs/footprint/tools/selftest.py`
- What was held back, and why: `brain/knowledge/_build/held.json` (private)
