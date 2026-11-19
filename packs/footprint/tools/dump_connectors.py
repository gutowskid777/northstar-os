#!/usr/bin/env python3
"""dump_connectors.py: source tier 5. Saves what a chat read through a connector (mail, calendar, Slack) as raw
dump files, in the same shape the extract step reads. Only the model can call connectors, so the routine
packs/footprint/routines/footprint-connectors.md does the reading and hands the items to this tool.

  python3 packs/footprint/tools/dump_connectors.py since <connector>            the date to read from (watermark)
  python3 packs/footprint/tools/dump_connectors.py add <connector> <file | ->   save items, move the watermark

Items are a JSON list of {"at": "2026-10-02T14:00:00", "from": "...", "to": "...", "subject": "...", "text": "..."}
(for a calendar, "subject" is the event title and "text" can be empty). "text" is cut to 2,000 characters; quoted
replies should already be cut by the routine. Writes brain/knowledge/_raw/connectors/<connector>/<yyyy-mm>.txt, one
line per item, deduped, so adding the same items twice changes nothing.
"""
import datetime as dt
import json
import pathlib
import re
import sys

from common import BUILD, RAW, ensure_dirs, load_json, log, save_json, sha, slug, write_raw

STATE = BUILD / "dump-connectors-state.json"
ID_RX = re.compile(r"^[a-z0-9][a-z0-9-]{0,30}$")


def main(a):
    if len(a) == 2 and a[0] == "since":
        st = load_json(STATE, {})
        last = st.get(a[1], {}).get("last")
        print(last or (dt.date.today() - dt.timedelta(days=365)).isoformat())
        return 0
    if len(a) == 3 and a[0] == "add" and ID_RX.match(a[1]):
        raw = sys.stdin.read() if a[2] == "-" else pathlib.Path(a[2]).read_text(encoding="utf-8")
        items = json.loads(raw)
        if not isinstance(items, list):
            print("refused: items must be a JSON list")
            return 2
        ensure_dirs()
        folder = RAW / "connectors" / a[1]
        by_month = {}
        for it in items:
            at = str(it.get("at") or "")[:16]
            if not re.match(r"\d{4}-\d{2}", at):
                continue
            text = re.sub(r"\s+", " ", str(it.get("text") or "")).strip()[:2000]
            line = (f"{at.replace('T', ' ')}  {str(it.get('from') or '?')[:60]} to {str(it.get('to') or '?')[:60]}: "
                    f"{str(it.get('subject') or '').strip()[:140]}" + (f" | {text}" if text else ""))
            by_month.setdefault(at[:7], {})[sha(line)] = line
        written = 0
        for month, lines in sorted(by_month.items()):
            path = folder / f"{month}.txt"
            old = {}
            if path.exists():
                for l in path.read_text(encoding="utf-8").splitlines():
                    if l and not l.startswith("#"):
                        old[sha(l)] = l
            old.update(lines)
            body = sorted(old.values())
            head = f"# {a[1]}, {month}, {len(body)} items\n# tag: connectors {slug(a[1])} {month}\n\n"
            written += write_raw(path, head + "\n".join(body) + "\n")
        st = load_json(STATE, {})
        last = max([str(i.get("at"))[:10] for i in items if i.get("at")] + [st.get(a[1], {}).get("last") or ""])
        st[a[1]] = {"last": last, "at": dt.datetime.now().isoformat(timespec="seconds")}
        save_json(STATE, st)
        log(f"connectors {a[1]}: {len(items)} items, {written} month files changed, read up to {last}")
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
