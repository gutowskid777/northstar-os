#!/usr/bin/env python3
"""install.py: install the connect pack. Idempotent: safe to run again.

  python3 packs/connect/install.py            create dashboard/data/today/, record the pack in config.json
  python3 packs/connect/install.py --check    what is installed, which connectors are on, which pieces exist
  python3 packs/connect/install.py --remove   unregister the pack (moves nothing; your data stays)

The connectors themselves are not installed here: they live in your Claude account (Settings, then Connectors).
/connect finds the ones this session has and writes brain/connectors.md.
"""
import datetime as dt
import json
import pathlib
import subprocess
import sys

PACK = pathlib.Path(__file__).resolve().parent
ROOT = PACK.parents[1]
CONFIG = ROOT / "brain" / "routines" / "config.json"
TODAY = ROOT / "dashboard" / "data" / "today"
REGISTRY = ROOT / "brain" / "connectors.md"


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


def install():
    TODAY.mkdir(parents=True, exist_ok=True)
    cfg = load_config()
    mine = cfg.setdefault("packs", {}).setdefault("connect", {})
    mine.setdefault("installed", dt.date.today().isoformat())
    mine.setdefault("extra_jobs", [])
    mine.pop("removed", None)
    save_config(cfg)
    print("connect pack installed.")
    print("  dashboard/data/today/ is ready.")
    if not REGISTRY.exists():
        print("  note: brain/connectors.md is missing. /connect will write it.")
    print("  next: run /connect in a chat. It finds your connectors and asks which to turn on.")
    return 0


def check():
    ok = True
    print("connect pack:")
    mine = (load_config().get("packs") or {}).get("connect")
    if mine and not mine.get("removed"):
        print(f"  ok      recorded in config.json (installed {mine.get('installed')})")
    else:
        ok = False
        print("  MISSING packs.connect in brain/routines/config.json")
    print(f"  {'ok     ' if TODAY.is_dir() else 'MISSING'} dashboard/data/today/")
    if REGISTRY.exists():
        r = subprocess.run([sys.executable, str(PACK / "tools" / "connectors.py"), "list"], capture_output=True, text=True)
        print("  ok      brain/connectors.md:")
        print("          " + r.stdout.strip().replace("\n", "\n          "))
    else:
        ok = False
        print("  MISSING brain/connectors.md (run /connect)")
    pieces = sorted(p.stem for p in TODAY.glob("*.json")) if TODAY.is_dir() else []
    print(f"  info    Today pieces saved so far: {', '.join(pieces) or 'none yet'}")
    voice = ROOT / "brain" / "docs" / "voice.md"
    print(f"  info    voice profile: {'brain/docs/voice.md' if voice.exists() else 'not made yet (say: learn my voice)'}")
    return 0 if ok else 1


def remove():
    cfg = load_config()
    mine = (cfg.get("packs") or {}).get("connect")
    if mine:
        mine["removed"] = dt.date.today().isoformat()
        save_config(cfg)
    print("connect pack unregistered: no connect job will run.")
    print("  Nothing was moved or deleted: brain/connectors.md and dashboard/data/today/ are still there.")
    return 0


if __name__ == "__main__":
    arg = sys.argv[1] if len(sys.argv) > 1 else ""
    sys.exit({"--check": check, "--remove": remove, "": install}.get(arg, lambda: (print(__doc__), 2)[1])())
