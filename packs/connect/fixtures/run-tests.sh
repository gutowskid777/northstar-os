#!/usr/bin/env bash
# packs/connect/fixtures/run-tests.sh: the connect pack's tools, offline, on invented data.
# Runs in a scratch COPY of the repo (never the real one). Prints PASS or FAIL per step and exits 1 on any FAIL.
# The routines themselves need real connectors in a chat, so they are not run here.
#
# Usage: bash packs/connect/fixtures/run-tests.sh
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(cd "$HERE/../../.." && pwd)"
SCRATCH="$(mktemp -d "${TMPDIR:-/tmp}/northstar-connect-test.XXXXXX")"
export PYTHONDONTWRITEBYTECODE=1
fails=0
pass() { echo "PASS  $1"; }
fail() { echo "FAIL  $1"; fails=$((fails + 1)); }
check() { if eval "$2"; then pass "$1"; else fail "$1"; fi; }

cp -R "$REPO" "$SCRATCH/repo"
R="$SCRATCH/repo"
cd "$R" || exit 1
export CLAUDE_PROJECT_DIR="$R"
T="python3 packs/connect/tools"
D="dashboard/data/today"
echo "scratch copy: $R"

# install
python3 packs/connect/install.py > /dev/null
python3 packs/connect/install.py > /dev/null
check "install creates dashboard/data/today/ and records the pack (twice, idempotent)" \
  '[ -d $D ] && python3 -c "import json;c=json.load(open(\"brain/routines/config.json\"));assert \"connect\" in c[\"packs\"]"'
check "install --check runs" 'python3 packs/connect/install.py --check > /dev/null'

# registry
check "empty registry: gmail is not on" '! $T/connectors.py on gmail > /dev/null'
python3 - <<'PY'
p = "brain/connectors.md"; s = open(p).read()
s = s.replace("| (none yet) | off | | | run /connect to fill this table | never without a yes |",
  "| gmail | on | search_threads, get_thread | inbox, last 7 days | needs-you scan | never without a yes |\n"
  "| slack | off | slack_search | DMs and mentions | needs-you scan | never without a yes |")
open(p, "w").write(s)
PY
check "registry: gmail on, slack off" '$T/connectors.py on gmail > /dev/null && ! $T/connectors.py on slack > /dev/null'

# today.py save: a good piece
$T/today.py save gmail "$HERE/gmail-good.json" > "$SCRATCH/s1.out" 2>&1
check "save: a good piece is saved" 'grep -q "saved dashboard/data/today/gmail.json: 2 needs_you, 2 school_news" "$SCRATCH/s1.out"'
check "save: a missing id is filled in" 'grep -q "\"gmail-2\"" $D/gmail.json'

# a long body gets cut
$T/today.py save gmail "$HERE/gmail-long-body.json" > "$SCRATCH/s2.out" 2>&1
check "save: a pasted message body is cut to its first line" \
  'grep -q "\"line\": \"I wanted to follow up on the lease.\"" $D/gmail.json && ! grep -q "landlord\|Thanks so much" $D/gmail.json && grep -q "cut to one line" "$SCRATCH/s2.out"'
check "save: an over-long line is capped at 140 characters" \
  'python3 -c "import json;d=json.load(open(\"$D/gmail.json\"));assert all(len(r[\"line\"])<=143 and len(r[\"who\"])<=63 for r in d[\"needs_you\"])"'

# unknown keys are refused and nothing is written
before="$(cksum < $D/gmail.json)"
$T/today.py save gmail "$HERE/gmail-unknown-key.json" > "$SCRATCH/s3.out" 2>&1; rc=$?
check "save: an unknown key in a row (a body field) is refused" '[ $rc = 2 ] && grep -q "unknown key(s) in needs_you\[0\]: body" "$SCRATCH/s3.out"'
$T/today.py save gmail "$HERE/top-unknown-key.json" > "$SCRATCH/s4.out" 2>&1; rc=$?
check "save: an unknown key at the top is refused" '[ $rc = 2 ] && grep -q "raw_threads" "$SCRATCH/s4.out"'
$T/today.py save gmail "$HERE/bad-kind.json" > "$SCRATCH/s5.out" 2>&1; rc=$?
check "save: a school_news kind outside the list is refused" '[ $rc = 2 ]'
check "save: a refused piece wrote nothing" '[ "$(cksum < $D/gmail.json)" = "$before" ]'
echo '{"source": "slack", "needs_you": []}' | $T/today.py save gmail - > "$SCRATCH/s6.out" 2>&1; rc=$?
check "save: a piece that names another source is refused" '[ $rc = 2 ]'
python3 -c "
import json; rows=[{'who':'P%d'%i,'line':'x'} for i in range(30)]
print(json.dumps({'needs_you': rows}))" | $T/today.py save bulk - > "$SCRATCH/s7.out" 2>&1
check "save: lists are capped (30 rows in, 15 kept)" 'python3 -c "import json;assert len(json.load(open(\"$D/bulk.json\"))[\"needs_you\"])==15"'
$T/today.py clear bulk > /dev/null
check "clear: empties the piece, keeps the file" '[ -f $D/bulk.json ] && python3 -c "import json;assert json.load(open(\"$D/bulk.json\"))[\"needs_you\"]==[]"'

# clash check plus calendar save
cp "$HERE/tracker.json" dashboard/data/tracker.json
$T/clash.py "$HERE/calendar-week.json" | $T/today.py save calendar - > "$SCRATCH/c1.out" 2>&1
check "clash: two events at once are flagged" 'grep -q "Team standup overlaps Dentist" $D/calendar.json'
check "clash: an exam on a packed day is flagged" 'grep -q "Exam 2 exam on a packed day (4 events" $D/calendar.json'
check "clash: the all-day event is kept and never clashes" 'grep -q "Family visit" $D/calendar.json && ! grep -q "Family visit overlaps" $D/calendar.json'
$T/clash.py "$D/calendar.json" | $T/today.py save calendar - > /dev/null 2>&1
check "clash: a rerun does not double the clash lines" '[ "$(grep -c "overlaps" $D/calendar.json)" = 1 ]'

# the merged Today
$T/today.py save slack "$HERE/slack.json" > /dev/null
$T/today.py save gmail "$HERE/gmail-good.json" > /dev/null
$T/today.py show > "$SCRATCH/show.out"
sed 's/^/      /' "$SCRATCH/show.out"
check "show: merges gmail, slack and calendar pieces" \
  'grep -q "Rae Okoro" "$SCRATCH/show.out" && grep -q "Dana Wells" "$SCRATCH/show.out" && grep -q "Team standup" "$SCRATCH/show.out" && grep -q "School news" "$SCRATCH/show.out"'

check "the real repo got no Today pieces from this test" '[ ! -f "$REPO/dashboard/data/today/bulk.json" ]'
echo
if [ "$fails" = 0 ]; then echo "ALL PASS (scratch copy left at $R)"; else echo "$fails FAILED (scratch copy left at $R)"; fi
[ "$fails" = 0 ]
