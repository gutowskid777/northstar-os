#!/usr/bin/env python3
"""dump_written.py: source tier 1. The brain's own files and the user's project context files.

Free and already theirs: nothing leaves the computer at this step. Copies each file's text to
brain/knowledge/_raw/written/<name>.txt with a short header. A file is rewritten only when it changed, so the
extract step only reads what is new.

Usage:
  python3 packs/footprint/tools/dump_written.py              dump
  python3 packs/footprint/tools/dump_written.py --estimate   counts and size only, writes nothing
"""
import argparse
import datetime as dt
import sys

from common import BUILD, RAW, ROOT, ensure_dirs, estimate_line, load_json, log, save_json, slug, write_raw

GLOBS = [
    "brain/facts-core.md", "brain/goals.md", "brain/brain-state.md", "brain/history/*.md", "brain/docs/*.md",
    "brain/workflows/*.md", "projects/*/context.md", "projects/_parked/*/context.md", "school/context.md",
]
OUT = RAW / "written"
STATE = BUILD / "dump-written-state.json"


def files():
    seen, out = set(), []
    for g in GLOBS:
        for p in sorted(ROOT.glob(g)):
            if p.is_file() and p not in seen and "knowledge" not in p.parts:
                seen.add(p)
                out.append(p)
    return out


def main():
    ap = argparse.ArgumentParser(description="Dump the brain's own written files for the knowledge brain.")
    ap.add_argument("--estimate", action="store_true", help="print counts and size, write nothing")
    a = ap.parse_args()
    fs = files()
    if a.estimate:
        chars = sum(len(p.read_text(encoding="utf-8", errors="replace")) for p in fs)
        print(estimate_line("written", [("files", len(fs))], chars))
        return 0
    ensure_dirs()
    state = load_json(STATE, {})
    changed = 0
    for p in fs:
        rel = p.relative_to(ROOT).as_posix()
        mod = dt.date.fromtimestamp(p.stat().st_mtime).isoformat()
        head = f"# file: {rel}\n# modified: {mod}\n# tag: written {rel} {mod}\n\n"
        name = slug(rel.replace("/", "-").removesuffix(".md"))
        if write_raw(OUT / f"{name}.txt", head + p.read_text(encoding="utf-8", errors="replace")):
            changed += 1
        state[rel] = {"modified": mod}
    state["_last_run"] = dt.datetime.now().isoformat(timespec="seconds")
    save_json(STATE, state)
    log(f"written: {len(fs)} files checked, {changed} new or changed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
