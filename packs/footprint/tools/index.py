#!/usr/bin/env python3
"""index.py: write brain/knowledge/INDEX.md, the only file a chat loads first. Never more than 80 lines.

Free, no model. Lists what is in each folder with counts, the last refresh and how to use the tree. Text the user
wrote between <!-- keep --> and <!-- /keep --> is carried over. If the lists would push the file past 80 lines they
are shortened ("and 12 more"), never the cap raised.

Usage: python3 packs/footprint/tools/index.py
"""
import sys

from common import BUILD, KNOW, TREE_FOLDERS, load_json, log, save_text
from merge import KEEP_RX

CAP = 80
WHAT = {
    "people": "one file per person: who they are, what is owed, every dated line",
    "projects": "the history of each build, job or idea, dead ones too",
    "decisions": "what you decided and why, one file per month",
    "facts": "facts about you, one file per topic",
    "timeline": "what happened, one file per year",
}


def folder_line(folder, room):
    files = [p for p in sorted((KNOW / folder).glob("*.md")) if not p.name.startswith("_")]
    lines = sum(1 for p in files for l in p.read_text(encoding="utf-8").splitlines() if l.startswith("- "))
    if folder == "people":
        files.sort(key=lambda p: -p.stat().st_size)
    names = [p.stem for p in files]
    shown = names[:room]
    more = f" and {len(names) - len(shown)} more" + (" (people/_index.md lists everyone)" if folder == "people" else "")
    listing = ", ".join(shown) + (more if len(names) > len(shown) else "")
    return f"- {folder}/: {len(files)} files, {lines:,} lines. {WHAT[folder]}." + (f" {listing}" if listing else "")


def render(room):
    mc = load_json(BUILD / "merge-counts.json", {})
    old = (KNOW / "INDEX.md").read_text(encoding="utf-8") if (KNOW / "INDEX.md").exists() else ""
    m = KEEP_RX.search(old)
    keep = m.group(0) if m else "<!-- keep -->\nnotes: (your own lines here; the index never changes them)\n<!-- /keep -->"
    held = mc.get("held") or {}
    per = mc.get("per_source") or {}
    out = [
        "# brain/knowledge/INDEX.md: start here (made by packs/footprint/tools/index.py, max 80 lines)",
        "",
        "## How to use it",
        "- Load this file, then open only the one file you need. Never load the whole folder.",
        "- Every line ends with its [source date]. No source, no line. Nothing here is a task.",
        "- Facts about a person: people/<name>.md. Everyone: people/_index.md.",
        "- The law of this folder: README.md. Raw dumps in _raw/ are private and never committed.",
        "",
        "## What is here",
        f"Last refresh: {mc.get('t', 'never')}. {mc.get('facts_total', 0):,} sourced lines in all.",
    ]
    for folder in TREE_FOLDERS:
        out.append(folder_line(folder, room))
    if per:
        out.append("- lines per source: " + ", ".join(f"{k} {v}" for k, v in sorted(per.items())))
    if held:
        out.append("- held back by the privacy rules: " + ", ".join(f"{k} {v}" for k, v in sorted(held.items())))
    out += ["", keep, ""]
    return "\n".join(out)


def main():
    room = 30
    text = render(room)
    while len(text.splitlines()) > CAP or max(len(l) for l in text.splitlines()) > 2000:
        room = max(0, room // 2)
        text = render(room)
        if room == 0:
            break
    save_text(KNOW / "INDEX.md", text)
    n = len(text.splitlines())
    log(f"index: INDEX.md written, {n} lines (cap {CAP})")
    return 0 if n <= CAP else 1


if __name__ == "__main__":
    sys.exit(main())
