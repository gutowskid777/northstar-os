#!/usr/bin/env python3
"""packs/student/tools/studentlib.py: small shared helpers for the student pack tools.

Not a command. The other tools import it. Python 3 standard library only.

Paths: the repo root is found from this file's own location (packs/student/tools/ is three levels
below the root), so a tool always works on the copy of the repo it lives in. Set NORTHSTAR_ROOT to
point it somewhere else on purpose. NORTHSTAR_DOWNLOADS overrides where browser downloads land
(default: the Downloads folder in your home folder).
"""
import json
import os
import re
import shutil
import unicodedata
from datetime import date, datetime

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.environ.get('NORTHSTAR_ROOT') or os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
PACK = os.path.join(ROOT, 'packs', 'student')
SCHOOL = os.path.join(ROOT, 'school')
CONFIG = os.path.join(ROOT, 'brain', 'routines', 'config.json')
CREDENTIALS = os.path.join(ROOT, 'brain', 'credentials.md')
TRACKER = os.path.join(ROOT, 'dashboard', 'data', 'tracker.json')
TODAY_DIR = os.path.join(ROOT, 'dashboard', 'data', 'today')
TODAY_SCHOOL = os.path.join(TODAY_DIR, 'school.json')
DOWNLOADS = os.environ.get('NORTHSTAR_DOWNLOADS') or os.path.join(os.path.expanduser('~'), 'Downloads')
BUCKETS = ('lectures', 'readings', 'homework', 'exams', 'submitted', 'announcements')


def now_iso():
    return datetime.now().astimezone().replace(microsecond=0).isoformat()


def now_local():
    return datetime.now().replace(microsecond=0).isoformat()


def today_s():
    return date.today().isoformat()


def rel(path):
    return os.path.relpath(path, ROOT)


def load(path, default):
    try:
        with open(path, encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def save(path, obj):
    """Atomic JSON write: a crash mid-write never leaves half a file."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(obj, f, indent=1, ensure_ascii=False)
        f.write('\n')
    os.replace(tmp, path)


def write_text(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        f.write(text)
    os.replace(tmp, path)


def term_code(d=None):
    """A short term code from a date: Jan to May = sp, Jun to Jul = su, Aug to Dec = fa. 2026-11-18 -> fa26."""
    d = d or date.today()
    season = 'sp' if d.month <= 5 else 'su' if d.month <= 7 else 'fa'
    return f"{season}{d.year % 100:02d}"


def valid_term(code):
    return bool(re.fullmatch(r'[a-z]{2}\d{2}', code or ''))


def config():
    return load(CONFIG, {})


def pack_settings():
    return (config().get('packs') or {}).get('student') or {}


def current_term():
    t = pack_settings().get('term')
    return t if valid_term(t) else term_code()


def term_dir(term=None):
    return os.path.join(SCHOOL, term or current_term())


def class_dir(code, term=None):
    return os.path.join(term_dir(term), code.lower())


def merge_config(settings=None, remove=False):
    """Merge this pack's entry into brain/routines/config.json, never touching other keys."""
    cfg = load(CONFIG, {})
    packs = cfg.setdefault('packs', {})
    if remove:
        old = packs.pop('student', None)
        if old is not None:
            cfg.setdefault('packs_removed', {})['student'] = dict(old, removed=today_s())
    else:
        entry = packs.setdefault('student', {})
        entry.update(settings or {})
    cfg.setdefault('_meta', {})['updated'] = today_s()
    save(CONFIG, cfg)
    return cfg


ASCII = {'‘': "'", '’': "'", '“': '', '”': '', '–': '-', '—': '-', '…': '...'}


def clean_name(name):
    """A safe plain-ASCII file name: no slashes, colons, control characters or curly quotes."""
    name = name or ''
    name = ''.join(ASCII.get(ch, ch) for ch in name)
    name = unicodedata.normalize('NFKD', name).encode('ascii', 'ignore').decode('ascii')
    name = re.sub(r'[\x00-\x1f\x7f]', ' ', name).replace('/', '-').replace(':', '-').replace('\\', '-')
    name = re.sub(r'\s+', ' ', name).strip().lstrip('.')
    return name[:150] or 'untitled'


def slug(text, n=40):
    s = re.sub(r'[^a-z0-9]+', '-', (text or '').lower()).strip('-')
    return s[:n].strip('-') or 'item'


def to_trash(path, what):
    """Never delete: move a file into _trash/school/<date>-<what>/ at the repo root (gitignored)."""
    if not os.path.exists(path):
        return None
    dest_dir = os.path.join(ROOT, '_trash', 'school', f"{today_s()}-{what}")
    os.makedirs(dest_dir, exist_ok=True)
    dest = os.path.join(dest_dir, os.path.basename(path))
    n = 1
    while os.path.exists(dest):
        stem, ext = os.path.splitext(os.path.basename(path))
        dest = os.path.join(dest_dir, f"{stem}-{n}{ext}")
        n += 1
    shutil.move(path, dest)
    return dest


def newest_download(prefix):
    """The newest <prefix>-<stamp>.json in the Downloads folder (Chrome may add ' (1)'), or None."""
    try:
        names = [n for n in os.listdir(DOWNLOADS)
                 if re.match(re.escape(prefix) + r'-\d{8}T\d{6}Z( \(\d+\))?\.json$', n)]
    except OSError:
        return None
    if not names:
        return None
    names.sort(key=lambda n: (re.search(r'\d{8}T\d{6}Z', n).group(0), n))
    return os.path.join(DOWNLOADS, names[-1])


def read_secret(name):
    """One NAME=value line from brain/credentials.md (local only, gitignored). Never printed."""
    try:
        text = open(CREDENTIALS, encoding='utf-8').read()
    except OSError:
        return None
    m = re.search(r'^\s*' + re.escape(name) + r'\s*[=:]\s*(\S+)', text, re.M)
    return m.group(1).strip('`"\'') if m else None


def parse_ts(s):
    """An ISO stamp (Z or offset) as an aware datetime in the machine's own time zone, or None."""
    if not s:
        return None
    try:
        d = datetime.fromisoformat(str(s).replace('Z', '+00:00'))
    except ValueError:
        return None
    if d.tzinfo is None:
        d = d.astimezone()
    return d.astimezone()


def norm_title(s):
    s = (s or '').lower()
    s = re.sub(r'\bhw\b', 'homework', s)
    s = re.sub(r'\bps\b', 'problem set', s)
    s = re.sub(r'#', ' ', s)
    return re.sub(r'[^a-z0-9]+', ' ', s).strip()


def parse_code(course_code, name=''):
    """(subject, number or None) from a course code: 'BIO 1010', 'BIO1010', 'BIO-1010', 'BIO 1010 001' and
    'BIO 1010 (2026FA)' all give ('BIO', '1010'). Free text with no number ('Toolkit', '2026-2027 Campus Safety')
    gives its first real word, letters only, up to 8 characters. Same rule as canvas-scan.js."""
    for s in (course_code or '', name or ''):
        m = re.match(r'\s*([A-Za-z]{2,8})[\s\-_.]*(\d{2,5})(?!\d)', s)
        if m:
            return m.group(1).upper(), m.group(2)
    for s in (course_code or '', name or ''):
        w = re.findall(r'[A-Za-z]{2,}', s)
        if w:
            return w[0][:8].upper(), None
    return 'CLASS', None


def _uniq(base, taken):
    code, n = base, 2
    while code in taken:
        code = f"{base}-{n}" if base[-1:].isdigit() else f"{base}{n}"
        n += 1
    return code


def assign_codes(courses, saved=None):
    """{course id: class code} for a whole list at once. The subject alone when it is unique among these courses
    (BIO, HIST); subject plus number for every course that shares a subject (ECON2100, ECON2240); a numbered
    suffix for a clash with no number. Codes in `saved` ({id: code}) never change. Ids are compared as strings."""
    saved = {str(k): v for k, v in (saved or {}).items() if v}
    parsed = {str(c['id']): parse_code(c.get('course_code'), c.get('name')) for c in courses}
    count = {}
    for subj, _ in parsed.values():
        count[subj] = count.get(subj, 0) + 1
    taken = set(saved.values())
    out = {}
    for c in courses:
        cid = str(c['id'])
        if cid in saved:
            out[cid] = saved[cid]
            continue
        subj, num = parsed[cid]
        code = _uniq(f"{subj}{num}" if count[subj] > 1 and num else subj, taken)
        taken.add(code)
        out[cid] = code
    return out


def short_code(course_code, name, taken):
    """A code for one new course next to existing codes (Gradescope-only or calendar-only classes): the subject
    alone unless an existing code already uses that subject, then subject plus number."""
    subj, num = parse_code(course_code, name)
    clash = any(t == subj or re.fullmatch(re.escape(subj) + r'\d+(-\d+)?', t or '') for t in taken)
    return _uniq(f"{subj}{num}" if clash and num else subj, set(taken))


def catch_all(term):
    """True for a term that is not a real academic term: no dates, no end, a 'default' name, or longer than 370
    days (the 'perpetual' terms schools use for trainings and orientation)."""
    if not term or not term.get('start_at') or not term.get('end_at') or 'default' in (term.get('name') or '').lower():
        return True
    s, e = parse_ts(term['start_at']), parse_ts(term['end_at'])
    return not s or not e or (e - s).days > 370


def choose_courses(pool, usable, only=None, now=None):
    """(chosen, how). Same rule as canvas-scan.js: the courses in live real terms; else the most common term,
    skipping catch-all terms when any other term is there."""
    from datetime import timedelta, timezone
    if only:
        return [c for c in usable if c['id'] in only], 'course ids given'
    now = now or datetime.now(timezone.utc)
    live = {(c.get('term') or {}).get('id') for c in pool if not catch_all(c.get('term'))
            and parse_ts(c['term']['start_at']) <= now + timedelta(days=14) and parse_ts(c['term']['end_at']) >= now}
    if live:
        return [c for c in pool if c.get('term') and c['term'].get('id') in live], 'term dates'
    key = lambda c: (c.get('term') or {}).get('id', 'none')  # noqa: E731
    count = {}
    for c in pool:
        count[key(c)] = count.get(key(c), 0) + 1
    real = [c for c in pool if not catch_all(c.get('term'))] or pool
    if not real:
        return [], 'most common term'
    best = max(real, key=lambda c: count[key(c)])
    return [c for c in pool if key(c) == key(best)], 'most common term'


def match_class(label, classes):
    """Find a tracker class for a course label from another site ('BIO 1010', 'Bio 1010: Intro Biology').
    Matches on subject letters plus number first, then on the name. Returns a class code or None."""
    flat = re.sub(r'[^A-Z0-9]', '', (label or '').upper())
    m = re.match(r'([A-Z]+)(\d+)', flat)
    for c in classes:
        cflat = re.sub(r'[^A-Z0-9]', '', (c.get('name') or '').upper())
        if m and m.group(0) in cflat:
            return c['code']
    low = norm_title(label)
    for c in classes:
        if low and low in norm_title(c.get('name')):
            return c['code']
    return None
