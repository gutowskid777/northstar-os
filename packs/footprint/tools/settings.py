#!/usr/bin/env python3
"""settings.py: turn footprint sources on or off and edit the leave-out list. Writes only packs.footprint in
brain/routines/config.json.

  python3 packs/footprint/tools/settings.py show
  python3 packs/footprint/tools/settings.py on <source>          written | chats | notes | imessage | connectors
  python3 packs/footprint/tools/settings.py off <source>
  python3 packs/footprint/tools/settings.py leave-out add "<topic or word>"     e.g. health, or "work: layoff|reorg"
  python3 packs/footprint/tools/settings.py leave-out remove "<topic or word>"
  python3 packs/footprint/tools/settings.py set max_calls 25 | people_min 2 | privacy_model_check true
"""
import json
import sys

from common import SOURCES, save_settings, settings
from privacy import TOPICS


def show():
    st = settings()
    on = [s for s in SOURCES if st["sources"].get(s)]
    print("sources on:", ", ".join(on) or "none")
    print("sources off:", ", ".join(s for s in SOURCES if s not in on) or "none")
    print("left out by choice:", ", ".join(st["leave_out"]) or "none", "| ready-made topics:", ", ".join(TOPICS))
    print(f"model calls per run: {st['max_calls']} | iMessage: top {st['imessage']['top']} people, last "
          f"{st['imessage']['since_months']} months, group chats {'on' if st['imessage']['groups'] else 'off'}")
    print("privacy model check:", "on" if st.get("privacy_model_check") else "off")


def main(a):
    if not a or a[0] == "show":
        show()
        return 0
    if a[0] in ("on", "off") and len(a) == 2 and a[1] in SOURCES:
        save_settings({"sources": {a[1]: a[0] == "on"}})
        print(f"{a[1]} is now {a[0]}.")
        return 0
    if a[0] == "leave-out" and len(a) == 3 and a[1] in ("add", "remove"):
        cur = list(settings()["leave_out"])
        if a[1] == "add" and a[2] not in cur:
            cur.append(a[2])
        if a[1] == "remove" and a[2] in cur:
            cur.remove(a[2])
        save_settings({"leave_out": cur})
        print("left out by choice:", ", ".join(cur) or "none")
        return 0
    if a[0] == "set" and len(a) == 3 and a[1] in ("max_calls", "people_min", "privacy_model_check"):
        val = json.loads(a[2]) if a[2] in ("true", "false") or a[2].isdigit() else a[2]
        save_settings({a[1]: val})
        print(f"{a[1]} = {val}")
        return 0
    if a[0] == "set" and len(a) == 3 and a[1] in ("imessage.top", "imessage.since_months", "imessage.groups"):
        val = json.loads(a[2]) if a[2] in ("true", "false") or a[2].isdigit() else a[2]
        save_settings({"imessage": {a[1].split(".")[1]: val}})
        print(f"{a[1]} = {val}")
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
