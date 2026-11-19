#!/usr/bin/env bash
# packs/student/fixtures/run-tests.sh: test the student pack on synthetic data, in a scratch COPY of the repo.
# It never touches the real repo's school/ folder or tracker: everything runs in a temp folder it prints.
#   bash packs/student/fixtures/run-tests.sh          
# Prints PASS or FAIL per step and exits 1 if any step failed.
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "$HERE/../../.." && pwd)"
WORK="$(mktemp -d "${TMPDIR:-/tmp}/northstar-student-test.XXXXXX")"
R="$WORK/repo"
FAILS=0

if command -v rsync >/dev/null 2>&1; then
  rsync -a --exclude .git --exclude _trash --exclude school --exclude '__pycache__' --exclude 'brain/credentials.md' --exclude '.env*' "$REPO/" "$R/"
else
  cp -R "$REPO" "$R"; mkdir -p "$WORK/not-copied"
  for x in .git school _trash brain/credentials.md; do [ -e "$R/$x" ] && mv "$R/$x" "$WORK/not-copied/"; done
fi
# a clean slate for the files this pack writes, whatever the real repo holds
mkdir -p "$R/_trash/test-reset"
for f in dashboard/data/tracker.json dashboard/data/today/school.json; do
  [ -e "$R/$f" ] && mv "$R/$f" "$R/_trash/test-reset/"
done
unset CLAUDE_PROJECT_DIR NORTHSTAR_ROOT
export TZ=America/New_York
export NORTHSTAR_DOWNLOADS="$WORK/Downloads"
export NORTHSTAR_VOICEMEMOS_DIR="$WORK/voice"
mkdir -p "$NORTHSTAR_DOWNLOADS" "$NORTHSTAR_VOICEMEMOS_DIR"
FX="$WORK/fixtures"
python3 "$R/packs/student/fixtures/make-fixtures.py" "$FX" >/dev/null
T="$R/packs/student/tools"
cd "$R" || exit 1
echo "scratch copy: $R"

step() {   # step "<name>" <command...>: PASS when the command exits 0
  local name="$1"; shift
  local out
  if out="$("$@" 2>&1)"; then echo "PASS  $name"; else echo "FAIL  $name"; echo "$out" | sed 's/^/      /' | tail -25; FAILS=$((FAILS+1)); fi
}
check() {  # check "<name>" "<python expression over j(path), ex(path), txt(path)>"
  step "$1" python3 -c "
import json, os, sys
R = '$R'
def j(p): return json.load(open(os.path.join(R, p)))
def ex(p): return os.path.exists(os.path.join(R, p))
def txt(p): return open(os.path.join(R, p)).read()
def row(i): return next(x for x in j('dashboard/data/tracker.json')['items'] if x['id'] == i)
ok = $2
sys.exit(0 if ok else 1)"
}

# 0. everything compiles
step "py_compile every .py" python3 -m py_compile "$R/packs/student/install.py" "$T"/*.py "$R/packs/student/fixtures/make-fixtures.py"
if command -v node >/dev/null 2>&1; then
  step "node --check canvas-scan.js" node --check "$T/canvas-scan.js"
  step "node --check gradescope-scan.js" node --check "$T/gradescope-scan.js"
  python3 "$T/canvas-ingest.py" js > "$WORK/scan.js"
  if out="$(node "$HERE/js-harness.js" "$WORK/scan.js" "$WORK/js-out.json" 2>&1)"; then echo "$out"; else echo "$out"; FAILS=$((FAILS+1)); fi
  for mode in fallback optin; do
    if out="$(node "$HERE/js-harness.js" "$WORK/scan.js" "$WORK/js-$mode.json" "$mode" 2>&1)"; then echo "$out"; else echo "$out"; FAILS=$((FAILS+1)); fi
  done
else
  echo "SKIP  node --check (node is not installed)"
fi

# 0b. the Python mirror of the scan's term and class-code rules
step "studentlib: codes, catch-all terms and the course pick match the browser script" python3 -c "
import sys; sys.path.insert(0, '$T'); import studentlib as L
from datetime import datetime, timezone
P = L.parse_code
assert P('BIO 1010') == ('BIO', '1010') and P('BIO1010') == ('BIO', '1010') and P('BIO-1010') == ('BIO', '1010')
assert P('BIO 1010 001') == ('BIO', '1010') and P('BIO 1010 (2026FA)') == ('BIO', '1010')
assert P('2026-2027 Campus Safety for New Students')[0] == 'CAMPUS' and P('Toolkit')[0] == 'TOOLKIT'
assert P('ART 300 (2026-2027)') == ('ART', '300') and P('Global-Programs ')[0] == 'GLOBAL' and P('Interdisciplinary')[0] == 'INTERDIS'
c = lambda i, code: {'id': i, 'course_code': code, 'name': code}
got = L.assign_codes([c(1, 'ECON 2100'), c(2, 'ECON 2240'), c(3, 'ECON 2600'), c(4, 'PSY 1101'), c(5, 'Toolkit')])
assert got == {'1': 'ECON2100', '2': 'ECON2240', '3': 'ECON2600', '4': 'PSY', '5': 'TOOLKIT'}, got
assert L.assign_codes([c(1, 'Lab'), c(2, 'Lab')]) == {'1': 'LAB', '2': 'LAB2'}
assert L.assign_codes([c(1, 'ECON 2100'), c(9, 'ECON 3000')], {'1': 'MICRO'}) == {'1': 'MICRO', '9': 'ECON3000'}
assert L.short_code('BIO 3000', '', {'BIO1010', 'HIST'}) == 'BIO3000' and L.short_code('CHEM 1100', '', {'BIO1010'}) == 'CHEM'
perp = {'id': 8, 'name': 'Perpetual Term', 'start_at': '2018-06-01T00:00:00Z', 'end_at': '2099-06-01T00:00:00Z'}
noend = {'id': 9, 'name': 'Ongoing', 'start_at': '2026-09-01T00:00:00Z', 'end_at': None}
fall = {'id': 7, 'name': 'Fall', 'start_at': '2026-08-21T00:00:00Z', 'end_at': '2027-01-16T00:00:00Z'}
assert L.catch_all(perp) and L.catch_all(noend) and not L.catch_all(fall)
now = datetime(2026, 11, 18, tzinfo=timezone.utc)
pool = [dict(c(1, 'BIO 1010'), term=fall), dict(c(2, 'Toolkit'), term=perp), dict(c(3, 'X 100'), term=perp), dict(c(4, 'Y 100'), term=noend)]
ch, how = L.choose_courses(pool, pool, None, now)
assert [x['id'] for x in ch] == [1] and how == 'term dates', ch
old = dict(fall, id=6, start_at='2026-01-10T00:00:00Z', end_at='2026-05-20T00:00:00Z')
pool2 = [dict(c(1, 'BIO 1010'), term=old), dict(c(2, 'A 1'), term=perp), dict(c(3, 'B 1'), term=perp), dict(c(4, 'C 1'), term=noend)]
ch, how = L.choose_courses(pool2, pool2, None, now)
assert [x['id'] for x in ch] == [1] and how == 'most common term', ch
"

# 1. install, twice (idempotent)
step "install.py --term fa26" python3 packs/student/install.py --term fa26
check "install made school/context.md, fa26/_inbox, workflows, archive, config entry" \
  "ex('school/context.md') and ex('school/fa26/_inbox') and ex('school/workflows/README.md') and ex('school/archive') and j('brain/routines/config.json')['packs']['student']['term'] == 'fa26'"
step "install.py again changes nothing" python3 packs/student/install.py --term fa26
if [ -f brain/tools/tree-check.py ]; then
  check "school root registered with tree-check (C2)" "'school' in j('brain/tree.json')['roots']"
else
  echo "SKIP  tree-check registration (brain/tools/tree-check.py not in this copy)"
fi

# 2. js prints the script with the KNOWN map injected
step "canvas-ingest.py js has KNOWN and CODES in front" bash -c "python3 '$T/canvas-ingest.py' js | head -2 | grep -q __northstarKnown && python3 '$T/canvas-ingest.py' js --courses 1001,1002 | grep -q '__northstarCourses = \[1001, 1002\]'"

# 3. the first scan, found in Downloads the way the browser leaves it
cp "$FX/canvas-scan-1.json" "$NORTHSTAR_DOWNLOADS/canvas-scan-20261117T140000Z.json"
step "canvas ingest (first scan)" python3 "$T/canvas-ingest.py" ingest
check "class folders BIO1010, BIO2200, HIST, buckets made only where files landed" \
  "all(ex(f'school/fa26/{c}/overview.md') for c in ('bio1010','bio2200','hist')) and not ex('school/fa26/bio2200/submitted')"
check "files bucketed (lecture, homework/<assignment>, exams/exam1, announcements, readings, syllabus in class root)" \
  "ex('school/fa26/bio1010/lectures/Lecture 1 Cells.pdf') and ex('school/fa26/bio1010/homework/problem-set-2/Problem Set 2.pdf') and ex('school/fa26/bio1010/exams/exam1/Exam 1 Practice.pdf') and ex('school/fa26/bio1010/announcements/Lab safety rules.pdf') and ex('school/fa26/bio2200/readings/Chapter 3.pdf') and ex('school/fa26/bio2200/Genetics Syllabus Fall.pdf')"
check "big file and locked file left on Canvas, unknown file guessed into lectures" \
  "not ex('school/fa26/bio2200/lectures/Lecture recording.mp4') and not ex('school/fa26/hist/lectures/Answer key.pdf') and ex('school/fa26/bio1010/lectures/misc-0042.pdf') and j('school/fa26/scan-manifest.json')['files']['c:9004']['guessed_bucket']"
check "announcements.md newest first, syllabus page saved raw" \
  "txt('school/fa26/bio1010/announcements/announcements.md').index('Lab safety') < txt('school/fa26/bio1010/announcements/announcements.md').index('Welcome') and ex('school/fa26/bio1010/syllabus-canvas-page.md')"
check "overview.md: BIO1010 from the syllabus page, BIO2200 from the syllabus file, HIST a no-syllabus stub" \
  "'Source: school/fa26/bio1010/syllabus-canvas-page.md' in txt('school/fa26/bio1010/overview.md') and 'Genetics Syllabus Fall.pdf' in txt('school/fa26/bio2200/overview.md') and 'No syllabus was found' in txt('school/fa26/hist/overview.md')"
check "graded work with no date found (BIO1010 participation, BIO2200 labs, HIST reading responses)" \
  "set(j('school/fa26/scan-manifest.json')['last_result']['graded_work_with_no_date']) == {'BIO1010','BIO2200','HIST'}"
check "manifest has no links" "'public-fixture' not in txt('school/fa26/scan-manifest.json')"
check "tracker: 8 dated published rows, no draft, statuses graded/submitted/missing/todo, no scores" \
  "len(j('dashboard/data/tracker.json')['items']) == 8 and row('canvas-5001')['status'] == 'graded' and row('canvas-6001')['status'] == 'submitted' and row('canvas-6005')['status'] == 'missing' and row('canvas-5002')['status'] == 'todo' and not any('score' in x for x in j('dashboard/data/tracker.json')['items']) and set(j('dashboard/data/tracker.json')['items'][0]) == {'id','class','title','type','due','due_time','status','starred','source','url','note','user_touched'}"
check "tracker classes BIO1010 BIO2200 HIST with colors" "[c['code'] for c in j('dashboard/data/tracker.json')['classes']] == ['BIO1010','BIO2200','HIST'] and all(1 <= c['color'] <= 8 for c in j('dashboard/data/tracker.json')['classes'])"
check "today/school.json (C5) has file and announcement news" \
  "{n['kind'] for n in j('dashboard/data/today/school.json')['school_news']} >= {'file','announcement','missing'} and j('dashboard/data/today/school.json')['source'] == 'school'"
check "the processed download moved out of Downloads into _trash/" \
  "not os.listdir('$NORTHSTAR_DOWNLOADS') and any('canvas-scan-20261117' in f for d, _, fs in os.walk(os.path.join(R, '_trash', 'school')) for f in fs)"

# 4. the user touches a row, then the next scan moves its date
step "tracker set-status canvas-5002 submitted (user touched)" python3 "$T/tracker.py" set-status canvas-5002 submitted
step "tracker star canvas-7002" python3 "$T/tracker.py" star canvas-7002
echo "my own line" >> school/fa26/bio1010/overview.md
cp "$FX/canvas-scan-2.json" "$NORTHSTAR_DOWNLOADS/canvas-scan-20261118T140000Z.json"
step "canvas ingest (second scan)" python3 "$T/canvas-ingest.py" ingest
check "touched row kept its status, and its moved date was carried" \
  "row('canvas-5002')['status'] == 'submitted' and row('canvas-5002')['user_touched'] and row('canvas-5002')['due'] == '2026-11-21'"
check "starred row kept its star, its date moved" "row('canvas-7002')['starred'] and row('canvas-7002')['due'] == '2026-11-22'"
check "newly graded carried, new assignment added, row gone from Canvas kept" \
  "row('canvas-6001')['status'] == 'graded' and row('canvas-7004')['due'] == '2026-12-04' and row('canvas-5003')['title'] == 'Exam 1'"
check "news: due-change and grade lines" \
  "{'due-change','grade'} <= {n['kind'] for n in j('dashboard/data/today/school.json')['school_news']}"
check "new file filed, replaced file's old copy in _trash, overview not rewritten" \
  "ex('school/fa26/bio1010/lectures/Lecture 2 DNA.pdf') and any('replaced' in d for d in os.listdir(os.path.join(R, '_trash', 'school'))) and txt('school/fa26/bio1010/overview.md').rstrip().endswith('my own line')"
check "a syllabus that turned up later replaced the HIST stub overview (stub kept in _trash)" \
  "'Source: school/fa26/hist/HIST 1500 Syllabus.pdf' in txt('school/fa26/hist/overview.md') and any('overview-stub' in d for d in os.listdir(os.path.join(R, '_trash', 'school')))"
step "a sync never moves a status backward (graded row offered todo)" bash -c "echo '[{\"id\":\"canvas-6001\",\"class\":\"BIO2200\",\"title\":\"PS 1\",\"status\":\"todo\"}]' > '$WORK/back.json' && python3 '$T/tracker.py' upsert --from '$WORK/back.json' >/dev/null"
check "canvas-6001 is still graded" "row('canvas-6001')['status'] == 'graded'"
step "canvas-ingest.py status" python3 "$T/canvas-ingest.py" status
step "ingest with nothing in Downloads says so and exits 0" bash -c "python3 '$T/canvas-ingest.py' ingest | grep -q 'nothing to ingest'"

# 5. Gradescope
step "gradescope-ingest.py js prints the script" bash -c "python3 '$T/gradescope-ingest.py' js | grep -q __northstarGs"
cp "$FX/gradescope-scan.json" "$NORTHSTAR_DOWNLOADS/gradescope-scan-20261118T140500Z.json"
step "gradescope ingest" python3 "$T/gradescope-ingest.py" ingest
check "Gradescope: BIO 2200 matched to BIO2200 (PS 1 not duplicated), missing past the late window, new CHEM class" \
  "len([x for x in j('dashboard/data/tracker.json')['items'] if x['class']=='BIO2200' and x['title']=='PS 1']) == 1 and row('gs-82')['status'] == 'missing' and row('gs-82')['class'] == 'BIO2200' and row('gs-83')['status'] == 'todo' and row('gs-91')['class'] == 'CHEM' and row('gs-91')['status'] == 'submitted'"

# 6. the calendar feed fallback
step "tracker from-ics (calendar feed)" python3 "$T/tracker.py" from-ics "$FX/calendar.ics"
check "ics: moved the touched row's date by assignment id, kept its status, added the event and a new class" \
  "row('canvas-5002')['due'] == '2026-11-23' and row('canvas-5002')['status'] == 'submitted' and any(x['title']=='Essay workshop' and x['class']=='HIST' and x['due']=='2026-11-19' for x in j('dashboard/data/tracker.json')['items']) and any(c['code']=='ART' for c in j('dashboard/data/tracker.json')['classes'])"
N_BEFORE=$(python3 -c "import json;print(len(json.load(open('$R/dashboard/data/tracker.json'))['items']))")
step "from-ics twice adds nothing" python3 "$T/tracker.py" from-ics "$FX/calendar.ics"
check "row count unchanged after the repeat" "len(j('dashboard/data/tracker.json')['items']) == $N_BEFORE"
step "tracker add (manual row)" python3 "$T/tracker.py" add --class HIST --title "Museum visit" --due 2026-11-30 --type other
step "tracker list --due 7" python3 "$T/tracker.py" list --due 7
step "tracker list --all --json parses" bash -c "python3 '$T/tracker.py' list --all --json | python3 -c 'import json,sys; json.load(sys.stdin)'"
step "tracker upsert --from (a list of rows)" bash -c "echo '[{\"class\":\"HIST\",\"title\":\"Museum visit\",\"due\":\"2026-12-01\"}]' > '$WORK/rows.json' && python3 '$T/tracker.py' upsert --from '$WORK/rows.json' | grep -q '1 moved'"

# 7. lecture transcripts (fake Voice Memos recording)
cp "$FX/voice-memo/"*.m4a "$NORTHSTAR_VOICEMEMOS_DIR/"
cp "$FX/schedule.json" school/fa26/schedule.json
step "lecture-transcript.py list shows the recording matched to BIO1010" bash -c "python3 '$T/lecture-transcript.py' list --days 100000 | grep -q 'transcript.*BIO1010'"
step "lecture-transcript.py pull" bash -c "python3 '$T/lecture-transcript.py' pull '20261118 101500-FIXTURE1.m4a' | grep -q helicase"
step "lecture-transcript.py file <rec> auto <topic>" python3 "$T/lecture-transcript.py" file "20261118 101500-FIXTURE1.m4a" auto "dna replication"
check "transcript filed under bio/lectures with the dated name" "'helicase' in txt('school/fa26/bio1010/lectures/2026-11-18-dna-replication-raw-transcript.txt')"

# 8. token-scan without a token gives the plain message, and the check passes
step "token-scan with no token explains itself" bash -c "python3 '$T/canvas-ingest.py' token-scan --host https://canvas.example.edu | grep -q 'No CANVAS_TOKEN'"
if [ -f "$HERE/fake-canvas.py" ]; then
  PORT=$(python3 -c 'import socket;s=socket.socket();s.bind(("127.0.0.1",0));print(s.getsockname()[1])')
  python3 "$HERE/fake-canvas.py" "$PORT" >/dev/null 2>&1 &
  FAKE=$!
  sleep 1
  mkdir -p "$R/brain"; echo "CANVAS_TOKEN=fixture-token" >> "$R/brain/credentials.md"
  step "token-scan against a local fake Canvas" python3 "$T/canvas-ingest.py" token-scan --host "http://127.0.0.1:$PORT"
  check "token-scan filed a new file the same way" "ex('school/fa26/hist/lectures/Week 9 slides.pdf')"
  check "token-scan skipped the perpetual-term trainings and the no-end-date course" \
    "{2001, 2002, 2003} <= {c['id'] for c in j('school/fa26/scan-manifest.json')['last_result']['other_courses_seen']} and not ex('school/fa26/campus') and not ex('school/fa26/toolkit')"
  if [ -f "$WORK/js-out.json" ]; then
    # the browser script's own output, with its file links pointed at the local server: a real urllib download
    python3 -c "
import json; d = json.load(open('$WORK/js-out.json'))
for f in d['files']:
    if f.get('download_url'): f['download_url'] = 'http://127.0.0.1:$PORT/download/9301'
json.dump(d, open('$NORTHSTAR_DOWNLOADS/canvas-scan-20261118T150000Z.json', 'w'))"
    step "ingest the browser script's own output (real downloads from the local server)" python3 "$T/canvas-ingest.py" ingest
    check "its courses clash with saved codes, so they became BIO1010-2 and BIO2200-2, files downloaded, syllabus PDF by its link label in the class folder, the KNOWN file skipped" \
      "row('canvas-901')['class'] == 'BIO1010-2' and row('canvas-901')['status'] == 'graded' and ex('school/fa26/bio1010-2/lectures/file-503.pdf') and open(os.path.join(R, 'school/fa26/bio1010-2/lectures/file-503.pdf'), 'rb').read().startswith(b'%PDF') and ex('school/fa26/bio1010-2/file-501.pdf') and 'file-501.pdf' in txt('school/fa26/bio1010-2/overview.md') and not any('file-504' in v['local'] for v in j('school/fa26/scan-manifest.json')['files'].values())"
  fi
  kill "$FAKE" 2>/dev/null; wait "$FAKE" 2>/dev/null
fi
# 9. rename a class to the student's own short code
step "rename-class refuses a code that is taken" bash -c "! python3 '$T/canvas-ingest.py' rename-class BIO2200 HIST"
step "rename-class BIO2200 GENETICS" python3 "$T/canvas-ingest.py" rename-class BIO2200 GENETICS
check "renamed everywhere: folder, manifest, tracker rows and classes, today news; nothing under the old code" \
  "ex('school/fa26/genetics/overview.md') and not ex('school/fa26/bio2200') and txt('school/fa26/genetics/overview.md').startswith('# GENETICS:') and j('school/fa26/scan-manifest.json')['classes']['1002']['code'] == 'GENETICS' and all(v['local'].startswith('school/fa26/genetics/') for v in j('school/fa26/scan-manifest.json')['files'].values() if v['class'] == 'GENETICS') and row('canvas-6001')['class'] == 'GENETICS' and row('gs-82')['class'] == 'GENETICS' and 'BIO2200' not in [c['code'] for c in j('dashboard/data/tracker.json')['classes']] and not any(n['class'] == 'BIO2200' for n in j('dashboard/data/today/school.json')['school_news'])"
cp "$FX/canvas-scan-2.json" "$NORTHSTAR_DOWNLOADS/canvas-scan-20261119T140000Z.json"
step "a scan after the rename" python3 "$T/canvas-ingest.py" ingest
check "the scan kept the new code (no BIO2200 folder or rows came back)" \
  "not ex('school/fa26/bio2200') and not any(x['class'] == 'BIO2200' for x in j('dashboard/data/tracker.json')['items'])"
step "js after the rename injects the new code" bash -c "python3 '$T/canvas-ingest.py' js | head -2 | grep -q '\"1002\":\"GENETICS\"'"
step "install.py --check" python3 packs/student/install.py --check
if [ -f brain/tools/tree-check.py ]; then
  step "tree-check --all: nothing under school/ is a stray or empty" bash -c "! python3 brain/tools/tree-check.py --all --tsv | grep '^school/'"
fi
step "install.py --remove keeps school/" bash -c "python3 packs/student/install.py --remove && test -f school/context.md && python3 packs/student/install.py --term fa26 >/dev/null"

echo
if [ "$FAILS" -eq 0 ]; then echo "ALL PASS"; else echo "$FAILS FAILED"; fi
echo "scratch folder (a temp folder, outside the repo): $WORK"
[ "$FAILS" -eq 0 ]
