# School: context
# The start-here map for everything about school. Read this before touching anything in school/.
# Written by packs/student/install.py. Yours to edit, except the Folders list, which the folder law reads.

**What:** your school files, filed by term, class and kind. Files, not software. It exists so any chat
can open already knowing your classes. The school scan fills it (`/school`, or say "scan my school").

**Exam prep:** before prepping for any exam, read `packs/student/routines/exam-prep.md` and your own
`workflows/` files.

## One source of truth per fact (the rule that keeps this from rotting)

- **Due dates live in the tracker. Only the tracker** (`dashboard/data/tracker.json`). No overview,
  note or plan ever carries a due date. A date in two places is a date that will be wrong in one.
- **A syllabus file is raw and never edited.** Everything else is built from it. An updated syllabus
  is saved as a new file with the date in its name, and the old one stays until you retire it.
- **Each class's `overview.md` is generated once from the syllabus**, with a `Source:` and
  `Generated:` line at the top. When the professor changes something, regenerate it. Never patch it.
- **A lecture slide beats the syllabus.** When slides or an announcement state a different deadline
  than the syllabus, the newer source wins, and the tracker gets the new date.
- **Announcements are rewritten by every scan** (`announcements/announcements.md`, newest first).
  Do not edit that file. Write your own notes somewhere else.
- **Canvas is not one place.** Each class hides its files somewhere different (Files tab, Modules,
  Pages, inside assignments). The scan reads all of them. Write down here any class that keeps its
  files somewhere odd, so nobody has to rediscover it.

## Where any file goes: term, then class, then bucket

`<term>/<class>/<bucket>/`, for example `fa26/bio/lectures/`. A term code is two letters for the season
(fa, sp, su) and two digits for the year. A class folder holds its raw syllabus, `overview.md`,
`links.md` (generated) and the buckets below. Homework and exams get one folder per assignment or exam.
A finished homework file stays beside its prompt until you say it is turned in, then it moves to
`submitted/`. Nothing here ever submits anything for you.

## Folders
<!-- The folder law (brain/tools/tree-check.py) reads this list. A new folder needs its line here.
     `*` = any one name, `[a-z][a-z][0-9][0-9]` = a term code, a trailing `/**` = free inside. -->

- `[a-z][a-z][0-9][0-9]/` one term: its schedule.json, scan-manifest.json and plans
- `[a-z][a-z][0-9][0-9]/_inbox/` syllabus or schedule files you drop in for Claude to read
- `[a-z][a-z][0-9][0-9]/*/` one class: raw syllabus, overview.md, links.md
- `[a-z][a-z][0-9][0-9]/*/lectures/` slides, handouts, lecture transcripts and notes
- `[a-z][a-z][0-9][0-9]/*/readings/` assigned readings
- `[a-z][a-z][0-9][0-9]/*/homework/` graded take-home work
- `[a-z][a-z][0-9][0-9]/*/homework/*/**` one assignment, free inside
- `[a-z][a-z][0-9][0-9]/*/exams/` everything for exams
- `[a-z][a-z][0-9][0-9]/*/exams/*/**` one exam or its prep, free inside
- `[a-z][a-z][0-9][0-9]/*/submitted/` final versions of what you turned in
- `[a-z][a-z][0-9][0-9]/*/announcements/` the class announcements file and its attachments
- `workflows/` how you like things done, one file per method
- `archive/` past terms
- `archive/*/**` one past term, free inside

## Classes this term
(The scan writes the list here the first time: code, full name, where its files live.)
