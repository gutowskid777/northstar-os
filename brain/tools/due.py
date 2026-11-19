#!/usr/bin/env python3
"""
brain/tools/due.py: what is due right now, in one place.

There is no cron in this system. Jobs run when a chat opens and they are due, or when you ask.
This tool is how a chat finds out: it reads the weekly review watermark, every installed pack's
jobs (packs/<name>/pack.json, plus packs.<name>.extra_jobs in brain/routines/config.json) and
the run log (dashboard/data/runs.json), and prints one line per job that is due.

  python3 brain/tools/due.py            plain list, or "Nothing is due."
  python3 brain/tools/due.py --hook     the same, shaped for the SessionStart hook: prints
                                        nothing at all when nothing is due, never fails
  python3 brain/tools/due.py --json     machine form

A job counts as due when its last ok run is older than its due_hours. A job that never ran is
offered only when its pack marks it "autostart"; otherwise its own command runs it the first
time ("starts_after" lets a daily sync count from the first scan). A job with a "connector" is
skipped while that connector is off in brain/connectors.md. Jobs with cadence "manual" are never
offered at session start; ask for them by name.
"""
import json
import os
import sys
from datetime import date, datetime

ROOT = os.environ.get("CLAUDE_PROJECT_DIR") or os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CONFIG = os.path.join(ROOT, "brain", "routines", "config.json")
RUNS = os.path.join(ROOT, "dashboard", "data", "runs.json")


def load(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def last_ok(runs, job):
    best = None
    for r in (runs.get("jobs", {}).get(job, {}) or {}).get("runs", []) or []:
        if r.get("status") != "ok":
            continue
        try:
            t = datetime.fromisoformat(str(r.get("at", ""))[:19])
        except ValueError:
            continue
        if best is None or t > best:
            best = t
    return best


def connector_on(cid):
    """True when brain/connectors.md has a table row for this connector whose status is on."""
    try:
        with open(os.path.join(ROOT, "brain", "connectors.md"), encoding="utf-8") as f:
            for line in f:
                cells = [c.strip().strip("`").lower() for c in line.strip().strip("|").split("|")]
                if len(cells) >= 2 and cells[0] == cid.lower():
                    return cells[1] == "on"
    except OSError:
        pass
    return False


def words(hours):
    if hours is None:
        return "never ran"
    if hours < 48:
        return "last ran %d h ago" % int(hours)
    return "last ran %d days ago" % int(hours // 24)


def find_due():
    cfg = load(CONFIG, {})
    runs = load(RUNS, {})
    now = datetime.now()
    out = []

    # The weekly review keeps its own watermark, so it works before any run log exists.
    wr = cfg.get("weekly_review") or {}
    cadence = wr.get("cadence_days") or 7
    last = wr.get("last_review")
    try:
        gap = (date.today() - date.fromisoformat(last)).days if last else None
    except ValueError:
        gap = None
    logged = last_ok(runs, "weekly-review")       # the routine also writes the run log; newest wins
    if logged is not None:
        days = (now - logged).days
        gap = days if gap is None else min(gap, days)
    goals = ""
    try:
        with open(os.path.join(ROOT, "brain", "goals.md"), encoding="utf-8") as f:
            goals = f.read(400)
    except OSError:
        pass
    if "PLACEHOLDER" not in goals and (gap is None or gap >= cadence):
        out.append({"job": "weekly-review", "label": "Weekly review", "pack": "core",
                    "why": "never ran" if gap is None else "last ran %d days ago" % gap,
                    "run": "/weekly-review"})

    for name, state in sorted((cfg.get("packs") or {}).items()):
        manifest = load(os.path.join(ROOT, "packs", name, "pack.json"), {})
        jobs = list(manifest.get("jobs") or [])
        if isinstance(state, dict):
            jobs += list(state.get("extra_jobs") or [])
            off = set(state.get("jobs_off") or [])
        else:
            off = set()
        for j in jobs:
            jid = j.get("id")
            if not jid or jid in off or j.get("cadence") == "manual":
                continue
            if j.get("connector") and not connector_on(j["connector"]):
                continue  # that connector is not turned on in brain/connectors.md
            hours = j.get("due_hours") or 24
            t = last_ok(runs, jid)
            if t is None and j.get("starts_after"):
                t = last_ok(runs, j["starts_after"])   # e.g. the daily sync starts after the first scan
            if t is None and not j.get("autostart"):
                continue  # never set up: its own command (/school, /footprint) runs it the first time
            age = None if t is None else (now - t).total_seconds() / 3600
            if age is None or age >= hours:
                out.append({"job": jid, "label": j.get("label") or jid, "pack": name,
                            "why": words(age), "run": j.get("routine") or ""})
    return out


def main(argv):
    hook = "--hook" in argv
    try:
        due = find_due()
    except Exception as e:  # a broken file must never cost the user their chat
        if hook:
            return 0
        print("due.py could not read the state: %s" % e)
        return 1
    if "--json" in argv:
        print(json.dumps(due, indent=1))
        return 0
    if not due:
        if not hook:
            print("Nothing is due.")
        return 0
    if hook:
        print("[session start] Jobs due now (there is no cron: they run when a chat opens). Offer them in "
              "one line, run the ones the user says yes to by following the routine file, and do not ask "
              "again in this chat:")
    for d in due:
        tail = (" Routine: %s" % d["run"]) if d["run"] else ""
        print("- %s (%s): %s.%s" % (d["label"], d["pack"], d["why"], tail))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
