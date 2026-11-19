#!/usr/bin/env python3
"""clash.py: the clash check for the calendar routine. Free, no model.

Reads a calendar piece (contract C5, with a `calendar` list), adds `needs_you` lines for:
  1. two timed events at the same time (all-day events never clash)
  2. a packed day (4 or more timed events, or 5 or more hours booked) that also has an exam, or a due date, from the
     student pack's tracker (dashboard/data/tracker.json), when that file exists
and prints the whole piece, ready for `today.py save calendar -`.

  python3 packs/connect/tools/clash.py <piece.json | ->  |  python3 packs/connect/tools/today.py save calendar -
"""
import collections
import datetime as dt
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[3]
TRACKER = ROOT / "dashboard" / "data" / "tracker.json"
PACKED_EVENTS, PACKED_HOURS = 4, 5.0


def parse(t):
    try:
        return dt.datetime.fromisoformat(str(t).replace("Z", "+00:00")).replace(tzinfo=None)
    except ValueError:
        return None


def timed(ev):
    s, e = parse(ev.get("start")), parse(ev.get("end"))
    if not s or "T" not in str(ev.get("start")):
        return None
    return s, (e if e and e > s else s + dt.timedelta(hours=1))


def tracker_due():
    if not TRACKER.exists():
        return []
    try:
        data = json.loads(TRACKER.read_text(encoding="utf-8"))
    except ValueError:
        return []
    return [i for i in data.get("items", []) if i.get("due") and i.get("status", "todo") == "todo"]


def check(piece):
    cal = piece.get("calendar", [])
    lines = []
    spans = sorted(((timed(ev), ev) for ev in cal if timed(ev)), key=lambda x: x[0][0])
    for i, ((s1, e1), a) in enumerate(spans):
        for (s2, e2), b in spans[i + 1:]:
            if s2 >= e1:
                break
            lines.append({"id": f"clash-{s2:%Y%m%d-%H%M}-{len(lines) + 1}", "who": "Calendar",
                          "line": f"{s2:%a %b %d %H:%M}: {a.get('title')} overlaps {b.get('title')}",
                          "at": s2.strftime("%Y-%m-%dT%H:%M:%S")})
    by_day = collections.defaultdict(list)
    for (s, e), ev in spans:
        by_day[s.date().isoformat()].append((s, e))
    for item in tracker_due():
        day = str(item["due"])[:10]
        evs = by_day.get(day, [])
        hours = sum((e - s).total_seconds() for s, e in evs) / 3600
        if len(evs) >= PACKED_EVENTS or hours >= PACKED_HOURS:
            what = "exam" if item.get("type") == "exam" else "due"
            d = dt.date.fromisoformat(day)
            lines.append({"id": f"packed-{day}-{item.get('id', len(lines))}"[:60], "who": "Calendar",
                          "line": f"{d:%a %b %d}: {item.get('class', '')} {item.get('title', '')} {what} on a packed day "
                                  f"({len(evs)} events, {hours:.0f} hours booked)".replace("  ", " "),
                          "at": f"{day}T00:00:00"})
    piece = dict(piece)
    keep = [r for r in piece.get("needs_you", []) if not str(r.get("id", "")).startswith(("clash-", "packed-"))]
    piece["needs_you"] = keep + lines
    return piece


def main(a):
    if len(a) != 1:
        print(__doc__)
        return 2
    raw = sys.stdin.read() if a[0] == "-" else pathlib.Path(a[0]).read_text(encoding="utf-8")
    print(json.dumps(check(json.loads(raw)), indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
