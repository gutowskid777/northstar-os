#!/usr/bin/env python3
"""common.py: shared helpers for the footprint pack (the knowledge brain).

The law of the tree is brain/knowledge/README.md. This file holds the paths, the small JSON helpers, the fact
record shape and the settings read from brain/routines/config.json.

Fact record (one JSON object per line in brain/knowledge/_build/<source>-facts.jsonl):
  id       sha1 of source tag + normalized text (the dedupe key, stable across reruns)
  kind     person | project | decision | fact | event
  who      who or what the line is about (a person's name, a project name, a topic)
  topic    for kind=fact: a one-word topic (work, school, money, health, habits, tools, tastes, family, other)
  text     one plain-English sentence, the fact itself
  date     YYYY-MM-DD or YYYY-MM when it was true or said (best effort)
  source   the bracket tag, e.g. "imessage sam-rivera 2026-03-02"
"""
import datetime as dt
import hashlib
import json
import os
import pathlib
import re
import subprocess
import sys
import unicodedata

HERE = pathlib.Path(__file__).resolve().parent


def find_root():
    """The repo root. The script's own location first (the tools live inside the repo), then
    $CLAUDE_PROJECT_DIR, then the git top level."""
    cand = HERE.parents[2]
    if (cand / "brain").is_dir() and (cand / "packs").is_dir():
        return cand
    env = os.environ.get("CLAUDE_PROJECT_DIR")
    if env and (pathlib.Path(env) / "brain").is_dir():
        return pathlib.Path(env).resolve()
    try:
        top = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True, timeout=10)
        if top.returncode == 0 and top.stdout.strip():
            return pathlib.Path(top.stdout.strip())
    except (OSError, subprocess.SubprocessError):
        pass
    return cand


ROOT = find_root()
KNOW = ROOT / "brain" / "knowledge"
RAW = KNOW / "_raw"
BUILD = KNOW / "_build"
CONFIG = ROOT / "brain" / "routines" / "config.json"
TREE_FOLDERS = ("people", "projects", "decisions", "facts", "timeline")
SOURCES = ("written", "chats", "notes", "imessage", "connectors")
KINDS = ("person", "project", "decision", "fact", "event")


def ensure_dirs():
    for d in [RAW, BUILD] + [KNOW / f for f in TREE_FOLDERS]:
        d.mkdir(parents=True, exist_ok=True)


def now():
    return dt.datetime.now().strftime("%Y-%m-%dT%H:%M:%S")


def today():
    return dt.date.today().isoformat()


def slug(name):
    ascii_name = unicodedata.normalize("NFKD", name or "").encode("ascii", "ignore").decode()
    cleaned = "".join(c for c in ascii_name.lower() if c.isalnum() or c.isspace() or c == "-")
    return "-".join(cleaned.replace("-", " ").split())[:60] or "unknown"


def fact_id(source, text):
    norm = re.sub(r"\W+", " ", (text or "").lower()).strip()
    return hashlib.sha1(f"{source}|{norm}".encode()).hexdigest()[:16]


def sha(text):
    return hashlib.sha1(text.encode("utf-8", "replace")).hexdigest()[:16]


def load_json(path, default):
    p = pathlib.Path(path)
    if not p.exists():
        return default
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except ValueError:
        return default


def save_json(path, obj):
    """Atomic write: a crash mid-write never leaves half a file."""
    p = pathlib.Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(f".{p.name}.{os.getpid()}.part")
    tmp.write_text(json.dumps(obj, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(p)


def save_text(path, text):
    p = pathlib.Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(f".{p.name}.{os.getpid()}.part")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(p)


def read_jsonl(path):
    p = pathlib.Path(path)
    if not p.exists():
        return []
    out = []
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            try:
                out.append(json.loads(line))
            except ValueError:
                continue
    return out


def append_jsonl(path, rows):
    p = pathlib.Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")


def log(msg):
    line = f"{now()}  {msg}"
    print(msg, flush=True)
    try:
        BUILD.mkdir(parents=True, exist_ok=True)
        with (BUILD / "log.txt").open("a", encoding="utf-8") as fh:
            fh.write(line + "\n")
    except OSError:
        pass


DEFAULTS = {
    "sources": {"written": False, "chats": False, "notes": False, "imessage": False, "connectors": False},
    "leave_out": ["romance"],
    "max_calls": 25,
    "imessage": {"top": 40, "since_months": 12, "groups": False},
    "people_min": 1,
}


def settings():
    """The footprint settings in brain/routines/config.json (packs.footprint), with defaults filled in."""
    cfg = load_json(CONFIG, {})
    mine = ((cfg.get("packs") or {}).get("footprint") or {})
    out = json.loads(json.dumps(DEFAULTS))
    for k, v in mine.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k].update(v)
        else:
            out[k] = v
    return out


def save_settings(updates):
    """Merge keys into packs.footprint in config.json. Never touches any other key."""
    cfg = load_json(CONFIG, {})
    packs = cfg.setdefault("packs", {})
    mine = packs.setdefault("footprint", {})
    for k, v in updates.items():
        if isinstance(v, dict) and isinstance(mine.get(k), dict):
            mine[k].update(v)
        else:
            mine[k] = v
    save_json(CONFIG, cfg)


def runlog(job, status, note, cadence="weekly", label=None):
    """Contract C1. Calls brain/tools/runlog.py if the core has it; says so plainly when it does not."""
    tool = ROOT / "brain" / "tools" / "runlog.py"
    if not tool.exists():
        print(f"(run log not written: {tool.relative_to(ROOT)} is not installed)")
        return
    args = [sys.executable, str(tool), "log", job, status, note, "--pack", "footprint", "--cadence", cadence]
    if label:
        args += ["--label", label]
    subprocess.run(args, check=False)


def human_size(n):
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024
    return f"{n} B"


CHUNK_CHARS = 24_000          # about 6,000 tokens of text per model call


def estimate_line(source, parts, chars, already=0):
    """One plain line for --estimate. `parts` is a list like [("threads", 40), ("messages", 9120)]."""
    calls = -(-max(0, chars - already) // CHUNK_CHARS)
    bits = ", ".join(f"{n:,} {label}" for label, n in parts)
    return (f"{source}: {bits}, {chars:,} characters ({human_size(chars)}). About {calls:,} model calls to read "
            f"it all at {CHUNK_CHARS:,} characters a call; at the default cap of 25 calls a run, that is "
            f"{max(1, -(-calls // 25)) if calls else 0} run(s).")


def write_raw(path, text):
    """Write a raw dump file only when its text changed. Returns True when it changed."""
    p = pathlib.Path(path)
    if p.exists() and p.read_text(encoding="utf-8", errors="replace") == text:
        return False
    save_text(p, text)
    return True
