#!/usr/bin/env python3
"""packs/student/tools/canvas-ingest.py: the laptop half of the Canvas scan (routines: school-scan.md, school-sync.md).

The browser half (canvas-scan.js) runs in the student's own signed-in Canvas tab and saves one file,
canvas-scan-<stamp>.json, in Downloads. This script files it:
  - creates school/<term>/<class>/ with its buckets (lectures readings homework exams submitted announcements)
  - downloads new or changed files with urllib into the right bucket (short-lived Canvas links, no login needed)
  - rewrites each class's announcements/announcements.md, newest first
  - saves the Canvas Syllabus page as a raw file and writes overview.md ONCE per class
  - keeps school/<term>/scan-manifest.json (file id, name, updated_at, local path; never a link)
  - upserts every dated assignment into the tracker (dashboard/data/tracker.json, through tracker.py)
  - writes dashboard/data/today/school.json (new files, announcements, moved dates, newly graded, missing work)
  - moves the processed download into _trash/school/ (it holds links, so it never stays in Downloads)

  python3 packs/student/tools/canvas-ingest.py js [--courses 123,456]
        print the browser script with what is already on disk in front of it, ready to paste
  python3 packs/student/tools/canvas-ingest.py ingest [FILE] [--dry-run] [--trash]
        file the newest Downloads/canvas-scan-*.json (or FILE; a FILE you name is only moved with --trash)
  python3 packs/student/tools/canvas-ingest.py status
        what the last scan found and what is still missing
  python3 packs/student/tools/canvas-ingest.py rename-class <old> <new> [--term fa26]
        give a class your own short code (ECON2100 -> MICRO): renames its folder and rewrites the code in the
        manifest, the tracker, today/school.json and schedule.json. Refuses if the new code is taken.
  python3 packs/student/tools/canvas-ingest.py token-scan --host https://canvas.school.edu [--courses 123,456]
        the fallback when the school lets students make a Canvas access token. Reads CANVAS_TOKEN= from
        brain/credentials.md, makes the same file the browser scan makes, then ingests it.

Read only toward Canvas. Never deletes: a file Canvas replaced moves to _trash/school/<date>-replaced/.
No grades or scores are read into any file this writes.
"""
import hashlib
import html.parser
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import studentlib as L  # noqa: E402
import tracker as T  # noqa: E402

JS = os.path.join(L.HERE, 'canvas-scan.js')
SKIP_OVER = 60 * 1024 * 1024


def manifest_path(term):
    return os.path.join(L.term_dir(term), 'scan-manifest.json')


def load_manifest(term):
    m = L.load(manifest_path(term), {})
    m.setdefault('_what', 'What the Canvas scan has filed this term (packs/student/tools/canvas-ingest.py). '
                 'files: key c:<canvas file id> -> name, updated_at, local path. No links are ever kept here.')
    for k in ('classes', 'files', 'skipped', 'links', 'announcements', 'syllabus'):
        m.setdefault(k, {})
    return m


# ---------- js ----------

def all_manifests():
    out = []
    if os.path.isdir(L.SCHOOL):
        for d in sorted(os.listdir(L.SCHOOL)):
            if L.valid_term(d):
                out.append(load_manifest(d))
    return out


def cmd_js(args):
    known, codes = {}, {}
    for man in all_manifests():
        for k, v in list(man['files'].items()) + list(man['skipped'].items()):
            t = L.parse_ts((v or {}).get('updated_at'))
            if k.startswith('c:') and t:
                known[k[2:]] = int(t.timestamp())
        for cid, c in man['classes'].items():
            codes[cid] = c.get('code')
    head = [f"window.__northstarKnown = {json.dumps(known, separators=(',', ':'))};",
            f"window.__northstarCodes = {json.dumps(codes, separators=(',', ':'))};"]
    if '--courses' in args:
        ids = [int(x) for x in re.findall(r'\d+', args[args.index('--courses') + 1])]
        head.append(f"window.__northstarCourses = {json.dumps(ids)};")
    with open(JS, encoding='utf-8') as f:
        print('\n'.join(head) + '\n' + f.read())
    return 0


# ---------- where a file goes ----------

def _num(pattern, text):
    m = re.search(pattern, text or '', re.I)
    return m.group(1) if m else None


def is_syllabus(rec):
    """A syllabus by its name, or a file the Syllabus page links to under a label that says syllabus."""
    if re.search(r'syllab', rec.get('name') or '', re.I):
        return True
    return any(s.get('type') == 'syllabus' and re.search(r'syllab', s.get('label') or '', re.I) for s in rec.get('sources') or [])


def bucket(rec):
    """(folder under the class, guessed?) for one file. '' = the class folder itself (syllabus and schedule)."""
    name = rec.get('name') or ''
    low = name.lower()
    srcs = rec.get('sources') or []
    types = {s.get('type') for s in srcs}
    wheres = ' | '.join(f"{s.get('where', '')} > {s.get('label', '')}" for s in srcs)
    text = f"{name} | {wheres}"
    if is_syllabus(rec) or re.search(r'course schedule|office ?hours', low) or (types == {'syllabus'} and re.search(r'schedule|calendar', low)):
        return '', False
    hw_words = r'problem set|assignment\s*#?\s*\d|homework|\bhw\s*\d|\bps\s*\d'
    n = _num(r'(?:exam|prelim|midterm)\s*#?\s*(\d)', name) or _num(r'(?:exam|prelim|midterm)\s*#?\s*(\d)', wheres)
    if n and not re.search(hw_words, low):
        return f"exams/exam{n}", False
    if re.search(r'\bfinal exam\b|\bfinal review\b', text, re.I):
        return 'exams/final', False
    if re.search(r'practice (exam|test|midterm)|past exam|exam review|review sheet', text, re.I):
        return 'exams/practice', False
    if types and types <= {'announcement'}:
        return 'announcements', False
    asg = next((s.get('where') for s in srcs if s.get('type') == 'assignment' and s.get('where')), None)
    if asg:
        return f"homework/{L.slug(asg)}", False
    for pat, pre in ((r'(?:homework|\bhw)\s*#?\s*(\d+)', 'hw'), (r'problem set\s*#?\s*(\d+)|\bps\s*#?\s*(\d+)', 'ps'),
                     (r'assignment\s*#?\s*(\d+)', 'assignment'), (r'\blab\s*#?\s*(\d+)', 'lab')):
        m = re.search(pat, text, re.I)
        if m:
            return f"homework/{pre}{next(g for g in m.groups() if g)}", False
    if re.search(r'reading|article|chapter|\bch\.?\s*\d|textbook|paper', text, re.I):
        return 'readings', False
    if re.search(r'lecture|slides?|deck|notes|week\s*\d|\blec\b|class \d|handout|module', text, re.I):
        return 'lectures', False
    return 'lectures', True


# ---------- download and place ----------

def fetch(url, dest):
    """Download url to dest with urllib. Returns (ok, why)."""
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'northstar-student-pack'})
        with urllib.request.urlopen(req, timeout=120) as r:
            ctype = r.headers.get('Content-Type', '')
            if 'text/html' in ctype:
                return False, 'got a web page instead of the file (the link probably expired)'
            with open(dest, 'wb') as f:
                while True:
                    chunk = r.read(1 << 20)
                    if not chunk:
                        break
                    f.write(chunk)
        return True, ''
    except Exception as e:  # noqa: BLE001
        return False, f"download failed ({e.__class__.__name__})"


def place(tmp, class_root, sub, fname, key, man):
    dest_dir = os.path.join(class_root, sub) if sub else class_root
    os.makedirs(dest_dir, exist_ok=True)
    dest = os.path.join(dest_dir, fname)
    prev = man['files'].get(key, {}).get('local')
    if os.path.exists(dest):
        if prev and os.path.join(L.ROOT, prev) == dest:
            L.to_trash(dest, 'replaced')
        else:
            stem, ext = os.path.splitext(fname)
            n = 2
            while os.path.exists(dest):
                dest = os.path.join(dest_dir, f"{stem} ({n}){ext}")
                n += 1
    os.replace(tmp, dest)
    return dest


def ensure_class(term, code):
    """The class folder. Its buckets (lectures readings homework exams submitted announcements) are made when
    the first file lands in one, because the folder law reports empty folders."""
    root = L.class_dir(code, term)
    os.makedirs(root, exist_ok=True)
    return root


# ---------- announcements, syllabus, overview, links ----------

def fmt_when(s, fmt='%Y-%m-%d %a %H:%M'):
    d = L.parse_ts(s)
    return d.strftime(fmt) if d else '?'


def write_announcements(term, inv, man, codes, first_run):
    by_class, fresh = {}, []
    for a in inv.get('announcements') or []:
        by_class.setdefault(codes.get(str(a.get('cid')), a.get('short')), []).append(a)
    names = {codes.get(str(c['id']), c.get('short')): c.get('name', '') for c in inv.get('courses') or []}
    recent_cut = datetime.now(timezone.utc) - timedelta(days=3)
    for code, items in by_class.items():
        items.sort(key=lambda a: a.get('posted_at') or '', reverse=True)
        out = [f"# {code}: {names.get(code, '')}. Announcements, newest first",
               f"# Written by packs/student/tools/canvas-ingest.py from the Canvas scan of {fmt_when(inv.get('generated_at'))}.",
               '# Generated: the next scan rewrites this file, so do not edit it. Attachments are saved in this folder.', '']
        for a in items:
            key = str(a.get('id'))
            digest = hashlib.sha256((a.get('title', '') + (a.get('text') or '')).encode()).hexdigest()[:16]
            old = man['announcements'].get(key)
            if not old:
                posted = L.parse_ts(a.get('posted_at'))
                if not first_run or (posted and posted > recent_cut):
                    fresh.append({'class': code, 'kind': 'announcement', 'line': (a.get('title') or '').strip()[:140],
                                  'at': a.get('posted_at'), 'url': a.get('url')})
            man['announcements'][key] = {'class': code, 'hash': digest,
                                         'first_seen': (old or {}).get('first_seen') or L.today_s()}
            out += [f"## {fmt_when(a.get('posted_at'))} | {(a.get('title') or '').strip()}",
                    f"From: {a.get('author') or '?'} | {a.get('url') or ''}"]
            if a.get('attachments'):
                out.append('Attachments: ' + ', '.join(a['attachments']))
            out += ['', (a.get('text') or '(no text)').strip(), '', '---', '']
        L.write_text(os.path.join(L.class_dir(code, term), 'announcements', 'announcements.md'), '\n'.join(out).rstrip() + '\n')
    return fresh


def save_syllabus_page(term, code, course, man):
    """The Canvas Syllabus page, saved raw. A changed page gets a new dated file; the old one is never edited."""
    text = (course.get('syllabus_text') or '').strip()
    if len(text) < 40:
        return None, False
    digest = hashlib.sha256(text.encode()).hexdigest()[:16]
    old = man['syllabus'].get(code)
    if old and old.get('hash') == digest and os.path.exists(os.path.join(L.ROOT, old.get('local', ''))):
        return old['local'], False
    root = L.class_dir(code, term)
    name = 'syllabus-canvas-page.md' if not old else f"syllabus-canvas-page-updated-{L.today_s()}.md"
    path = os.path.join(root, name)
    L.write_text(path, f"# {course.get('name', '')}: the Canvas Syllabus page, saved {L.today_s()}. Raw copy, never edited.\n\n{text}\n")
    man['syllabus'][code] = {'local': L.rel(path), 'hash': digest, 'saved': L.today_s()}
    return L.rel(path), bool(old)


def coursework_map(inv, cid):
    """Weighted groups and how much of each has dates. The 'graded work with no date' insight."""
    groups = [g for g in inv.get('groups') or [] if g.get('cid') == cid]
    rows = []
    for g in groups:
        items = [a for a in inv.get('assignments') or [] if a.get('cid') == cid and a.get('group') == g.get('name')
                 and a.get('published', True) and not a.get('omit')]
        dated = sum(1 for a in items if a.get('due_at'))
        rows.append({'group': g.get('name'), 'weight': g.get('weight'), 'dated': dated, 'undated': len(items) - dated,
                     'total': len(items)})
    return rows


def no_date_lines(rows):
    out = []
    for r in rows:
        w = r.get('weight')
        if not w:
            continue
        if r['total'] == 0:
            out.append(f"{r['group']} ({w:g}%): nothing posted yet, so none of it is on the tracker")
        elif r['undated']:
            out.append(f"{r['group']} ({w:g}%): {r['undated']} of {r['total']} have no due date")
    return out


def write_overview(term, code, course, inv, syllabus_local, file_syllabus):
    path = os.path.join(L.class_dir(code, term), 'overview.md')
    src = file_syllabus or syllabus_local          # a syllabus file is usually the full document; the page is often a blurb
    if os.path.exists(path):
        # a stub written when no syllabus existed is replaced once one turns up (the stub goes to _trash)
        if src and 'No syllabus was found' in open(path, encoding='utf-8').read():
            L.to_trash(path, 'overview-stub')
        else:
            return False
    rows = coursework_map(inv, course['id'])
    where = {}
    for f in inv.get('files') or []:
        if f.get('cid') == course['id']:
            for t in {s.get('type') for s in f.get('sources') or []}:
                where[t] = where.get(t, 0) + 1
    names = {'files': 'Files tab', 'module': 'Modules', 'page': 'Pages', 'assignment': 'assignment descriptions',
             'announcement': 'announcements', 'syllabus': 'the Syllabus page'}
    lines = [f"# {code}: {course.get('name', '')}",
             f"Source: {src or 'none found'} | Generated: {L.today_s()} by packs/student/tools/canvas-ingest.py",
             '',
             'This file is generated once from the syllabus. If the syllabus changes, regenerate it; never patch it by hand.',
             'Due dates are not kept here. They live only in the tracker.', '']
    if not src:
        lines += ['**No syllabus was found on Canvas for this class.** Drop the syllabus file into '
                  f"`school/{term}/_inbox/` and say \"read my syllabus\", and this file is regenerated from it.", '']
    lines += ['## Grade weights (Canvas assignment groups)']
    weighted = [r for r in rows if r.get('weight')]
    lines += [f"- {r['group']}: {r['weight']:g}%" for r in weighted] or ['- Canvas shows no weights for this class. Check the syllabus.']
    lines += ['', '## Graded work with no date']
    lines += [f"- {x}" for x in no_date_lines(rows)] or ['- Every weighted part of this class has dated work on the tracker.']
    lines += ['', '## Where this class keeps its files']
    lines += [f"- {names.get(k, k)}: {v}" for k, v in sorted(where.items(), key=lambda kv: -kv[1])] or ['- No files found yet.']
    lines += ['', '## Course arc, rules and policies',
              '(Claude fills this from the syllabus during the scan: topics in order, exam format and rules, the late',
              'policy, attendance, what is allowed on homework. Facts from the syllabus only.)',
              '', '## Lecture log', '(one line per lecture: date, topic, the file in lectures/)', '']
    L.write_text(path, '\n'.join(lines))
    return True


def write_links(term, code, links):
    if not links:
        return
    out = [f"# {code}: links the Canvas scan found (generated, rewritten each scan; open these from Canvas or here)", '']
    for x in sorted(links, key=lambda x: (x.get('kind', ''), x.get('label') or x.get('url'))):
        where = '; '.join(sorted({f"{s.get('type')}: {s.get('where', '')}" for s in x.get('sources') or []}))[:120]
        out.append(f"- [{x.get('kind')}] {x.get('label') or x.get('host')}: {x.get('url')} ({where})")
    L.write_text(os.path.join(L.class_dir(code, term), 'links.md'), '\n'.join(out) + '\n')


# ---------- the today piece (contract C5) ----------

def write_today(news):
    """Merge new school_news lines into dashboard/data/today/school.json. Keeps 14 days, newest first, max 50."""
    cur = L.load(L.TODAY_SCHOOL, {})
    old = cur.get('school_news') or []
    seen = {(n.get('class'), n.get('kind'), n.get('line')) for n in old}
    merged = old + [n for n in news if (n.get('class'), n.get('kind'), n.get('line')) not in seen]
    cut = (datetime.now(timezone.utc) - timedelta(days=14)).isoformat()
    keep = [n for n in merged if (L.parse_ts(n.get('at')) or datetime.now().astimezone()).astimezone(timezone.utc).isoformat() >= cut]
    keep.sort(key=lambda n: (L.parse_ts(n.get('at')) or datetime.now().astimezone()).astimezone(timezone.utc).isoformat(), reverse=True)
    for n in keep:
        n.setdefault('url', None)
    L.save(L.TODAY_SCHOOL, {'source': 'school', 'updated': L.now_local(), 'school_news': keep[:50]})


def tracker_news(rep, site):
    news, at = [], L.now_iso()
    for r in rep['moved']:
        try:
            nice = datetime.strptime(f"{r['due']} {r.get('due_time') or '00:00'}", '%Y-%m-%d %H:%M')
            nice = nice.strftime('%a %b %-d') + (nice.strftime(', %-I:%M %p') if r.get('due_time') else '')
        except ValueError:
            nice = r['due']
        news.append({'class': r['class'], 'kind': 'due-change', 'line': f"{r['title']} moved to {nice}",
                     'at': at, 'url': r.get('url')})
    for r in rep['status']:
        if r['now'] == 'graded':
            news.append({'class': r['class'], 'kind': 'grade', 'line': f"{r['title']} graded on {site}", 'at': at, 'url': r.get('url')})
        elif r['now'] == 'missing':
            news.append({'class': r['class'], 'kind': 'missing', 'line': f"{r['title']} is marked missing on {site}", 'at': at,
                         'url': r.get('url')})
    for r in rep['added']:
        if r['status'] == 'missing':
            news.append({'class': r['class'], 'kind': 'missing', 'line': f"{r['title']} is marked missing on {site}", 'at': at,
                         'url': r.get('url')})
    return news


# ---------- ingest ----------

def canvas_status(a, missing_ids):
    if a.get('id') in missing_ids or a.get('missing'):
        return 'missing'
    if a.get('state') == 'graded':
        return 'graded'
    if a.get('state') in ('submitted', 'pending_review') or a.get('submitted'):
        return 'submitted'
    return 'todo'


def tracker_rows(inv, codes):
    missing_ids = {m.get('id') for m in inv.get('missing') or []}
    rows = []
    for a in inv.get('assignments') or []:
        if not a.get('published', True) or not a.get('due_at') or a.get('excused'):
            continue
        d = L.parse_ts(a['due_at'])
        code = codes.get(str(a.get('cid')), a.get('short'))
        rows.append({'id': f"canvas-{a['id']}", 'class': code, 'title': re.sub(r'\s+', ' ', a.get('name') or '').strip(),
                     'type': T.kind_of(a.get('name') or '', a.get('group') or ''), 'due': d.strftime('%Y-%m-%d'),
                     'due_time': d.strftime('%H:%M'), 'status': canvas_status(a, missing_ids), 'url': a.get('url'),
                     'source': 'canvas'})
    return rows


def cmd_ingest(args):
    dry = '--dry-run' in args
    explicit = next((a for a in args if not a.startswith('--')), None)
    path = explicit or L.newest_download('canvas-scan')
    if not path:
        print(f"canvas-ingest: nothing to ingest (no canvas-scan-*.json in {L.DOWNLOADS})")
        return 0
    inv = L.load(path, None)
    if not isinstance(inv, dict) or inv.get('kind', 'canvas-scan') != 'canvas-scan':
        print(f"canvas-ingest: {path} is not a Canvas scan file")
        return 2
    term = L.current_term()
    if not os.path.exists(os.path.join(L.SCHOOL, 'context.md')):
        print('note: the student pack is not installed yet (no school/context.md). Run python3 packs/student/install.py too.')
    man = load_manifest(term)
    first_run = not man['files'] and not man['announcements']

    # class codes, in one pass over the whole list: an earlier scan's code for a course id always wins
    saved = {cid: c['code'] for cid, c in man['classes'].items()}
    for m in all_manifests():
        for cid, c in m['classes'].items():
            saved.setdefault(cid, c.get('code'))
    codes = L.assign_codes(inv.get('courses') or [], saved)
    for c in inv.get('courses') or []:
        cid = str(c['id'])
        if cid not in man['classes']:
            man['classes'][cid] = {'code': codes[cid], 'name': c.get('name'), 'course_code': c.get('course_code'),
                                   'first_seen': L.today_s()}
    result = {'new': {}, 'updated': [], 'unchanged': 0, 'skipped': [], 'errors': [], 'guessed': [], 'syllabus_new': []}
    tmp_dir = os.path.join(L.ROOT, '_trash', 'school', '.partial')
    if not dry:
        os.makedirs(tmp_dir, exist_ok=True)
        for code in codes.values():
            ensure_class(term, code)

    file_syllabus = {}
    for f in inv.get('files') or []:
        key = f.get('key') or f"c:{f.get('id')}"
        code = codes.get(str(f.get('cid')), f.get('short'))
        sub, guessed = bucket(f)
        old = man['files'].get(key)
        if old and old.get('updated_at') == f.get('updated_at') and os.path.exists(os.path.join(L.ROOT, old.get('local', ''))):
            result['unchanged'] += 1
            if sub == '' and is_syllabus(f):
                file_syllabus[code] = old['local']
            continue
        if f.get('locked'):
            man['skipped'][key] = {'class': code, 'name': f.get('name'), 'updated_at': f.get('updated_at'), 'why': 'locked on Canvas'}
            continue
        if (f.get('size') or 0) > SKIP_OVER:
            man['skipped'][key] = {'class': code, 'name': f.get('name'), 'updated_at': f.get('updated_at'),
                                   'why': f"over {SKIP_OVER // 2**20}MB, open it on Canvas"}
            result['skipped'].append(f"{code}: {f.get('name')} (too big, left on Canvas)")
            continue
        if dry:
            result['new'].setdefault(code, []).append(f"{f.get('name')} -> {sub or '.'}")
            continue
        tmp = os.path.join(tmp_dir, f"c{f.get('id')}.part")
        if f.get('fixture'):
            with open(tmp, 'w', encoding='utf-8') as fh:
                fh.write(f"Placeholder for the fixture file {f.get('name')} (no real file behind a fixture record).\n")
        elif f.get('download_url'):
            okd, why = fetch(f['download_url'], tmp)
            if not okd:
                result['errors'].append(f"{code}: {f.get('name')}: {why}. The next scan makes a fresh link.")
                continue
        else:
            result['errors'].append(f"{code}: {f.get('name')}: no link in this scan (run the scan again)")
            continue
        fname = L.clean_name(f.get('name'))
        if sub == '' and old and (is_syllabus(f) or re.search(r'schedule', fname, re.I)):
            stem, ext = os.path.splitext(fname)
            fname = f"{stem} updated-{(f.get('updated_at') or L.today_s())[:10]}{ext}"
        dest = place(tmp, L.class_dir(code, term), sub, fname, key, man)
        if guessed:
            result['guessed'].append(f"{code}: {L.rel(dest)}")
        if sub == '' and is_syllabus(f):
            file_syllabus[code] = L.rel(dest)
            result['syllabus_new'].append(f"{code}: {L.rel(dest)}")
        man['files'][key] = {'class': code, 'canvas_id': f.get('id'), 'name': f.get('name'), 'updated_at': f.get('updated_at'),
                             'size': f.get('size'), 'local': L.rel(dest), 'guessed_bucket': guessed, 'syllabus': is_syllabus(f),
                             'first_seen': (old or {}).get('first_seen') or L.today_s()}
        (result['updated'].append(f"{code}: {L.rel(dest)}") if old else result['new'].setdefault(code, []).append(os.path.basename(dest)))

    if dry:
        print(json.dumps({'term': term, 'classes': codes, 'would_file': result['new'],
                          'tracker_rows': len(tracker_rows(inv, codes))}, indent=1))
        return 0

    # links, announcements, syllabus page, overview
    links_by = {}
    for x in inv.get('externals') or []:
        code = codes.get(str(x.get('cid')), x.get('short'))
        links_by.setdefault(code, []).append(x)
        man['links'][x['key']] = {'class': code, 'kind': x.get('kind'), 'label': x.get('label'), 'host': x.get('host')}
    for code, links in links_by.items():
        write_links(term, code, links)
    news = write_announcements(term, inv, man, codes, first_run)
    overviews = []
    for c in inv.get('courses') or []:
        code = codes[str(c['id'])]
        syl, changed = save_syllabus_page(term, code, c, man)
        if changed:
            news.append({'class': code, 'kind': 'file', 'line': 'The Syllabus page changed (saved as a new dated copy)', 'at': L.now_iso(), 'url': c.get('url')})
        if write_overview(term, code, c, inv, syl, file_syllabus.get(code)):
            overviews.append(code)
    for code, names in result['new'].items():
        line = (f"Filed {len(names)} files from Canvas" if first_run else
                f"{len(names)} new file{'s' if len(names) > 1 else ''}: " + ', '.join(names[:3]) + (' ...' if len(names) > 3 else ''))
        news.append({'class': code, 'kind': 'file', 'line': line, 'at': L.now_iso(), 'url': None})

    # tracker (contract C4)
    t = T.load()
    t['_meta']['term'] = term
    T.add_classes(t, [{'code': codes[str(c['id'])], 'name': f"{c.get('name', '')}".strip()} for c in inv.get('courses') or []])
    rep = T.upsert(t, tracker_rows(inv, codes), 'canvas')
    T.save(t)
    news += tracker_news(rep, 'Canvas')
    write_today(news)

    nodate = {}
    for c in inv.get('courses') or []:
        lines = no_date_lines(coursework_map(inv, c['id']))
        if lines:
            nodate[codes[str(c['id'])]] = lines
    no_syllabus = [codes[str(c['id'])] for c in inv.get('courses') or []
                   if not man['syllabus'].get(codes[str(c['id'])]) and not file_syllabus.get(codes[str(c['id'])])
                   and not any(v.get('class') == codes[str(c['id'])] and v.get('syllabus') for v in man['files'].values())]
    man['last_result'] = {'at': L.now_local(), 'scan_at': inv.get('generated_at'), 'term_name': (inv.get('term') or {}).get('name'),
                          'classes': {codes[str(c['id'])]: c.get('name') for c in inv.get('courses') or []},
                          'new_files': result['new'], 'updated_files': result['updated'], 'unchanged': result['unchanged'],
                          'left_on_canvas': result['skipped'], 'errors': result['errors'] + [
                              f"{e.get('short')}: {e.get('what')} ({e.get('status')})" for e in inv.get('errors') or []],
                          'guessed_bucket': result['guessed'], 'no_syllabus': no_syllabus, 'graded_work_with_no_date': nodate,
                          'tracker': {'added': len(rep['added']), 'moved': len(rep['moved']), 'status': len(rep['status']),
                                      'kept_yours': len(rep['kept'])},
                          'new_announcements': len([n for n in news if n['kind'] == 'announcement']),
                          'links_to_open_by_hand': len(man['links']), 'other_courses_seen': inv.get('other_courses') or []}
    man['updated'] = L.now_local()
    L.save(manifest_path(term), man)
    moved_to = None
    if not explicit or '--trash' in args:
        moved_to = L.to_trash(path, 'scans')

    total_new = sum(len(v) for v in result['new'].values())
    print(f"canvas scan filed into school/{term}/: {len(codes)} classes ({', '.join(sorted(codes.values()))}), "
          f"{total_new} new files, {len(result['updated'])} updated, {result['unchanged']} unchanged, "
          f"{man['last_result']['new_announcements']} new announcements")
    print(f"tracker: {len(rep['added'])} added, {len(rep['moved'])} dates moved, {len(rep['status'])} status changes, "
          f"{len(rep['kept'])} of your own statuses kept")
    for line in T.describe(rep)[:40]:
        print(line)
    if overviews:
        print('overview.md written for: ' + ', '.join(overviews))
    if no_syllabus:
        print('no syllabus found for: ' + ', '.join(no_syllabus) + f" (drop it in school/{term}/_inbox/)")
    if nodate:
        print('graded work with no date (it counts toward the grade but is not on the tracker):')
        for code, lines in sorted(nodate.items()):
            for x in lines:
                print(f"  {code}: {x}")
    if result['guessed']:
        print(f"{len(result['guessed'])} files went to lectures/ because the scan could not tell where they belong:")
        for x in result['guessed'][:10]:
            print('  ? ' + x)
    for e in man['last_result']['errors'][:15]:
        print('  x ' + e)
    if moved_to:
        print(f"the scan file moved to {L.rel(moved_to)} (it held short-lived links)")
    return 0


def cmd_status(args):
    term = L.current_term()
    man = load_manifest(term)
    r = man.get('last_result')
    if not r:
        print(f"no Canvas scan filed yet for {term}. Run the school scan (say \"scan my school\" or /school).")
        return 0
    print(f"last Canvas scan: {r.get('scan_at')} (filed {r.get('at')}), term {r.get('term_name') or term}")
    print(f"classes: {', '.join(f'{k} ({v})' for k, v in sorted((r.get('classes') or {}).items()))}")
    print(f"files on disk: {len(man['files'])}, left on Canvas: {len(man['skipped'])}, links to open by hand: {len(man['links'])}")
    print(f"tracker last time: {r.get('tracker')}")
    if r.get('no_syllabus'):
        print('missing: no syllabus for ' + ', '.join(r['no_syllabus']))
    for code, lines in sorted((r.get('graded_work_with_no_date') or {}).items()):
        for x in lines:
            print(f"no date: {code}: {x}")
    for e in r.get('errors') or []:
        print('error: ' + e)
    if r.get('guessed_bucket'):
        print(f"{len(r['guessed_bucket'])} files were put in lectures/ by guess")
    return 0


# ---------- token-scan: the same scan through the Canvas API with a student access token ----------

class _Text(html.parser.HTMLParser):
    def __init__(self, origin):
        super().__init__()
        self.out, self.files, self.ext, self.origin, self._href = [], [], [], origin, None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in ('br', 'p', 'div', 'li', 'tr', 'h1', 'h2', 'h3', 'h4'):
            self.out.append('\n' + ('- ' if tag == 'li' else ''))
        raw = a.get('href') or a.get('src')
        if tag in ('a', 'iframe', 'img') and raw:
            u = urllib.parse.urlparse(urllib.parse.urljoin(self.origin + '/', raw))
            m = re.search(r'/files/(\d+)', u.path)
            if m and u.netloc == urllib.parse.urlparse(self.origin).netloc:
                self.files.append({'id': int(m.group(1)), 'label': a.get('title') or ''})
            elif u.scheme in ('http', 'https') and u.netloc != urllib.parse.urlparse(self.origin).netloc:
                self.ext.append({'url': f"{u.scheme}://{u.netloc}{u.path}", 'label': a.get('title') or ''})
            if tag == 'a':
                self._href = raw
        ep = a.get('data-api-endpoint') or ''
        m = re.search(r'/files/(\d+)$', ep)
        if m:
            self.files.append({'id': int(m.group(1)), 'label': ''})

    def handle_endtag(self, tag):
        if tag == 'a' and self._href and not self._href.startswith('#'):
            self.out.append(f" ({urllib.parse.urljoin(self.origin + '/', self._href)})")
        self._href = None

    def handle_data(self, data):
        self.out.append(data)


def html_scan(body, origin):
    p = _Text(origin)
    try:
        p.feed(body or '')
    except Exception:  # noqa: BLE001  (bad markup never stops a scan)
        pass
    text = re.sub(r'\n{3,}', '\n\n', re.sub(r'[ \t]+\n', '\n', ''.join(p.out).replace('\xa0', ' '))).strip()
    return text, p.files, p.ext


def token_scan(host, tok, only=None):
    host = host.rstrip('/')

    def get(path):
        url = path if path.startswith('http') else host + path
        req = urllib.request.Request(url, headers={'Authorization': 'Bearer ' + tok, 'Accept': 'application/json'})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                body = r.read().decode('utf-8', 'replace')
                body = body[9:] if body.startswith('while(1);') else body
                return r.status, r.headers.get('Link', ''), json.loads(body or 'null')
        except urllib.error.HTTPError as e:
            return e.code, '', None
        except Exception:  # noqa: BLE001
            return 0, '', None

    def every(path):
        out, url, n = [], path, 0
        while url and n < 40:
            n += 1
            st, link, data = get(url)
            if st != 200 or not isinstance(data, list):
                return {'error': st} if n == 1 else out
            out += data
            m = re.search(r'<([^>]+)>;\s*rel="next"', link)
            url = m.group(1) if m else None
        return out

    raw = every('/api/v1/courses?enrollment_state=active&include[]=term&include[]=syllabus_body&per_page=100')
    if not isinstance(raw, list):
        return None, f"Canvas said {raw.get('error')} to the token. Check the token and the --host address."
    usable = [c for c in raw if c.get('id') and c.get('name') and not c.get('access_restricted_by_date')]
    pool = [c for c in usable if any('student' in (e.get('type') or '').lower() for e in c.get('enrollments') or [])] or usable
    nowd = datetime.now(timezone.utc)
    chosen, how = L.choose_courses(pool, usable, only, nowd)
    term = next((c['term'] for c in chosen if c.get('term')), {})
    man_codes = {}
    for m in all_manifests():
        man_codes.update({k: v.get('code') for k, v in m['classes'].items()})
    codes = {int(k): v for k, v in L.assign_codes(chosen, man_codes).items()}
    known = {}
    for m in all_manifests():
        for k, v in m['files'].items():
            t = L.parse_ts(v.get('updated_at'))
            if k.startswith('c:') and t:
                known[int(k[2:])] = int(t.timestamp())
    out = {'kind': 'canvas-scan', 'version': 1, 'via': 'token', 'generated_at': nowd.strftime('%Y-%m-%dT%H:%M:%SZ'),
           'origin': host, 'term': {k: term.get(k) for k in ('id', 'name', 'start_at', 'end_at')},
           'how_courses_were_found': how,
           'other_courses': [{'id': c['id'], 'code': c.get('course_code') or '', 'name': c.get('name'),
                              'term': (c.get('term') or {}).get('name') or ''} for c in usable if c not in chosen],
           'courses': [], 'files': [], 'externals': [], 'announcements': [], 'assignments': [], 'groups': [], 'missing': [], 'errors': []}
    refs, exts = {}, {}

    def scan(body, cid, short, src):
        _, files, ext = html_scan(body, host)
        for f in files:
            refs.setdefault(f['id'], {'cid': cid, 'short': short, 'sources': []})['sources'].append(dict(src, label=f['label']))
        for e in ext:
            exts.setdefault(e['url'], {'cid': cid, 'short': short, 'url': e['url'], 'sources': []})['sources'].append(dict(src, label=e['label']))

    def add(fid, cid, short, src):
        if fid:
            refs.setdefault(fid, {'cid': cid, 'short': short, 'sources': []})['sources'].append(src)

    start = (term.get('start_at') or (nowd - timedelta(days=200)).isoformat())[:10]
    end = (nowd + timedelta(days=365)).isoformat()[:10]
    for c in chosen:
        cid, short = c['id'], codes[c['id']]
        text, _, _ = html_scan(c.get('syllabus_body'), host)
        out['courses'].append({'id': cid, 'short': short, 'course_code': c.get('course_code') or '', 'name': c.get('name') or '',
                               'syllabus_text': text, 'url': f"{host}/courses/{cid}"})
        groups = every(f"/api/v1/courses/{cid}/assignment_groups?include[]=assignments&include[]=submission&per_page=100")
        if isinstance(groups, list):
            for g in groups:
                out['groups'].append({'cid': cid, 'short': short, 'id': g.get('id'), 'name': g.get('name'), 'weight': g.get('group_weight')})
                for a in g.get('assignments') or []:
                    s = a.get('submission') or {}
                    out['assignments'].append({'cid': cid, 'short': short, 'id': a.get('id'), 'name': a.get('name'), 'group': g.get('name'),
                                               'group_weight': g.get('group_weight'), 'due_at': a.get('due_at'), 'lock_at': a.get('lock_at'),
                                               'types': a.get('submission_types') or [], 'published': a.get('published') is not False,
                                               'omit': bool(a.get('omit_from_final_grade')), 'url': a.get('html_url'),
                                               'state': s.get('workflow_state'), 'submitted': bool(s.get('submitted_at')),
                                               'missing': bool(s.get('missing')), 'late': bool(s.get('late')), 'excused': bool(s.get('excused'))})
                    scan(a.get('description'), cid, short, {'type': 'assignment', 'where': a.get('name')})
        else:
            out['errors'].append({'cid': cid, 'short': short, 'what': 'assignment_groups', 'status': groups.get('error')})
        files = every(f"/api/v1/courses/{cid}/files?per_page=100")
        if isinstance(files, list):
            folders = every(f"/api/v1/courses/{cid}/folders?per_page=100")
            fname = {f['id']: f.get('full_name') for f in folders} if isinstance(folders, list) else {}
            for f in files:
                add(f.get('id'), cid, short, {'type': 'files', 'where': fname.get(f.get('folder_id'), '')})
        mods = every(f"/api/v1/courses/{cid}/modules?include[]=items&per_page=100")
        if isinstance(mods, list):
            for m in mods:
                items = m.get('items')
                if items is None:
                    r = every(f"/api/v1/courses/{cid}/modules/{m['id']}/items?per_page=100")
                    items = r if isinstance(r, list) else []
                for i in items:
                    src = {'type': 'module', 'where': m.get('name'), 'label': i.get('title')}
                    if i.get('type') == 'File':
                        add(i.get('content_id'), cid, short, src)
                    elif i.get('type') == 'ExternalUrl' and i.get('external_url'):
                        exts.setdefault(i['external_url'], {'cid': cid, 'short': short, 'url': i['external_url'], 'sources': []})['sources'].append(src)
                    elif i.get('type') == 'Page' and i.get('page_url'):
                        st, _, p = get(f"/api/v1/courses/{cid}/pages/{urllib.parse.quote(i['page_url'])}")
                        if p:
                            scan(p.get('body'), cid, short, {'type': 'page', 'where': f"{m.get('name')} / {i.get('title')}"})
        pages = every(f"/api/v1/courses/{cid}/pages?per_page=100")
        if isinstance(pages, list):
            for p in pages:
                st, _, d = get(f"/api/v1/courses/{cid}/pages/{urllib.parse.quote(p.get('url') or '')}")
                if d:
                    scan(d.get('body'), cid, short, {'type': 'page', 'where': p.get('title')})
        scan(c.get('syllabus_body'), cid, short, {'type': 'syllabus', 'where': 'Syllabus page'})
        ann = every(f"/api/v1/announcements?context_codes[]=course_{cid}&start_date={start}&end_date={end}&per_page=100")
        if isinstance(ann, list):
            for a in ann:
                text, _, _ = html_scan(a.get('message'), host)
                out['announcements'].append({'cid': cid, 'short': short, 'id': a.get('id'), 'title': a.get('title'),
                                             'posted_at': a.get('posted_at') or a.get('created_at'),
                                             'author': (a.get('author') or {}).get('display_name') or a.get('user_name') or '',
                                             'url': a.get('html_url'), 'text': text,
                                             'attachments': [x.get('display_name') for x in a.get('attachments') or []]})
                scan(a.get('message'), cid, short, {'type': 'announcement', 'where': a.get('title')})
                for x in a.get('attachments') or []:
                    add(x.get('id'), cid, short, {'type': 'announcement', 'where': a.get('title'), 'label': x.get('display_name')})
    for fid, ref in refs.items():
        st, _, f = get(f"/api/v1/courses/{ref['cid']}/files/{fid}")
        if st != 200:
            st, _, f = get(f"/api/v1/files/{fid}")
        if st != 200 or not f or not f.get('id'):
            out['errors'].append({'cid': ref['cid'], 'short': ref['short'], 'what': 'file', 'id': fid, 'status': st})
            continue
        rec = {'key': f"c:{fid}", 'cid': ref['cid'], 'short': ref['short'], 'id': fid, 'name': f.get('display_name'),
               'filename': f.get('filename'), 'size': f.get('size'), 'updated_at': f.get('updated_at'), 'ctype': f.get('content-type'),
               'locked': bool(f.get('locked_for_user')), 'sources': ref['sources'], 'download_url': None}
        t = L.parse_ts(rec['updated_at'])
        if not rec['locked'] and (rec['size'] or 0) <= SKIP_OVER and known.get(fid) != (int(t.timestamp()) if t else None):
            st, _, pu = get(f"/api/v1/files/{fid}/public_url")
            rec['download_url'] = (pu or {}).get('public_url') or f.get('url') or None
        out['files'].append(rec)
    for url, e in exts.items():
        u = urllib.parse.urlparse(url)
        kind = ('dropbox' if u.netloc.endswith('dropbox.com') else 'box' if u.netloc.endswith('box.com') else
                'google' if 'google.com' in u.netloc else 'video' if re.search(r'youtube|youtu\.be|vimeo', u.netloc) else 'web')
        out['externals'].append({'key': f"x:{u.netloc}{u.path}", 'cid': e['cid'], 'short': e['short'], 'kind': kind, 'host': u.netloc,
                                 'label': next((s.get('label') for s in e['sources'] if s.get('label')), ''),
                                 'url': f"{u.scheme}://{u.netloc}{u.path}", 'sources': e['sources']})
    miss = every('/api/v1/users/self/missing_submissions?include[]=course&filter[]=submittable&per_page=100')
    if isinstance(miss, list):
        out['missing'] = [{'cid': a.get('course_id'), 'short': codes.get(a.get('course_id'), ''), 'id': a.get('id'),
                           'name': a.get('name'), 'due_at': a.get('due_at'), 'url': a.get('html_url')} for a in miss]
    return out, None


def cmd_token_scan(args):
    if '--host' not in args:
        print('usage: canvas-ingest.py token-scan --host https://canvas.school.edu [--courses 123,456]')
        return 2
    host = args[args.index('--host') + 1]
    tok = L.read_secret('CANVAS_TOKEN')
    if not tok:
        print('No CANVAS_TOKEN= line in brain/credentials.md. In Canvas: Account > Settings > New Access Token. '
              'Many schools turn this off for students; if the button is missing, use the Chrome scan or the calendar feed.')
        return 2
    only = [int(x) for x in re.findall(r'\d+', args[args.index('--courses') + 1])] if '--courses' in args else None
    inv, err = token_scan(host, tok, only)
    if err:
        print(err)
        return 1
    stamp = inv['generated_at'].replace('-', '').replace(':', '')
    os.makedirs(L.DOWNLOADS, exist_ok=True)
    path = os.path.join(L.DOWNLOADS, f"canvas-scan-{stamp}.json")
    L.save(path, inv)
    print(f"token scan: {len(inv['courses'])} courses, {len(inv['files'])} files, {len(inv['assignments'])} assignments")
    return cmd_ingest([path, '--trash'])


# ---------- rename-class: the student's own short name for a class ----------

def _swap_prefix(path, old_dir, new_dir):
    return new_dir + path[len(old_dir):] if path and (path == old_dir or path.startswith(old_dir + '/')) else path


def cmd_rename_class(args):
    """rename-class <old> <new> [--term fa26]: one code everywhere. Renames the folder (never deletes), and
    rewrites the code in the manifest, the tracker (classes and rows), today/school.json and schedule.json."""
    pos = [a for a in args if not a.startswith('--')]
    if '--term' in args:
        pos = [a for a in pos if a != args[args.index('--term') + 1]]
    if len(pos) != 2:
        print('usage: canvas-ingest.py rename-class <old code> <new code> [--term fa26]')
        return 2
    old, new = pos[0].upper(), pos[1].upper()
    if not re.fullmatch(r'[A-Z][A-Z0-9-]{0,11}', new):
        print('the new code must start with a letter and use only letters, digits and "-" (at most 12 characters)')
        return 2
    term = args[args.index('--term') + 1] if '--term' in args else L.current_term()
    man = load_manifest(term)
    t = T.load()
    known = {c['code'] for c in man['classes'].values()} | {c['code'] for c in t['classes']}
    gs = ((man.get('gradescope') or {}).get('courses') or {})
    known |= {v.get('code') for v in gs.values()}
    if old not in known:
        print(f"no class with the code {old} in {term}")
        return 1
    if new in known or os.path.exists(L.class_dir(new, term)):
        print(f"{new} is already used in {term}. Pick another code; nothing was changed.")
        return 1
    old_dir, new_dir = L.class_dir(old, term), L.class_dir(new, term)
    if os.path.isdir(old_dir):
        os.rename(old_dir, new_dir)
    o_rel, n_rel = L.rel(old_dir), L.rel(new_dir)
    for c in man['classes'].values():
        if c.get('code') == old:
            c['code'] = new
    for v in gs.values():
        if v.get('code') == old:
            v['code'] = new
    for bucket_name in ('files', 'skipped', 'links', 'announcements'):
        for v in man[bucket_name].values():
            if v.get('class') == old:
                v['class'] = new
            if v.get('local'):
                v['local'] = _swap_prefix(v['local'], o_rel, n_rel)
    if old in man['syllabus']:
        man['syllabus'][new] = man['syllabus'].pop(old)
        man['syllabus'][new]['local'] = _swap_prefix(man['syllabus'][new].get('local'), o_rel, n_rel)
    man.setdefault('renames', []).append({'from': old, 'to': new, 'at': L.now_local()})
    L.save(manifest_path(term), man)
    n_rows = 0
    for c in t['classes']:
        if c['code'] == old:
            c['code'] = new
    for i in t['items']:
        if i.get('class') == old:
            i['class'] = new
            n_rows += 1
    T.save(t)
    today = L.load(L.TODAY_SCHOOL, None)
    if today:
        for n in today.get('school_news') or []:
            if n.get('class') == old:
                n['class'] = new
        L.save(L.TODAY_SCHOOL, today)
    sched_path = os.path.join(L.term_dir(term), 'schedule.json')
    sched = L.load(sched_path, None)
    if sched:
        for c in sched.get('classes') or []:
            if c.get('class') == old:
                c['class'] = new
        L.save(sched_path, sched)
    ov = os.path.join(new_dir, 'overview.md')
    if os.path.exists(ov):
        text = open(ov, encoding='utf-8').read()
        if text.startswith(f"# {old}:"):
            L.write_text(ov, f"# {new}:" + text[len(old) + 3:])
    print(f"renamed {old} to {new} in {term}: folder {n_rel}/, {n_rows} tracker rows, the manifest and today's news. "
          "The next scan keeps the new code.")
    return 0


def main():
    cmd, args = (sys.argv[1], sys.argv[2:]) if len(sys.argv) > 1 else ('', [])
    fn = {'js': cmd_js, 'ingest': cmd_ingest, 'status': cmd_status, 'token-scan': cmd_token_scan,
          'rename-class': cmd_rename_class}.get(cmd)
    if not fn:
        print(__doc__)
        return 2
    return fn(args) or 0


if __name__ == '__main__':
    sys.exit(main())
