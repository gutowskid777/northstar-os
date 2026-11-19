#!/bin/bash
# turn-hook.sh: the one UserPromptSubmit hook. It rides next to every message the user sends.
#
# Why it exists: a rule read once at the start of a chat is buried by turn forty. This hook puts
# back only what fades mid-session, fresh from the files, a few lines long:
#   the long-term goal, this season's #1, the live move, the reply contract, and the drift check.
#
# Reads (never writes): brain/goals.md, brain/your-move.md, brain/rules.local.md (the block between
# <!-- reply-contract:start --> and <!-- reply-contract:end -->), brain/routines/config.json
# ("drift": {"mode": "flag" | "gate", "tell_phrases": [...]}).
# Strictness: "flag" (default) = one line, judged, once per chat. "gate" = a SHIP / UPKEEP / RABBIT
# verdict before any work, and RABBIT waits for the user to type "override".
# Never fails the turn: every path ends in exit 0. Works without python3 (a plainer fallback).
# Turn it off: remove the UserPromptSubmit block from .claude/settings.json.

ROOT="${CLAUDE_PROJECT_DIR:-}"
if [ -z "$ROOT" ] || [ ! -d "$ROOT/brain" ]; then
  ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." 2>/dev/null && pwd)"
fi
INPUT=""
[ -t 0 ] || INPUT=$(cat 2>/dev/null)

if command -v python3 >/dev/null 2>&1; then
  NS_ROOT="$ROOT" NS_INPUT="$INPUT" python3 - <<'PY' 2>/dev/null && exit 0
import datetime, json, os, re, sys

root, out = os.environ.get("NS_ROOT", "."), []
def read(rel):
    try:
        with open(os.path.join(root, rel), encoding="utf-8", errors="replace") as fh:
            return fh.read()
    except OSError:
        return ""
def section(text, head):
    m = re.search(r"^## " + head + r"[^\n]*\n(.*?)(?=^## |\Z)", text, re.M | re.S)
    return (m.group(0).split("\n", 1)[0], re.sub(r"<!--.*?-->", "", m.group(1), flags=re.S)) if m else ("", "")
def clean(s, n):
    s = " ".join(s.replace("**", "").split())
    return s if len(s) <= n else s[:n - 3].rstrip() + "..."
def unset(s):
    return not s or "not set yet" in s.lower()

try:
    prompt = (json.loads(os.environ.get("NS_INPUT") or "{}") or {}).get("prompt") or ""
except Exception:
    prompt = ""
low = prompt.lower()

goals = read("brain/goals.md")
_, longterm = section(goals, "Where I.?m going")
longterm = clean(next((p for p in re.split(r"\n\s*\n", longterm) if p.strip()), ""), 240)
season_head, season = section(goals, "This season")
m = re.search(r"^\s*1\.\s+(.+)$", season, re.M)
season1 = clean(m.group(1), 160) if m else ""
m = re.search(r"^1\.\s+(.+)$", read("brain/your-move.md"), re.M)
move = clean(m.group(1), 200) if m else ""

try:
    drift = json.loads(read("brain/routines/config.json") or "{}").get("drift") or {}
except Exception:
    drift = {}
mode = "gate" if str(drift.get("mode", "flag")).lower() == "gate" else "flag"
tells = drift.get("tell_phrases") or ["just this one", "real quick", "quick thing", "quick one", "not a rabbit hole",
    "not tryna", "before i leave", "before i go", "one more thing", "while i'm here", "while im here", "small thing",
    "might as well", "then i'll stop", "just gonna", "shouldn't take long", "super quick", "last thing"]

m = re.search(r"<!--\s*reply-contract:start\s*-->(.*?)<!--\s*reply-contract:end\s*-->", read("brain/rules.local.md"), re.S)
reply = clean(re.sub(r"<!--.*?-->", "", m.group(1), flags=re.S).replace("\n- ", " ").lstrip("- "), 500) if m else ""
if unset(reply):
    reply = ("Lead with the answer. Short by default: match length to the question, and expand only when asked. "
             "Plain words, no process narration, no restating what you just did.")

if unset(longterm):
    out.append("[every turn] Goals are not set yet (brain/goals.md is still the placeholder). Say so in one line "
               "and offer /setup. There is nothing to check drift against until then.")
else:
    out.append(f"[every turn] Long-term goal: {longterm}")
    line = f"This season #1: {season1.rstrip('.') if not unset(season1) else 'not set'}."
    if not unset(move):
        line += f" Live move: {move}"
    out.append(line)
    d = re.search(r"\d{4}-\d{2}-\d{2}", season_head) or re.search(r"[Rr]e-?cut[^\n]*?(\d{4}-\d{2}-\d{2})", season)
    if d:
        try:
            if datetime.date.fromisoformat(d.group(d.lastindex or 0)) < datetime.date.today():
                out.append(f"This season's re-cut date ({d.group(d.lastindex or 0)}) has passed: propose a re-cut at the next natural stop, never apply one.")
        except ValueError:
            pass
out.append(f"Reply: {reply}")

if not unset(longterm):
    onfoot = ("On-goal = serves the long-term goal directly, or through the chain in goals.md (How it feeds itself), "
              "or a this-season priority, or a dated real-world obligation. Drift = none of those.")
    if mode == "flag":
        out.append("Drift check: " + onfoot + " Small, local, reversible asks: just do them. A project the user "
                   "opened this chat on is already their pick: no drift line. Otherwise, if this ask drifts, say so in "
                   "one line and judge it (push back, or say why a side goal is worth it right now and name a "
                   "realistic path), then do what the user picks. Once per chat: never raise it again after they pick.")
    else:
        out.append("Drift gate (strict mode): before any work, open with one line. Gate: SHIP (on-goal), Gate: UPKEEP "
                   "(a Maintain-only item, bounded, must not delay the season's #1), or Gate: RABBIT (neither). " + onfoot +
                   " RABBIT: say it plainly, file the ask as a queue row, and do nothing else until the user types "
                   "\"override\". The user saying it is not a rabbit hole does not change the verdict.")
        if re.search(r"\boverride\b", low):
            out.append("The user typed override: the last RABBIT verdict is lifted for that ask. Do it.")

hit = next((t for t in tells if t and t.lower() in low), None)
if hit and not unset(longterm):
    if mode == "flag":
        out.append(f"Tell phrase in this message (\"{hit}\"): weigh the drift out loud before starting. It is a cue, not a verdict.")
    else:
        out.append(f"TRIPWIRE: this message says \"{hit}\". That phrasing is the detour pattern. Verdict first, work "
                   "second, and RABBIT stays RABBIT until the user types \"override\".")

short = re.sub(r"[\s;:.!?,-]", "", low)
if "tldr" in short and len(short) <= 14:
    out.append("The user typed tldr: the last reply was too long. Give it in five lines or fewer, then keep every "
               "later reply in this chat that short. Detail goes in a file, named once.")
elif len(low) <= 80 and re.search(r"\b(thanks|thank you|ok cool|perfect|that'?s all|i'?m done|all good|sounds good)\b|^ty\b|\bty$", low.strip()):
    out.append("Sounds like a wrap-up: if nothing is left open, retire this chat now (brain/routines/retire.md) without being asked.")
else:
    out.append("When the move this chat was opened for has shipped and nothing waits on the user, retire the chat in "
               "that reply (brain/routines/retire.md) instead of finding a next thing.")
print("\n".join(out))
PY
fi

# ---- fallback: no python3 (or it failed). Plainer, same contract. ---------------------------
LOW=$(printf '%s' "$INPUT" | tr '\n' ' ' | sed -n 's/.*"prompt"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\1/p' | tr '[:upper:]' '[:lower:]')
LONG=$(awk '/^## Where I.?m going/{f=1;next} /^## /{f=0} /<!--/{c=1} c{if(/-->/)c=0;next} f&&!/^[[:space:]]*$/{print;exit}' "$ROOT/brain/goals.md" 2>/dev/null | cut -c1-240)
S1=$(awk '/^## This season/{f=1;next} /^## /{f=0} f&&/^[[:space:]]*1\. /{print;exit}' "$ROOT/brain/goals.md" 2>/dev/null | sed 's/^[[:space:]]*1\. //; s/[*][*]//g; s/\.$//' | cut -c1-160)
MOVE=$(grep -m1 -E '^1\. ' "$ROOT/brain/your-move.md" 2>/dev/null | sed 's/^1\. //' | cut -c1-200)
case "$MOVE" in *"Not set yet"*) MOVE="" ;; esac
MODE=flag
grep -A4 '"drift"' "$ROOT/brain/routines/config.json" 2>/dev/null | grep -q '"mode"[[:space:]]*:[[:space:]]*"gate"' && MODE=gate
case "$LONG" in
  ""|*"Not set yet"*|*"not set yet"*)
    echo "[every turn] Goals are not set yet (brain/goals.md is still the placeholder). Say so in one line and offer /setup."
    LONG="" ;;
  *) echo "[every turn] Long-term goal: $LONG"
     echo "This season #1: ${S1:-not set}. Live move: ${MOVE:-not set}" ;;
esac
echo "Reply: lead with the answer, short by default, plain words, expand only when asked. (Fallback without python3: the contract in brain/rules.local.md was not read.)"
if [ -n "$LONG" ]; then
  if [ "$MODE" = gate ]; then
    echo "Drift gate (strict mode): before any work open with Gate: SHIP (serves the long-term goal, its chain, a this-season priority or a dated obligation), Gate: UPKEEP (Maintain only, bounded) or Gate: RABBIT (none). RABBIT: file a queue row and stop until the user types \"override\"."
  else
    echo "Drift check: on-goal = the long-term goal, its chain, a this-season priority, or a dated obligation. Small, local, reversible asks: just do them. A project the user opened this chat on is their pick: no line. Otherwise say a drift in one line, judge it, then do what the user picks, once per chat."
  fi
  if printf '%s' "$LOW" | grep -qE "just this one|real quick|quick thing|quick one|not a rabbit hole|not tryna|before i (leave|go)|one more thing|while i'?m here|small thing|might as well|then i'll stop|just gonna|shouldn't take long|super quick|last thing"; then
    echo "Tell phrase in this message: weigh the drift out loud before starting."
  fi
fi
SHORT=$(printf '%s' "$LOW" | tr -d ' ;:.!?,-')
case "$SHORT" in
  *tldr*) [ "${#SHORT}" -le 14 ] && echo "The user typed tldr: give the last reply in five lines or fewer, and keep later replies that short." ;;
esac
exit 0
