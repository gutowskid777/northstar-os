#!/usr/bin/env bash
# packs/footprint/fixtures/run-tests.sh: the whole footprint pipeline, offline, on invented data.
# Runs in a scratch COPY of the repo (never the real one), with NORTHSTAR_FAKE_LLM so no model is ever called.
# Prints PASS or FAIL per step and exits 1 if any step failed. Leaves the scratch copy in your temp folder and
# prints its path, so you can look at what it built.
#
# Usage: bash packs/footprint/fixtures/run-tests.sh
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(cd "$HERE/../../.." && pwd)"
SCRATCH="$(mktemp -d "${TMPDIR:-/tmp}/northstar-footprint-test.XXXXXX")"
export PYTHONDONTWRITEBYTECODE=1
fails=0
pass() { echo "PASS  $1"; }
fail() { echo "FAIL  $1"; fails=$((fails + 1)); }
check() { if eval "$2"; then pass "$1"; else fail "$1"; fi; }

cp -R "$REPO" "$SCRATCH/repo"
R="$SCRATCH/repo"
cd "$R" || exit 1
export CLAUDE_PROJECT_DIR="$R"
export NORTHSTAR_FAKE_LLM="$HERE/llm"
export NORTHSTAR_CHATS_DIR="$HERE/chats"
export NORTHSTAR_CHATS_SETTLE_MIN=0
export NORTHSTAR_NOTES_JSON="$HERE/notes.json"
export NORTHSTAR_CHAT_DB="$SCRATCH/chat.db"
T="python3 packs/footprint/tools"
K="brain/knowledge"

# The core's run log and folder-law tools. If the core has not shipped them yet, use tiny stand-ins (scratch only).
if [ ! -f brain/tools/runlog.py ]; then
  printf 'import sys\nprint("stand-in runlog:", " ".join(sys.argv[1:]))\n' > brain/tools/runlog.py
  echo "note  brain/tools/runlog.py missing: using a stand-in in the scratch copy"
fi
if [ ! -f brain/tools/tree-check.py ]; then
  printf 'import sys\nprint("stand-in tree-check:", " ".join(sys.argv[1:]))\n' > brain/tools/tree-check.py
  echo "note  brain/tools/tree-check.py missing: using a stand-in in the scratch copy"
fi
mkdir -p projects/trailmark && cp "$HERE/written/projects/trailmark/context.md" projects/trailmark/context.md
python3 "$HERE/make_chatdb.py" "$SCRATCH/chat.db" >/dev/null

echo "scratch copy: $R"

# 1. install
python3 packs/footprint/install.py > "$SCRATCH/install.out" 2>&1
check "install creates the tree and the private .gitignore" \
  '[ -d $K/people ] && [ -d $K/_raw ] && [ -f $K/README.md ] && grep -q "^_raw/" $K/.gitignore'
python3 packs/footprint/install.py > /dev/null 2>&1
check "install is idempotent (second run, same config)" \
  'python3 -c "import json;c=json.load(open(\"brain/routines/config.json\"));assert c[\"packs\"][\"footprint\"][\"leave_out\"]==[\"romance\"]"'
check "install --check reports clean" 'python3 packs/footprint/install.py --check > /dev/null'
check "romance is left out by default" '$T/privacy.py topics | grep -q romance'

# 2. estimates write nothing
$T/dump_written.py --estimate > "$SCRATCH/est.out" && $T/dump_chats.py --estimate >> "$SCRATCH/est.out" \
  && $T/dump_notes.py --estimate >> "$SCRATCH/est.out" && $T/dump_imessage.py --estimate >> "$SCRATCH/est.out"
sed 's/^/      /' "$SCRATCH/est.out"
check "estimate prints counts for all four local sources" '[ "$(grep -c "model calls" "$SCRATCH/est.out")" = 4 ]'
check "estimate wrote nothing to _raw/" '[ -z "$(find $K/_raw -type f)" ]'
check "imessage estimate counts 3 people, group chat off" 'grep -q "imessage: 3 people" "$SCRATCH/est.out"'

# 3. turn sources on, one at a time, and dump
for s in written chats notes imessage; do $T/settings.py on $s > /dev/null; done
$T/dump_imessage.py --pick > /dev/null
sed -i.orig -e 's/+15550100101 /+15550100101 = Priya Shah /' -e 's/+15550100202 /+15550100202 = Alex Kim /' \
  -e 's/marcus.hale@example.com /marcus.hale@example.com = Marcus Hale /' $K/_build/imessage-pick.md
$T/dump_written.py > /dev/null && $T/dump_chats.py > /dev/null && $T/dump_notes.py > /dev/null && $T/dump_imessage.py > /dev/null
check "dumps wrote all four sources" '[ -d $K/_raw/written ] && ls $K/_raw/chats/*.txt >/dev/null && [ "$(ls $K/_raw/notes | wc -l | tr -d " ")" = 3 ] && [ -d $K/_raw/imessage/priya-shah ]'
check "chat dump kept typed text, skipped tool output and injected text" \
  'grep -q "USER: I decided" $K/_raw/chats/*.txt && ! grep -q "tool output that must be skipped\|injected text" $K/_raw/chats/*.txt'
check "locked note skipped" '! ls $K/_raw/notes | grep -q locked'
check "imessage: group chat never read" '! grep -rq "group chat message" $K/_raw/imessage'
check "imessage: text inside attributedBody decoded" 'grep -rq "bike co-op" $K/_raw/imessage/priya-shah'
check "pick file names used for folders" '[ -d $K/_raw/imessage/alex-kim ] && [ -d $K/_raw/imessage/marcus-hale ]'
check "dump state files written" '[ -f $K/_build/dump-imessage-state.json ] && [ -f $K/_build/dump-chats-state.json ]'

# 4. extract within the budget
$T/extract.py all --dry-run > "$SCRATCH/dry.out"
check "extract --dry-run sends nothing" '[ ! -f $K/_build/chats-facts.jsonl ] && grep -q "Nothing sent" "$SCRATCH/dry.out"'
$T/extract.py all --max-calls 2 > "$SCRATCH/cap.out"
check "extract stops cleanly at --max-calls 2 and says what is left" 'grep -q "Stopped at the cap: 2 of 2 calls used" "$SCRATCH/cap.out"'
$T/extract.py all --max-calls 100 > "$SCRATCH/ext.out"
check "extract finishes the rest" 'grep -q "nothing left to read" "$SCRATCH/ext.out"'
check "the card number never reached the facts store" '! grep -rq "4242" $K/_build/*-facts.jsonl'
$T/extract.py all > "$SCRATCH/ext2.out"
check "extract rerun reads nothing again (0 calls)" 'grep -q "Done: 0 calls, 0 new facts" "$SCRATCH/ext2.out"'

# 5. merge, privacy, idempotency
$T/merge.py > "$SCRATCH/merge1.out"
TREE="$K/people $K/projects $K/decisions $K/facts $K/timeline"
check "merge built people, projects, decisions, facts, timeline" \
  '[ -f $K/people/priya-shah.md ] && [ -f $K/people/marcus-hale.md ] && ls $K/projects/*.md >/dev/null && ls $K/decisions/2026-*.md >/dev/null && ls $K/facts/*.md >/dev/null && [ -f $K/timeline/2026.md ]'
check "privacy: the fake card number is not in the tree" '! grep -rq "4242" $TREE && grep -rq "\[redacted\]" $TREE'
check "privacy: the held-back romance line is not in the tree" '! grep -rqi "kissed" $TREE'
check "privacy: the held-back line is listed in _build/held.json" 'grep -q "topic:romance" $K/_build/held.json'
check "privacy: the rest of that person stays (platonic lines kept)" 'grep -q "climbing" $K/people/alex-kim.md'
check "near-duplicate from two sources folded into one line" '[ "$(grep -c "beta test" $K/people/priya-shah.md)" = 1 ]'
check "every tree line carries a [source date] tag (index files aside)" \
  '! cat $(find $TREE -name "*.md" -not -name "_*") | grep "^- " | grep -vq "\[[^]]*[0-9]\{4\}-[0-9]\{2\}[^]]*\]$"'
sum1="$(cat $(find $TREE -name '*.md' | sort) | cksum)"
lines1="$(grep -rh '^- ' $TREE | wc -l | tr -d ' ')"
python3 - "$K/people/priya-shah.md" <<'PY'
import sys, re
p = sys.argv[1]; s = open(p).read()
s = re.sub(r"<!-- keep -->.*?<!-- /keep -->", "<!-- keep -->\nhow to talk to them: short texts, she replies fast\n<!-- /keep -->", s, flags=re.S)
open(p, "w").write(s)
PY
$T/merge.py > "$SCRATCH/merge2.out"
lines2="$(grep -rh '^- ' $TREE | wc -l | tr -d ' ')"
check "merge twice: no duplicate lines ($lines1 then $lines2)" '[ "$lines1" = "$lines2" ] && [ -z "$(grep -rh "^- " $TREE | sort | uniq -d)" ]'
check "merge keeps the user's own keep block" 'grep -q "she replies fast" $K/people/priya-shah.md'
$T/settings.py leave-out add health > /dev/null
$T/merge.py > /dev/null
sum3="$(cat $(find $TREE -name '*.md' -not -name priya-shah.md | sort) | cksum)"
$T/merge.py > /dev/null
sum4="$(cat $(find $TREE -name '*.md' -not -name priya-shah.md | sort) | cksum)"
check "merge rerun leaves every file byte for byte the same" '[ "$sum3" = "$sum4" ]'

# 5b. connectors tier and the optional privacy model check
$T/settings.py on connectors > /dev/null
$T/dump_connectors.py add gmail "$HERE/connectors-gmail.json" > /dev/null
c1="$(cksum < $K/_raw/connectors/gmail/2026-09.txt)"
$T/dump_connectors.py add gmail "$HERE/connectors-gmail.json" > /dev/null
check "connectors: the same items added twice change nothing" '[ "$(cksum < $K/_raw/connectors/gmail/2026-09.txt)" = "$c1" ] && [ "$($T/dump_connectors.py since gmail)" = 2026-09-14 ]'
$T/extract.py connectors > /dev/null && $T/merge.py > /dev/null
check "privacy: a doubtful line (a weak word like love) is held back by default" '! grep -rq "would love to join" $TREE && grep -q "doubtful, held to be safe" $K/_build/held.json'
$T/settings.py set privacy_model_check true > /dev/null
$T/merge.py > "$SCRATCH/merge-judge.out"
check "privacy: with the model check on, a not-romantic verdict lets it in, cached" 'grep -rq "would love to join" $K/people/dana-wells.md && grep -q "false" $K/_build/privacy-judged.json'
$T/settings.py set privacy_model_check false > /dev/null

# 6. index under the cap
$T/index.py > "$SCRATCH/index.out"
n="$(wc -l < $K/INDEX.md | tr -d ' ')"
check "INDEX.md written within 80 lines ($n)" '[ "$n" -le 80 ] && grep -q "How to use it" $K/INDEX.md'

# 7. selftest and the weekly refresh
$T/selftest.py > "$SCRATCH/self.out"; rc=$?
sed 's/^/      /' "$SCRATCH/self.out"
check "selftest passes" '[ $rc = 0 ]'
$T/refresh.py > "$SCRATCH/refresh.out" 2>&1
check "weekly refresh with nothing new spends 0 calls and says so" 'grep -q "nothing new (0 calls" "$SCRATCH/refresh.out"'
check "refresh wrote a run-log line (job footprint-refresh)" \
  'grep -q "footprint-refresh" dashboard/data/runs.json 2>/dev/null || grep -q "stand-in runlog" "$SCRATCH/refresh.out"'

# 8. llm.py with no claude command on the PATH gives the plain message
out="$(env -u NORTHSTAR_FAKE_LLM PATH=/usr/bin:/bin python3 packs/footprint/tools/llm.py ask "hi" 2>&1)"
check "llm.py without the claude command says how to install it" 'echo "$out" | grep -q "was not found. Install Claude Code"'

# 9. nothing touched the real repo
check "the real repo has no brain/knowledge/ from this test" '[ ! -d "$REPO/brain/knowledge/_raw" ]'

echo
if [ "$fails" = 0 ]; then echo "ALL PASS (scratch copy left at $R)"; else echo "$fails FAILED (scratch copy left at $R)"; fi
[ "$fails" = 0 ]
