#!/usr/bin/env python3
"""queue-rank.py: score every open row of brain/queue.json 0 to 10 against brain/goals.md.

  python3 brain/tools/queue-rank.py              the ranked list, best first, with the reason for each score
  python3 brain/tools/queue-rank.py --top 5      only the first five
  python3 brain/tools/queue-rank.py --json       the same list as JSON (for the dashboard or a routine)
  python3 brain/tools/queue-rank.py --write      also store each score in the row's optional `score` field
  python3 brain/tools/queue-rank.py --queue PATH --goals PATH   rank another pair of files (the example/ ones)

No model call. The score is a rule, so the same files always give the same ranking, and anyone can
read why a row landed where it did. The weekly review and /move read this list; a person decides.

THE RUBRIC (0 to 10, one integer per row):
  Base by type:   task 4, bug 5, decision 5, idea 2. A reference row is always 0: a fact to look up,
                  never an action, and never an archive candidate.
  Goal attachment (the best one counts, they do not stack; a Parked match always wins). A row's own `goal` field
  wins when it is set (season:1, season:2, season:3, long-term, chain, maintain, parked). Otherwise a row attaches
  to a goal line when it shares two meaningful words with it, or its project (the words of project_id) appears in it:
                  this season #1 +4, #2 +3, #3 +2; the long-term goal or its chain +2;
                  Maintain only +0; Parked -2.
  Starred:        +2 (the user said this one matters).
  Dated:          a `due` or `expires` date passed, or within 3 days: +3; within 7 days: +2.
  In motion:      status doing +1; status blocked -1.
  Age:            an idea or task untouched for 30+ days -1, 60+ days -2 (uses `updated`, else `created`).
  Clamp to 1..10 for open rows. Closed rows (done, killed, merged, archived, answered, expired) are not ranked.
A row scoring 2 or less is a kill-list candidate for the weekly review.
Cost is not an input: score what a row is worth, not what it takes.
"""
import datetime as dt
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CLOSED = {"done", "killed", "merged", "archived", "answered", "expired"}
BASE = {"task": 4, "bug": 5, "decision": 5, "idea": 2, "reference": 0}
STOP = set("""a an and are as at be been but by can do for from get got has have how i if in into is it its
just like make more my no not now of on one or our out so than that the their them then there these they this
to too up us very was we what when which who why will with without you your want need also about over under
only every each first last next week weeks month year real thing things work moved set yet nothing""".split())


def stem(w):
    for suf in ("ing", "ed", "es", "s"):
        if w.endswith(suf) and len(w) - len(suf) >= 4:
            return w[: -len(suf)]
    return w


def words(s):
    out = set()
    for w in re.findall(r"[a-z0-9][a-z0-9'+-]{2,}", (s or "").lower()):
        for part in [w] + (w.split("-") if "-" in w else []):   # "shift-swap" also counts as shift, swap
            if len(part) >= 3 and part not in STOP:
                out.add(stem(part))
    return out


GOAL_FIELD = re.compile(r"^(season)[: #]*([123])$|^(long-term|chain|maintain|parked)$")


def stated_goal(row):
    """The row's own `goal` field, set by whoever filed it: season:1, season:2, season:3, long-term,
    chain, maintain or parked. A person or a model knows which goal a row serves; word matching
    can only guess. When the field is there it wins."""
    m = GOAL_FIELD.match(str(row.get("goal") or "").strip().lower())
    if not m:
        return None
    if m.group(1):
        return ("season #" + m.group(2), {"1": 4, "2": 3, "3": 2}[m.group(2)])
    return {"long-term": ("long-term goal", 2), "chain": ("the chain", 2),
            "maintain": ("maintain only", 0), "parked": ("parked", -2)}[m.group(3)]


def section(text, head):
    m = re.search(r"^## " + head + r"[^\n]*\n(.*?)(?=^## |\Z)", text, re.M | re.S)
    return re.sub(r"<!--.*?-->", "", m.group(1), flags=re.S) if m else ""


def lines(block):
    out = []
    for ln in block.splitlines():
        ln = re.sub(r"^\s*(?:\d+\.|-)\s+", "", ln).replace("**", "").strip()
        if ln and "not set yet" not in ln.lower() and "nothing yet" not in ln.lower():
            out.append(ln)
    return out


def load_goals(path):
    try:
        text = open(path, encoding="utf-8").read()
    except OSError:
        return []
    goals = []
    season = section(text, "This season")
    ranked = re.findall(r"^\s*([123])\.\s+(.+(?:\n(?!\s*\d\.)\s{2,}.+)*)", season, re.M)
    for n, body in ranked:
        body = " ".join(body.split()).replace("**", "")
        if "not set yet" not in body.lower():
            goals.append((f"season #{n}", {"1": 4, "2": 3, "3": 2}[n], body))
    for head, label in (("Where I.?m going", "long-term goal"), ("How it feeds itself", "the chain")):
        for ln in lines(section(text, head)):
            goals.append((label, 2, ln))
    for ln in lines(section(text, "Maintain only")):
        goals.append(("maintain only", 0, ln))
    for ln in lines(section(text, "Parked")):
        goals.append(("parked", -2, ln))
    return goals


def parse_date(s):
    try:
        return dt.date.fromisoformat(str(s)[:10])
    except (TypeError, ValueError):
        return None


def score(row, goals, today):
    t = row.get("type", "task")
    if t == "reference":
        return 0, ["reference: lookup only"]
    s, why = BASE.get(t, 3), [t]
    text = " ".join(str(row.get(k) or "") for k in ("text", "title", "verbatim", "next", "rationale"))
    rw, pid = words(text), (row.get("project_id") or "").lower()
    pw = words(pid) - {"general"}          # a row inherits its project's goal: "cafe-swap" is cafe, swap
    best = None
    stated = stated_goal(row)
    if stated:
        best = (stated[0], stated[1], stated[0] == "parked")
    for label, bonus, body in ([] if stated else goals):
        bl = body.lower()
        gw = words(body)
        shared = rw & gw
        hit = len(shared) >= 2 or (pid and pid not in ("general", "") and
                                   (pid in bl or pid.replace("-", " ") in bl or
                                    len(pw & gw) >= 2 or (pw & gw and shared)))
        if hit and label == "parked":
            best = (label, bonus, True)
        elif hit and (best is None or (not best[2] and bonus > best[1])):
            best = (label, bonus, False)
    if best:
        s += best[1]
        why.append(f"{best[0]} {best[1]:+d}")
    elif goals:
        why.append("no goal attached")
    if row.get("starred"):
        s += 2
        why.append("starred +2")
    dates = [d for d in (parse_date(row.get("due")), parse_date(row.get("expires"))) if d]
    if dates:
        days = (min(dates) - today).days
        if days <= 3:
            s += 3
            why.append("overdue +3" if days < 0 else f"due in {days}d +3")
        elif days <= 7:
            s += 2
            why.append(f"due in {days}d +2")
    st = row.get("status")
    if st == "doing":
        s += 1
        why.append("doing +1")
    elif st == "blocked":
        s -= 1
        why.append("blocked -1")
    touched = parse_date(row.get("updated")) or parse_date(row.get("created"))
    if touched and t in ("idea", "task"):
        age = (today - touched).days
        if age >= 60:
            s -= 2
            why.append(f"{age}d old -2")
        elif age >= 30:
            s -= 1
            why.append(f"{age}d old -1")
    return max(1, min(10, s)), why


def main(argv):
    def arg(name, default):
        return argv[argv.index(name) + 1] if name in argv and argv.index(name) + 1 < len(argv) else default
    qpath = arg("--queue", os.path.join(ROOT, "brain", "queue.json"))
    gpath = arg("--goals", os.path.join(ROOT, "brain", "goals.md"))
    try:
        top = int(arg("--top", "0"))
    except ValueError:
        top = 0
    try:
        q = json.load(open(qpath, encoding="utf-8"))
        rows = q["items"]
    except (OSError, ValueError, KeyError, TypeError) as e:
        print(f"Could not read the queue at {qpath} ({e}).", file=sys.stderr)
        return 2
    goals = load_goals(gpath)
    today = dt.date.today()
    ranked = []
    for r in rows:
        if r.get("status") in CLOSED:
            continue
        sc, why = score(r, goals, today)
        ranked.append((sc, r, why))
    ranked.sort(key=lambda x: (-x[0], x[1].get("created") or ""))

    if "--write" in argv:
        # re-read right before writing and merge by id, so a row added meanwhile is never lost
        fresh = json.load(open(qpath, encoding="utf-8"))
        scores = {r["id"]: sc for sc, r, _ in ranked if r.get("id")}
        changed = 0
        for r in fresh["items"]:
            if r.get("id") in scores and r.get("score") != scores[r["id"]]:
                r["score"] = scores[r["id"]]
                changed += 1
        fresh["_meta"]["count"] = len(fresh["items"])
        tmp = qpath + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(fresh, fh, indent=2, ensure_ascii=False)
            fh.write("\n")
        os.replace(tmp, qpath)
        print(f"wrote {changed} changed scores into {os.path.relpath(qpath, ROOT)}", file=sys.stderr)

    shown = ranked[:top] if top else ranked
    if "--json" in argv:
        print(json.dumps([{"id": r.get("id"), "score": sc, "why": why, "type": r.get("type"),
                           "project_id": r.get("project_id"), "text": r.get("text")} for sc, r, why in shown],
                         indent=1, ensure_ascii=False))
        return 0
    if not goals:
        print("Goals are not set yet (brain/goals.md), so this ranking uses only type, stars, dates and age. "
              "Run /setup to rank against real goals.\n")
    print(f"{len(ranked)} open rows, best first:\n")
    for sc, r, why in shown:
        txt = " ".join(str(r.get("text") or r.get("title") or "").split())[:60]
        print(f"  {sc:>2}  {r.get('id', '?'):<34} {txt}")
        print(f"      {', '.join(why)}")
    kill = [(sc, r) for sc, r, _ in ranked if sc <= 2 and r.get("type") != "reference"]
    if kill:
        print(f"\n{len(kill)} rows at 2 or less: kill-list candidates for the weekly review:")
        for sc, r in kill:
            print(f"  {sc:>2}  {r.get('id')}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
