# Exam prep playbook

Read this before helping with any exam. On demand: "help me study for <exam>". Read the user's
own `school/workflows/` files too: their methods beat this playbook. After each exam, the retro
log at the end gets one row, so the next prep is better than this one.

## How to teach (keep this, it works)
- One idea at a time, then a short question before moving on. Not a lecture, not a wall of steps.
- Put every symbol into words the first time it appears ("Δp, the change in price").
- Anchor each step to what it answers in plain English.
- When the user brings their own worked practice: check it, say plainly what they already have,
  and add exactly one missing piece.
- The course's method and notation win. If the answer key does it one way, teach that way.
- Short replies. Answer first. Equations as plain lines.

## Steps

1. `python3 brain/tools/runlog.py due exam-prep 1` (on demand; this keeps the log).

2. Gather what the exam covers, from files on disk, before any studying:
   - The date, time and room: from the tracker only (`tracker.py list --class <CODE> --all`).
     Not there: ask, then add it with `tracker.py add --type exam`.
   - The rules: the class `overview.md` and the raw syllabus (what is allowed: calculator, notes,
     formula sheet; the format; what it covers).
   - The material: `lectures/` (slides, transcripts, notes), `readings/`, past homework and its
     keys in `homework/`, practice exams in `exams/`. Announcements that mention the exam.
   - Ask once for anything missing: "Is there a practice exam or a review sheet?"
   Write the list of topics to `school/<term>/<class>/exams/<exam>/plan.md`. Cap this step at one
   hour. Filing is not studying.

3. Build the plan backward from the exam day (D):

   | When | Do |
   |---|---|
   | D-7 | Confirm the rules and topics. Book study blocks. |
   | D-7 to D-4 | Practice problems, easy to hard, one topic at a time. |
   | D-3 | Timed practice exam, real conditions. Grade it against the key. Start the error log. |
   | D-2 | Two fresh problems for every error-log item. |
   | D-1 | Second timed practice exam (new problems). Grade, fix. One-page review sheet. |
   | D-0 | Review sheet and error log only. Nothing new in the last two hours. |

   Starting late: keep the order, squeeze the days. A practice exam on exam day is too late to help.

4. Practice first, re-read last. Reading notes feels like studying; doing problems is studying.
   Before mixed practice, build a "which kind of problem is this" map (the cue in the question,
   then the method), and drill naming the type.

5. Keep an error log in `plan.md`: what went wrong, why, and the fix. Drill the log, not the whole
   course. Patterns that repeat across classes go to `school/workflows/exam-prep.md` (the user's
   own file), so every later exam starts with them.

6. The last ten minutes of the exam (say this the day before): reread the last line of each
   question, check signs and units, check the givens you copied, and check that each answer is a
   sane size.

7. After the exam: add one row to the retro log below (in the user's own copy,
   `school/workflows/exam-prep.md`; make it from this table the first time). When the grade comes
   back, the user may fill "how it went" in words. No scores are needed.

8. Log: `python3 brain/tools/runlog.py log exam-prep ok "<class> <exam>: plan written" --label "Exam prep" --pack student --cadence manual`.

## Retro log (copy into school/workflows/exam-prep.md)

| Exam | Date | Prep started | How it went | Top lesson for next time |
|---|---|---|---|---|
