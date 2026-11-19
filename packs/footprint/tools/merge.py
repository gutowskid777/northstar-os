#!/usr/bin/env python3
"""merge.py: build the knowledge tree from the extracted facts. Free: no model call unless the privacy model
check is on.

Reads every brain/knowledge/_build/<source>-facts.jsonl, runs each fact through privacy.py, folds near-duplicates,
and rewrites the tree whole:
  people/<slug>.md  projects/<slug>.md  decisions/<yyyy-mm>.md  facts/<topic>.md  timeline/<yyyy>.md
  people/_index.md (everyone, one line each)
Every line ends with its [source date] tag. No source, no line.

Idempotent: the files are rebuilt from the facts store on every run, so a rerun updates and never duplicates, and a
file whose text did not change is not touched. Text the user wrote between <!-- keep --> and <!-- /keep --> in a
file is carried over as is. A file the merge made earlier that has no facts left (say a new leave-out topic now
holds them all back) is moved to _trash/knowledge/<date>/, never deleted. Held-back lines are listed, with the
reason, in _build/held.json (private).

Usage: python3 packs/footprint/tools/merge.py [--people-min 1] [--model-calls 2]
"""
import argparse
import collections
import datetime as dt
import re
import shutil
import sys

from common import BUILD, KNOW, ROOT, TREE_FOLDERS, load_json, log, read_jsonl, save_json, save_text, settings, slug
from privacy import Filter, scrub

MARK = "<!-- made by packs/footprint/tools/merge.py: edit only inside the keep block -->"
KEEP_RX = re.compile(r"<!-- keep -->.*?<!-- /keep -->", re.S)
WORD_RX = re.compile(r"[a-z0-9]+")


def toks(text):
    return set(w for w in WORD_RX.findall(text.lower()) if len(w) > 2)


def jaccard(a, b):
    return len(a & b) / len(a | b) if a and b else 0.0


def load_facts():
    facts, seen = [], set()
    for p in sorted(BUILD.glob("*-facts.jsonl")):
        for f in read_jsonl(p):
            if f.get("id") in seen or not f.get("text") or not f.get("source"):
                continue
            seen.add(f["id"])
            f["text"] = scrub(f["text"])
            facts.append(f)
    return facts


def fold(facts):
    """Near-duplicates (same kind and subject, 80 percent the same words) keep the earliest-dated line."""
    groups = collections.defaultdict(list)
    for f in facts:
        groups[(f["kind"], (f.get("who") or "").lower().strip())].append(f)
    kept, dropped = [], 0
    for g in groups.values():
        g.sort(key=lambda f: (f.get("date") or "9999", f["id"]))
        out = []
        for f in g:
            t = toks(f["text"])
            if any(jaccard(t, toks(o["text"])) >= 0.8 for o in out):
                dropped += 1
                continue
            out.append(f)
        kept += out
    return kept, dropped


def keep_block(path, default):
    if path.exists():
        m = KEEP_RX.search(path.read_text(encoding="utf-8"))
        if m:
            return m.group(0)
    return f"<!-- keep -->\n{default}\n<!-- /keep -->"


def line(f):
    return f"- {f['text']} [{f['source']}]"


def render(path, title, keep_default, sections):
    """sections: list of (heading or None, [fact])."""
    out = [f"# {title}", MARK, "", keep_block(path, keep_default), ""]
    for heading, fs in sections:
        if not fs:
            continue
        if heading:
            out += [f"## {heading}", ""]
        out += [line(f) for f in sorted(fs, key=lambda f: (f.get("date") or "9999", f["text"]))]
        out.append("")
    return "\n".join(out).rstrip() + "\n"


def write(path, text, written):
    written.add(path)
    if path.exists() and path.read_text(encoding="utf-8") == text:
        return 0
    save_text(path, text)
    return 1


def build(facts, people_min):
    files = {}            # path -> text
    people = collections.defaultdict(list)
    names = {}
    projects = collections.defaultdict(list)
    pnames = {}
    decisions = collections.defaultdict(list)
    topics = collections.defaultdict(list)
    timeline = collections.defaultdict(list)
    for f in facts:
        who = (f.get("who") or "").strip()
        k = f["kind"]
        if k == "person" and who and who.lower() not in ("me", "owner", "user"):
            s = slug(who)
            people[s].append(f)
            names[s] = max(names.get(s, ""), who, key=len)
        elif k == "project":
            s = slug(who or "untitled")
            projects[s].append(f)
            pnames[s] = pnames.get(s) or who
        elif k == "decision":
            decisions[(f.get("date") or "")[:7] or "undated"].append(f)
        elif k == "event":
            timeline[(f.get("date") or "")[:4] or "undated"].append(f)
        else:
            topics[slug(f.get("topic") or "other")].append(f)
    index_lines = []
    for s, fs in sorted(people.items()):
        if len(fs) < people_min:
            continue
        files[KNOW / "people" / f"{s}.md"] = render(
            KNOW / "people" / f"{s}.md", names[s],
            "how to talk to them: (your own line goes here; the merge never changes it)",
            [("What I know", fs)])
        last = max((f.get("date") or "" for f in fs), default="")
        index_lines.append(f"- {names[s]}: people/{s}.md, {len(fs)} lines" + (f", latest {last}" if last else ""))
    if index_lines:
        files[KNOW / "people" / "_index.md"] = "\n".join(
            ["# Everyone in people/", MARK, "", *index_lines]) + "\n"
    for s, fs in sorted(projects.items()):
        files[KNOW / "projects" / f"{s}.md"] = render(KNOW / "projects" / f"{s}.md", pnames[s] or s,
                                                      "summary: (your own line goes here)", [("History", fs)])
    for m, fs in sorted(decisions.items()):
        files[KNOW / "decisions" / f"{m}.md"] = render(KNOW / "decisions" / f"{m}.md", f"Decisions, {m}",
                                                       "notes: (yours)", [(None, fs)])
    for t, fs in sorted(topics.items()):
        files[KNOW / "facts" / f"{t}.md"] = render(KNOW / "facts" / f"{t}.md", f"Facts: {t}",
                                                   "notes: (yours)", [(None, fs)])
    for y, fs in sorted(timeline.items()):
        by_month = collections.defaultdict(list)
        for f in fs:
            by_month[(f.get("date") or "")[:7] or "undated"].append(f)
        files[KNOW / "timeline" / f"{y}.md"] = render(KNOW / "timeline" / f"{y}.md", f"Timeline, {y}",
                                                      "notes: (yours)", sorted(by_month.items()))
    return files


def sweep(written):
    """Move merge-made files that are no longer produced to _trash/knowledge/<date>/ (never delete)."""
    moved = 0
    dest = ROOT / "_trash" / "knowledge" / dt.date.today().isoformat()
    for folder in TREE_FOLDERS:
        for p in sorted((KNOW / folder).glob("*.md")):
            if p in written:
                continue
            if MARK not in p.read_text(encoding="utf-8", errors="replace"):
                continue
            dest.mkdir(parents=True, exist_ok=True)
            target = dest / f"{folder}-{p.name}"
            n = 2
            while target.exists():
                target = dest / f"{folder}-{p.stem}-{n}.md"
                n += 1
            shutil.move(str(p), str(target))
            moved += 1
    return moved


def main():
    st = settings()
    ap = argparse.ArgumentParser(description="Rebuild the knowledge tree from the extracted facts.")
    ap.add_argument("--people-min", type=int, default=int(st.get("people_min", 1)),
                    help="facts a person needs before they get a file (default 1)")
    ap.add_argument("--model-calls", type=int, default=2,
                    help="model calls allowed for the privacy model check, when it is on (default 2)")
    a = ap.parse_args()
    for d in TREE_FOLDERS:
        (KNOW / d).mkdir(parents=True, exist_ok=True)
    facts = load_facts()
    filt = Filter()
    for f in facts:
        filt.reason(f["text"])
    if filt.doubtful:
        filt.judge_pending(a.model_calls)
    keep, held = [], []
    for f in facts:
        why = filt.reason(f["text"])
        if why:
            held.append({"id": f["id"], "why": why, "source": f["source"], "text": f["text"]})
        else:
            keep.append(f)
    kept, dropped = fold(keep)
    files = build(kept, a.people_min)
    written, changed = set(), 0
    for path, text in files.items():
        changed += write(path, text, written)
    moved = sweep(written)
    save_json(BUILD / "held.json", {"what": "lines held back from the tree, and why (private, never committed)",
                                    "count": len(held), "lines": held})
    why_counts = collections.Counter(h["why"].split(" (")[0] for h in held)
    counts = {"t": dt.datetime.now().isoformat(timespec="seconds"), "facts_total": len(kept),
              "held": dict(why_counts), "folded": dropped, "files": len(files), "changed": changed, "moved": moved,
              "per_source": dict(collections.Counter(f.get("src", "?") for f in kept))}
    save_json(BUILD / "merge-counts.json", counts)
    log(f"merge: {len(facts)} facts read, {len(held)} held back ({', '.join(f'{k} {v}' for k, v in why_counts.items()) or 'none'}), "
        f"{dropped} near-duplicates folded, {len(kept)} in the tree, {len(files)} files ({changed} changed"
        + (f", {moved} moved to _trash" if moved else "") + ")")
    return 0


if __name__ == "__main__":
    sys.exit(main())
