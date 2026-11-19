#!/usr/bin/env python3
"""packs/student/install.py: install the student pack (contract C3). Safe to run again: it only adds.

  python3 packs/student/install.py [--term fa26]   create school/ from the templates and register it
  python3 packs/student/install.py --check         what is installed and what is missing
  python3 packs/student/install.py --remove        unregister the pack; moves and deletes nothing (your files stay)

What it creates at the repo root:
  school/context.md             the start-here file, with the Folders list the folder law enforces
  school/<term>/_inbox/         the current term (fa26, sp27 ...; computed from today unless --term is given)
  school/workflows/README.md    where your own study methods get saved
  school/archive/               past terms
It registers the `school` root with brain/tools/tree-check.py (contract C2) and records the pack in
brain/routines/config.json under packs.student (merged, never overwriting other keys).
Class folders are made later, by the school scan.
"""
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'tools'))
import studentlib as L  # noqa: E402

TREE_CHECK = os.path.join(L.ROOT, 'brain', 'tools', 'tree-check.py')
TREE_JSON = os.path.join(L.ROOT, 'brain', 'tree.json')
INBOX_README = ('# _inbox/: drop school files here\n\nPut a syllabus, a course schedule or any class handout the school sites do not '
                'show in this folder, then say "read my syllabus" (or run /school). Claude reads each file, files it under its class, '
                'writes the class overview and puts every dated item on the tracker. A file it has filed moves out of here.\n')
ARCHIVE_README = ('# archive/: past terms\n\nAt the end of a term its whole folder (for example fa26/) moves here, as is. '
                  'Nothing is deleted.\n')


def copy_if_missing(src, dest):
    if os.path.exists(dest):
        return False
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    shutil.copyfile(src, dest)
    return True


def root_registered():
    return 'school' in (L.load(TREE_JSON, {}).get('roots') or [])


def register_root():
    if root_registered():
        return 'already registered'
    if not os.path.exists(TREE_CHECK):
        return 'pending: brain/tools/tree-check.py is not there yet; run this installer again once it is'
    r = subprocess.run([sys.executable, TREE_CHECK, 'add-root', 'school'], capture_output=True, text=True, cwd=L.ROOT)
    if r.returncode != 0:
        return 'failed: ' + (r.stdout + r.stderr).strip()[:200]
    return 'registered'


def install(term):
    made = []
    for path, readme in ((os.path.join(L.SCHOOL, term, '_inbox'), INBOX_README), (os.path.join(L.SCHOOL, 'archive'), ARCHIVE_README),
                         (os.path.join(L.SCHOOL, 'workflows'), None)):
        if not os.path.isdir(path):
            os.makedirs(path)
            made.append(L.rel(path) + '/')
        if readme and not os.path.exists(os.path.join(path, 'README.md')):
            L.write_text(os.path.join(path, 'README.md'), readme)
    if copy_if_missing(os.path.join(HERE, 'templates', 'context.md'), os.path.join(L.SCHOOL, 'context.md')):
        made.append('school/context.md')
    if copy_if_missing(os.path.join(HERE, 'templates', 'workflows', 'README.md'), os.path.join(L.SCHOOL, 'workflows', 'README.md')):
        made.append('school/workflows/README.md')
    tree = register_root()
    settings = L.pack_settings()
    entry = {'term': term, 'tree_root': tree if tree != 'already registered' else 'registered'}
    if not settings.get('installed'):
        entry['installed'] = L.today_s()
    entry.setdefault('sites', settings.get('sites') or [])
    L.merge_config(entry)
    print(f"student pack installed for term {term}.")
    print('created: ' + (', '.join(made) if made else 'nothing new (it was already there)'))
    print(f"school root with the folder law: {tree}")
    print('next: /school runs the first scan of your school sites.')
    return 0


def check():
    s = L.pack_settings()
    term = s.get('term') or L.term_code()
    rows = [
        ('pack recorded in brain/routines/config.json', bool(s.get('installed'))),
        ('school/context.md', os.path.exists(os.path.join(L.SCHOOL, 'context.md'))),
        (f"school/{term}/ (this term)", os.path.isdir(os.path.join(L.SCHOOL, term))),
        ('school/workflows/', os.path.isdir(os.path.join(L.SCHOOL, 'workflows'))),
        ('school/archive/', os.path.isdir(os.path.join(L.SCHOOL, 'archive'))),
        ('school root registered with the folder law', root_registered()),
        ('tracker (dashboard/data/tracker.json)', os.path.exists(L.TRACKER)),
        (f"a Canvas scan filed (school/{term}/scan-manifest.json)", os.path.exists(os.path.join(L.SCHOOL, term, 'scan-manifest.json'))),
        (f"class times (school/{term}/schedule.json, for lecture matching)", os.path.exists(os.path.join(L.SCHOOL, term, 'schedule.json'))),
        ('run log tool (brain/tools/runlog.py)', os.path.exists(os.path.join(L.ROOT, 'brain', 'tools', 'runlog.py'))),
    ]
    for label, okay in rows:
        print(f"{'ok     ' if okay else 'missing'}  {label}")
    classes = []
    if os.path.isdir(os.path.join(L.SCHOOL, term)):
        classes = sorted(d for d in os.listdir(os.path.join(L.SCHOOL, term))
                         if os.path.isdir(os.path.join(L.SCHOOL, term, d)) and not d.startswith('_'))
    print(f"term {term}, classes: {', '.join(classes) if classes else 'none yet (run /school)'}")
    print(f"sites set up: {', '.join(s.get('sites') or []) or 'none yet'}")
    print('needs: Claude in Chrome for the scan (the ladder in /school works without it), a Mac for Voice Memos transcripts')
    return 0 if all(okay for label, okay in rows[:6]) else 1


def remove():
    L.merge_config(remove=True)
    note = ''
    if root_registered():
        r = subprocess.run([sys.executable, TREE_CHECK, 'remove-root', 'school'], capture_output=True, text=True, cwd=L.ROOT) \
            if os.path.exists(TREE_CHECK) else None
        note = ('school root unregistered' if r and r.returncode == 0 else
                'the folder law still lists the school root (harmless: it only checks folders). To drop it: python3 brain/tools/tree-check.py remove-root school')
    print('student pack removed from brain/routines/config.json. Nothing was moved or deleted: school/ and the tracker stay.')
    if note:
        print(note)
    return 0


def main(argv):
    if '--check' in argv:
        return check()
    if '--remove' in argv:
        return remove()
    term = argv[argv.index('--term') + 1] if '--term' in argv else (L.pack_settings().get('term') or L.term_code())
    if not L.valid_term(term):
        print(f"term must look like fa26 or sp27, not {term!r}")
        return 2
    return install(term)


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
