#!/usr/bin/env python3
"""packs/student/tools/tracker.py: the assignment tracker, dashboard/data/tracker.json (contract C4).

This tool and the dashboard are the only writers of that file. A sync adds rows and carries date
changes. It never removes a row, and it never changes a row the user touched (a star or a status
they set by hand) except to move its date. No grades, no scores, no GPA: a status of "graded" is
fine, a number is not.

  python3 packs/student/tools/tracker.py add --class BIO --title "Problem Set 3" --due 2026-11-21
                                             [--time 23:59] [--type homework] [--url U] [--note N]
  python3 packs/student/tools/tracker.py upsert --from <file.json> [--source canvas]
        <file.json> is a list of rows, or {"classes": [...], "items": [...]}. Rows match by id,
        then by class and title. A row with no "status" key never changes the status.
  python3 packs/student/tools/tracker.py set-status <id> <todo|submitted|graded|missing>
  python3 packs/student/tools/tracker.py star <id> [--off]
  python3 packs/student/tools/tracker.py list [--due 7] [--class BIO] [--all] [--json]
  python3 packs/student/tools/tracker.py from-ics <url, file, or CANVAS_ICS> [--dry-run]
        CANVAS_ICS (any NAME in capitals) reads the link from that line of brain/credentials.md, so the
        private feed link never appears in a chat or a shell history.
        the Canvas calendar feed fallback (dates only). Canvas puts the course in brackets at the
        end of each event title, "Problem Set 3 [BIO 1010 Intro Biology]".

Row shape: id, class, title, type, due (YYYY-MM-DD), due_time (HH:MM), status, starred, source,
url, note, user_touched. type: homework exam quiz reading project other.
"""
import argparse
import hashlib
import json
import os
import re
import sys
import urllib.request
from datetime import date, datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import studentlib as L  # noqa: E402

TYPES = ('homework', 'exam', 'quiz', 'reading', 'project', 'other')
STATUSES = ('todo', 'submitted', 'graded', 'missing')
FIELDS = ('id', 'class', 'title', 'type', 'due', 'due_time', 'status', 'starred', 'source', 'url', 'note',
          'user_touched')


def load():
    t = L.load(L.TRACKER, {})
    t.setdefault('_meta', {})
    t.setdefault('classes', [])
    t.setdefault('items', [])
    return t


def save(t):
    t['_meta']['term'] = t['_meta'].get('term') or L.current_term()
    t['_meta']['updated'] = L.now_local()
    L.save(L.TRACKER, t)


def kind_of(name, group=''):
    s = f"{name} {group}".lower()
    if re.search(r'\b(exam|midterm|prelim|final)\b', s):
        return 'exam'
    if re.search(r'\bquiz', s):
        return 'quiz'
    if re.search(r'\bread(ing)?s?\b', s) and not re.search(r'response|reflection', s):
        return 'reading'
    if re.search(r'\b(project|paper|essay|presentation|portfolio|proposal)\b', s):
        return 'project'
    if re.search(r'\b(homework|hw|problem set|ps\s*\d|assignment|lab|worksheet|exercise|response)\b', s):
        return 'homework'
    return 'other'


def add_classes(t, classes):
    have = {c['code']: c for c in t['classes']}
    used = {c.get('color') for c in t['classes']}
    added = []
    for c in classes or []:
        code = c.get('code')
        if not code:
            continue
        if code in have:
            if c.get('name') and not have[code].get('name'):
                have[code]['name'] = c['name']
            continue
        color = next((i for i in range(1, 9) if i not in used), (len(t['classes']) % 8) + 1)
        used.add(color)
        row = {'code': code, 'name': c.get('name') or code, 'color': c.get('color') or color}
        t['classes'].append(row)
        have[code] = row
        added.append(code)
    return added


def find(t, row):
    by_id = next((i for i in t['items'] if i.get('id') == row.get('id')), None)
    if by_id:
        return by_id
    nt = L.norm_title(row.get('title'))
    return next((i for i in t['items'] if i.get('class') == row.get('class') and L.norm_title(i.get('title')) == nt), None)


def new_id(t, cls, title):
    base = f"{(cls or 'x').lower()}-{L.slug(title, 24)}"
    ids = {i.get('id') for i in t['items']}
    out, n = base, 2
    while out in ids:
        out, n = f"{base}-{n}", n + 1
    return out


RANK = {'todo': 0, 'missing': 1, 'submitted': 2, 'graded': 3}


def forward(cur, new):
    """A sync moves a status forward only (todo -> missing -> submitted -> graded), so one site saying
    "no submission" never undoes another site's "submitted". The one way back: missing -> todo (an extension)."""
    if cur not in RANK:
        return True
    return RANK[new] > RANK[cur] or (cur == 'missing' and new == 'todo')


def upsert(t, rows, source='sync'):
    """Add or update rows. Returns a report dict: added, moved, status, untouched_kept (lists of dicts)."""
    rep = {'added': [], 'moved': [], 'status': [], 'kept': []}
    for r in rows:
        if not r.get('title') or not r.get('class'):
            continue
        cur = find(t, r)
        if cur is None:
            row = {'id': r.get('id') or new_id(t, r['class'], r['title']), 'class': r['class'], 'title': r['title'],
                   'type': r.get('type') if r.get('type') in TYPES else kind_of(r['title']),
                   'due': r.get('due'), 'due_time': r.get('due_time'),
                   'status': r.get('status') if r.get('status') in STATUSES else 'todo',
                   'starred': False, 'source': r.get('source') or source, 'url': r.get('url'),
                   'note': r.get('note') or '', 'user_touched': False}
            t['items'].append(row)
            rep['added'].append(row)
            continue
        # the date moves for every row, touched or not (the one thing a sync may change on a touched row)
        if r.get('due') and (cur.get('due') != r.get('due') or (r.get('due_time') and cur.get('due_time') != r.get('due_time'))):
            was = f"{cur.get('due') or 'no date'} {cur.get('due_time') or ''}".strip()
            cur['due'] = r['due']
            if r.get('due_time'):
                cur['due_time'] = r['due_time']
            rep['moved'].append(dict(cur, was=was))
        if cur.get('user_touched'):
            if 'status' in r and r.get('status') != cur.get('status'):
                rep['kept'].append(dict(cur, offered=r.get('status')))
            continue
        if r.get('status') in STATUSES and r['status'] != cur.get('status') and forward(cur.get('status'), r['status']):
            rep['status'].append(dict(cur, was=cur.get('status'), now=r['status']))
            cur['status'] = r['status']
        for k in ('url', 'type'):
            if r.get(k) and not cur.get(k):
                cur[k] = r[k]
    return rep


def describe(rep):
    lines = []
    for r in rep['added']:
        lines.append(f"  + {r['class']} {r['title']} (due {r.get('due') or 'no date'}, {r['status']})")
    for r in rep['moved']:
        lines.append(f"  > {r['class']} {r['title']}: {r['was']} -> {r['due']} {r.get('due_time') or ''}".rstrip())
    for r in rep['status']:
        lines.append(f"  * {r['class']} {r['title']}: {r['was']} -> {r['now']}")
    for r in rep['kept']:
        lines.append(f"  = {r['class']} {r['title']}: kept your status {r.get('status')} (the site says {r['offered']})")
    return lines


# ---------- the Canvas calendar feed (.ics) ----------

def ics_events(text):
    text = re.sub(r'\r?\n[ \t]', '', text)            # unfold long lines
    events, cur = [], None
    for line in text.splitlines():
        if line == 'BEGIN:VEVENT':
            cur = {}
        elif line == 'END:VEVENT' and cur is not None:
            events.append(cur)
            cur = None
        elif cur is not None and ':' in line:
            k, v = line.split(':', 1)
            cur[k.split(';')[0].upper()] = (k, v.replace('\\,', ',').replace('\\;', ';').replace('\\n', ' '))
    return events


def ics_when(key, val):
    """(date 'YYYY-MM-DD', time 'HH:MM' or None) in the machine's own time zone."""
    if re.fullmatch(r'\d{8}', val):
        return f"{val[:4]}-{val[4:6]}-{val[6:]}", None
    m = re.fullmatch(r'(\d{8})T(\d{6})(Z?)', val)
    if not m:
        return None, None
    d = datetime.strptime(m.group(1) + m.group(2), '%Y%m%d%H%M%S')
    if m.group(3) == 'Z':
        d = d.replace(tzinfo=timezone.utc).astimezone()
    return d.strftime('%Y-%m-%d'), d.strftime('%H:%M')


def from_ics(t, text):
    rows, classes = [], []
    for e in ics_events(text):
        summary = e.get('SUMMARY', ('', ''))[1].strip()
        if not summary or 'DTSTART' not in e:
            continue
        due, tm = ics_when(*e['DTSTART'])
        if not due:
            continue
        m = re.match(r'(.*?)\s*\[([^\]]+)\]\s*$', summary)
        title, course = (m.group(1), m.group(2)) if m else (summary, '')
        code = L.match_class(course, t['classes'] + classes) if course else None
        if not code:
            taken = {c['code'] for c in t['classes'] + classes}
            code = L.short_code(course, course or 'Other', taken) if course else 'OTHER'
            if code not in taken:
                classes.append({'code': code, 'name': course or 'Other'})
        uid = e.get('UID', ('', ''))[1]
        am = re.search(r'assignment-(\d+)', uid)
        rid = f"canvas-{am.group(1)}" if am else f"ics-{hashlib.sha1((uid or summary).encode()).hexdigest()[:10]}"
        rows.append({'id': rid, 'class': code, 'title': title, 'type': kind_of(title), 'due': due, 'due_time': tm,
                     'url': e.get('URL', ('', None))[1], 'source': 'ics'})
    return classes, rows


# ---------- commands ----------

def cmd_add(a):
    t = load()
    add_classes(t, [{'code': a.cls}])
    rep = upsert(t, [{'class': a.cls, 'title': a.title, 'due': a.due, 'due_time': a.time, 'type': a.type,
                      'url': a.url, 'note': a.note or '', 'source': 'manual'}], 'manual')   # no status: an existing row keeps its own
    save(t)
    print('\n'.join(describe(rep)) or 'no change (that row is already there)')


def cmd_upsert(a):
    data = L.load(a.source_file, None)
    if data is None:
        print(f"could not read {a.source_file}")
        return 2
    rows = data if isinstance(data, list) else data.get('items') or []
    t = load()
    add_classes(t, [] if isinstance(data, list) else data.get('classes'))
    rep = upsert(t, rows, a.source)
    save(t)
    print(f"tracker: {len(rep['added'])} added, {len(rep['moved'])} moved, {len(rep['status'])} status changes, "
          f"{len(rep['kept'])} of your own kept")
    print('\n'.join(describe(rep)))


def cmd_set_status(a):
    if a.status not in STATUSES:
        print('status must be one of: ' + ', '.join(STATUSES))
        return 2
    t = load()
    row = next((i for i in t['items'] if i.get('id') == a.id), None)
    if not row:
        print(f"no row with id {a.id}")
        return 1
    row['status'], row['user_touched'] = a.status, True
    save(t)
    print(f"{row['class']} {row['title']}: {a.status} (yours now: a sync will only move its date)")


def cmd_star(a):
    t = load()
    row = next((i for i in t['items'] if i.get('id') == a.id), None)
    if not row:
        print(f"no row with id {a.id}")
        return 1
    row['starred'], row['user_touched'] = not a.off, True
    save(t)
    print(f"{row['class']} {row['title']}: {'starred' if row['starred'] else 'star removed'}")


def cmd_list(a):
    t = load()
    rows = [i for i in t['items'] if a.all or i.get('status') in ('todo', 'missing')]
    if a.cls:
        rows = [i for i in rows if i.get('class') == a.cls]
    if a.due is not None:
        end = (date.today() + timedelta(days=a.due)).isoformat()
        rows = [i for i in rows if i.get('due') and i['due'] <= end]
    rows.sort(key=lambda i: (i.get('due') or '9999', i.get('due_time') or ''))
    if a.json:
        print(json.dumps(rows, indent=1))
        return
    if not rows:
        print('nothing open' + (f" due in the next {a.due} days" if a.due is not None else ''))
    for i in rows:
        star = '*' if i.get('starred') else ' '
        print(f"{star} {i.get('due') or 'no date':10} {i.get('due_time') or '':5} {i['class']:6} {i['status']:9} "
              f"{i['title']}  [{i['id']}]")


def cmd_from_ics(a):
    src = a.source
    if re.fullmatch(r'[A-Z][A-Z0-9_]*', src):
        secret = L.read_secret(src)
        if not secret:
            print(f"no {src}= line in brain/credentials.md. In Canvas: Calendar, then Calendar Feed; paste the link there as {src}=<link>.")
            return 1
        src = secret
    if re.match(r'https?://', src):
        try:
            with urllib.request.urlopen(src, timeout=30) as r:
                text = r.read().decode('utf-8', 'replace')
        except Exception as e:   # noqa: BLE001  (any network failure is the same answer to the user)
            print(f"could not fetch the calendar feed ({e.__class__.__name__}). Check the link in Canvas > Calendar > Calendar Feed.")
            return 1
    else:
        try:
            text = open(src, encoding='utf-8').read()
        except OSError as e:
            print(f"could not read {src} ({e.strerror})")
            return 1
    t = load()
    classes, rows = from_ics(t, text)
    if a.dry_run:
        print(json.dumps({'classes': classes, 'items': rows}, indent=1))
        return 0
    add_classes(t, classes)
    rep = upsert(t, rows, 'ics')
    save(t)
    print(f"calendar feed: {len(rows)} dated events, {len(rep['added'])} added, {len(rep['moved'])} moved")
    print('\n'.join(describe(rep)))
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(description='The assignment tracker (dashboard/data/tracker.json).')
    sub = p.add_subparsers(dest='cmd')
    s = sub.add_parser('add')
    s.add_argument('--class', dest='cls', required=True)
    s.add_argument('--title', required=True)
    s.add_argument('--due')
    s.add_argument('--time')
    s.add_argument('--type', choices=TYPES)
    s.add_argument('--url')
    s.add_argument('--note')
    s = sub.add_parser('upsert')
    s.add_argument('--from', dest='source_file', required=True)
    s.add_argument('--source', default='sync')
    s = sub.add_parser('set-status')
    s.add_argument('id')
    s.add_argument('status')
    s = sub.add_parser('star')
    s.add_argument('id')
    s.add_argument('--off', action='store_true')
    s = sub.add_parser('list')
    s.add_argument('--due', type=int)
    s.add_argument('--class', dest='cls')
    s.add_argument('--all', action='store_true')
    s.add_argument('--json', action='store_true')
    s = sub.add_parser('from-ics')
    s.add_argument('source')
    s.add_argument('--dry-run', action='store_true')
    a = p.parse_args(argv)
    fn = {'add': cmd_add, 'upsert': cmd_upsert, 'set-status': cmd_set_status, 'star': cmd_star, 'list': cmd_list,
          'from-ics': cmd_from_ics}.get(a.cmd)
    if not fn:
        p.print_help()
        return 2
    return fn(a) or 0


if __name__ == '__main__':
    sys.exit(main())
