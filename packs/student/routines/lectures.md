# Lecture transcripts

On demand: "file my lectures", "file today's lecture", or a lecture recording the user mentions.
No job id of its own; it logs under `lectures` so the dashboard can show when it last ran.

## The rundown (say this the first time, in your own short words)

If you have never done this, here is the whole idea:
1. Record class with the Voice Memos app on your iPhone or Mac. Put the phone on the desk and
   press record when class starts. (Ask your professor if your school needs permission.)
2. Voice Memos syncs the recording to your Mac through iCloud. Turn on iCloud for Voice Memos on
   both: Settings, your name, iCloud, Voice Memos.
3. Your Mac writes a transcript of the recording by itself (recent macOS does this on the Mac,
   nothing is uploaded). If a recording has no transcript yet, open it once in Voice Memos on the
   Mac and press the transcript button (the speech bubble).
4. You say "file my lectures". Claude pulls each transcript, files it under the right class as
   `school/<term>/<class>/lectures/YYYY-MM-DD-<topic>-raw-transcript.txt`, and writes short notes
   beside it in `-notes.md`. The raw transcript is never edited; the notes are what you study.

How Claude knows which class a recording belongs to: you give your class times once (days, start
and end). They live in `school/<term>/schedule.json`. A recording that starts between 15 minutes
before a class and the end of that class belongs to that class. Anything else, Claude asks.

## Steps

1. `python3 brain/tools/runlog.py due lectures 1` (on demand, so it is due; this keeps the log).

2. No `school/<term>/schedule.json` yet: ask for the class times in one message, then write it:
   `{"classes": [{"class": "BIO", "days": ["Mon", "Wed", "Fri"], "start": "10:10", "end": "11:00"}]}`.
   Class codes are the folder names in `school/<term>/`, in capitals. Days are Mon Tue Wed Thu Fri
   Sat Sun. Times are 24-hour.

3. `python3 packs/student/tools/lecture-transcript.py list --days 14`. It shows date, time,
   length, whether a transcript is inside, and the matched class. Not a Mac: go to "Not on a Mac".
   "Full Disk Access" message: tell the user the exact path it printed, then try again.

4. For each recording with a transcript and a class (skip ones already filed; the tool says so):
   `python3 packs/student/tools/lecture-transcript.py file "<recording>" auto "<topic>"`.
   Pick the topic from the first minute of the transcript (`pull` prints it), two to four words.
   No match: ask "Which class was the recording at <day> <time>?" and pass the code instead of auto.
   "No transcript yet": tell the user to open it once in Voice Memos and press the transcript button.

5. Write `-notes.md` beside each new transcript, same name with `-notes.md` in place of
   `-raw-transcript.txt`:
   - First line: `Source: <the transcript file> | Generated: <date>`.
   - The main ideas in order, short bullets, in plain words. Every symbol in words the first time.
   - Anything the professor said will be on an exam, or said twice. Mark it "said in class".
   - Any date, deadline or change the professor said out loud: put it on the tracker
     (`tracker.py add`) and say so. The tracker holds dates; the notes do not.
   - Questions to check later (things the transcript garbled).
   Then add one line to the class `overview.md` "Lecture log": date, topic, the notes file.
   Long transcripts: read in parts; never paste a whole transcript into the chat.

6. Log: `python3 brain/tools/runlog.py log lectures ok "<n> lectures filed" --label "Lecture transcripts" --pack student --cadence manual`.

## Not on a Mac

Voice Memos transcripts are a Mac feature. Anywhere else:
- Record with any app that makes a transcript (many phones and meeting apps do), or get the
  lecture transcript your school's video system already makes.
- Save the transcript as a text file in `school/<term>/<class>/lectures/`, named
  `YYYY-MM-DD-<topic>-raw-transcript.txt`.
- Say "write notes for my lecture". Claude does step 5 for each transcript with no notes yet.
An audio file alone cannot be read; it needs a transcript first.
