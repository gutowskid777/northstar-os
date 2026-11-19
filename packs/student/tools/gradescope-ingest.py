#!/usr/bin/env python3
"""packs/student/tools/gradescope-ingest.py: the laptop half of the Gradescope scan.

Some classes collect work on Gradescope, not Canvas, so a "No Submission" there is invisible to a
Canvas-only scan. The browser half (gradescope-scan.js) saves gradescope-scan-<stamp>.json in
Downloads: every assignment of this term's courses with its status and its released, due and late-due
times. Statuses and dates only: no scores ever reach this file or the tracker.

  python3 packs/student/tools/gradescope-ingest.py js                print the browser script, ready to paste
  python3 packs/student/tools/gradescope-ingest.py ingest [FILE] [--trash]
        match each Gradescope course to a tracker class, upsert its dated assignments into the tracker,
        add news to dashboard/data/today/school.json, move the download into _trash/school/
  python3 packs/student/tools/gradescope-ingest.py status            what the last Gradescope scan found

Status rules: a score on the page = graded, "Submitted" = submitted, "No Submission" after the late
window (or the due time when there is no late window) closed = missing, otherwise todo.
A row the user touched keeps their status; only its date moves.
"""
import importlib.util
import os
import re
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import studentlib as L  # noqa: E402
import tracker as T  # noqa: E402

JS = os.path.join(L.HERE, 'gradescope-scan.js')
_spec = importlib.util.spec_from_file_location('canvas_ingest', os.path.join(L.HERE, 'canvas-ingest.py'))
CI = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(CI)


def when(stamp):
    """Gradescope's '2026-10-27 23:59:00 -0400' (or ISO) -> aware datetime in local time, or None."""
    if not stamp:
        return None
    for fmt in ('%Y-%m-%d %H:%M:%S %z', '%Y-%m-%dT%H:%M:%S%z'):
        try:
            return datetime.strptime(stamp, fmt).astimezone()
        except ValueError:
            pass
    return L.parse_ts(stamp)


def status_of(item, now):
    s = (item.get('status') or '').lower()
    if s == 'graded':
        return 'graded'
    if s == 'submitted':
        return 'submitted'
    if s == 'no submission':
        end = when(item.get('late_due')) or when(item.get('due'))
        return 'missing' if end and end < now else 'todo'
    return 'todo'


def cmd_js(args):
    with open(JS, encoding='utf-8') as f:
        print(f.read())
    return 0


def cmd_ingest(args):
    explicit = next((a for a in args if not a.startswith('--')), None)
    path = explicit or L.newest_download('gradescope-scan')
    if not path:
        print(f"gradescope-ingest: nothing to ingest (no gradescope-scan-*.json in {L.DOWNLOADS})")
        return 0
    inv = L.load(path, None)
    if not isinstance(inv, dict) or inv.get('kind') != 'gradescope-scan':
        print(f"gradescope-ingest: {path} is not a Gradescope scan file")
        return 2
    term = L.current_term()
    man_path = CI.manifest_path(term)
    man = CI.load_manifest(term)
    gmap = man.setdefault('gradescope', {}).setdefault('courses', {})
    t = T.load()
    now = datetime.now(timezone.utc)
    rows, new_classes = [], []
    for c in inv.get('courses') or []:
        cid = str(c.get('id'))
        code = (gmap.get(cid) or {}).get('code') or L.match_class(f"{c.get('shortname', '')}", t['classes']) \
            or L.match_class(c.get('name', ''), t['classes'])
        if not code:
            code = L.short_code(c.get('shortname'), c.get('name'), {x['code'] for x in t['classes']} | {x['code'] for x in new_classes})
            new_classes.append({'code': code, 'name': f"{c.get('shortname', '')} {c.get('name', '')}".strip()})
        gmap[cid] = {'code': code, 'shortname': c.get('shortname'), 'name': c.get('name')}
        for i in c.get('items') or []:
            due = when(i.get('due'))
            if not i.get('name') or not due:
                continue
            rows.append({'id': f"gs-{i['id']}" if i.get('id') else None, 'class': code, 'title': re.sub(r'\s+', ' ', i['name']).strip(),
                         'type': T.kind_of(i['name']), 'due': due.strftime('%Y-%m-%d'), 'due_time': due.strftime('%H:%M'),
                         'status': status_of(i, now), 'source': 'gradescope',
                         'url': (inv.get('origin') or 'https://www.gradescope.com') + i['url'] if i.get('url') else None})
    T.add_classes(t, new_classes)
    rep = T.upsert(t, rows, 'gradescope')
    T.save(t)
    news = CI.tracker_news(rep, 'Gradescope')
    CI.write_today(news)
    man['gradescope']['last_result'] = {'at': L.now_local(), 'scan_at': inv.get('generated_at'), 'term': inv.get('term'),
                                        'courses': {v['code']: v.get('shortname') for v in gmap.values()},
                                        'rows': len(rows), 'added': len(rep['added']), 'moved': len(rep['moved']),
                                        'status': len(rep['status']), 'kept_yours': len(rep['kept']),
                                        'missing': [f"{r['class']} {r['title']}" for r in rows if r['status'] == 'missing'],
                                        'errors': inv.get('errors') or []}
    L.save(man_path, man)
    moved = L.to_trash(path, 'scans') if (not explicit or '--trash' in args) else None
    print(f"gradescope scan ({inv.get('term') or 'term ?'}): {len(inv.get('courses') or [])} courses, {len(rows)} dated assignments")
    print(f"tracker: {len(rep['added'])} added, {len(rep['moved'])} dates moved, {len(rep['status'])} status changes, "
          f"{len(rep['kept'])} of your own statuses kept")
    for line in T.describe(rep)[:40]:
        print(line)
    for m in man['gradescope']['last_result']['missing']:
        print(f"  ! no submission on your account, window closed: {m} (if a teammate submitted for you, check that you were added to the group)")
    if moved:
        print(f"the scan file moved to {L.rel(moved)}")
    return 0


def cmd_status(args):
    man = CI.load_manifest(L.current_term())
    r = (man.get('gradescope') or {}).get('last_result')
    if not r:
        print('no Gradescope scan filed yet this term')
        return 0
    print(f"last Gradescope scan: {r.get('scan_at')} ({r.get('term')}), courses: {r.get('courses')}")
    print(f"{r.get('rows')} dated assignments; last time {r.get('added')} added, {r.get('moved')} moved, {r.get('status')} status changes")
    for m in r.get('missing') or []:
        print('missing: ' + m)
    return 0


def main():
    cmd, args = (sys.argv[1], sys.argv[2:]) if len(sys.argv) > 1 else ('', [])
    fn = {'js': cmd_js, 'ingest': cmd_ingest, 'status': cmd_status}.get(cmd)
    if not fn:
        print(__doc__)
        return 2
    return fn(args) or 0


if __name__ == '__main__':
    sys.exit(main())
