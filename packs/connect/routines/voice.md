# Routine: your voice (job id `voice`, manual, refresh monthly)
# Pack: connect. Writes `brain/docs/voice.md`, a profile of how you write email and messages.

## Charter (read first; it wins over anything below)
- Job: learn how you write, from mail and messages you wrote yourself, so a draft written under your name sounds
  like you and not like a template.
- Never: sends, drafts into your mailbox, or saves anything before you approve the examples. Never stores another
  person's words. Never reads mail you did not write.
- Quiet when: it is not asked. It runs when you ask ("learn my voice", "refresh my voice"), or when a chat offers it
  because `python3 brain/tools/runlog.py due voice 720` says a month has passed.
- This is for email and messages. It is not an essay writer, and it does not write school work.

## Steps
1. Due check: `python3 brain/tools/runlog.py due voice 720`. If it says `not due` and the user did not ask for this
   run, stop here.
2. Registry check: `python3 packs/connect/tools/connectors.py on gmail` (and `on slack`). If neither is on, use the
   fallback in step 9.
3. Read your own sent mail: search `in:sent newer_than:180d` with the Gmail tools, and pick 30 to 50 messages you
   wrote. Skip forwards, auto-replies, calendar replies, one-word replies and anything that is mostly a quote of
   someone else. For each, keep only your own text: cut the quoted part (from the "On ... wrote:" line down) and
   any signature block you did not type.
4. If Slack is on, also read 20 to 30 of your own Slack messages from the last 60 days (search for messages from
   you). Only your own words.
5. Sort each message by who it went to: professor or teacher, friend, recruiter or employer, team or coworker,
   family, a company or service. Use the address and the greeting; when unsure, call it "other".
6. Work out, from what you actually wrote (count, do not guess):
   - how you open (the first words, by audience) and how you close (sign-off, or none)
   - typical length: the middle word count, and the range, by audience
   - sentence rhythm: short or long sentences, one paragraph or several, lists or not
   - habits: capital letters, exclamation marks, emoji, contractions, "lol" or "haha", how you write dates and times
   - words and phrases you use often
   - words you never use, checked against stock email phrases ("I hope this email finds you well", "circle back",
     "per my last email", "delve", "kindly", "reach out"): list the ones you never wrote
   - how the tone shifts from one audience to the next, in one line each
7. Pick five short real examples, one or two sentences each, from different audiences. Replace every other
   person's name, email address and phone number with `[name]`. Show the five to the user and ask: "Are these yours
   and fine to keep as examples?" Drop any they say no to. Do not save until they say yes.
8. Write `brain/docs/voice.md` in this shape (replace the whole file; move an older version to
   `_trash/connect/<date>-voice/` first, never delete it):
   ```
   # brain/docs/voice.md: how I write email and messages
   # Made by packs/connect/routines/voice.md on <date> from <N> sent emails and <M> Slack messages. Refresh monthly.
   Rule: any draft written under my name reads this file first. Nothing is ever sent without my yes in that chat.
   This is for email and messages. It is not an essay writer.

   ## Openers and closers
   ## Length and rhythm
   ## Habits
   ## Words I use / words I never use
   ## By audience            (one short paragraph each: professor, friend, recruiter, team, family, other)
   ## Five real examples     (the approved ones)
   ## My own methods         (empty at first: when the user explains how they like to write something, add it here)
   ```
   Keep it under 80 lines. Plain words.
9. Fallback, no connector: ask the user to paste five things they wrote themselves (emails or messages, to
   different kinds of people). Do steps 5 to 8 on those. Say in one line that a connected inbox gives a better
   profile, and how to add one (/connect).
10. Log: `python3 brain/tools/runlog.py log voice ok "voice profile from <N> messages" --label "Voice profile" --pack connect --cadence manual`
    (use `skipped` if the user stopped before approving).
