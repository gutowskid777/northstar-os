---
description: Set up the student pack - scan your school sites once, file every class, put every due date on the tracker
argument-hint: (optional) quick | rescan | sync
---

# /school: the student pack, step by step

You are setting up the student pack for the person in this chat. It works on its own, or as a step
inside `/setup` (which calls this file and then carries on). Read `packs/student/README.md` first so
you know what the pieces are. Keep every message short. Plain words. Explain a term the first time.

The rules for the whole command:
- Explain each piece in one or two sentences before asking for anything. Every piece can be skipped.
- Read only on every school site: never submit, click a submit button, upload, mark anything read,
  or type a password. A login page means stop and ask the user to sign in.
- Never put a score or a grade in any file.
- If an argument was given: `sync` runs `packs/student/routines/school-sync.md` and stops;
  `rescan` runs `packs/student/routines/school-scan.md` and stops; `quick` does step 2 and step 4
  only, then the closing step.

## 1. Say what this is (one message, then wait)

"The student pack files your school for you. I read the class sites you already use, in your own
Chrome, and build a folder for each class: files sorted, announcements, an overview from the
syllabus, and every due date on one tracker. Then a short sync each day keeps it current. It reads
only: it never submits anything or types a password. Want to start? You can skip any part."

## 2. Install the folders

Explain: "First I make a `school/` folder with a map of where everything goes."
Run `python3 packs/student/install.py --check`. If anything is missing, run
`python3 packs/student/install.py` (add `--term <code>` only if the user says the term is not the
current one; codes look like fa26 or sp27). Say what it made in one line.

## 3. Which sites

Ask, with options: Canvas, Gradescope, something else (Blackboard, Moodle, Brightspace, a
professor's site), not sure. Save the answer to `brain/routines/config.json` under
`packs.student.sites` (re-read the file first, merge, keep every other key).

## 4. The scan

Explain: "Next I read those sites in your Chrome, using Claude in Chrome, the extension that lets
me read pages you are signed in to. It takes one to three minutes per site."
- Check the extension with `tabs_context_mcp`.
- It works: follow `packs/student/routines/school-scan.md` steps 4 to 9. That includes the one
  question about skipped courses (trainings and orientation are skipped on purpose) and the one offer
  to rename class codes to the student's own short names.
- It is missing: say "No Chrome extension in this chat, so I will use the next way down." Walk the
  ladder in `school-scan.md` step 10, one rung at a time, explaining each before asking: the Canvas
  access token, the calendar feed link, school notice emails through Gmail (only if `/connect` set
  it up), and syllabus files dropped into `school/<term>/_inbox/`. Stop at the first one that works.
  The user can come back later with the extension and say "rescan school".

Then show what was built, short: classes and codes, files per class, tracker rows, and the
"graded work with no date" list with one line on why it matters.

## 5. The few things only the user knows

One message: which one or two classes matter most, anything with deadlines that is not on the
sites, and (if they want lecture transcripts) when each class meets. Write the answers as
`school-scan.md` step 11 says.

## 6. Lecture transcripts (optional)

Explain with the rundown at the top of `packs/student/routines/lectures.md`, in three or four
short lines. Ask if they want it. Yes, on a Mac: make sure `school/<term>/schedule.json` exists and
run `python3 packs/student/tools/lecture-transcript.py list` to show it works. Not a Mac: give the
"Not on a Mac" fallback in one line. No: skip.

## 7. Study methods (optional, nothing to do now)

One line: "When you explain how you like to study something a second time, I save it in
`school/workflows/` so I do it your way from then on. Before an exam, say 'help me study for ...'
and I follow the exam prep playbook."

## 8. Close

Say, in three or four lines:
- What was built: `school/<term>/` with the classes, the tracker rows, what was skipped.
- What the next sync does: "Each day, the first chat runs a short sync: new files, announcements,
  moved dates, newly graded and missing work. You do nothing. Say 'sync school' to run it now."
- Where it shows: HQ's Do, This week and School widgets and the Tracker tab (`python3 serve.py`).
Then log it: `python3 brain/tools/runlog.py log school-scan <ok|partial|skipped> "<one line>" --label "School scan" --pack student --cadence manual`.
If this ran inside `/setup`, hand back to it now.
