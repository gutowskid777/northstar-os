#!/usr/bin/env python3
"""today.py: the only way a connect routine saves what it found. Contract C5.

Each source writes its own piece, dashboard/data/today/<source>.json, so no two writers share a file:
  {"source": "gmail", "updated": "2026-11-18T08:02:00",
   "needs_you":   [{"id", "who", "line", "url", "at"}],
   "calendar":    [{"start", "end", "title", "where"}],
   "school_news": [{"class", "kind", "line", "at", "url"}]}
Any of the three lists may be absent. No message bodies, ever: only who and one line.

  python3 packs/connect/tools/today.py save <source> <file.json | ->   check a piece and save it
  python3 packs/connect/tools/today.py show                           the merged Today, in plain text
  python3 packs/connect/tools/today.py clear <source>                 empty that piece (the file stays, lists empty)

What `save` enforces:
  - unknown keys anywhere are refused (exit 2, nothing written), so a typo never ships silently
  - every text field is cut to its first line and a length cap (a line is 140 characters); anything that looks like
    a pasted message body is cut, and the cut is reported
  - lists are capped: needs_you 15, calendar 60, school_news 20
  - school_news kind is one of: grade, file, announcement, due-change
  - the write is atomic (temp file, then rename)
"""
import datetime as dt
import json
import os
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
TODAY = ROOT / "dashboard" / "data" / "today"

TOP_KEYS = {"source", "updated", "needs_you", "calendar", "school_news"}
SHAPES = {
    "needs_you": {"id": 60, "who": 60, "line": 140, "url": 500, "at": 25},
    "calendar": {"start": 25, "end": 25, "title": 100, "where": 80},
    "school_news": {"class": 30, "kind": 20, "line": 140, "at": 25, "url": 500},
}
REQUIRED = {"needs_you": ("who", "line"), "calendar": ("start", "title"), "school_news": ("kind", "line")}
CAPS = {"needs_you": 15, "calendar": 60, "school_news": 20}
KINDS = {"grade", "file", "announcement", "due-change"}
SOURCE_RX = re.compile(r"^[a-z0-9][a-z0-9-]{0,30}$")
TIME_RX = re.compile(r"^\d{4}-\d{2}-\d{2}(T\d{2}:\d{2}(:\d{2})?([+-]\d{2}:?\d{2}|Z)?)?$")


GREETING_RX = re.compile(r"(?i)^(hi|hey|hello|dear|good (morning|afternoon|evening))\b.{0,40}[,!]?$|^[^ ]+( [^ ]+){0,3},$")


class Refused(ValueError):
    pass


def one_line(value, cap, where, notes):
    if value is None:
        return None
    if not isinstance(value, str):
        value = str(value)
    text = value.strip()
    lines = [l.strip() for l in re.split(r"[\r\n]+", text) if l.strip()]
    if len(lines) > 1:
        # several lines means a pasted message: skip the greeting, keep the first sentence of what follows
        body = [l for l in lines if not GREETING_RX.match(l)] or lines
        first = re.split(r"(?<=[.!?])\s", body[0], maxsplit=1)[0]
    else:
        first = lines[0] if lines else ""
    first = re.sub(r"\s+", " ", first)
    if len(first) > cap:
        cut = first[:cap].rsplit(" ", 1)[0] if " " in first[:cap] else first[:cap]
        first = cut.rstrip(" ,.;:") + "..."
    if first != re.sub(r"\s+", " ", text):
        notes.append(f"{where}: cut to one line of at most {cap} characters")
    return first


def clean(piece, source):
    """Validate one piece. Returns (clean piece, notes). Raises Refused on anything outside the contract."""
    if not isinstance(piece, dict):
        raise Refused("a piece must be a JSON object")
    extra = set(piece) - TOP_KEYS
    if extra:
        raise Refused(f"unknown key(s) at the top: {', '.join(sorted(extra))}. Allowed: {', '.join(sorted(TOP_KEYS))}")
    if piece.get("source") not in (None, source):
        raise Refused(f"the piece says source {piece.get('source')!r} but you are saving it as {source!r}")
    notes = []
    out = {"source": source, "updated": piece.get("updated") or dt.datetime.now().strftime("%Y-%m-%dT%H:%M:%S")}
    if not TIME_RX.match(str(out["updated"])):
        raise Refused(f"updated {out['updated']!r} is not a date or date-time like 2026-11-18T08:02:00")
    for key, shape in SHAPES.items():
        if key not in piece:
            continue
        rows = piece[key]
        if not isinstance(rows, list):
            raise Refused(f"{key} must be a list")
        clean_rows = []
        for i, row in enumerate(rows):
            if not isinstance(row, dict):
                raise Refused(f"{key}[{i}] must be an object")
            bad = set(row) - set(shape)
            if bad:
                raise Refused(f"unknown key(s) in {key}[{i}]: {', '.join(sorted(bad))}. "
                              f"Allowed: {', '.join(shape)}. Message bodies are never stored.")
            r = {}
            for field, cap in shape.items():
                if field in row:
                    r[field] = one_line(row[field], cap, f"{key}[{i}].{field}", notes)
            missing = [f for f in REQUIRED[key] if not r.get(f)]
            if missing:
                raise Refused(f"{key}[{i}] is missing {', '.join(missing)}")
            if key == "school_news" and r["kind"] not in KINDS:
                raise Refused(f"school_news[{i}].kind must be one of {', '.join(sorted(KINDS))}")
            for tf in ("at", "start", "end"):
                if r.get(tf) and not TIME_RX.match(r[tf]):
                    raise Refused(f"{key}[{i}].{tf} {r[tf]!r} is not a date or date-time")
            if key == "needs_you" and not r.get("id"):
                r["id"] = f"{source}-{i + 1}"
            clean_rows.append(r)
        if len(clean_rows) > CAPS[key]:
            notes.append(f"{key}: {len(clean_rows)} rows, kept the first {CAPS[key]}")
            clean_rows = clean_rows[: CAPS[key]]
        out[key] = clean_rows
    return out, notes


def save(source, src):
    if not SOURCE_RX.match(source):
        raise Refused("source must be short, lowercase letters, digits and dashes (gmail, calendar, slack, linear)")
    raw = sys.stdin.read() if src == "-" else pathlib.Path(src).read_text(encoding="utf-8")
    try:
        piece = json.loads(raw)
    except ValueError as e:
        raise Refused(f"not valid JSON: {e}")
    out, notes = clean(piece, source)
    TODAY.mkdir(parents=True, exist_ok=True)
    path = TODAY / f"{source}.json"
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(path)
    counts = ", ".join(f"{len(out[k])} {k}" for k in SHAPES if k in out) or "no lists"
    print(f"saved {path.relative_to(ROOT)}: {counts}")
    for n in notes:
        print("  note:", n)
    return 0


def pieces():
    out = []
    if TODAY.exists():
        for p in sorted(TODAY.glob("*.json")):
            try:
                out.append(json.loads(p.read_text(encoding="utf-8")))
            except ValueError:
                print(f"(skipped {p.name}: not valid JSON)")
    return out


def show():
    ps = pieces()
    if not ps:
        print("Today is empty. No connector routine has saved anything yet.")
        return 0
    needs, cal, news = [], [], []
    for p in ps:
        src = p.get("source", "?")
        needs += [(src, r) for r in p.get("needs_you", [])]
        cal += [(src, r) for r in p.get("calendar", [])]
        news += [(src, r) for r in p.get("school_news", [])]
    print("Updated: " + ", ".join(f"{p.get('source')} {p.get('updated', '?')}" for p in ps))
    print(f"\nNeeds you ({len(needs)})")
    for src, r in sorted(needs, key=lambda x: x[1].get("at") or ""):
        print(f"  - {r['who']}: {r['line']}  ({src})")
    print(f"\nThe week ({len(cal)})")
    for src, r in sorted(cal, key=lambda x: x[1].get("start") or ""):
        s = r["start"].replace("T", " ")[:16]
        e = (r.get("end") or "")[11:16]
        print(f"  - {s}{'-' + e if e else ''}  {r['title']}" + (f" @ {r['where']}" if r.get("where") else ""))
    if news:
        print(f"\nSchool news ({len(news)})")
        for src, r in news:
            print(f"  - {r.get('class') or '?'} {r['kind']}: {r['line']}")
    return 0


def clear(source):
    if not SOURCE_RX.match(source):
        raise Refused("bad source name")
    path = TODAY / f"{source}.json"
    TODAY.mkdir(parents=True, exist_ok=True)
    empty = {"source": source, "updated": dt.datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
             "needs_you": [], "calendar": [], "school_news": []}
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(empty, indent=1) + "\n", encoding="utf-8")
    tmp.replace(path)
    print(f"cleared {path.relative_to(ROOT)} (the file stays, its lists are empty)")
    return 0


def main(a):
    try:
        if len(a) == 3 and a[0] == "save":
            return save(a[1], a[2])
        if a == ["show"]:
            return show()
        if len(a) == 2 and a[0] == "clear":
            return clear(a[1])
    except Refused as e:
        print("refused, nothing written:", e, file=sys.stderr)
        return 2
    except FileNotFoundError as e:
        print("refused, nothing written: no such file:", e.filename, file=sys.stderr)
        return 2
    print(__doc__)
    return 2 if a else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
