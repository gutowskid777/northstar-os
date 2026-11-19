# School scan (the first time)

Job id `school-scan`, run once per term, and again any time the user says "rescan school".
It reads the school sites the user is already signed in to, in their own Chrome, and files
everything: one folder per class, the files sorted, the announcements, an overview per class,
and every dated assignment on the tracker. No manual typing of due dates.

Rules for the whole routine:
- Read only. Never submit, click a submit button, upload, mark anything read or change a setting.
- Never type a password. On a login page, stop and say: "Please sign in to <site> in Chrome, then
  tell me." Single sign-on and two-factor prompts are the user's to finish.
- Explain each step in one or two plain sentences before doing it. The user can skip any step.
- File links from a scan are short-lived. They only travel inside the downloaded file, never in
  the chat.

## Steps

1. Run `python3 brain/tools/runlog.py due school-scan 1`. Exit 0 means go on. (This routine is
   on demand, so it is almost always due.) Run `python3 packs/student/install.py --check`; if
   anything is missing, run `python3 packs/student/install.py` first.

2. Ask which school sites they use, in one question with options: Canvas, Gradescope, another
   class site (Blackboard, Moodle, Brightspace, a professor's page), or "I'm not sure". If not
   sure, say: "Open the site where you see your assignments and tell me its address." Save the
   answer in `brain/routines/config.json` under `packs.student.sites` (re-read the file, merge).

3. Check for Claude in Chrome (the browser extension that lets Claude read pages in your own
   Chrome). Call `tabs_context_mcp`. If the tool is missing or no browser is connected, say so in
   one line and jump to step 10 (the ladder). Do not ask the user to install anything they did
   not ask for; offer it once.

4. Canvas. Open a new tab with `tabs_create_mcp` and go to the Canvas address the user gave (for
   example `https://canvas.<school>.edu`). If it shows a login page, stop and ask them to sign in.
   Then:
   a. Run `python3 packs/student/tools/canvas-ingest.py js` and paste its whole output into the
      `javascript_tool` on that tab. It answers `started` at once.
   b. Poll `window.__northstarScan.state` about every 20 seconds (the tool gives up after 45
      seconds, the scan takes one to three minutes). Read `window.__northstarScan.progress` if
      the user asks what it is doing.
   c. When `done`, read `window.__northstarScan.summary`. `courses` lists what was scanned as
      [id, code, name]; `skipped_courses` lists what was not, as [id, course code, name]. Courses in
      catch-all terms are skipped on purpose: orientation, trainings, toolkits, anything in a term
      with no end date or one longer than a year, and old terms. Check both lists with the user in
      one message, once:
      "I found these classes for <term>: BIO 1010, HIST 1500. I skipped these: <short list of
      skipped names>. Is any skipped one a real class?"
      A yes: run `python3 packs/student/tools/canvas-ingest.py js --courses <every id in courses>,<the new id>`
      (`--courses` replaces the automatic pick, so list them all) and paste it again. A class that
      should not be there: leave it out of that list the same way.
   d. `state: 'error'`: read `window.__northstarScan.summary.hint` or `.error`, say it plainly,
      and go to step 10 for Canvas. `saved_as: null`: Chrome blocked the download; ask the user to
      allow downloads from that site and run 4a again.
   e. Chrome may ask once to allow the download. Tell the user to click Allow.

5. File the Canvas scan: `python3 packs/student/tools/canvas-ingest.py ingest`. It finds the
   newest `canvas-scan-*.json` in Downloads, files everything, updates the tracker and moves the
   scan file into `_trash/school/`. Keep its printout for step 9.

6. Gradescope (if they use it). Same tab, go to `https://www.gradescope.com/account`. A login
   page: stop and ask. Paste the output of `python3 packs/student/tools/gradescope-ingest.py js`
   into `javascript_tool`, poll `window.__northstarGs.state`, then run
   `python3 packs/student/tools/gradescope-ingest.py ingest`. If the term it picked is wrong
   (`terms_seen` lists the others), set `window.__northstarGsTerm = '<term heading>'` and run it
   again.

7. Any other school site (best effort). See "Other school sites" below.

8. Class codes. Each class gets a short code that is also its folder name: the subject alone when
   no other class shares it (HIST, PSY), the subject plus the number when two or more do (ECON2100,
   ECON2240). Offer once: "Your class codes are ECON2100, ECON2240 and PSY. Want your own short names
   instead, like MICRO for ECON2100?" For each one they pick:
   `python3 packs/student/tools/canvas-ingest.py rename-class <old> <new>`. It renames the folder and
   rewrites the code in the manifest, the tracker and today's news, and refuses a code already used.
   Later scans keep the new code.

9. Finish each class (Claude does this, from files on disk):
   - For each class whose `overview.md` says "Claude fills this", read its raw syllabus (the
     `syllabus-canvas-page.md` or the syllabus file in the class folder) and fill the "Course
     arc, rules and policies" section: topics in order, exam format and rules, late policy,
     attendance, what is allowed. Facts from the syllabus only, no dates.
   - Any date in a syllabus that is not on the tracker yet: add it with
     `python3 packs/student/tools/tracker.py add --class <CODE> --title "<what>" --due <YYYY-MM-DD> [--time HH:MM] --type <type>`.
   - Fill the "Classes this term" list at the end of `school/context.md`: code, full name, and
     where its files live if it is unusual.
   - Then show what was built, short:
     - classes and their codes, files filed per class, announcements, tracker rows added
     - "graded work with no date" per class, from the ingest printout. Say why it matters in one
       line: "20% of BIO 2200 is labs with no due dates, so the tracker cannot warn you about them."
     - anything missing: no syllabus, files left on Canvas, links to open by hand (`links.md`)

10. The ladder, when a rung is missing (tell the user which rung you are on and why):
   1. Chrome scan (steps 4 to 6).
   2. Canvas access token. Ask: "In Canvas, open Account, then Settings. Is there a button that
      says New Access Token?" Many schools hide it for students. If it is there, they make one
      and add one line to `brain/credentials.md` themselves: `CANVAS_TOKEN=<token>` (never paste
      it into the chat). Then run
      `python3 packs/student/tools/canvas-ingest.py token-scan --host https://canvas.<school>.edu`.
      Same filing, same tracker.
   3. The Canvas calendar feed, for dates only. In Canvas: Calendar, then "Calendar Feed" at the
      bottom right. They copy the link into `brain/credentials.md` as `CANVAS_ICS=<link>` (it is
      private: anyone with it sees their calendar). Run
      `python3 packs/student/tools/tracker.py from-ics CANVAS_ICS` (it reads the link from that
      line, so the link never shows in the chat). No files, no announcements, but every due date
      lands on the tracker.
   4. School notification emails, through the Gmail connector (if `/connect` set it up and
      `brain/connectors.md` allows reading mail). See "Notice emails" below.
   5. Files they drop in `school/<term>/_inbox/`. See "Dropped syllabus files" below.

11. Ask the two or three things only the user knows, in one message:
    - Which classes matter most this term (one or two), so the daily view ranks them first.
    - Anything that is not on the sites: a lab that meets elsewhere, a club with deadlines, a
      class that uses a professor's own website.
    - When each class meets (days and times), if they want lecture transcripts. Write
      `school/<term>/schedule.json`:
      `{"classes": [{"class": "BIO", "days": ["Mon", "Wed", "Fri"], "start": "10:10", "end": "11:00"}]}`.
    Write the answers where they belong: priorities in `brain/goals.md` "This season" only if the
    user says so, extra deadlines on the tracker, class times in `schedule.json`.

12. Say what the next sync will do: "Each day, the first chat runs a short sync: new files,
    announcements, moved dates and newly graded work. Nothing else for you to do." Then log:
    `python3 brain/tools/runlog.py log school-scan ok "<n> classes, <n> files, <n> tracker rows" --label "School scan" --pack student --cadence manual`.
    Use `partial` when a site was skipped, `failed` when nothing could be read.

## Other school sites (best effort)

Blackboard, Moodle, Brightspace, a registrar page or a professor's own site. There is no tested
script for these, so say "best effort" out loud.
1. Open the site in a new tab. Login page: stop and ask.
2. Use `get_page_text` (or `read_page`) on the course list, then on each course's assignments,
   calendar and announcements pages. Use `find` to locate links named Assignments, Calendar,
   Syllabus, Content or Announcements.
3. File what you can read: each dated item through `tracker.py add` (source is the site name in
   the note), announcements into `school/<term>/<class>/announcements/announcements.md` written
   by hand in the same shape (newest first), and a list of files you saw in the class's
   `links.md`. Do not try to download files from these sites; list them and let the user save
   the ones they want into `_inbox/`.
4. Tell the user exactly what was read and what was not.

## Notice emails (Gmail)

Many students get an email for each new announcement, file, grade or due date change. When the
Gmail connector is set up and allowed in `brain/connectors.md`:
1. Search mail since the last sync (`runlog.py show` gives the time) for notices from the
   school's Canvas or Gradescope (for example `from:instructure.com` or `from:gradescope.com`;
   the school may send them from its own address, so look at one real notice first).
2. Read only the subject and the first lines. For each notice, make one row of this shape and
   save them all to a file (for example `_trash/school/<date>-notices.json`):
   ```json
   {"classes": [{"code": "BIO", "name": "BIO 1010 Intro Biology"}],
    "items": [{"class": "BIO", "title": "Problem Set 4", "due": "2026-12-03", "due_time": "23:59",
               "type": "homework", "source": "gmail", "note": "from a Canvas notice email"}]}
   ```
   What a notice means for the tracker:
   - "Assignment Created" or "Assignment Due Date Changed": a row with its due date.
   - "Submission Graded" or Gradescope "Your submission has been graded": the row's status is
     `graded` (put `"status": "graded"`). Never read or keep the score.
   - "New File Added" or "New Announcement": no row. Add a `school_news` line instead, by running
     the next Chrome scan, or by telling the user in the final line.
   Then run `python3 packs/student/tools/tracker.py upsert --from <that file> --source gmail`.
3. A notice email is a hint, not the truth. When a Chrome scan runs later, its dates win.
4. Never mark mail read, label it, or reply.

## Dropped syllabus files

1. List `school/<term>/_inbox/`. For each file, read it (PDF, Word, text, image).
2. Decide the class. A new class: pick its code by the same rule as the scan (the subject alone,
   like HIST, unless another class shares the subject; then subject and number, like ECON2240), and
   make `school/<term>/<code lowercased>/`.
3. Move the file into the class folder (it stays raw, never edited; add `updated-<date>` to the
   name if a syllabus is already there).
4. Write `overview.md` if the class has none, in the same shape the scan writes: a `Source:` and
   `Generated:` line, grade weights, graded work with no date, course arc and rules. No dates.
5. Every dated item in it goes on the tracker with `tracker.py add`.
6. Tell the user what was filed and what had no date.
