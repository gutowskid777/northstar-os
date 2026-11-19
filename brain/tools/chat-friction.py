#!/usr/bin/env python3
"""chat-friction.py: your own corrections from recent chats, so rule changes come from evidence.

A rule nobody broke is a guess. This lists the messages where you corrected the assistant, repeated
an ask, told it to stop, or sounded frustrated, so the weekly review can propose at most one rule
change that fixes something that actually happened.

  python3 brain/tools/chat-friction.py                  last 7 days, flagged messages only
  python3 brain/tools/chat-friction.py --days 14 --all  every message of yours, flagged ones marked
  python3 brain/tools/chat-friction.py --out FILE       write the report to a file instead
  python3 brain/tools/chat-friction.py --dir PATH       read transcripts from another folder (fixtures)
  python3 brain/tools/chat-friction.py --judge          also ask `claude -p` for one proposed rule change

Where it looks: Claude Code keeps each project's transcripts in
~/.claude/projects/<the project's absolute path with every / (and other non-letter characters)
turned into ->/*.jsonl. The folder name is worked out from this repo's location at runtime, and
CLAUDE_CONFIG_DIR is honored if you moved ~/.claude. Only top-level transcripts are read: subagent
folders hold Claude talking to Claude, and headless `claude -p` runs are skipped.

Only your typed messages count: tool results, slash commands and injected text are skipped.
Read-only. Writes nothing unless --out. No model call unless --judge.
"""
import argparse
import collections
import datetime as dt
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent


def repo_root():
    env = os.environ.get("CLAUDE_PROJECT_DIR")
    if env and (pathlib.Path(env) / "brain").is_dir():
        return pathlib.Path(env).resolve()
    try:
        r = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True, cwd=HERE)
        if r.returncode == 0 and r.stdout.strip():
            return pathlib.Path(r.stdout.strip()).resolve()
    except OSError:
        pass
    return HERE.parent.parent


def transcript_dirs(root):
    base = pathlib.Path(os.environ.get("CLAUDE_CONFIG_DIR") or (pathlib.Path.home() / ".claude")) / "projects"
    names = []
    for p in {str(root), os.path.realpath(root)}:
        names += [p.replace("/", "-"), re.sub(r"[^A-Za-z0-9]", "-", p)]
    seen, out = set(), []
    for n in names:
        d = base / n
        if n not in seen and d.is_dir():
            seen.add(n)
            out.append(d)
    return out, base / re.sub(r"[^A-Za-z0-9]", "-", str(root))


PATTERNS = {
    "correction": r"^(no+|nope|nah)\b|\bnot what i (asked|meant|said|want)|\bi meant\b|\bi said\b|\bthat'?s not\b|\bwrong\b|\bincorrect\b|\bmisread|\bmisunderst",
    "repeat":     r"\bi already (said|told|asked|did)|\bi told you\b|\blike i said\b|\bevery time\b|\byou keep\b|\bagain\?|\bstill (not|doesn'?t|isn'?t|broken|wrong|the same)\b|\bsame (thing|problem|issue) again\b",
    "stop":       r"^stop\b|\bstop (doing|it|that|making|adding)\b|\bundo\b|\brevert\b|\bput (it |that |them )?back\b|\bgo back to\b",
    "confusion":  r"\bwhat are you talking\b|\bwdym\b|\bwhat do you mean\b|\bwhat is this\b|\bwhat happened to\b|\bwhy is there\b|\bconfus",
    "length":     r"\btoo long\b|\bshorter\b|\btoo much (text|info)\b|\btoo wordy\b|\bsimpler\b|\bplain english\b|\btldr\b",
    "frustration": r"\bugh\b|\bwtf\b|\bomg\b|\bseriously\b|\bcome on\b|\bwhy (did|are|would|do) (you|u)\b|\bwhy'?d you\b",
    "ask-first":  r"\bask (me )?first\b|\bwithout asking\b|\bdid ?n[o']?t ask you\b|\bi did ?n[o']?t (approve|say to|tell you to)\b",
}
RX = {k: re.compile(v, re.I | re.M) for k, v in PATTERNS.items()}
INJECTED = ("<local-command", "<command-", "<system-reminder", "<task-notification", "<bash-", "<user-prompt-submit",
            "[Request interrupted", "<ide_", "Caveat: The messages below", "This session is being continued")


def user_text(obj):
    """The text the user typed, or None when this record is not one of their messages."""
    if obj.get("type") != "user" or obj.get("isMeta") or obj.get("isSidechain"):
        return None
    if obj.get("entrypoint") == "sdk-cli":
        return None  # a headless `claude -p` run: a script, not the user
    m = obj.get("message") or {}
    if m.get("role") != "user":
        return None
    c = m.get("content")
    if isinstance(c, list):
        parts = [x.get("text", "") for x in c if isinstance(x, dict) and x.get("type") == "text"]
        if not parts:
            return None  # tool results only
        c = "\n".join(parts)
    if not isinstance(c, str):
        return None
    t = c.strip()
    if not t or t.startswith("/") or t.startswith(INJECTED):
        return None
    t = re.sub(r"<pasted_content[^>]*>.*?</pasted_content[^>]*>", "[pasted]", t, flags=re.S)
    t = re.sub(r"<system-reminder>.*?</system-reminder>", "", t, flags=re.S).strip()
    return t or None


def scan(path, since):
    title, msgs = None, []
    with open(path, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            try:
                o = json.loads(line)
            except ValueError:
                continue
            if not isinstance(o, dict):
                continue
            if o.get("type") in ("ai-title", "custom-title", "summary") and (o.get("title") or o.get("summary")):
                title = o.get("title") or o.get("summary")
            t = user_text(o)
            if t is None:
                continue
            try:
                when = dt.datetime.fromisoformat(str(o.get("timestamp", "")).replace("Z", "+00:00")).astimezone()
            except ValueError:
                when = None
            if when and when < since:
                continue
            msgs.append((when, t, [k for k, rx in RX.items() if rx.search(t)]))
    return title, msgs


def judge(report):
    exe = shutil.which("claude")
    if not exe:
        return "(--judge skipped: the claude command is not installed, so no model was asked.)"
    flagged = [ln for ln in report.splitlines() if ln.startswith("- ") and "[-]" not in ln][:60]
    if not flagged:
        return "(--judge skipped: nothing flagged to judge.)"
    prompt = ("Below are messages where a user corrected or redirected their AI assistant in recent chats. "
              "Propose AT MOST ONE rule change for the assistant's rules file that would have prevented the most "
              "repeated friction. Answer in three lines: Rule (one sentence, plain words), Evidence (which "
              "messages, by time), Why one rule is enough. If nothing repeats, say 'No rule change: nothing "
              "repeats.'\n\n" + "\n".join(flagged)[:8000])
    try:
        # run from a neutral folder so this project's hooks and boot files do not ride along
        import tempfile
        r = subprocess.run([exe, "-p", prompt], capture_output=True, text=True, timeout=180,
                           cwd=tempfile.gettempdir())
        return r.stdout.strip() or f"(--judge got no answer: {r.stderr.strip()[:200]})"
    except (OSError, subprocess.TimeoutExpired) as e:
        return f"(--judge failed: {e})"


def main():
    ap = argparse.ArgumentParser(description="Your own corrections from recent chats.")
    ap.add_argument("--days", type=int, default=7)
    ap.add_argument("--all", action="store_true", help="every message, not only the flagged ones")
    ap.add_argument("--out")
    ap.add_argument("--dir", help="read *.jsonl transcripts from this folder instead")
    ap.add_argument("--width", type=int, default=300, help="characters kept per message")
    ap.add_argument("--judge", action="store_true", help="ask `claude -p` for one proposed rule change")
    a = ap.parse_args()
    since = dt.datetime.now().astimezone() - dt.timedelta(days=a.days)

    if a.dir:
        dirs, expected = ([pathlib.Path(a.dir)] if pathlib.Path(a.dir).is_dir() else []), pathlib.Path(a.dir)
    else:
        dirs, expected = transcript_dirs(repo_root())
    files = [p for d in dirs for p in d.glob("*.jsonl")]
    if not files:
        print(f"No chat transcripts found for this project yet (looked in {expected}).\n"
              f"That is normal on a fresh install: Claude Code writes them as you chat here. Nothing to report.")
        return 0

    chats = []
    for p in sorted(files):
        if dt.datetime.fromtimestamp(p.stat().st_mtime).astimezone() < since:
            continue
        title, msgs = scan(p, since)
        if msgs:
            chats.append((p, title, msgs))
    total = sum(len(m) for _, _, m in chats)
    flagged = sum(1 for _, _, m in chats for _, _, ls in m if ls)
    counts = collections.Counter(l for _, _, m in chats for _, _, ls in m for l in ls)
    out = [f"# Chat friction, last {a.days} days (generated {dt.date.today()})",
           f"{len(chats)} chats, {total} messages from you, {flagged} flagged"
           + (": " + ", ".join(f"{k} {v}" for k, v in counts.most_common()) if counts else "."),
           "(first) marks the opening message of a chat: usually the ask, not a correction.", ""]
    if not chats:
        out.append("No messages from you in that window. Try --days 30.")
    for p, title, msgs in sorted(chats, key=lambda c: min((w for w, _, _ in c[2] if w), default=since)):
        shown = [(i, m) for i, m in enumerate(msgs) if a.all or m[2]]
        if not shown:
            continue
        first = next((w for w, _, _ in msgs if w), None)
        head = " ".join(str(title or msgs[0][1]).split())[:80]
        out.append(f"## {first.strftime('%m-%d') if first else '??-??'} {head}  ({p.stem[:8]}, {len(msgs)} msgs, "
                   f"{sum(1 for m in msgs if m[2])} flagged)")
        for i, (when, t, labels) in shown:
            t1 = " ".join(t.split())
            if len(t1) > a.width:
                t1 = t1[:a.width] + "..."
            out.append(f"- {when.strftime('%H:%M') if when else '--:--'}{' (first)' if i == 0 else ''} "
                       f"[{','.join(labels) or '-'}] {t1}")
        out.append("")
    if a.judge:
        out += ["## Proposed rule change (from claude -p, a proposal only)", judge("\n".join(out)), ""]
    text = "\n".join(out)
    if a.out:
        pathlib.Path(a.out).write_text(text, encoding="utf-8")
        print(f"wrote {a.out}: {len(chats)} chats, {total} messages, {flagged} flagged")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
