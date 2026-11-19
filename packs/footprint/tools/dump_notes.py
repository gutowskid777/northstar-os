#!/usr/bin/env python3
"""dump_notes.py: source tier 3. Apple Notes, Mac only, read only.

Exports every note through osascript (the Mac's own scripting tool) and writes one .txt per note to
brain/knowledge/_raw/notes/. Locked notes are skipped (their text cannot be read anyway), and so is Recently
Deleted. A note is rewritten only when its text changed.

Usage:
  python3 packs/footprint/tools/dump_notes.py              dump
  python3 packs/footprint/tools/dump_notes.py --estimate   counts and size only, writes nothing
Test hook: NORTHSTAR_NOTES_JSON=<file> reads a JSON list of notes instead of asking the Notes app.
"""
import argparse
import datetime as dt
import json
import os
import pathlib
import subprocess
import sys

from common import BUILD, RAW, ensure_dirs, estimate_line, load_json, log, save_json, slug, write_raw

OUT = RAW / "notes"
STATE = BUILD / "dump-notes-state.json"

JXA = r"""
const Notes = Application('Notes');
const out = [];
for (const acct of Notes.accounts()) {
  for (const f of acct.folders()) {
    const fname = f.name();
    if (fname === 'Recently Deleted') continue;
    for (const n of f.notes()) {
      let locked = false;
      try { locked = n.passwordProtected(); } catch (e) {}
      const rec = { id: n.id(), folder: fname, title: n.name(), locked: locked,
                    modified: n.modificationDate().toISOString() };
      if (!locked) { try { rec.body = n.plaintext(); } catch (e) { rec.body = ''; } }
      out.push(rec);
    }
  }
}
JSON.stringify(out);
"""

PERMISSION_HELP = """Notes could not be read: macOS has not given this app permission to control Notes.
Fix: open System Settings, then Privacy & Security, then Automation. Find the app you run Claude in (Terminal,
iTerm or the Claude app), and switch on Notes under it. Then run this again."""


def load_notes():
    if os.environ.get("NORTHSTAR_NOTES_JSON"):
        return json.loads(pathlib.Path(os.environ["NORTHSTAR_NOTES_JSON"]).read_text(encoding="utf-8"))
    if sys.platform != "darwin":
        raise SystemExit("notes: Apple Notes only exists on a Mac. This source is off on this computer.")
    r = subprocess.run(["osascript", "-l", "JavaScript", "-e", JXA], capture_output=True, text=True, timeout=900)
    if r.returncode != 0:
        err = r.stderr.strip()
        if "-1743" in err or "not authorized" in err.lower() or "not allowed" in err.lower():
            raise SystemExit(PERMISSION_HELP)
        raise SystemExit("notes: the export failed: " + err[:300])
    return json.loads(r.stdout or "[]")


def main():
    ap = argparse.ArgumentParser(description="Dump Apple Notes for the knowledge brain (Mac only).")
    ap.add_argument("--estimate", action="store_true", help="print counts and size, write nothing")
    a = ap.parse_args()
    notes = load_notes()
    live = [n for n in notes if not n.get("locked")]
    locked = len(notes) - len(live)
    if a.estimate:
        chars = sum(len(n.get("body") or "") for n in live)
        print(estimate_line("notes", [("notes", len(live)), ("locked, skipped", locked)], chars))
        return 0
    ensure_dirs()
    state = load_json(STATE, {})
    used, changed = {}, 0
    for n in sorted(live, key=lambda n: str(n.get("id"))):
        base = slug(n.get("title") or "untitled")
        used[base] = used.get(base, 0) + 1
        name = base if used[base] == 1 else f"{base}-{used[base]}"
        mod = str(n.get("modified") or "")[:10] or dt.date.today().isoformat()
        head = (f"# note: {n.get('title') or 'untitled'}\n# folder: {n.get('folder', '')}\n# modified: {mod}\n"
                f"# tag: notes \"{(n.get('title') or 'untitled')[:40]}\" {mod}\n\n")
        if write_raw(OUT / f"{name}.txt", head + (n.get("body") or "") + "\n"):
            changed += 1
        state[str(n.get("id"))] = {"file": name, "modified": mod}
    state["_last_run"] = dt.datetime.now().isoformat(timespec="seconds")
    save_json(STATE, state)
    log(f"notes: {len(live)} notes checked, {changed} new or changed, {locked} locked skipped")
    return 0


if __name__ == "__main__":
    sys.exit(main())
