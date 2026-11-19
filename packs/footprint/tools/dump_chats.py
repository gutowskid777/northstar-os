#!/usr/bin/env python3
"""dump_chats.py: source tier 2. This project's own Claude Code chats.

Reads ~/.claude/projects/<folder>/*.jsonl, where <folder> is this repo's absolute path with every character that is
not a letter, digit or dash turned into a dash (that is how Claude Code names it). Keeps only what the user typed and,
per turn, the assistant's final reply (capped). Tool calls, tool output and injected text are skipped. Writes one
.txt per chat to brain/knowledge/_raw/chats/. A chat file is re-read only when it changed, and a chat changed in the
last 30 minutes is left for next time (it is probably still open).

Usage:
  python3 packs/footprint/tools/dump_chats.py              dump
  python3 packs/footprint/tools/dump_chats.py --estimate   counts and size only, writes nothing
Test hook: NORTHSTAR_CHATS_DIR=<folder> reads that folder instead.
"""
import argparse
import datetime as dt
import json
import os
import pathlib
import re
import sys
import time

from common import BUILD, RAW, ROOT, ensure_dirs, estimate_line, load_json, log, save_json, write_raw

OUT = RAW / "chats"
STATE = BUILD / "dump-chats-state.json"
REPLY_CAP = 3000
SETTLE = int(os.environ.get("NORTHSTAR_CHATS_SETTLE_MIN", "30")) * 60
INJECTED = ("Base directory for this skill", "<local-command", "<command-", "<system-reminder", "<task-notification",
            "<bash-", "<user-prompt-submit", "[Request interrupted", "<ide_", "Caveat: The messages below",
            "This session is being continued")


def chats_dir():
    if os.environ.get("NORTHSTAR_CHATS_DIR"):
        return pathlib.Path(os.environ["NORTHSTAR_CHATS_DIR"])
    name = re.sub(r"[^A-Za-z0-9-]", "-", str(ROOT.resolve()))
    return pathlib.Path.home() / ".claude" / "projects" / name


def user_text(o):
    if o.get("type") != "user" or o.get("isMeta") or o.get("isSidechain"):
        return None
    m = o.get("message") or {}
    if m.get("role") != "user":
        return None
    c = m.get("content")
    if isinstance(c, list):
        parts = [x.get("text", "") for x in c if isinstance(x, dict) and x.get("type") == "text"]
        if not parts:
            return None
        c = "\n".join(parts)
    if not isinstance(c, str):
        return None
    t = c.strip()
    if not t or t.startswith("/") or t.startswith(INJECTED):
        return None
    t = re.sub(r"<system-reminder>.*?</system-reminder>", "", t, flags=re.S)
    t = re.sub(r"<[a-z_-]+>.*?</[a-z_-]+>", "", t, flags=re.S).strip()
    return t or None


def reply_text(o):
    if o.get("type") != "assistant" or o.get("isSidechain"):
        return None
    c = (o.get("message") or {}).get("content")
    if isinstance(c, str):
        return c.strip() or None
    if isinstance(c, list):
        t = "\n".join(x.get("text", "") for x in c if isinstance(x, dict) and x.get("type") == "text").strip()
        return t or None
    return None


def when(o):
    try:
        return dt.datetime.fromisoformat(str(o.get("timestamp") or "").replace("Z", "+00:00")).astimezone()
    except ValueError:
        return None


def read_turns(path):
    turns, pending, last = [], None, None
    with open(path, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            try:
                o = json.loads(line)
            except ValueError:
                continue
            t = user_text(o)
            if t is not None:
                if pending is not None:
                    turns.append((pending[0], pending[1], last))
                pending, last = (when(o), t), None
                continue
            r = reply_text(o)
            if r is not None and pending is not None:
                last = r
    if pending is not None:
        turns.append((pending[0], pending[1], last))
    return turns


def render(stem, turns):
    first = next((w for w, _, _ in turns if w), None)
    day = first.date().isoformat() if first else dt.date.today().isoformat()
    lines = [f"# chat {stem}", f"# {len(turns)} turns, first {day}", f"# tag: chats {stem[:8]} {day}", ""]
    for w, t, r in turns:
        stamp = w.strftime("%Y-%m-%d %H:%M") if w else "????-??-?? --:--"
        lines.append(f"{stamp}  USER: {t}")
        if r:
            lines.append(f"{stamp}  CLAUDE: {r if len(r) <= REPLY_CAP else r[:REPLY_CAP] + ' [...]'}")
        lines.append("")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(description="Dump this project's Claude Code chats for the knowledge brain.")
    ap.add_argument("--estimate", action="store_true", help="print counts and size, write nothing")
    a = ap.parse_args()
    d = chats_dir()
    files = sorted(d.glob("*.jsonl")) if d.exists() else []
    if not files:
        print(f"chats: no chat files found in {d}. Nothing to read yet." if not a.estimate
              else f"chats: 0 chats found in {d}.")
        return 0
    state = load_json(STATE, {})
    if a.estimate:
        n_turns = chars = 0
        for p in files:
            text = render(p.stem, read_turns(p))
            n_turns += text.count("  USER: ")
            chars += len(text)
        print(estimate_line("chats", [("chats", len(files)), ("turns", n_turns)], chars))
        return 0
    ensure_dirs()
    new = live = total = 0
    for p in files:
        mtime = p.stat().st_mtime
        key = p.name
        if state.get(key, {}).get("mtime") == mtime and (OUT / f"{p.stem}.txt").exists():
            continue
        if time.time() - mtime < SETTLE:
            live += 1
            continue
        turns = read_turns(p)
        state[key] = {"mtime": mtime, "turns": len(turns)}
        if turns and write_raw(OUT / f"{p.stem}.txt", render(p.stem, turns)):
            new += 1
            total += len(turns)
    state["_last_run"] = dt.datetime.now().isoformat(timespec="seconds")
    save_json(STATE, state)
    log(f"chats: {len(files)} chats checked, {new} new or changed ({total:,} turns)"
        + (f", {live} still open, read next time" if live else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
