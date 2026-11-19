#!/usr/bin/env python3
"""connectors.py: read the connectors registry, brain/connectors.md (contract C8). Every routine asks it first.

  python3 packs/connect/tools/connectors.py list          every row: id, status, used for
  python3 packs/connect/tools/connectors.py on <id>       exit 0 if that connector is on, else exit 1 and say why

The registry is a markdown table that /connect writes. A row looks like:
  | gmail | on | gmail, search_threads, get_thread | mail in the inbox, last 7 days | needs-you scan, school notices | never without a yes |
"""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[3]
REG = ROOT / "brain" / "connectors.md"
COLS = ("id", "status", "tools", "may_read", "used_for", "sends")


def rows():
    if not REG.exists():
        return []
    out, in_table = [], False
    for line in REG.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if s.startswith("| id |"):
            in_table = True
            continue
        if in_table and s.startswith("|---"):
            continue
        if in_table and s.startswith("|"):
            cells = [c.strip() for c in s.strip("|").split("|")]
            if len(cells) >= len(COLS) and cells[0] and not cells[0].startswith("("):
                out.append(dict(zip(COLS, cells)))
        elif in_table and s and not s.startswith("|"):
            in_table = False
    return out


def main(a):
    if a[:1] == ["list"]:
        rs = rows()
        if not rs:
            print("No connectors registered yet. Run /connect in a chat.")
            return 0
        for r in rs:
            print(f"{r['id']:<18} {r['status']:<4} {r['used_for']}")
        return 0
    if len(a) == 2 and a[0] == "on":
        for r in rows():
            if r["id"] == a[1]:
                if r["status"].lower() == "on":
                    print(f"{a[1]} is on: may read {r['may_read']}; sends: {r['sends']}")
                    return 0
                print(f"{a[1]} is registered but off. Run /connect to turn it on.")
                return 1
        print(f"{a[1]} is not in brain/connectors.md. Run /connect first.")
        return 1
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
