#!/usr/bin/env python3
"""build.py: fills the HQ page (dashboard/hq/template.html) with your data.

serve.py calls bake() on every page load, so the page is always fresh. You can also build a static copy:

  python3 dashboard/hq/build.py --out /tmp/hq.html            your data
  python3 dashboard/hq/build.py --demo --out /tmp/hq.html     the made-up demo data
  python3 dashboard/hq/build.py --demo --now 2026-11-29T09:00 --out /tmp/hq.html

WHERE EACH WIDGET COMES FROM
  Priorities    the top widget: up to ten things to work on, ranked by a rule (no model call). Exams in the next
                week and work due in three days first (an exam five days out or closer becomes "Study for ..."),
                then replies owed, then applications and outreach, then your open queue by score. A queue row can
                carry `short`, `why`, `url` and `copy` (the exact message to send: the page shows it with a Copy
                button). It folds in the old Do list (its rows are one of the sources).
  Do            the Today pieces' needs_you rows, tracker rows due today, tomorrow or late, the top open decision
  Today, week   the Today pieces' calendar rows plus tracker due dates and exams
  School        tracker rows marked missing, exams in the next 7 days, school_news (grades, moved dates)
  Bots          dashboard/data/runs.json (one bar per job, 30 days), plus how fresh each Today piece is
  Tracker tab   dashboard/data/tracker.json (the student pack writes it; edits on the page save back to it)
  Archive       queue rows closed in the last 30 days
  Everything else is optional and comes from dashboard/data/hq/extras.json when it exists: reachout,
  outreach, learned, daily_read, tenpoint_pick, news, edge_e, grades_e, scanners, bot_lights, archive.
  daily_read.passage.verse ({text, ref}) puts one short line beside the date (a quote, a verse, a motto),
  and tenpoint_pick ({line, url, source}) puts one headline under it.
  The Oracle tab reads dashboard/data/hq/oracle.json. A widget with nothing to show is not drawn.

Python 3 standard library only.
"""
import argparse
import glob
import hashlib
import json
import os
import re
import sys
from datetime import date, datetime, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
DASH = os.path.dirname(HERE)
ROOT = os.path.dirname(DASH)
TEMPLATE = os.path.join(HERE, 'template.html')

MONTH = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September',
         'October', 'November', 'December']
MON = [m[:3] for m in MONTH]
DAY = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
DAY3 = [d[:3] for d in DAY]

# The tracker tab's own vocabulary, and how it maps to the student pack's tracker.json.
STATUSES = [{'name': 'Not Started'}, {'name': 'In Progress'}, {'name': 'Submitted', 'done': True},
            {'name': 'Graded', 'done': True}]
TYPES = [{'name': 'Homework'}, {'name': 'Quiz'}, {'name': 'Reading'}, {'name': 'Project', 'big': True},
         {'name': 'Exam', 'big': True}, {'name': 'Other'}]
TIMES = ['11:59 PM', '11:00 PM', '8:00 AM', 'Before Class', 'In Class', 'End of Day', 'TBA']
TYPE_TO_E = {'homework': 'Homework', 'quiz': 'Quiz', 'reading': 'Reading', 'project': 'Project',
             'exam': 'Exam', 'other': 'Other'}
TYPE_FROM_E = {v: k for k, v in TYPE_TO_E.items()}
STATUS_TO_E = {'todo': 'Not Started', 'missing': 'Not Started', 'submitted': 'Submitted', 'graded': 'Graded'}
STATUS_FROM_E = {'Not Started': 'todo', 'In Progress': 'todo', 'Submitted': 'submitted', 'Graded': 'graded'}
TERM_WORD = {'fa': 'Fall', 'sp': 'Spring', 'su': 'Summer', 'wi': 'Winter'}
EXAM_RX = re.compile(r'\b(exam|prelim|midterm|final)\b', re.I)


# ---- small helpers ------------------------------------------------------------------------------

def load(path, default=None):
    try:
        with open(path, encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def d_of(s):
    try:
        return date.fromisoformat(str(s)[:10])
    except (TypeError, ValueError):
        return None


def t_of(s):
    try:
        t = datetime.fromisoformat(str(s).replace('Z', '+00:00'))
    except (TypeError, ValueError):
        return None
    return t.astimezone().replace(tzinfo=None) if t.tzinfo else t


def ampm(hhmm, short=False):
    """'23:59' -> '11:59 PM' (short: '11:59pm', '2pm')."""
    m = re.match(r'^(\d{1,2}):(\d\d)', str(hhmm or ''))
    if not m:
        return ''
    h, mi = int(m.group(1)), int(m.group(2))
    s = '%d:%02d %s' % ((h % 12) or 12, mi, 'AM' if h < 12 else 'PM')
    if short:
        s = s.replace(':00', '').replace(' ', '').lower()
    return s


def mday(d):
    return '%s %d' % (MON[d.month - 1], d.day)


def short_words(s, n=6):
    w = str(s or '').split()
    return ' '.join(w[:n]) + ('' if len(w) <= n else '')


def hid(*parts):
    return hashlib.sha1('|'.join(str(p) for p in parts).encode()).hexdigest()[:12]


def term_name(code):
    m = re.match(r'^([a-z]{2})(\d\d)$', str(code or ''))
    return '%s 20%s' % (TERM_WORD.get(m.group(1), m.group(1).upper()), m.group(2)) if m else (code or 'This term')


# ---- inputs ---------------------------------------------------------------------------------------

class Sources:
    """Every file the page reads, already loaded. `paths` is serve.py's Paths (or the same names)."""

    def __init__(self, paths, now=None, shift=None):
        self.now = now or datetime.now().replace(microsecond=0)
        self.today = self.now.date()
        sh = shift or (lambda data, path: data)
        self.tracker = sh(load(paths.tracker), paths.tracker) if os.path.exists(paths.tracker) else None
        self.runs = sh(load(paths.runs, {}), paths.runs) or {}
        self.queue = sh(load(paths.queue, {}), paths.queue) or {}
        self.pieces = []
        for p in sorted(glob.glob(os.path.join(paths.today_dir, '*.json'))):
            doc = load(p)
            if isinstance(doc, dict):
                self.pieces.append((os.path.basename(p)[:-5], sh(doc, p)))
        hq_dir = os.path.join(os.path.dirname(paths.runs), 'hq')
        ex = os.path.join(hq_dir, 'extras.json')
        orc = os.path.join(hq_dir, 'oracle.json')
        self.extras = sh(load(ex, {}), ex) or {}
        self.oracle = sh(load(orc), orc) if os.path.exists(orc) else None
        self.move, self.move_why = read_move(paths.move)
        self.state = getattr(paths, 'state', None)

    def rows(self, key):
        out = []
        for name, doc in self.pieces:
            for r in doc.get(key) or []:
                if isinstance(r, dict):
                    out.append(dict(r, source=str(doc.get('source') or name)))
        return out


def read_move(path):
    move, why = None, ''
    try:
        with open(path, encoding='utf-8') as f:
            for line in f:
                if move is None and line.startswith('1. '):
                    move = line[3:].strip()
                elif line.lower().startswith('why now:'):
                    why = line.split(':', 1)[1].strip()
    except OSError:
        pass
    return move, why


# ---- the tracker, both ways -----------------------------------------------------------------------

def tracker_to_e(tr):
    """dashboard/data/tracker.json -> the Tracker tab's state (one semester)."""
    if not tr:
        return {'activeSemester': 'term', 'version': 1, 'updatedAt': 0,
                'settings': {'statuses': STATUSES, 'types': TYPES, 'times': TIMES},
                'semesters': [{'id': 'term', 'name': 'This term', 'archived': False, 'classes': [], 'assignments': []}]}
    meta = tr.get('_meta') or {}
    term = meta.get('term') or 'term'
    classes = sorted(tr.get('classes') or [], key=lambda c: (c.get('color') or 99))
    rows = []
    for r in tr.get('items') or []:
        rows.append({'id': r.get('id'), 'name': r.get('title') or '', 'cls': r.get('class') or '',
                     'type': TYPE_TO_E.get(r.get('type'), 'Other'), 'due': r.get('due') or '',
                     'time': ampm(r.get('due_time')), 'status': STATUS_TO_E.get(r.get('status'), 'Not Started'),
                     'star': bool(r.get('starred'))})
    up = t_of(meta.get('updated'))
    return {'activeSemester': term, 'version': 1, 'updatedAt': int(up.timestamp() * 1000) if up else 0,
            'settings': {'statuses': STATUSES, 'types': TYPES, 'times': TIMES},
            'semesters': [{'id': term, 'name': term_name(term), 'archived': False,
                           'classes': [{'code': c.get('code'), 'name': c.get('name') or c.get('code')} for c in classes],
                           'assignments': rows}]}


def to24(t):
    m = re.match(r'^(\d{1,2}):(\d\d)\s*([AP])M$', str(t or '').strip(), re.I)
    if not m:
        return None
    h = int(m.group(1)) % 12 + (12 if m.group(3).upper() == 'P' else 0)
    return '%02d:%s' % (h, m.group(2))


def e_to_tracker(state, tr):
    """The Tracker tab's saved state -> rows for tracker.json. Rows the page dropped are kept (never delete)."""
    tr = json.loads(json.dumps(tr or {'_meta': {'term': 'term'}, 'classes': [], 'items': []}))
    sems = (state or {}).get('semesters') or []
    sem = next((s for s in sems if s.get('id') == state.get('activeSemester')), sems[0] if sems else None)
    if not sem:
        return tr
    known = {c.get('code'): c for c in tr.get('classes') or []}
    for c in sem.get('classes') or []:
        code = str(c.get('code') or '').strip()
        if code and code not in known:
            used = {k.get('color') for k in known.values()}
            color = next((i for i in range(1, 9) if i not in used), 1)
            known[code] = {'code': code, 'name': c.get('name') or code, 'color': color}
            tr.setdefault('classes', []).append(known[code])
    by_id = {r.get('id'): r for r in tr.get('items') or []}
    for a in sem.get('assignments') or []:
        rid = str(a.get('id') or '')
        if not re.match(r'^[a-z0-9][a-z0-9._-]{0,63}$', rid):
            rid = 'manual-' + hid(a.get('name'), a.get('due'), a.get('cls'))
        status = STATUS_FROM_E.get(a.get('status'), 'todo')
        want = {'class': a.get('cls') or '', 'title': a.get('name') or '', 'type': TYPE_FROM_E.get(a.get('type'), 'other'),
                'due': a.get('due') or None, 'due_time': to24(a.get('time')), 'starred': bool(a.get('star'))}
        old = by_id.get(rid)
        if old is None:
            row = dict(want, id=rid, status=status, source='manual', url=None, note='', user_touched=True)
            tr.setdefault('items', []).append(row)
            by_id[rid] = row
            continue
        if old.get('status') == 'missing' and status == 'todo':
            status = 'missing'
        want['status'] = status
        changed = any(old.get(k) != v for k, v in want.items())
        if changed:
            old.update(want)
            old['user_touched'] = True
    tr.setdefault('_meta', {})['updated'] = datetime.now().replace(microsecond=0).isoformat()
    return tr


# ---- the HQ data ----------------------------------------------------------------------------------

def open_rows(S):
    tr = S.tracker or {}
    names = {c.get('code'): c.get('name') for c in tr.get('classes') or []}
    out = []
    for r in tr.get('items') or []:
        if r.get('status') not in ('todo', 'missing'):
            continue
        d = d_of(r.get('due'))
        out.append(dict(r, _d=d, _name=names.get(r.get('class')) or r.get('class')))
    return out


def is_exam(r):
    t = r.get('type')
    return t == 'exam' or (t in (None, '', 'quiz') and bool(EXAM_RX.search(r.get('title') or '')))


def agenda(S, days=21):
    """Calendar rows plus tracker due dates and exams, one list, sorted."""
    out = []
    start, end = S.today - timedelta(days=1), S.today + timedelta(days=days)
    for r in S.rows('calendar'):
        t = t_of(r.get('start'))
        d = t.date() if t else d_of(r.get('start'))
        if not d or not (start <= d <= end):
            continue
        title = r.get('title') or ''
        kind = r.get('kind') or ('exam' if EXAM_RX.search(title) else 'personal')
        out.append({'date': d.isoformat(), 'time': ampm(t.strftime('%H:%M')) if t and 'T' in str(r.get('start')) else '',
                    'title': title, 'where': r.get('where') or '', 'kind': kind, 'why': r.get('why') or '',
                    'url': r.get('url') or '', 'id': r.get('id') or 'cal-' + hid(title, r.get('start'))})
    for r in open_rows(S):
        d = r['_d']
        if not d or not (start <= d <= end):
            continue
        ex = is_exam(r)
        out.append({'date': d.isoformat(), 'time': ampm(r.get('due_time')),
                    'title': ('%s %s' % (r.get('class'), r.get('title'))) if ex else 'Due: %s %s' % (r.get('class'), r.get('title')),
                    'where': r.get('note') or '', 'kind': 'exam' if ex else 'due', 'why': '', 'url': r.get('url') or '',
                    'id': 'tr-' + str(r.get('id')), 'cls': r.get('class'), 'name': r.get('title')})
    out.sort(key=lambda a: (a['date'], to24(a['time']) or '99:99'))
    return out


def do_rows(S, ag):
    """At most six candidates; the page shows five. Late or due today first, then people, then one decision."""
    rows = []
    for r in open_rows(S):
        d = r['_d']
        if not d:
            continue
        late = (d - S.today).days
        if r.get('status') == 'missing' or late <= 1:
            if late < -14:
                continue
            rows.append((0 if late <= 0 else 1, late, {
                'id': 'tr-' + str(r.get('id')), 'src': 'agenda', 'short': short_words(r.get('title'), 6) + ' (' + str(r.get('class')) + ')',
                'fact': '%s, %s' % (r.get('class'), ampm(r.get('due_time'), True) or 'today'), 'due': d.isoformat(),
                'url': r.get('url') or '', 'verb': 'open' if r.get('url') else 'done',
                'title': '%s: %s' % (r.get('class'), r.get('title')), 'why': ''}))
    for r in S.rows('needs_you'):
        d = d_of(r.get('due'))
        prio = 1 if d and (d - S.today).days <= 1 else 2
        verb = r.get('verb') or ('reply' if r.get('url') else 'done')
        rows.append((prio, (d - S.today).days if d else 99, {
            'id': str(r.get('id') or hid(r.get('who'), r.get('line'))), 'src': 'needs',
            'short': r.get('short') or ('%s: %s' % (r.get('who'), short_words(r.get('line'), 5))),
            'fact': r.get('fact') or r.get('line') or '', 'due': r.get('due') or '', 'url': r.get('url') or '',
            'verb': verb, 'title': r.get('line') or '', 'why': r.get('who') or ''}))
    dec = [q for q in (S.queue.get('items') or []) if q.get('type') == 'decision' and q.get('status') in ('open', 'todo')]
    dec.sort(key=lambda q: -(q.get('score') or 0))
    if dec:
        q = dec[0]
        rows.append((3, 0, {'id': 'q-' + str(q.get('id')), 'src': 'decision', 'short': q.get('short') or q.get('text') or q.get('title'),
                            'fact': 'A decision on your queue', 'due': q.get('due') or '', 'url': '', 'verb': 'answer',
                            'title': q.get('text') or q.get('title') or '', 'why': ''}))
    rows.sort(key=lambda x: (x[0], x[1]))
    out = []
    for i, (_, _, r) in enumerate(rows[:6]):
        r['rank'] = i
        out.append(r)
    return out


def needs(S):
    out = []
    for r in S.rows('needs_you'):
        at = t_of(r.get('at'))
        out.append({'id': str(r.get('id') or hid(r.get('who'), r.get('line'))), 'title': r.get('line') or '',
                    'why': r.get('why') or '', 'meta': '%s, %s' % (r.get('who') or '', r.get('source') or ''),
                    'when': 'today' if at and at.date() == S.today else (mday(at.date()) if at else ''),
                    'hot': bool(r.get('due') and d_of(r.get('due')) and (d_of(r.get('due')) - S.today).days <= 1),
                    'url': r.get('url') or '', 'due': r.get('due') or '', 'kind': 'needs',
                    'sender_name': r.get('who') or '', 'person': True, 'short': r.get('short') or r.get('line') or ''})
    return out


def school_rows(S):
    out = []
    for r in open_rows(S):
        d = r['_d']
        if r.get('status') == 'missing' and d:
            out.append({'id': 'miss-' + str(r.get('id')), 'kind': 'missing',
                        'short': '%s %s: missing' % (r.get('class'), r.get('title')),
                        'fact': 'Was due %s %s.' % (MON[d.month - 1], d.day), 'url': r.get('url') or ''})
    for n in S.rows('school_news'):
        kind = n.get('kind')
        if kind == 'file':
            continue
        out.append({'id': 'sn-' + hid(n.get('class'), n.get('line'), n.get('at')),
                    'kind': 'grade' if kind == 'grade' else 'flag',
                    'short': '%s: %s' % (n.get('class'), n.get('line')) if n.get('class') else n.get('line'),
                    'fact': n.get('fact') or '', 'url': n.get('url') or ''})
    for r in open_rows(S):
        d = r['_d']
        if d and is_exam(r) and 0 <= (d - S.today).days <= 7:
            out.append({'id': 'exam-' + str(r.get('id')), 'kind': 'exam', 'short': '%s %s' % (r.get('class'), r.get('title')),
                        'fact': DAY[d.weekday()] + (', ' + ampm(r.get('due_time'), True) if r.get('due_time') else ''),
                        'url': r.get('url') or ''})
    return out


def day_block(ag, d):
    iso = d.isoformat()
    blk = {'date': iso, 'day': DAY3[d.weekday()], 'exams': [], 'due': [], 'meet': [], 'study': 0}
    for a in ag:
        if a['date'] != iso:
            continue
        item = {'time': a['time'], 'title': a.get('name') or a['title'], 'kind': a['kind'], 'where': a['where'], 'full': a['title']}
        if a['kind'] == 'exam':
            item['title'] = a['title']
            blk['exams'].append(item)
        elif a['kind'] == 'due':
            item['cls'] = a.get('cls') or ''
            blk['due'].append(item)
        elif a['kind'] in ('personal', 'campus', 'meeting'):
            blk['meet'].append(item)
        elif a['kind'] == 'study':
            blk['study'] += 1
    return blk


def clashes(ag, dates):
    seen, out = {}, []
    for a in ag:
        if a['date'] not in dates or not a['time'] or a['kind'] in ('due', 'class'):
            continue
        k = (a['date'], a['time'])
        if k in seen:
            out.append({'date': a['date'], 'time': a['time'], 'a': seen[k]['title'], 'b': a['title']})
        else:
            seen[k] = a
    return out


def lookahead(S, ag):
    tom = S.today + timedelta(days=1)
    tb = day_block(ag, tom)
    first = (tb['exams'] + tb['meet'] + tb['due'])
    first.sort(key=lambda x: to24(x['time']) or '99:99')
    tomorrow = {'exams': tb['exams'], 'due': tb['due'], 'meet': tb['meet'], 'study': [],
                'first': first[0] if first else None, 'date': tom.isoformat(), 'day': DAY[tom.weekday()],
                'heads_up': S.extras.get('tomorrow_heads_up') or '', 'clashes': clashes(ag, {tom.isoformat()})}
    end = S.today + timedelta(days=(6 - S.today.weekday()) + 7)
    days = [day_block(ag, S.today + timedelta(days=k)) for k in range(1, (end - S.today).days + 1)]
    late = [{'title': r.get('title'), 'cls': r.get('class'), 'due': r['_d'].isoformat(), 'url': r.get('url') or ''}
            for r in open_rows(S) if r.get('status') == 'missing' and r['_d']]
    exams = [(d, x) for d in days for x in d['exams']]
    hu = S.extras.get('week_heads_up') or ''
    if not hu and exams:
        d, x = exams[0]
        hu = '%s %s: %s. Start the review before the weekend ends.' % (DAY[d_of(d['date']).weekday()], x['time'], x['title'])
    week = {'start': days[0]['date'] if days else tom.isoformat(), 'end': end.isoformat(), 'days': days,
            'clashes': clashes(ag, {d['date'] for d in days}), 'late': late, 'heads_up': hu}
    return tomorrow, week


def timers(S):
    """dashboard/data/runs.json -> one status bar per job: 30 days, last run, uptime."""
    out = []
    jobs = (S.runs.get('jobs') or {}) if isinstance(S.runs, dict) else {}
    for jid, j in jobs.items():
        runs = [dict(r, _t=t_of(r.get('at'))) for r in j.get('runs') or []]
        runs = [r for r in runs if r['_t'] and r['_t'] <= S.now]
        if not runs:
            continue
        runs.sort(key=lambda r: r['_t'])
        last = runs[-1]
        cad = j.get('cadence') or 'manual'
        by_day = {}
        for r in runs:
            by_day.setdefault(r['_t'].date(), []).append(r['status'])
        cells, okd, rund = [], 0, 0
        for k in range(29, -1, -1):
            d = S.today - timedelta(days=k)
            st = by_day.get(d)
            if st:
                s = 'ok' if 'ok' in st else ('failed' if 'failed' in st else st[-1])
                rund += 1
                okd += 1 if s == 'ok' else (0.5 if s in ('partial', 'skipped') else 0)
            elif cad == 'daily':
                s = 'pending' if k == 0 else 'missed'
                if k:
                    rund += 1
            else:
                s = 'none'
            cells.append({'d': d.isoformat(), 's': s})
        lt = last['_t']
        when = 'today' if lt.date() == S.today else ('yesterday' if lt.date() == S.today - timedelta(days=1) else DAY3[lt.weekday()] if (S.today - lt.date()).days < 7 else mday(lt.date()) + ',')
        clock = ampm(lt.strftime('%H:%M'), True)
        st = last.get('status') or 'ok'
        line = 'ran %s %s, %s' % ('' if when == 'today' else when, clock, st if st == 'ok' else (last.get('note') or st))
        out.append({'id': 'tm-' + jid, 'label': j.get('label') or jid, 'where': j.get('pack') or 'core',
                    'when': {'daily': 'daily', 'weekly': 'weekly', 'on-open': 'when a chat opens', 'manual': 'when you ask'}.get(cad, cad),
                    'what': last.get('note') or '', 'status': st, 'line': re.sub(r'\s+', ' ', line),
                    'last': lt.isoformat(timespec='minutes'),
                    'runs': [{'at': '%s %s' % (DAY3[r['_t'].weekday()], ampm(r['_t'].strftime('%H:%M'), True)), 'status': r['status'],
                              'words': r.get('note') or r['status']} for r in reversed(runs[-8:])],
                    'days': cells, 'uptime': round(100.0 * okd / rund, 2) if rund else None})
        if st == 'failed':
            out[-1]['fix'] = {'label': 'Retry', 'url': ''}
    return out


def scanners(S):
    out = []
    for name, doc in S.pieces:
        up = t_of(doc.get('updated'))
        age = (S.now - up).days if up else None
        label = {'gmail': 'Gmail', 'calendar': 'Calendar', 'slack': 'Slack', 'school': 'School sync'}.get(name, name.title())
        row = {'id': 'fix-' + name, 'label': label, 'status': 'ok' if age is not None and age <= 3 else 'failed',
               'last': up.isoformat() if up else ''}
        if row['status'] == 'failed':
            row['why'] = 'Last good read %s' % ('%d days ago' % age if age is not None else 'never')
            row['fix'] = {'label': 'Retry', 'url': ''}
        out.append(row)
    return out + list(S.extras.get('scanners') or [])


def activity(S, tms, acted):
    days = {}
    for t in tms:
        for c in t['days']:
            if c['s'] in ('ok', 'partial', 'failed', 'skipped'):
                days[c['d']] = days.get(c['d'], 0) + 1
    jobs = (S.runs.get('jobs') or {}) if isinstance(S.runs, dict) else {}
    for j in jobs.values():
        for r in j.get('runs') or []:
            t = t_of(r.get('at'))
            if t and (S.today - t.date()).days >= 30:
                days[t.date().isoformat()] = days.get(t.date().isoformat(), 0) + 1
    for x in S.extras.get('activity_bots') or []:
        days[x['d']] = days.get(x['d'], 0) + int(x.get('n') or 0)
    taps = {}
    for a in (acted or {}).values():
        at = t_of((a or {}).get('at'))
        if at:
            taps[at.date().isoformat()] = taps.get(at.date().isoformat(), 0) + 1
    out = []
    for k in range(125, -1, -1):
        d = (S.today - timedelta(days=k)).isoformat()
        b, tp = days.get(d, 0), taps.get(d, 0)
        out.append({'d': d, 'bots': b, 'taps': tp, 'n': b + tp})
    return out


def archive(S):
    by_day = {}
    for q in S.queue.get('items') or []:
        if q.get('status') not in ('done', 'closed', 'killed', 'dropped'):
            continue
        d = d_of(q.get('updated') or q.get('closed') or q.get('created'))
        if not d or (S.today - d).days > 30:
            continue
        by_day.setdefault(d.isoformat(), []).append({
            'id': 'q-' + str(q.get('id')), 'title': q.get('text') or q.get('title') or '', 'why': '', 'section': 'queue',
            'source': q.get('code') or 'queue', 'url': '', 'status': q.get('status'), 'at': d.isoformat() + 'T12:00', 'day': d.isoformat()})
    for day in (S.extras.get('archive') or {}).get('days') or []:
        by_day.setdefault(day.get('day'), []).extend(day.get('items') or [])
    days = [{'day': k, 'items': v} for k, v in sorted(by_day.items(), reverse=True) if k]
    return {'days': days, 'total': sum(len(d['items']) for d in days), 'window_days': 30}


# ---- Priorities: one ranked list at the top of HQ ------------------------------------------------

P_OPEN = {'open', 'todo', 'doing', 'promoted', 'in-progress', 'in_progress', 'active'}
P_REPLY = re.compile(r'^(reply|respond|answer|text|follow[ -]?up|write back|get back)\b|\bfollow[ -]?ups?\b', re.I)
P_APPLY = re.compile(r'\b(apply|application|applications|internship|outreach|cold email|send (the )?emails?)\b', re.I)
P_GENERIC = {'the', 'a', 'i', 'it', 'up', 'today', 'tomorrow', 'mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun'}
STUDY_DAYS = 5
STALE_DAYS = 21


def _p_keys(text):
    """Proper nouns after the first word: two rows about the same thing keep only the higher one."""
    words = re.findall(r"[A-Za-z][A-Za-z'&.-]+", text or '')
    return {w.lower().strip(".'") for w in words[1:] if w[0].isupper() and w.lower().strip(".'") not in P_GENERIC}


def _p_cut(t, n=60, split=True):
    t = re.sub(r'\s*\([^)]*\)', '', str(t or '')).strip()
    if split:
        t = re.split(r'[:;]| - ', t)[0].strip()
    return t if len(t) <= n else t[:n - 3].rsplit(' ', 1)[0] + '...'


def _p_when(d, t, today):
    dd = d_of(d)
    if not dd:
        return ''
    n = (dd - today).days
    day = 'Today' if n == 0 else 'Tomorrow' if n == 1 else '%s %d/%d' % (DAY3[dd.weekday()], dd.month, dd.day)
    return day + (', ' + t if t else '')


def priorities(S, ag, do):
    today = S.today
    cand = []
    for a in ag:
        dd = d_of(a.get('date'))
        if not dd:
            continue
        n = (dd - today).days
        exam, due = a.get('kind') == 'exam', a.get('kind') == 'due'
        if n < 0 or not (exam or due) or (exam and n > 7) or (not exam and n > 3):
            continue
        if a.get('name'):
            name = _p_cut('%s %s' % (a.get('cls') or '', a['name']), 60, False) if not exam else _p_cut(a.get('title'))
        else:
            name = _p_cut(re.sub(r'^due:\s*', '', a.get('title') or '', flags=re.I).split(',')[0])
        when = _p_when(a['date'], a.get('time') or '', today) + (', ' + a['where'] if a.get('where') else '')
        if exam and 0 < n <= STUDY_DAYS:
            cand.append({'id': 'study-' + str(a.get('id')), 'cls': 0, 'sub': -1, 'due': a['date'], 'score': 0,
                         'short': 'Study for the ' + name, 'why': 'Exam ' + when, 'url': '', 'verb': 'done', 'src': 'agenda'})
            continue
        cand.append({'id': a.get('id'), 'cls': 0, 'sub': 0 if exam else 1, 'due': a['date'], 'score': 0,
                     'short': name, 'why': when, 'url': '', 'verb': 'done', 'src': 'agenda'})
    for r in do:
        if r.get('src') == 'agenda':
            continue
        t = (r.get('short') or '') + ' ' + (r.get('title') or '')
        due = r.get('due') or ''
        n = (d_of(due) - today).days if d_of(due) else None
        cls = 0 if (n is not None and n <= 3) else 1 if (r.get('verb') == 'reply' or P_REPLY.search(r.get('short') or '')) \
            else 2 if P_APPLY.search(t) else 1
        cand.append({'id': r['id'], 'cls': cls, 'sub': 2, 'due': due, 'score': 0, 'short': r.get('short') or _p_cut(r.get('title')),
                     'why': r.get('fact') or '', 'url': r.get('url') or '', 'verb': r.get('verb') or 'done', 'src': r.get('src') or 'do'})
    for q in S.queue.get('items') or []:
        if q.get('status') not in P_OPEN or q.get('type') in ('decision', 'idea', 'note'):
            continue
        title = q.get('text') or q.get('title') or ''
        if not title:
            continue
        last = d_of(q.get('updated') or q.get('created'))
        if last and (today - last).days > STALE_DAYS and not (q.get('starred') or q.get('short')):
            continue
        due = q.get('due') or ''
        n = (d_of(due) - today).days if d_of(due) else None
        if n is not None and n < -1:
            continue
        cls = 0 if (n is not None and n <= 3) else 1 if P_REPLY.search(title) else 2 if P_APPLY.search(title) else 3
        cand.append({'id': 'q-' + str(q.get('id')), 'cls': cls, 'sub': 2, 'due': due, 'score': q.get('score') or 0,
                     'short': q.get('short') or _p_cut(title), 'why': q.get('why') or '', 'url': q.get('url') or '',
                     'verb': 'open' if q.get('url') and not q.get('copy') else 'done', 'src': 'queue', 'copy': q.get('copy') or ''})
    # study rows first, then by date inside a class, so work due today beats work due Tuesday
    cand.sort(key=lambda c: (c['cls'], min(c['sub'], 0), c['due'] or '9999', c['sub'], -c['score']))
    out, seen, per = [], set(), {}
    for c in cand:
        k = _p_keys(c['short'])
        if c['id'] in {o['id'] for o in out} or (k and k & seen):
            continue
        if c['cls'] == 2 and per.get(2, 0) >= 4:
            continue
        seen |= k
        per[c['cls']] = per.get(c['cls'], 0) + 1
        out.append({x: c.get(x, '') for x in ('id', 'short', 'why', 'due', 'url', 'verb', 'src', 'cls', 'copy')})
    top3 = next((o for o in out if o['cls'] == 3), None)
    out = out[:10]
    if top3 and top3 not in out:
        out[-1] = top3   # the top project always makes the list
    return out


def hq_data(S, acted=None):
    ag = agenda(S)
    tomorrow, week = lookahead(S, ag)
    tms = timers(S)
    ups = [t['uptime'] for t in tms if t.get('uptime') is not None]
    today_iso = S.today.isoformat()
    D = {
        'generated': S.now.isoformat(timespec='seconds'),
        'move': S.move or '', 'move_why': S.move_why,
        'agenda': ag,
        'today': [{'id': a['id'], 'title': a['title'], 'time': a['time'].replace(':00', '').replace(' ', '').lower(),
                   'at': a['date'] + 'T' + (to24(a['time']) or '00:00')} for a in ag if a['date'] == today_iso and a['kind'] != 'due'],
        'do': do_rows(S, ag),
        'needs': needs(S),
        'school': [], 'school_e': school_rows(S),
        'decisions': [], 'decisions_total': 0,
        'timers': tms, 'uptime': round(sum(ups) / len(ups), 2) if ups else None,
        'scanners': scanners(S), 'bot_lights': list(S.extras.get('bot_lights') or []),
        'activity': activity(S, tms, acted), 'archive': archive(S),
        'tomorrow': tomorrow, 'week_ahead': week,
        'reachout': [], 'outreach': [], 'learned': [], 'news': [], 'edge': [], 'edge_e': [],
        'invest_alerts': [], 'linkedin_e': None, 'daily_read': None, 'tenpoint_pick': None, 'grades_e': None,
    }
    for k in ('reachout', 'outreach', 'learned', 'news', 'edge_e', 'daily_read', 'tenpoint_pick', 'grades_e',
              'digest_url', 'invest_alerts', 'linkedin_e'):
        if S.extras.get(k) is not None:
            D[k] = S.extras[k]
    D['priorities'] = priorities(S, ag, D['do'])
    if D['daily_read']:
        dr = dict(D['daily_read'])
        age = (S.today - (d_of(dr.get('date')) or S.today)).days
        dr['age'] = age
        D['daily_read'] = dr if age <= 2 else None
    return D


def oracle_data(S):
    if S.oracle:
        return S.oracle
    return {'name': 'Oracle', 'generated': S.now.isoformat(timespec='seconds'), 'scan_at': '',
            'headline': 'Nothing here yet. This tab shows the weekly action and thought that a research run of your own writes to dashboard/data/hq/oracle.json.',
            'window_days': 7, 'threads': [], 'people': [], 'network': {'nodes': [], 'links': []},
            'stats': {'threads': 0, 'open': 0, 'kept': 0, 'dropped': 0, 'shifts': 0, 'seeds': 0, 'forecasts': 0,
                      'hits': 0, 'misses': 0, 'digs': 0, 'sources_ok': 0, 'sources_failed': 0, 'items_pulled': 0},
            'taps': {}, 'next_run': '', 'weekly': {'current': None, 'history': []}}


def js_json(obj):
    """JSON safe inside a <script> tag."""
    return json.dumps(obj, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/').replace('<!--', '<\\!--')


def bake(paths, now=None, shift=None, acted=None):
    S = Sources(paths, now=now, shift=shift)
    with open(TEMPLATE, encoding='utf-8') as f:
        html = f.read()
    return (html.replace('{{HQ_DATA}}', js_json(hq_data(S, acted)))
                .replace('{{ORACLE_DATA}}', js_json(oracle_data(S)))
                .replace('{{TRACKER_DATA}}', js_json(tracker_to_e(S.tracker))))


def main():
    sys.path.insert(0, ROOT)
    import serve  # noqa: E402  (Paths and the demo date shift live there)
    ap = argparse.ArgumentParser(description='Build the HQ page as one static file.')
    ap.add_argument('--demo', action='store_true', help='use the made-up demo data')
    ap.add_argument('--now', help='pretend it is this moment, e.g. 2026-11-29T09:00')
    ap.add_argument('--out', required=True, help='where to write the HTML')
    a = ap.parse_args()
    serve.P = serve.Paths(demo=a.demo)
    now = datetime.fromisoformat(a.now) if a.now else None
    html = bake(serve.P, now=now, shift=lambda d, p: serve.demo_shift(d, p, now))
    with open(a.out, 'w', encoding='utf-8') as f:
        f.write(html)
    print('wrote', a.out, len(html), 'bytes')


if __name__ == '__main__':
    main()
