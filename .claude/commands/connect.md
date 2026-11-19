---
description: Find the connectors this chat has (Gmail, Calendar, Slack, others), turn on the ones you want, and write brain/connectors.md
argument-hint: (no arguments)
---

# /connect: hook up Gmail, Google Calendar, Slack and anything else you connected

A connector is an app you linked to your Claude account (Gmail, Google Calendar, Slack, Drive, Notion and so on).
Only Claude inside a chat can use one, so the connect pack is a set of routines (steps Claude follows) plus small
tools that check and save what Claude found. No passwords, no API keys.

## Steps

1. Install the pack if it is not yet: `python3 packs/connect/install.py --check`. If it reports MISSING, run
   `python3 packs/connect/install.py`.

2. Look at the tools this chat actually has. Group them by connector, from the tool names:
   - names containing `gmail` (or `mail`): Gmail
   - names containing `google_calendar` or `calendar`: Google Calendar
   - names containing `slack`: Slack
   - anything else that looks like an outside app (`drive`, `notion`, `linear`, `github`, `asana` and so on): list
     each by its name
   Do not call any of them yet. Ignore tools that only sign in (an "authenticate" tool alone means the connector is
   not connected yet: say so).

3. If none are present, say exactly this and stop:
   "No connectors are linked to this chat yet. To add one: open Claude, go to Settings, then Connectors, and
   connect Gmail, Google Calendar or Slack. Then start a new chat here and run /connect again."

4. Tell the user, in plain words, what you found and what each would be used for:
   - Gmail: each day, find the few threads where a real person is waiting on you (never newsletters, receipts or
     automated mail), and, if the student pack is on, pass on school notices. Once, and then monthly, learn how you
     write from your own sent mail, for drafts in your voice.
   - Google Calendar: the next 7 days on your Today page, plus a clash check (two things at once, or an exam on a
     packed day).
   - Slack: direct messages and mentions where someone is waiting on you.
   - Anything else: ask one question per connector: "What should I use <name> for?" Then follow
     `packs/connect/routines/other-connectors.md` to give it a row and, if they want, its own routine.
   Then say the rule once: "Nothing is ever sent, replied to, marked read or changed without your yes in that chat.
   Reading is the only standing permission."

5. Ask which to turn on (AskUserQuestion with one option per connector found, more than one allowed). For a
   calendar, also ask which calendars to read (default: the main one).

6. Write `brain/connectors.md` (re-read it first; keep its header and rule sections as they are). One row per
   connector found, in the table under `## Connectors`, replacing the `(none yet)` row:
   ```
   | id | status | tools look like | may read | used for | sends |
   | gmail | on | <two or three real tool names> | inbox, last 7 days; your own sent mail for the voice profile | needs-you scan, school notices, voice profile | never without a yes |
   | google-calendar | on | ... | events, now to 7 days ahead, <calendars> | the week, clash check | never without a yes |
   | slack | off | ... | DMs and mentions of you, last 2 days | needs-you scan | never without a yes |
   | linear | on | ... | issues assigned to you | <their answer> | never without a yes |
   ```
   Ids are short, lowercase, with dashes. A connector they said no to still gets a row, with status `off`.
   Check it reads back: `python3 packs/connect/tools/connectors.py list`.

7. Offer the first runs, one line each, and run the ones they say yes to, in this order:
   `packs/connect/routines/inbox-scan.md`, `calendar.md`, `slack-scan.md`. Then show
   `python3 packs/connect/tools/today.py show`.

8. Offer the voice profile in one line: "Want me to learn how you write from your sent mail, so drafts sound like
   you? It reads 30 to 50 emails you wrote and shows you five examples before saving anything." If yes, run
   `packs/connect/routines/voice.md`.

9. End with how it keeps going, in two lines: the daily jobs (`inbox-scan`, `calendar`, `slack-scan`) run when a
   chat opens and `python3 brain/tools/runlog.py due <job> 20` says they are due, or when you ask. No timers.
