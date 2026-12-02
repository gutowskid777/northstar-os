#!/usr/bin/env python3
"""Local server for the dashboard.

Run with:  python3 serve.py              your own data, on http://127.0.0.1:8000/
           python3 serve.py --port 8123  another port (PORT=8123 also works)
           python3 serve.py --demo       a complete made-up data set, so you can see every tile full
                                         before setting anything up. Demo mode writes nothing.

Zero dependencies: Python 3 standard library only. No web framework, no pip install,
no virtualenv. `python3 -m http.server` will not work in its place: it 501s on POST, so
every write from the dashboard would silently fail.

WHAT IT SERVES
  /  and /index.html    the HQ page: dashboard/hq/template.html filled with your data by
                        dashboard/hq/build.py on every load (tabs HQ, Oracle, Tracker).
                        ?now=2026-11-29T09:00 bakes it as if it were that moment.
  dashboard/            the only static root, nothing above it.
  /api/*                explicit JSON routes. Most read and write dashboard/data/;
                        /api/queue reads and writes brain/queue.json, which is THE queue
                        for the whole system and must not be forked into a second copy.
                        /api/today also reads brain/your-move.md and brain/goals.md.

  GET  /api/today       every dashboard/data/today/<source>.json merged, plus the move
                        (line "1. " of brain/your-move.md), the long-term goal line and
                        the tracker rows due in the next 7 days or missing.
  GET  /api/tracker     dashboard/data/tracker.json (404 when there is none yet)
  POST /api/tracker     {"items": [rows to add or change], "classes": [optional]}.
                        Rows not sent are kept. Changed rows get user_touched: true.
  GET  /api/runs        dashboard/data/runs.json (written by brain/tools/runlog.py)
  GET|POST /api/state/<a>/<b>   the page's own saved state, one JSON doc each: state/actions (taps),
                        state/layout (widget order, pins, archived), state/oracle (Oracle taps)
                        in dashboard/data/state/. tracker/state is the Tracker tab: it reads
                        dashboard/data/tracker.json and saves its edits back into that file.
  GET|POST /api/queue, /api/projects, /api/life, /api/archive-project; GET /api/health

  brain/ is NOT a static root. `GET /brain/queue.json` 404s. It is reachable only
  through /api/queue, which validates the document before it writes.

SECURITY POSTURE
  - Binds 127.0.0.1 ONLY. Binding 0.0.0.0 would publish this to everyone on the
    same Wi-Fi.
  - No CORS. The dashboard is same-origin, so it never needed it, and
    Access-Control-Allow-Origin:* would let any open tab read your data.
  - Writes require a same-origin Origin/Referer AND Content-Type: application/json.
    Dropping CORS alone does not stop a plain <form> POST from another site; those
    skip preflight entirely.
  - Dotfiles (.env, .git, ...) and backup/temp files are unreachable; directory
    listings are off.
  - Writes are atomic and back up the previous copy, so a crash mid-write cannot
    truncate queue.json to zero bytes.

STILL UNAUTHENTICATED BY DESIGN: localhost-only, single user. Anyone who can reach
the port can read and overwrite everything. Do not port-forward it, tunnel it, or
map it out of a container.
"""

import argparse
import glob
import json
import os
import re
import shutil
import sys
from datetime import date, datetime, timedelta
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

ROOT       = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, 'dashboard', 'hq'))
import build as hq_build  # noqa: E402  the HQ page's data (dashboard/hq/build.py)
STATIC_DIR = os.path.join(ROOT, 'dashboard')
DATA_DIR   = os.path.join(STATIC_DIR, 'data')
DEMO_DIR   = os.path.join(STATIC_DIR, 'demo')

HOST = '127.0.0.1'
MAX_BODY_BYTES = 4 * 1024 * 1024   # a big queue.json is ~300KB; 4MiB is generous and bounds an OOM

# Never serve these over HTTP, no matter what the filesystem says. Anything whose path has a
# component starting with '.' is also blocked (.env, .git, .DS_Store).
BLOCKED_NAMES    = {'credentials.md'}
BLOCKED_DIRS     = {'_trash', 'node_modules'}
BLOCKED_SUFFIXES = ('.bak', '.tmp')   # save_json's own artifacts are not public

# The HQ page's saved docs (window.claude.use("db") in dashboard/hq/template.html). Anything else 404s.
STATE_DOCS = {'state/actions', 'state/layout', 'state/oracle', 'tracker/state'}
DEMO_STATE = {}   # demo mode keeps taps in memory only: a restart wipes them (seeded from dashboard/demo/state/)

# Tracker rules (contract C4). No grades and no GPA, so no field for either.
TRACKER_TYPES    = {'homework', 'exam', 'quiz', 'reading', 'project', 'other'}
TRACKER_STATUSES = {'todo', 'submitted', 'graded', 'missing'}
TRACKER_FIELDS   = {'id', 'class', 'title', 'type', 'due', 'due_time', 'status', 'starred',
                    'source', 'url', 'note', 'user_touched'}
ID_RX    = re.compile(r'^[a-z0-9][a-z0-9._-]{0,63}$')
CLASS_RX = re.compile(r'^[A-Za-z0-9][A-Za-z0-9 ._-]{0,15}$')
DATE_RX  = re.compile(r'^\d{4}-\d{2}-\d{2}$')
TIME_RX  = re.compile(r'^([01]\d|2[0-3]):[0-5]\d$')


class Paths:
    """Where every file lives. Demo mode points the same names at dashboard/demo/."""
    def __init__(self, demo=False):
        self.demo = demo
        base = DEMO_DIR if demo else DATA_DIR
        self.queue     = os.path.join(DEMO_DIR, 'queue.json') if demo else os.path.join(ROOT, 'brain', 'queue.json')
        self.move      = os.path.join(DEMO_DIR, 'your-move.md') if demo else os.path.join(ROOT, 'brain', 'your-move.md')
        self.goals     = os.path.join(DEMO_DIR, 'goals.md') if demo else os.path.join(ROOT, 'brain', 'goals.md')
        self.projects  = os.path.join(base, 'projects.json')
        self.life      = os.path.join(base, 'life-data.json')
        self.tracker   = os.path.join(base, 'tracker.json')
        self.runs      = os.path.join(base, 'runs.json')
        self.state     = os.path.join(DATA_DIR, 'state')
        self.today_dir = os.path.join(base, 'today')


P = Paths()


class BadRequest(Exception):
    """Raised by _read_body and the route handlers; carries the status code to return."""
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status
        self.message = message


def load_json(path, default=None):
    """Read a data file. `default` is returned when the file does not exist yet."""
    if not os.path.exists(path):
        if default is None:
            raise BadRequest(404, f'{os.path.basename(path)} does not exist yet')
        return default
    with open(path, 'r', encoding='utf-8') as f:
        return demo_shift(json.load(f), path)


def save_json(path, data):
    """Atomic write with a one-deep backup.

    A naive open('w') truncates first, so a crash or Ctrl-C mid-write leaves a zero-length
    file. For queue.json, the entire task history, that is the failure that actually bites.
    Write a sibling .tmp, fsync, then os.replace() (atomic on the same filesystem).
    """
    if P.demo:
        raise AssertionError('demo mode never writes')  # the handlers return before this
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if os.path.exists(path):
        try:
            shutil.copy2(path, path + '.bak')
        except OSError:
            pass  # a failed backup must never block the write itself
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write('\n')
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


# ---- demo dates ---------------------------------------------------------------------------
# The demo files are written as of one week (DEMO_ANCHOR below). So the demo never goes stale, every
# date in them is moved forward by whole weeks to the current week, so every weekday stays a
# weekday and a Sunday stays a Sunday. Runs that would land in the future are dropped, which is
# also what a real week looks like early on.

# The demo data is written for the week of Sunday 2026-11-29. It moves by whole weeks to the current
# week, so a Tuesday in the data is still a Tuesday on your screen.
DEMO_ANCHOR = date(2026, 11, 29)
_DATE_PREFIX = re.compile(r'^(\d{4}-\d{2}-\d{2})(.*)$')


def _shift(value, days):
    if isinstance(value, str):
        m = _DATE_PREFIX.match(value)
        if m:
            try:
                d = date.fromisoformat(m.group(1)) + timedelta(days=days)
                return d.isoformat() + m.group(2)
            except ValueError:
                return value
        return value
    if isinstance(value, list):
        return [_shift(v, days) for v in value]
    if isinstance(value, dict):
        return {k: _shift(v, days) for k, v in value.items()}
    return value


def demo_shift(data, path, now=None):
    if not P.demo:
        return data
    now = now or datetime.now()
    today = now.date()
    monday_anchor = DEMO_ANCHOR - timedelta(days=DEMO_ANCHOR.weekday())
    monday_today = today - timedelta(days=today.weekday())
    data = _shift(data, (monday_today - monday_anchor).days)
    if os.path.basename(path) == 'runs.json':
        stamp = now.isoformat(timespec='seconds')
        for job in (data.get('jobs') or {}).values():
            job['runs'] = [r for r in job.get('runs', []) if str(r.get('at', '')) <= stamp]
    return data


# ---- brain files read by /api/today --------------------------------------------------------

def read_move():
    """Line '1. ' of brain/your-move.md: the live move."""
    try:
        with open(P.move, encoding='utf-8') as f:
            for line in f:
                if line.startswith('1. '):
                    return line[3:].strip()
    except OSError:
        pass
    return None


def read_goal():
    """The first real line under '## Where I'm going' in brain/goals.md (comments skipped)."""
    try:
        with open(P.goals, encoding='utf-8') as f:
            text = f.read()
    except OSError:
        return None
    m = re.search(r"^## Where I'm going\s*$(.*?)(?=^## |\Z)", text, re.M | re.S)
    if not m:
        return None
    body = re.sub(r'<!--.*?-->', '', m.group(1), flags=re.S)
    for line in body.splitlines():
        line = line.strip().lstrip('-* ').strip()
        if line and not line.lower().startswith('not set yet'):
            return line
    return None


def tracker_due(tracker, days=7):
    """Open tracker rows due from today through today+days, plus every row marked missing."""
    today = date.today()
    end = today + timedelta(days=days)
    out = []
    for row in tracker.get('items', []):
        status = row.get('status')
        try:
            due = date.fromisoformat(str(row.get('due')))
        except ValueError:
            due = None
        if status == 'missing' or (status == 'todo' and due and today <= due <= end):
            out.append(row)
    out.sort(key=lambda r: (str(r.get('due') or '9999'), str(r.get('due_time') or '99:99')))
    return out


def merge_today():
    pieces, broken = [], []
    for path in sorted(glob.glob(os.path.join(P.today_dir, '*.json'))):
        name = os.path.basename(path)
        try:
            doc = load_json(path, {})
            if not isinstance(doc, dict):
                raise ValueError('not an object')
        except Exception:
            broken.append(name)   # one bad piece never hides the others
            continue
        pieces.append((name[:-5], doc))
    out = {'sources': [], 'needs_you': [], 'calendar': [], 'school_news': [], 'broken': broken}
    for default_source, doc in pieces:
        source = str(doc.get('source') or default_source)
        out['sources'].append({'source': source, 'updated': doc.get('updated')})
        for key in ('needs_you', 'calendar', 'school_news'):
            for row in doc.get(key) or []:
                if isinstance(row, dict):
                    out[key].append(dict(row, source=source))
    out['needs_you'].sort(key=lambda r: str(r.get('at') or ''), reverse=True)
    out['calendar'].sort(key=lambda r: str(r.get('start') or ''))
    out['school_news'].sort(key=lambda r: str(r.get('at') or ''), reverse=True)
    out['move'] = read_move()
    out['goal'] = read_goal()
    try:
        tracker = load_json(P.tracker, None) if os.path.exists(P.tracker) else None
    except Exception:
        tracker = None
    out['due'] = tracker_due(tracker) if tracker else []
    out['classes'] = (tracker or {}).get('classes', [])
    out['has_tracker'] = tracker is not None
    out['demo'] = P.demo
    return out


# ---- validation ----------------------------------------------------------------------------

def valid_date(s):
    if not isinstance(s, str) or not DATE_RX.match(s):
        return False
    try:
        date.fromisoformat(s)
        return True
    except ValueError:
        return False


def check_row(row, known_classes, is_new):
    """Raise BadRequest unless a tracker row (whole or partial) fits contract C4."""
    if not isinstance(row, dict):
        raise BadRequest(400, 'each item must be an object')
    extra = set(row) - TRACKER_FIELDS
    if extra:
        raise BadRequest(400, f'unknown field(s) {sorted(extra)}; the tracker has no grades and no free-form fields')
    rid = row.get('id')
    if not isinstance(rid, str) or not ID_RX.match(rid):
        raise BadRequest(400, f'id {rid!r} must be lowercase letters, digits, dot, dash or underscore')
    if is_new:
        for need in ('class', 'title', 'due'):
            if row.get(need) in (None, ''):
                raise BadRequest(400, f'new row {rid!r} needs {need}')
    if 'class' in row and row['class'] not in known_classes:
        raise BadRequest(400, f'class {row["class"]!r} is not in the tracker; add it under "classes" first')
    if 'title' in row and (not isinstance(row['title'], str) or not row['title'].strip() or len(row['title']) > 200):
        raise BadRequest(400, 'title must be 1 to 200 characters')
    if 'type' in row and row['type'] not in TRACKER_TYPES:
        raise BadRequest(400, f'type must be one of {sorted(TRACKER_TYPES)}')
    if 'status' in row and row['status'] not in TRACKER_STATUSES:
        raise BadRequest(400, f'status must be one of {sorted(TRACKER_STATUSES)}')
    if 'due' in row and not valid_date(row['due']):
        raise BadRequest(400, f'due {row["due"]!r} must be a real date written YYYY-MM-DD')
    if 'due_time' in row and row['due_time'] not in (None, '') and not (isinstance(row['due_time'], str) and TIME_RX.match(row['due_time'])):
        raise BadRequest(400, 'due_time must be HH:MM (24 hour) or null')
    if 'starred' in row and not isinstance(row['starred'], bool):
        raise BadRequest(400, 'starred must be true or false')
    if 'url' in row and row['url'] is not None and not (isinstance(row['url'], str) and re.match(r'^https?://', row['url'])):
        raise BadRequest(400, 'url must be an http(s) link or null')
    if 'note' in row and (not isinstance(row['note'], str) or len(row['note']) > 1000):
        raise BadRequest(400, 'note must be text up to 1000 characters')
    if 'source' in row and not isinstance(row['source'], str):
        raise BadRequest(400, 'source must be text')


def check_class(c):
    if not isinstance(c, dict):
        raise BadRequest(400, 'each class must be an object')
    if set(c) - {'code', 'name', 'color'}:
        raise BadRequest(400, 'a class has only code, name and color')
    if not isinstance(c.get('code'), str) or not CLASS_RX.match(c['code']):
        raise BadRequest(400, f'class code {c.get("code")!r} must be 1 to 16 letters, digits, space, dot or dash')
    if 'name' in c and (not isinstance(c['name'], str) or len(c['name']) > 120):
        raise BadRequest(400, 'class name must be text up to 120 characters')
    if 'color' in c and not (isinstance(c['color'], int) and not isinstance(c['color'], bool) and 1 <= c['color'] <= 8):
        raise BadRequest(400, 'class color must be a whole number from 1 to 8')


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        # directory= pins the static root to dashboard/ regardless of the process cwd.
        super().__init__(*args, directory=STATIC_DIR, **kwargs)

    def log_message(self, fmt, *args):
        print(fmt % args)

    def _send_json(self, status, body):
        payload = json.dumps(body).encode()
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', len(payload))
        self.send_header('Cache-Control', 'no-store')
        # No Access-Control-Allow-Origin: the dashboard is same-origin and never needed it,
        # while '*' would let any site open in the browser read this data.
        self.end_headers()
        self.wfile.write(payload)

    def _demo_noop(self):
        """Demo mode: accept the write, save nothing, and say so."""
        return self._send_json(200, {'ok': True, 'demo': True, 'saved': False,
                                     'note': 'Demo data: nothing was saved.'})

    # ---- request guards -------------------------------------------------------------------

    def _allowed_origins(self):
        port = self.server.server_address[1]
        return {f'http://127.0.0.1:{port}', f'http://localhost:{port}'}

    def _check_origin(self):
        """Reject cross-site writes. Returns True if the request may proceed.

        Browsers send Origin on every POST/PATCH, including same-origin ones. A curl request
        with no Origin and no Referer is a local shell, not a drive-by page, so it's allowed.
        """
        origin = self.headers.get('Origin')
        if origin is not None:
            if origin in self._allowed_origins():
                return True
            self._send_json(403, {'error': 'cross-origin write refused'})
            return False
        referer = self.headers.get('Referer')
        if referer:
            split = urlsplit(referer)
            if f'{split.scheme}://{split.netloc}' not in self._allowed_origins():
                self._send_json(403, {'error': 'cross-origin write refused'})
                return False
        return True

    def _read_body(self):
        ctype = (self.headers.get('Content-Type') or '').split(';')[0].strip().lower()
        if ctype != 'application/json':
            # Without this, a plain <form enctype="text/plain"> POST from any website is a
            # "simple request" that skips preflight and lands here with attacker-chosen JSON.
            raise BadRequest(415, 'Content-Type must be application/json')
        try:
            length = int(self.headers.get('Content-Length', 0))
        except ValueError:
            raise BadRequest(400, 'bad Content-Length')
        if length <= 0:
            raise BadRequest(400, 'empty body')
        if length > MAX_BODY_BYTES:
            raise BadRequest(413, f'body too large (max {MAX_BODY_BYTES} bytes)')
        try:
            return json.loads(self.rfile.read(length))
        except (json.JSONDecodeError, UnicodeDecodeError):
            raise BadRequest(400, 'body is not valid JSON')

    # ---- static file lockdown -------------------------------------------------------------

    def translate_path(self, path):
        resolved = super().translate_path(path)
        root = os.path.abspath(STATIC_DIR)
        target = os.path.abspath(resolved)
        # Belt and braces: SimpleHTTPRequestHandler already strips '..', but confirm containment.
        if target != root and not target.startswith(root + os.sep):
            return os.path.join(root, '__forbidden__')
        rel = os.path.relpath(target, root)
        if rel != '.':
            parts = rel.split(os.sep)
            if any(p.startswith('.') for p in parts) \
               or any(p in BLOCKED_DIRS for p in parts) \
               or parts[-1] in BLOCKED_NAMES \
               or parts[-1].endswith(BLOCKED_SUFFIXES):
                return os.path.join(root, '__forbidden__')
        return resolved

    def list_directory(self, path):
        # Directory listings would turn dashboard/ into a browsable index.
        self.send_error(404, 'Not Found')
        return None

    # ---- routing --------------------------------------------------------------------------

    def do_OPTIONS(self):
        # No CORS headers: this exists only so a preflight doesn't 501.
        self.send_response(204)
        self.send_header('Content-Length', '0')
        self.end_headers()

    def do_GET(self):
        path = urlsplit(self.path).path
        try:
            if path in ('/', '/index.html'):
                return self._send_page()
            if path.startswith('/api/state/'):
                return self._send_json(200, self._state_get(path[len('/api/state/'):]))
            if path == '/api/health':
                return self._send_json(200, {'ok': True, 'demo': P.demo,
                                             'data_dir': 'dashboard/demo' if P.demo else 'dashboard/data',
                                             'queue': 'dashboard/demo/queue.json' if P.demo else 'brain/queue.json'})
            if path == '/api/today':
                return self._send_json(200, merge_today())
            if path == '/api/tracker':
                return self._send_json(200, load_json(P.tracker))
            if path == '/api/runs':
                return self._send_json(200, load_json(P.runs))
            if path == '/api/projects':
                return self._send_json(200, load_json(P.projects, []))
            if path == '/api/queue':
                return self._send_json(200, load_json(P.queue, {'_meta': {'count': 0}, 'items': []}))
            if path == '/api/life':
                return self._send_json(200, load_json(P.life, []))
            if path.startswith('/api/'):
                return self._send_json(404, {'error': 'Not found'})
        except BadRequest as e:
            return self._send_json(e.status, {'error': e.message})
        except Exception as e:
            print(f'ERROR GET {self.path}: {e}', file=sys.stderr)
            return self._send_json(500, {'error': 'internal error'})
        # Fall through to static file serving out of dashboard/.
        super().do_GET()

    def do_POST(self):
        if not self._check_origin():
            return
        path = urlsplit(self.path).path
        routes = {
            '/api/queue': self._handle_write_queue,
            '/api/projects': self._handle_write_project,
            '/api/archive-project': self._handle_archive_project,
            '/api/life': self._handle_post_life,
            '/api/tracker': self._handle_write_tracker,
        }
        try:
            if path in routes:
                routes[path]()
            elif path.startswith('/api/state/'):
                self._state_post(path[len('/api/state/'):])
            elif path.startswith('/api/life/'):
                # Same as PATCH, for clients that cannot send one.
                self._handle_patch_life(path[len('/api/life/'):])
            else:
                self._send_json(404, {'error': 'Not found'})
        except BadRequest as e:
            self._send_json(e.status, {'error': e.message})
        except Exception as e:
            # Raw exception text leaks filesystem paths to the response. Log it, don't send it.
            print(f'ERROR POST {self.path}: {e}', file=sys.stderr)
            self._send_json(500, {'error': 'internal error'})

    def do_PATCH(self):
        if not self._check_origin():
            return
        path = urlsplit(self.path).path
        try:
            if path.startswith('/api/life/'):
                self._handle_patch_life(path[len('/api/life/'):])
            else:
                self._send_json(404, {'error': 'Not found'})
        except BadRequest as e:
            self._send_json(e.status, {'error': e.message})
        except Exception as e:
            print(f'ERROR PATCH {self.path}: {e}', file=sys.stderr)
            self._send_json(500, {'error': 'internal error'})

    # ---- handlers -------------------------------------------------------------------------

    def _handle_write_tracker(self):
        """POST /api/tracker: body {"items": [...], "classes": [...]}, both optional, one required.

        Each item is a whole new row or a partial change to an existing one (matched by id).
        Rows the body does not mention are kept as they are: this route never drops a row.
        A row the user changed gets user_touched: true, so the next school sync leaves it alone.
        """
        body = self._read_body()
        if not isinstance(body, dict) or not (isinstance(body.get('items'), list) or isinstance(body.get('classes'), list)):
            raise BadRequest(400, 'expected {"items": [...]} and/or {"classes": [...]}')
        if set(body) - {'items', 'classes'}:
            raise BadRequest(400, 'only "items" and "classes" may be sent')
        if os.path.exists(P.tracker):
            doc = load_json(P.tracker)
        else:
            doc = {'_meta': {'term': None, 'updated': None}, 'classes': [], 'items': []}
        if not isinstance(doc, dict) or not isinstance(doc.get('items'), list):
            raise BadRequest(409, 'tracker.json on disk is not a {classes, items} document; fix it before editing here')
        doc.setdefault('classes', [])
        classes = {c.get('code'): c for c in doc['classes'] if isinstance(c, dict)}
        for c in body.get('classes') or []:
            check_class(c)
            if c['code'] in classes:
                classes[c['code']].update(c)
            else:
                new = {'code': c['code'], 'name': c.get('name') or c['code'], 'color': c.get('color') or (len(classes) % 8) + 1}
                doc['classes'].append(new)
                classes[c['code']] = new
        by_id = {r.get('id'): r for r in doc['items'] if isinstance(r, dict)}
        seen, added, changed = set(), 0, 0
        for row in body.get('items') or []:
            is_new = isinstance(row, dict) and row.get('id') not in by_id
            check_row(row, classes, is_new)
            if row['id'] in seen:
                raise BadRequest(400, f'id {row["id"]!r} sent twice')
            seen.add(row['id'])
            if is_new:
                new = {'id': row['id'], 'class': row['class'], 'title': row['title'].strip(),
                       'type': row.get('type', 'other'), 'due': row['due'], 'due_time': row.get('due_time') or None,
                       'status': row.get('status', 'todo'), 'starred': bool(row.get('starred', False)),
                       'source': row.get('source') or 'manual', 'url': row.get('url'), 'note': row.get('note', ''),
                       'user_touched': True}
                doc['items'].append(new)
                by_id[new['id']] = new
                added += 1
            else:
                cur = by_id[row['id']]
                diff = {k: v for k, v in row.items() if k not in ('id', 'user_touched') and cur.get(k) != v}
                if diff:
                    if 'title' in diff:
                        diff['title'] = diff['title'].strip()
                    cur.update(diff)
                    cur['user_touched'] = True
                    changed += 1
        doc.setdefault('_meta', {})['updated'] = datetime.now().isoformat(timespec='seconds')
        if P.demo:
            return self._demo_noop()
        save_json(P.tracker, doc)
        self._send_json(200, {'ok': True, 'added': added, 'changed': changed, 'count': len(doc['items'])})

    def _send_page(self):
        """The HQ page, baked now from the current files (dashboard/hq/build.py)."""
        q = parse_qs(urlsplit(self.path).query)
        now = None
        if q.get('now'):
            try:
                now = datetime.fromisoformat(q['now'][0])
            except ValueError:
                raise BadRequest(400, 'now must look like 2026-11-29T09:00')
        acted = (self._state_get('state/actions') or {}).get('acted')
        html = hq_build.bake(P, now=now, shift=lambda d, p: demo_shift(d, p, now), acted=acted).encode()
        self.send_response(200)
        self.send_header('Content-Type', 'text/html; charset=utf-8')
        self.send_header('Content-Length', len(html))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(html)

    def _state_path(self, doc):
        if doc not in STATE_DOCS:
            raise BadRequest(404, 'Not found')
        return os.path.join(P.state, doc.replace('/', '--') + '.json')

    def _state_get(self, doc):
        """GET /api/state/<doc>: the saved doc, or null before the first save."""
        path = self._state_path(doc)
        if P.demo:
            return DEMO_STATE.get(doc)
        if doc == 'tracker/state':
            tracker = load_json(P.tracker, None) if os.path.exists(P.tracker) else None
            return {'state': hq_build.tracker_to_e(tracker)} if tracker else None
        return load_json(path, None) if os.path.exists(path) else None

    def _state_post(self, doc):
        """POST /api/state/<doc>: replace the doc. tracker/state is written into tracker.json, never dropping a row."""
        path = self._state_path(doc)
        body = self._read_body()
        if not isinstance(body, dict):
            raise BadRequest(400, 'expected a JSON object')
        if P.demo:
            DEMO_STATE[doc] = body
            return self._send_json(200, {'ok': True, 'demo': True, 'saved': False})
        if doc == 'tracker/state':
            state = body.get('state')
            if not isinstance(state, dict) or not isinstance(state.get('semesters'), list):
                raise BadRequest(400, 'expected {"state": {"semesters": [...]}}')
            tracker = load_json(P.tracker, None) if os.path.exists(P.tracker) else None
            save_json(P.tracker, hq_build.e_to_tracker(state, tracker))
            return self._send_json(200, {'ok': True})
        os.makedirs(P.state, exist_ok=True)
        save_json(path, body)
        self._send_json(200, {'ok': True})

    def _handle_write_queue(self):
        """POST /api/queue: body is the full queue doc {_meta, items}, replacing queue.json.

        The dashboard posts the whole document after any star/done/park action.
        items holds tasks AND ideas/decisions, so anything that would drop rows is refused.
        """
        body = self._read_body()
        if not isinstance(body, dict) or not isinstance(body.get('items'), list):
            return self._send_json(400, {'error': 'expected {_meta, items} queue doc'})
        if body.get('_meta') is None:
            return self._send_json(400, {'error': 'queue doc missing _meta; refusing to strip it'})
        # Shrink guard. No dashboard action removes rows in bulk: a "kill" keeps the row with
        # status=killed. So a replace that halves the file is a stale client posting an old
        # snapshot, which is how rows silently disappear.
        if os.path.exists(P.queue):
            try:
                existing = len(load_json(P.queue).get('items', []))
            except (json.JSONDecodeError, OSError):
                existing = 0
            if existing and len(body['items']) < existing * 0.5:
                return self._send_json(409, {
                    'error': f'refusing to shrink queue from {existing} to {len(body["items"])} rows.'
                             ' This looks like a stale client. Reload the dashboard.'
                })
        if P.demo:
            return self._demo_noop()
        # Keep _meta.count honest. The dashboard does not know this field exists.
        body['_meta']['count'] = len(body['items'])
        save_json(P.queue, body)
        self._send_json(200, {'ok': True, 'count': len(body['items'])})

    def _handle_write_project(self):
        """POST /api/projects: body { id, status }. Updates status and last_updated."""
        body = self._read_body()
        project_id = body.get('id') if isinstance(body, dict) else None
        new_status = body.get('status') if isinstance(body, dict) else None
        if not project_id or not new_status:
            return self._send_json(400, {'error': 'id and status required'})
        valid = {'active', 'queue', 'paused', 'done'}
        if new_status not in valid:
            return self._send_json(400, {'error': f'status must be one of {sorted(valid)}'})
        projects = load_json(P.projects, [])
        for i, p in enumerate(projects):
            if p.get('id') == project_id:
                if P.demo:
                    return self._demo_noop()
                projects[i]['status'] = new_status
                projects[i]['last_updated'] = date.today().isoformat()
                save_json(P.projects, projects)
                return self._send_json(200, {'ok': True})
        self._send_json(404, {'error': f'Project {project_id!r} not found'})

    def _handle_archive_project(self):
        """POST /api/archive-project: body { id, archived? }. Sets archived (default true)."""
        body = self._read_body()
        project_id = body.get('id') if isinstance(body, dict) else None
        if not project_id:
            return self._send_json(400, {'error': 'id required'})
        archived = body.get('archived', True)
        if not isinstance(archived, bool):
            return self._send_json(400, {'error': 'archived must be true or false'})
        projects = load_json(P.projects, [])
        for i, p in enumerate(projects):
            if p.get('id') == project_id:
                if P.demo:
                    return self._demo_noop()
                projects[i]['archived'] = archived
                projects[i]['last_updated'] = date.today().isoformat()
                save_json(P.projects, projects)
                return self._send_json(200, {'ok': True})
        self._send_json(404, {'error': f'Project {project_id!r} not found'})

    def _handle_post_life(self):
        """POST /api/life: two shapes.

        { parentId, item }  append item to that parent's children (parentId null = root)
        [ ... ]             replace the whole tree (used by drag-to-reorder)
        """
        body = self._read_body()

        if isinstance(body, list):
            if P.demo:
                return self._demo_noop()
            save_json(P.life, body)
            return self._send_json(200, {'ok': True, 'count': len(body)})

        if not isinstance(body, dict):
            return self._send_json(400, {'error': 'expected an object or an array'})

        data = load_json(P.life, [])
        parent_id = body.get('parentId') or body.get('parent_id')
        item = body.get('item', body)

        def append_to_parent(nodes, pid, new_item):
            for node in nodes:
                if node.get('id') == pid:
                    node.setdefault('children', []).append(new_item)
                    return True
                if append_to_parent(node.get('children', []), pid, new_item):
                    return True
            return False

        if parent_id:
            if not append_to_parent(data, parent_id, item):
                return self._send_json(404, {'error': f'Parent {parent_id!r} not found'})
        else:
            data.append(item)

        if P.demo:
            return self._demo_noop()
        save_json(P.life, data)
        self._send_json(200, {'ok': True})

    def _handle_patch_life(self, item_id):
        """PATCH /api/life/:id: merge the body into one node, found anywhere in the tree."""
        body = self._read_body()
        if not isinstance(body, dict):
            return self._send_json(400, {'error': 'expected an object of fields to update'})
        data = load_json(P.life, [])

        def update_node(nodes, target_id, updates):
            for i, node in enumerate(nodes):
                if node.get('id') == target_id:
                    nodes[i].update(updates)
                    return True
                if update_node(node.get('children', []), target_id, updates):
                    return True
            return False

        if not update_node(data, item_id, body):
            return self._send_json(404, {'error': f'Item {item_id!r} not found'})

        if P.demo:
            return self._demo_noop()
        save_json(P.life, data)
        self._send_json(200, {'ok': True})


def main():
    global P
    ap = argparse.ArgumentParser(description='Serve the dashboard on this machine only.')
    ap.add_argument('--port', type=int, default=int(os.environ.get('PORT', 8000)),
                    help='port to listen on (default 8000, or $PORT)')
    ap.add_argument('--demo', action='store_true',
                    help='serve the made-up data in dashboard/demo/ and save nothing')
    args = ap.parse_args()
    if not os.path.isdir(STATIC_DIR):
        sys.exit('No dashboard/ directory next to serve.py.')
    if args.demo and not os.path.isdir(DEMO_DIR):
        sys.exit('No dashboard/demo/ directory, so there is no demo data to show.')
    P = Paths(demo=args.demo)
    if args.demo:
        # The demo starts from its own saved docs (the author's widget layout), kept in memory only.
        for path in glob.glob(os.path.join(DEMO_DIR, 'state', '*.json')):
            doc = os.path.basename(path)[:-5].replace('--', '/')
            if doc in STATE_DOCS:
                DEMO_STATE[doc] = load_json(path, None)
    os.chdir(ROOT)
    # ThreadingHTTPServer, not HTTPServer: the dashboard fires several concurrent fetches on
    # load; a single-threaded server head-of-line-blocks them.
    ThreadingHTTPServer.allow_reuse_address = True
    try:
        server = ThreadingHTTPServer((HOST, args.port), Handler)
    except OSError:
        sys.exit(f'Port {args.port} is busy. Try:  python3 serve.py --port {args.port + 1}')
    print(f'Dashboard  ->  http://{HOST}:{args.port}/')
    print('Serving    ->  dashboard/  (localhost only: no other machine can reach it)')
    if args.demo:
        print('Data       ->  dashboard/demo/  DEMO DATA, made up. Writes are accepted and not saved.')
    else:
        print('Data       ->  dashboard/data/  +  brain/queue.json (via /api/queue only)')
    print('Press Ctrl+C to stop.')
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print('\nStopped.')


if __name__ == '__main__':
    main()
