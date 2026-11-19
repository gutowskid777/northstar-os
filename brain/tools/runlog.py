#!/usr/bin/env python3
"""runlog.py: the run log. Every recurring job writes one line here when it runs.

There is no cron anywhere in this system. A job runs when a chat opens and `due` says so, or when
the user asks. This log is how the next chat knows what already ran, and what the dashboard's
status bars are drawn from.

  python3 brain/tools/runlog.py log <job-id> <ok|partial|failed|skipped> "<one line>"
                                    [--label "School scan"] [--pack student] [--cadence daily|weekly|on-open|manual]
  python3 brain/tools/runlog.py due <job-id> <hours>
        exit 0 and print `due: ...` when the last ok run is older than <hours> (or there is none),
        else print `not due: ...` and exit 1
  python3 brain/tools/runlog.py show
        a plain table of every job, its last run and its last ok run

Writes dashboard/data/runs.json:
  {"_meta": {"what": "...", "keep_weeks": 12},
   "jobs": {"<job-id>": {"label", "pack", "cadence", "runs": [{"at", "status", "note"}]}}}
Runs are newest last. The write is atomic (temp file, then rename) and runs older than 12 weeks are
pruned on every log. Python 3 standard library only.
"""
import datetime as dt
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PATH = os.path.join(ROOT, "dashboard", "data", "runs.json")
STATUSES = ("ok", "partial", "failed", "skipped")
CADENCES = ("daily", "weekly", "on-open", "manual")
KEEP_WEEKS = 12
ID_RX = re.compile(r"^[a-z0-9][a-z0-9._-]{0,63}$")
USAGE = __doc__.split("\n\n")[2]


def die(msg, code=2):
    print(msg, file=sys.stderr)
    sys.exit(code)


def now():
    return dt.datetime.now().replace(microsecond=0)


def parse_at(s):
    try:
        t = dt.datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    except ValueError:
        return None
    if t.tzinfo is not None:
        t = t.astimezone().replace(tzinfo=None)
    return t


def empty():
    return {"_meta": {"what": "every recurring job's runs, newest last", "keep_weeks": KEEP_WEEKS}, "jobs": {}}


def load():
    try:
        with open(PATH, encoding="utf-8") as fh:
            data = json.load(fh)
    except FileNotFoundError:
        return empty()
    except ValueError as e:
        die(f"dashboard/data/runs.json is not valid JSON ({e}). Move it to _trash/ and the next log starts a "
            f"fresh one.")
    if not isinstance(data, dict) or not isinstance(data.get("jobs"), dict):
        die("dashboard/data/runs.json does not have a jobs object. Move it to _trash/ and the next log starts "
            "a fresh one.")
    data.setdefault("_meta", empty()["_meta"])
    return data


def save(data):
    os.makedirs(os.path.dirname(PATH), exist_ok=True)
    tmp = f"{PATH}.{os.getpid()}.tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=1, ensure_ascii=False)
        fh.write("\n")
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, PATH)


class Lock:
    """Two jobs logging at once must not lose a run. flock where the platform has it."""
    def __enter__(self):
        os.makedirs(os.path.dirname(PATH), exist_ok=True)
        self.fh = open(PATH + ".lock", "w")
        try:
            import fcntl
            fcntl.flock(self.fh, fcntl.LOCK_EX)
        except (ImportError, OSError):
            pass
        return self

    def __exit__(self, *exc):
        self.fh.close()


def opts(args, names):
    out, rest, i = {}, [], 0
    while i < len(args):
        a = args[i]
        if a.startswith("--") and a[2:] in names:
            if i + 1 >= len(args):
                die(f"{a} needs a value.")
            out[a[2:]] = args[i + 1]
            i += 2
        elif a.startswith("--"):
            die(f"unknown option {a}.\n\n{USAGE}")
        else:
            rest.append(a)
            i += 1
    return out, rest


def cmd_log(args):
    o, rest = opts(args, ("label", "pack", "cadence", "at"))
    if len(rest) != 3:
        die(f"log needs three things: a job id, a status and a one-line note.\n\n{USAGE}")
    job, status, note = rest
    if not ID_RX.match(job):
        die(f"'{job}' is not a usable job id: lowercase letters, digits, dot, dash or underscore, like school-scan.")
    if status not in STATUSES:
        die(f"status must be one of {', '.join(STATUSES)}, not '{status}'.")
    if "cadence" in o and o["cadence"] not in CADENCES:
        die(f"--cadence must be one of {', '.join(CADENCES)}, not '{o['cadence']}'.")
    at = now()
    if "at" in o:
        at = parse_at(o["at"]) or die(f"--at '{o['at']}' is not an ISO date-time like 2026-11-18T08:02:00.")
    note = " ".join(note.split())[:300]
    with Lock():
        data = load()
        j = data["jobs"].setdefault(job, {"label": job, "pack": "core", "cadence": "manual", "runs": []})
        for k in ("label", "pack", "cadence"):
            if k in o:
                j[k] = o[k]
        j.setdefault("runs", [])
        j["runs"].append({"at": at.isoformat(), "status": status, "note": note})
        j["runs"].sort(key=lambda r: parse_at(r.get("at")) or dt.datetime.min)
        keep = int(data["_meta"].get("keep_weeks") or KEEP_WEEKS)
        cutoff = now() - dt.timedelta(weeks=keep)
        pruned = 0
        for jj in data["jobs"].values():
            before = len(jj.get("runs", []))
            jj["runs"] = [r for r in jj.get("runs", []) if (parse_at(r.get("at")) or now()) >= cutoff]
            pruned += before - len(jj["runs"])
        save(data)
    print(f"logged {job}: {status} at {at.strftime('%Y-%m-%d %H:%M')}"
          + (f" (pruned {pruned} runs older than {keep} weeks)" if pruned else ""))
    return 0


def last(job, status=None):
    runs = [r for r in job.get("runs", []) if status is None or r.get("status") == status]
    runs = [(parse_at(r.get("at")), r) for r in runs]
    runs = [x for x in runs if x[0]]
    best = (None, None)
    for t, r in runs:  # newest wins; on a tie the one logged later (further down the list) wins
        if best[0] is None or t >= best[0]:
            best = (t, r)
    return best


def ago(t):
    h = (now() - t).total_seconds() / 3600
    if h < 1:
        return f"{int(h * 60)} min ago"
    if h < 48:
        return f"{h:.0f} h ago"
    return f"{h / 24:.0f} days ago"


def cmd_due(args):
    if len(args) != 2:
        die(f"due needs a job id and a number of hours, like:  runlog.py due school-scan 24\n\n{USAGE}")
    job, hours = args
    try:
        hours = float(hours)
    except ValueError:
        die(f"'{hours}' is not a number of hours.")
    j = load()["jobs"].get(job)
    t, _ = last(j, "ok") if j else (None, None)
    if t is None:
        print(f"due: {job} has no ok run on record.")
        return 0
    age_h = (now() - t).total_seconds() / 3600
    if age_h >= hours:
        print(f"due: {job} last ran ok {ago(t)} ({t.strftime('%Y-%m-%d %H:%M')}), and it runs every {hours:g} h.")
        return 0
    print(f"not due: {job} ran ok {ago(t)}; next due in {hours - age_h:.0f} h.")
    return 1


def cmd_show(_):
    jobs = load()["jobs"]
    if not jobs:
        print("No runs logged yet. Each job adds itself the first time it runs (runlog.py log ...).")
        return 0
    rows = [("job", "label", "pack", "cadence", "last run", "status", "last ok", "runs")]
    for k in sorted(jobs):
        j = jobs[k]
        t, r = last(j)
        tok, _ = last(j, "ok")
        rows.append((k, str(j.get("label", k))[:24], str(j.get("pack", "")), str(j.get("cadence", "")),
                     t.strftime("%m-%d %H:%M") if t else "never", r.get("status", "") if r else "",
                     ago(tok) if tok else "never", str(len(j.get("runs", [])))))
    w = [max(len(row[i]) for row in rows) for i in range(len(rows[0]))]
    for n, row in enumerate(rows):
        print("  ".join(c.ljust(w[i]) for i, c in enumerate(row)).rstrip())
        if n == 0:
            print("  ".join("-" * x for x in w))
    return 0


def main(argv):
    cmds = {"log": cmd_log, "due": cmd_due, "show": cmd_show}
    if not argv or argv[0] in ("-h", "--help", "help"):
        print(__doc__)
        return 0 if argv else 2
    if argv[0] not in cmds:
        die(f"unknown command '{argv[0]}'.\n\n{USAGE}")
    return cmds[argv[0]](argv[1:])


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
