#!/usr/bin/env python3
"""extract.py: turn raw dumps into candidate facts, through `claude -p` on the user's subscription.

Reads brain/knowledge/_raw/<source>/ (every .txt, folders included), cuts each file into pieces of about 24,000
characters, cuts secrets out of each piece (privacy.py) before it is sent, and asks the model for the facts worth
keeping. Facts land in brain/knowledge/_build/<source>-facts.jsonl (private). A piece already read is never read
again (its fingerprint is kept in _build/extract-state-<source>.json), so a rerun only costs what is new.

Budget: at most --max-calls model calls per run (default 25, or packs.footprint.max_calls). At the cap it stops
cleanly and says how much is left, so a big footprint builds over several sessions.

Usage:
  python3 packs/footprint/tools/extract.py <source|all> [--max-calls 25] [--dry-run]
  sources: written chats notes imessage connectors
  --dry-run   says what it would send and how many calls, sends nothing
"""
import argparse
import datetime as dt
import re
import sys

from common import (BUILD, CHUNK_CHARS, RAW, ROOT, SOURCES, KINDS, append_jsonl, ensure_dirs, fact_id, load_json,
                    log, save_json, settings, sha)
from llm import LLMError, ask
from privacy import scrub

MAX_FACTS = 40

SYSTEM = """You pull durable knowledge out of a person's own files and messages for their private second brain.
"ME" or "USER" in the text is the owner. Output only facts worth remembering a year from now. JSON only."""

PROMPT = """Who the owner is (from their own notes, may be empty):
{identity}

From the text below, list the facts worth keeping. Each fact has:
- "kind": person (about another person: who they are, how the owner knows them, what they want, what is owed),
  project (a build, job, club, idea: what it is, its status, why it changed), decision (something the owner chose,
  with the reason), fact (about the owner: "topic" is one word such as work, school, money, health, habits, tools,
  tastes, family, other), event (something that happened on a date).
- "who": the person's full name as written, the project name, or "me" for facts about the owner.
- "topic": one word (use "" when it does not fit).
- "text": one plain sentence that stands alone. Name people, never "he" or "they". No dashes as punctuation.
- "date": YYYY-MM-DD or YYYY-MM when it was true or said, from the timestamps. "" when unknown.
Skip small talk, logistics ("omw"), jokes with no information, and anything about the assistant's own work.
Never output passwords, codes, card, account or ID numbers. At most {max_facts} facts. None worth keeping: [].
Return JSON only: {{"facts": [{{"kind": "...", "who": "...", "topic": "...", "text": "...", "date": "..."}}]}}

SOURCE: {label}
TEXT:
{chunk}"""


def identity():
    p = ROOT / "brain" / "facts-core.md"
    if not p.exists():
        return ""
    lines = [l for l in p.read_text(encoding="utf-8").splitlines() if l.strip() and not l.startswith("#")]
    return "\n".join(lines)[:1500]


def chunk_text(text, size=CHUNK_CHARS):
    if len(text) <= size:
        return [text]
    out, cur, n = [], [], 0
    for line in text.splitlines(keepends=True):
        if n + len(line) > size and cur:
            out.append("".join(cur))
            cur, n = [], 0
        cur.append(line[:size])
        n += len(line[:size])
    if cur:
        out.append("".join(cur))
    return out


def file_tag(source, path, text):
    """(label, fallback date) from the '# tag:' header line the dump wrote."""
    m = re.search(r"^# tag: (\S+) (.+?) (\d{4}-\d{2}(?:-\d{2})?)\s*$", text, re.M)
    if m:
        return m.group(2), m.group(3)
    return path.stem, ""


def pieces(source):
    """[(key, label, date, text)] for every piece of every raw file of one source, in a stable order."""
    base = RAW / source
    out = []
    if not base.exists():
        return out
    for p in sorted(base.rglob("*.txt")):
        text = p.read_text(encoding="utf-8", errors="replace")
        label, date = file_tag(source, p, text)
        body = re.sub(r"\A(?:#[^\n]*\n)+\n?", "", text)
        for i, c in enumerate(chunk_text(body)):
            if len(c.strip()) < 40:
                continue
            out.append((sha(f"{source}|{p.relative_to(base)}|{i}|{c}"), label, date, c))
    return out


def clean_date(d, fallback):
    d = str(d or "").strip()
    if re.fullmatch(r"\d{4}-\d{2}(-\d{2})?", d):
        return d
    return fallback or ""


def run(source, max_calls, dry_run=False):
    """Returns (calls made, facts added, pieces left)."""
    state_path = BUILD / f"extract-state-{source}.json"
    state = load_json(state_path, {})
    todo = [p for p in pieces(source) if p[0] not in state]
    if dry_run:
        chars = sum(len(p[3]) for p in todo)
        print(f"{source}: {len(todo)} new pieces, {chars:,} characters, {len(todo)} model calls "
              f"(the cap is {max_calls} a run). Nothing sent.")
        return 0, 0, len(todo)
    ident = identity()
    calls = added = 0
    out_path = BUILD / f"{source}-facts.jsonl"
    seen = {r.get("id") for r in load_jsonl_ids(out_path)}
    for key, label, date, chunk in todo:
        if calls >= max_calls:
            break
        prompt = PROMPT.format(identity=ident or "(not written yet)", max_facts=MAX_FACTS,
                               label=f"{source} {label}", chunk=scrub(chunk))
        try:
            data = ask(prompt, system=SYSTEM)
        except LLMError as e:
            log(f"extract {source}: stopped, {e}")
            break
        calls += 1
        facts = (data or {}).get("facts", []) if isinstance(data, dict) else (data or [])
        rows = []
        for f in facts[:MAX_FACTS]:
            if not isinstance(f, dict):
                continue
            kind = str(f.get("kind", "")).strip().lower()
            text = scrub(re.sub(r"\s+", " ", str(f.get("text", ""))).strip())
            if kind not in KINDS or len(text) < 8:
                continue
            fdate = clean_date(f.get("date"), date)
            tag = f"{source} {label} {fdate or dt.date.today().isoformat()}"
            fid = fact_id(tag, text)
            if fid in seen:
                continue
            seen.add(fid)
            rows.append({"id": fid, "kind": kind, "who": str(f.get("who") or "").strip()[:80] or "me",
                         "topic": str(f.get("topic") or "").strip().lower()[:20], "text": text[:400],
                         "date": fdate, "source": tag, "src": source, "piece": key})
        append_jsonl(out_path, rows)
        state[key] = {"facts": len(rows), "at": dt.datetime.now().isoformat(timespec="seconds")}
        save_json(state_path, state)
        added += len(rows)
    left = len([p for p in todo if p[0] not in state])
    return calls, added, left


def load_jsonl_ids(path):
    from common import read_jsonl
    return read_jsonl(path)


def main():
    st = settings()
    ap = argparse.ArgumentParser(description="Pull candidate facts out of the raw dumps with claude -p.")
    ap.add_argument("source", help="one of: " + " ".join(SOURCES) + ", or all")
    ap.add_argument("--max-calls", type=int, default=int(st.get("max_calls", 25)), help="model calls this run")
    ap.add_argument("--dry-run", action="store_true", help="say what would be sent, send nothing")
    a = ap.parse_args()
    ensure_dirs()
    sources = list(SOURCES) if a.source == "all" else [a.source]
    if any(s not in SOURCES for s in sources):
        print("unknown source. Pick one of:", " ".join(SOURCES))
        return 2
    budget, total_calls, total_facts, total_left = a.max_calls, 0, 0, 0
    for s in sources:
        calls, facts, left = run(s, budget - total_calls, a.dry_run)
        total_calls += calls
        total_facts += facts
        total_left += left
        if not a.dry_run:
            log(f"extract {s}: {calls} calls, {facts} new facts, {left} pieces left")
    if not a.dry_run:
        if total_left and total_calls >= a.max_calls:
            print(f"Stopped at the cap: {total_calls} of {a.max_calls} calls used. {total_left} pieces are left "
                  f"(about {total_left} calls). Run it again in a later session to keep building.")
        elif total_left:
            print(f"Stopped early after {total_calls} calls (see the line above). {total_left} pieces are left.")
        else:
            print(f"Done: {total_calls} calls, {total_facts} new facts, nothing left to read.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
