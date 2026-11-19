# Student pack

Your school, filed for you. One scan of the school sites you already use, in your own signed-in
Chrome, builds a folder for every class: the files sorted by kind, the announcements, an overview
made from the syllabus, and every due date on the tracker. After that, a short sync each day keeps
it current. You never type a due date in.

Install it with `/school`. It explains each piece before it asks for anything, and you can skip any
piece.

## What you get

| Piece | What it does |
|---|---|
| Class codes | Each class gets a short code that is also its folder name: the subject alone when no other class shares it (HIST), the subject and number when two do (ECON2100, ECON2240). Rename any of them to your own short name with `rename-class`. Trainings and orientation courses are skipped, and the scan asks once if any skipped course is a real class. |
| The school tree | `school/<term>/<class>/` with `lectures/ readings/ homework/ exams/ submitted/ announcements/`, a raw syllabus, `overview.md` and `links.md`. `school/context.md` is the map. |
| The scan | Reads Canvas (and Gradescope) through Claude in Chrome, the browser extension that lets Claude read pages in your own Chrome. Read only. |
| The tracker | Every dated assignment, quiz and exam in `dashboard/data/tracker.json`. Stars and statuses you set are yours: a sync only moves their dates. No grades. |
| Graded work with no date | The scan finds parts of your grade that have no due dates (participation, weekly labs, reading responses), so you know what the tracker cannot warn you about. |
| School news | New files, announcements, moved dates, newly graded and missing work, in `dashboard/data/today/school.json` for the dashboard. |
| Lecture transcripts | Record class in Voice Memos; your Mac transcribes it; Claude files it under the class and writes notes. Mac only, with a fallback. |
| Exam prep | A playbook: gather what the exam covers, plan backward from the date, practice first, keep an error log, write a short retro after. |
| Your workflows | `school/workflows/`: your own study methods, saved the second time you explain one. |

## When a piece is missing (the ladder)

1. Chrome scan: the main path. Works at any school that uses Canvas, no setup on the school side.
2. Canvas access token: only if your school lets students make one (many do not).
3. Canvas calendar feed: due dates only, from a private link in Canvas Calendar.
4. Notice emails: if Canvas or Gradescope email you about new work, the Gmail connector (`/connect`)
   reads the subject lines and carries dates and "graded" onto the tracker.
5. Dropped files: put a syllabus in `school/<term>/_inbox/` and Claude reads it.

Other sites (Blackboard, Moodle, Brightspace, a professor's own page) get a best-effort read of the
signed-in page, filed into the same tree and tracker.

## Academic integrity

This pack reads what your school already shows you and files it where you can find it. It never
submits, uploads, clicks a submit button or types a password, and it does not keep scores. It ships
no essay or homework writing workflow: it organizes your classes and helps you study, and the work
you turn in is yours. Check your school's rules before recording a class.

## Tools

All Python 3 standard library. Run from the repo root.

```
python3 packs/student/install.py [--term fa26] | --check | --remove
python3 packs/student/tools/canvas-ingest.py js [--courses 123,456]
python3 packs/student/tools/canvas-ingest.py ingest [FILE] [--dry-run] [--trash]
python3 packs/student/tools/canvas-ingest.py status
python3 packs/student/tools/canvas-ingest.py rename-class ECON2100 MICRO [--term fa26]
python3 packs/student/tools/canvas-ingest.py token-scan --host https://canvas.school.edu [--courses 123,456]
python3 packs/student/tools/gradescope-ingest.py js | ingest [FILE] [--trash] | status
python3 packs/student/tools/tracker.py add --class BIO --title "Problem Set 3" --due 2026-11-21 [--time 23:59] [--type homework]
python3 packs/student/tools/tracker.py upsert --from rows.json [--source gmail]
python3 packs/student/tools/tracker.py set-status <id> <todo|submitted|graded|missing>
python3 packs/student/tools/tracker.py star <id> [--off]
python3 packs/student/tools/tracker.py list [--due 7] [--class BIO] [--all] [--json]
python3 packs/student/tools/tracker.py from-ics <link, file, or CANVAS_ICS>
python3 packs/student/tools/lecture-transcript.py list [--days 14] | pull <recording> | file <recording> <class|auto> <topic>
bash packs/student/fixtures/run-tests.sh      (tests on made-up data, in a scratch copy of the repo)
```

The browser scripts (`tools/canvas-scan.js`, `tools/gradescope-scan.js`) are never pasted by hand:
the `js` command prints them with what is already on disk in front, so a repeat run only fetches
what is new.

## Files

```
pack.json  install.py  README.md
tools/      canvas-scan.js canvas-ingest.py gradescope-scan.js gradescope-ingest.py tracker.py
            lecture-transcript.py studentlib.py
routines/   school-scan.md school-sync.md lectures.md exam-prep.md
templates/  context.md workflows/README.md
fixtures/   make-fixtures.py run-tests.sh fake-canvas.py js-harness.js and the synthetic data they make
```
