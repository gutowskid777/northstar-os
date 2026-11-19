#!/usr/bin/env python3
"""install.py: install the footprint pack (the knowledge brain). Idempotent: safe to run again.

  python3 packs/footprint/install.py            create brain/knowledge/, register it, record the settings
  python3 packs/footprint/install.py --check    what is installed and what is missing
  python3 packs/footprint/install.py --remove   unregister the pack (moves nothing; your knowledge stays)

What it does:
  1. creates brain/knowledge/ with people/ projects/ decisions/ facts/ timeline/ _raw/ _build/
  2. copies the folder law to brain/knowledge/README.md (only if missing) and writes brain/knowledge/.gitignore
     so _raw/ and _build/ are never committed
  3. registers the folder through the folder law: brain/tools/tree-check.py allow-brain knowledge/
  4. records packs.footprint in brain/routines/config.json (merged, no other key touched). Every source starts OFF;
     /footprint turns them on one at a time. The leave-out list starts as ["romance"].
"""
import datetime as dt
import json
import pathlib
import shutil
import subprocess
import sys

PACK = pathlib.Path(__file__).resolve().parent
ROOT = PACK.parents[1]
KNOW = ROOT / "brain" / "knowledge"
CONFIG = ROOT / "brain" / "routines" / "config.json"
TREE_CHECK = ROOT / "brain" / "tools" / "tree-check.py"
FOLDERS = ("people", "projects", "decisions", "facts", "timeline", "_raw", "_build")
GITIGNORE = """# Private parts of the knowledge brain (packs/footprint). Never committed.
# _raw/ holds the dumps of your chats, notes and messages. _build/ holds the extracted facts, the held-back lines
# and the state files. The tree itself (people, projects, decisions, facts, timeline, INDEX.md) is committed.
_raw/
_build/
"""
DEFAULTS = {
    "sources": {"written": False, "chats": False, "notes": False, "imessage": False, "connectors": False},
    "leave_out": ["romance"],
    "max_calls": 25,
    "imessage": {"top": 40, "since_months": 12, "groups": False},
    "people_min": 1,
    "privacy_model_check": False,
}


def load_config():
    if CONFIG.exists():
        try:
            return json.loads(CONFIG.read_text(encoding="utf-8"))
        except ValueError:
            sys.exit(f"{CONFIG.relative_to(ROOT)} is not valid JSON. Fix it first; nothing was changed.")
    return {}


def save_config(cfg):
    CONFIG.parent.mkdir(parents=True, exist_ok=True)
    tmp = CONFIG.with_name(CONFIG.name + ".tmp")
    tmp.write_text(json.dumps(cfg, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(CONFIG)


def tree_check(*args):
    if not TREE_CHECK.exists():
        print(f"  note: {TREE_CHECK.relative_to(ROOT)} is not there yet, so knowledge/ was not registered. "
              "Run this installer again once the core is installed.")
        return False
    r = subprocess.run([sys.executable, str(TREE_CHECK), *args], capture_output=True, text=True)
    out = (r.stdout + r.stderr).strip()
    if out:
        print("  " + out.replace("\n", "\n  "))
    return r.returncode == 0


def install():
    for f in FOLDERS:
        (KNOW / f).mkdir(parents=True, exist_ok=True)
    if not (KNOW / "README.md").exists():
        shutil.copyfile(PACK / "templates" / "knowledge-README.md", KNOW / "README.md")
    gi = KNOW / ".gitignore"
    if not gi.exists() or "_raw/" not in gi.read_text(encoding="utf-8"):
        gi.write_text(GITIGNORE, encoding="utf-8")
    tree_check("allow-brain", "knowledge/")
    cfg = load_config()
    mine = cfg.setdefault("packs", {}).setdefault("footprint", {})
    for k, v in DEFAULTS.items():
        if k not in mine:
            mine[k] = json.loads(json.dumps(v))
        elif isinstance(v, dict) and isinstance(mine[k], dict):
            for kk, vv in v.items():
                mine[k].setdefault(kk, vv)
    mine.setdefault("installed", dt.date.today().isoformat())
    mine.pop("removed", None)
    save_config(cfg)
    print("footprint pack installed.")
    print("  brain/knowledge/ is ready, every source is off, leave-out list:", ", ".join(mine["leave_out"]) or "none")
    print("  next: run /footprint in a chat to see what it would read and turn on the first source.")
    return 0


def check():
    ok = True
    print("footprint pack:")
    for f in FOLDERS:
        there = (KNOW / f).is_dir()
        ok &= there
        print(f"  {'ok     ' if there else 'MISSING'} brain/knowledge/{f}/")
    for p, what in ((KNOW / "README.md", "the folder law"), (KNOW / ".gitignore", "keeps _raw/ and _build/ private"),
                    (KNOW / "INDEX.md", "made by the first build (fine to be missing before then)")):
        there = p.exists()
        if p.name != "INDEX.md":
            ok &= there
        print(f"  {'ok     ' if there else 'missing'} {p.relative_to(ROOT)}: {what}")
    mine = (load_config().get("packs") or {}).get("footprint")
    if mine and not mine.get("removed"):
        on = [s for s, v in (mine.get("sources") or {}).items() if v]
        print(f"  ok      recorded in config.json (installed {mine.get('installed')}); sources on: "
              f"{', '.join(on) or 'none yet'}; leave out: {', '.join(mine.get('leave_out') or []) or 'none'}")
    else:
        ok = False
        print("  MISSING packs.footprint in brain/routines/config.json")
    import shutil as _sh
    print(f"  {'ok     ' if _sh.which('claude') else 'missing'} the claude command (needed for the extract step)")
    print(f"  {'ok     ' if sys.platform == 'darwin' else 'n/a    '} macOS (needed only for Notes and iMessage)")
    return 0 if ok else 1


def remove():
    cfg = load_config()
    mine = (cfg.get("packs") or {}).get("footprint")
    if mine:
        mine["removed"] = dt.date.today().isoformat()
        for s in mine.get("sources", {}):
            mine["sources"][s] = False
        save_config(cfg)
    tree_check("disallow-brain", "knowledge/")
    print("footprint pack unregistered: every source is off and no refresh will run.")
    print("  Nothing was moved or deleted. brain/knowledge/ is still there; move it to _trash/ yourself if you want it gone.")
    return 0


if __name__ == "__main__":
    arg = sys.argv[1] if len(sys.argv) > 1 else ""
    sys.exit({"--check": check, "--remove": remove, "": install}.get(arg, lambda: (print(__doc__), 2)[1])())
