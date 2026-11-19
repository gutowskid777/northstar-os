#!/usr/bin/env python3
"""refresh.py: the weekly pass (job id `footprint-refresh`). Only what is new since the last refresh.

For every source the user turned on (brain/routines/config.json, packs.footprint.sources): dump (only new or changed
text is rewritten), then extract within the call budget, then merge and index. One failed source never stops the
others. If nothing new turned up, nothing is merged and the run says "nothing new" (no model call spent).
Writes brain/knowledge/_build/weekly-<date>.md (plain report) and _build/latest.json, then one run-log line.

The connectors source (mail, calendar, Slack) is not run here: only a chat can call connectors. Its routine,
packs/footprint/routines/footprint-connectors.md, fills _raw/connectors/ and this pass reads whatever it left.

Usage: python3 packs/footprint/tools/refresh.py [--max-calls 25] [--force] [--only <source>]
"""
import argparse
import datetime as dt
import subprocess
import sys

from common import BUILD, HERE, SOURCES, ensure_dirs, load_json, log, read_jsonl, runlog, save_json, save_text, settings
import extract

DUMPS = {"written": "dump_written.py", "chats": "dump_chats.py", "notes": "dump_notes.py",
         "imessage": "dump_imessage.py"}


def count_facts():
    return sum(len(read_jsonl(p)) for p in BUILD.glob("*-facts.jsonl"))


def main():
    st = settings()
    ap = argparse.ArgumentParser(description="The weekly knowledge-brain refresh.")
    ap.add_argument("--max-calls", type=int, default=int(st.get("max_calls", 25)))
    ap.add_argument("--force", action="store_true", help="merge and index even when nothing is new")
    ap.add_argument("--only", choices=SOURCES, help="just this source")
    a = ap.parse_args()
    ensure_dirs()
    on = [s for s in SOURCES if (st.get("sources") or {}).get(s)]
    if a.only:
        on = [a.only]
    if not on:
        print("No sources are on yet. Run /footprint to turn one on.")
        runlog("footprint-refresh", "skipped", "no sources on", label="Footprint refresh")
        return 0
    problems, before = [], count_facts()
    for s in on:
        if s in DUMPS:
            r = subprocess.run([sys.executable, str(HERE / DUMPS[s])], capture_output=True, text=True)
            msg = (r.stdout.strip() or r.stderr.strip()).splitlines()
            print(*msg, sep="\n")
            if r.returncode != 0:
                problems.append(f"{s}: dump failed: {(msg or ['no message'])[0][:160]}")
                continue
    calls = left = 0
    for s in on:
        if calls >= a.max_calls:
            left += len([p for p in extract.pieces(s)
                         if p[0] not in load_json(BUILD / f"extract-state-{s}.json", {})])
            continue
        c, f, l = extract.run(s, a.max_calls - calls)
        calls += c
        left += l
        log(f"extract {s}: {c} calls, {f} new facts, {l} pieces left")
    new = count_facts() - before
    stamp = dt.date.today().isoformat()
    if new == 0 and not a.force:
        note = f"nothing new ({calls} calls" + (f", {left} pieces left" if left else "") + ")"
        print("Refresh:", note)
        save_json(BUILD / "latest.json", {"at": dt.datetime.now().isoformat(timespec="seconds"), "new_facts": 0,
                                          "calls": calls, "left": left, "problems": problems})
        runlog("footprint-refresh", "partial" if problems else "ok", note, label="Footprint refresh")
        return 0
    for tool in ("merge.py", "index.py"):
        r = subprocess.run([sys.executable, str(HERE / tool)], capture_output=True, text=True)
        print(r.stdout.strip())
        if r.returncode != 0:
            problems.append(f"{tool} failed: {(r.stderr or r.stdout).strip()[:160]}")
    mc = load_json(BUILD / "merge-counts.json", {})
    report = [f"# Footprint refresh, {stamp}", "",
              f"- Sources read: {', '.join(on)}",
              f"- New facts: {new} from {calls} model calls" + (f" ({left} pieces left for next time)" if left else ""),
              f"- In the tree now: {mc.get('facts_total', 0)} lines in {mc.get('files', 0)} files "
              f"({mc.get('changed', 0)} files changed)",
              f"- Held back by the privacy rules: " + (", ".join(f"{k} {v}" for k, v in (mc.get('held') or {}).items()) or "none"),
              "- Problems: " + ("; ".join(problems) if problems else "none"), ""]
    save_text(BUILD / f"weekly-{stamp}.md", "\n".join(report))
    save_json(BUILD / "latest.json", {"at": dt.datetime.now().isoformat(timespec="seconds"), "new_facts": new,
                                      "calls": calls, "left": left, "problems": problems})
    print("\n".join(report))
    status = "partial" if problems or left else "ok"
    runlog("footprint-refresh", status, f"{new} new facts, {calls} calls" + (f", {left} left" if left else ""),
           label="Footprint refresh")
    return 0


if __name__ == "__main__":
    sys.exit(main())
