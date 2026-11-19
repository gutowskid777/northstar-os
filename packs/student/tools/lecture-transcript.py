#!/usr/bin/env python3
"""packs/student/tools/lecture-transcript.py: file a lecture transcript from a Voice Memos recording (macOS only).

Voice Memos keeps no text file. When a Mac transcribes a recording, the transcript is stored inside the
recording itself, as a block of JSON after a 'tsrp' marker. This pulls it out. The whole method, for someone
who has never done it, is in packs/student/routines/lectures.md.

  python3 packs/student/tools/lecture-transcript.py list [--days 14]
        recent recordings: date, time, length, whether a transcript is inside, and the class it matches
  python3 packs/student/tools/lecture-transcript.py pull <recording>
        print the transcript (<recording> is a file name from `list`, or a full path)
  python3 packs/student/tools/lecture-transcript.py file <recording> <class|auto> <topic>
        save school/<term>/<class>/lectures/YYYY-MM-DD-<topic>-raw-transcript.txt ("auto" = match by schedule)

Matching a recording to a class uses school/<term>/schedule.json, written once from the class times the user
gives: {"classes": [{"class": "BIO", "days": ["Mon", "Wed", "Fri"], "start": "10:10", "end": "11:00"}]}.
A recording that starts between 15 minutes before a class and the class's end time belongs to it.
NORTHSTAR_VOICEMEMOS_DIR overrides where recordings are read from (the tests use it).
"""
import json
import os
import re
import struct
import sys
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import studentlib as L  # noqa: E402

PLACES = ('Library/Group Containers/group.com.apple.VoiceMemos.shared/Recordings',
          'Library/Application Support/com.apple.voicememos/Recordings')
DAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']


def recordings_dir():
    if os.environ.get('NORTHSTAR_VOICEMEMOS_DIR'):
        return os.environ['NORTHSTAR_VOICEMEMOS_DIR']
    home = os.path.expanduser('~')
    for p in PLACES:
        full = os.path.join(home, p)
        if os.path.isdir(full):
            return full
    return None


def mac_only():
    if sys.platform != 'darwin' and not os.environ.get('NORTHSTAR_VOICEMEMOS_DIR'):
        print('Voice Memos transcripts are a Mac feature, and this is not a Mac. Instead: put a transcript or text file '
              'for each lecture in school/<term>/<class>/lectures/ and say "write notes for my lecture". '
              'See packs/student/routines/lectures.md, section "Not on a Mac".')
        return False
    return True


def started_at(path):
    """Voice Memos names recordings 'YYYYMMDD HHMMSS-ID.m4a'. Fall back to the file's own time."""
    m = re.match(r'(\d{8}) (\d{6})', os.path.basename(path))
    if m:
        try:
            return datetime.strptime(m.group(1) + m.group(2), '%Y%m%d%H%M%S')
        except ValueError:
            pass
    return datetime.fromtimestamp(os.path.getmtime(path))


def length_s(data):
    """Duration from the MP4 'mvhd' box, in seconds, or None."""
    i = data.find(b'mvhd')
    if i < 0 or len(data) < i + 32:
        return None
    version = data[i + 4]
    try:
        if version == 1:
            scale, dur = struct.unpack('>IQ', data[i + 24:i + 36])
        else:
            scale, dur = struct.unpack('>II', data[i + 16:i + 24])
    except struct.error:
        return None
    return dur / scale if scale else None


def transcript(data):
    i = data.find(b'tsrp')
    if i < 0:
        return None
    j = data.find(b'{', i)
    if j < 0:
        return None
    try:
        obj, _ = json.JSONDecoder().raw_decode(data[j:].decode('utf-8', 'ignore'))
    except ValueError:
        return None
    runs = (obj.get('attributedString') or {}).get('runs') if isinstance(obj.get('attributedString'), dict) else obj.get('runs')
    if runs is None and isinstance(obj.get('attributedString'), list):
        runs = obj['attributedString']
    return ''.join(r for r in runs or [] if isinstance(r, str)) or None


def schedule():
    return L.load(os.path.join(L.term_dir(), 'schedule.json'), {}).get('classes') or []


def match(start):
    for c in schedule():
        if DAYS[start.weekday()] not in (c.get('days') or []):
            continue
        try:
            s = datetime.combine(start.date(), datetime.strptime(c['start'], '%H:%M').time())
            e = datetime.combine(start.date(), datetime.strptime(c['end'], '%H:%M').time())
        except (KeyError, ValueError):
            continue
        if s - timedelta(minutes=15) <= start <= e:
            return c.get('class')
    return None


def find(name):
    if os.path.isfile(name):
        return name
    d = recordings_dir()
    if d:
        p = os.path.join(d, name)
        if os.path.isfile(p):
            return p
        hits = [f for f in os.listdir(d) if f.startswith(name)]
        if len(hits) == 1:
            return os.path.join(d, hits[0])
    return None


def cmd_list(args):
    days = int(args[args.index('--days') + 1]) if '--days' in args else 14
    d = recordings_dir()
    if not d:
        print('No Voice Memos recordings folder found. Open Voice Memos once, and turn on iCloud for it on the phone '
              'and the Mac (Settings > your name > iCloud > Voice Memos).')
        return 1
    try:
        names = [n for n in os.listdir(d) if n.lower().endswith(('.m4a', '.qta'))]
    except PermissionError:
        print('macOS blocked reading the Voice Memos folder. Give the app you run this in (Terminal, or the Claude app) '
              'Full Disk Access: System Settings > Privacy & Security > Full Disk Access. Then try again.')
        return 1
    cut = datetime.now() - timedelta(days=days)
    rows = []
    for n in names:
        p = os.path.join(d, n)
        st = started_at(p)
        if st < cut:
            continue
        data = open(p, 'rb').read()
        ln = length_s(data)
        rows.append((st, n, ln, transcript(data) is not None, match(st)))
    if not rows:
        print(f"no recordings in the last {days} days")
    for st, n, ln, has, cls in sorted(rows, reverse=True):
        mins = f"{ln / 60:.0f} min" if ln else '? min'
        print(f"{st:%Y-%m-%d %a %H:%M}  {mins:>7}  {'transcript' if has else 'no transcript yet':17}  {cls or '-':6}  {n}")
    return 0


def cmd_pull(args):
    if not args:
        print('usage: lecture-transcript.py pull <recording>')
        return 2
    p = find(args[0])
    if not p:
        print(f"no recording called {args[0]}")
        return 1
    text = transcript(open(p, 'rb').read())
    if not text:
        print('No transcript inside this recording yet. Open it in Voice Memos on the Mac and press the transcript '
              'button (the speech bubble) once; the Mac transcribes it by itself.')
        return 1
    print(text)
    return 0


def cmd_file(args):
    if len(args) < 3:
        print('usage: lecture-transcript.py file <recording> <class|auto> <topic>')
        return 2
    p = find(args[0])
    if not p:
        print(f"no recording called {args[0]}")
        return 1
    text = transcript(open(p, 'rb').read())
    if not text:
        print('No transcript inside this recording yet (open it in Voice Memos and press the transcript button once).')
        return 1
    st = started_at(p)
    cls = match(st) if args[1] == 'auto' else args[1]
    if not cls:
        print(f"could not match {st:%a %H:%M} to a class in school/{L.current_term()}/schedule.json. Name the class instead of auto.")
        return 1
    folder = os.path.join(L.class_dir(cls), 'lectures')
    out = os.path.join(folder, f"{st:%Y-%m-%d}-{L.slug(' '.join(args[2:]))}-raw-transcript.txt")
    if os.path.exists(out):
        print(f"already filed: {L.rel(out)}")
        return 0
    ln = length_s(open(p, 'rb').read())
    head = (f"# Raw lecture transcript. Class: {cls.upper()}. Recorded {st:%Y-%m-%d %a %H:%M}"
            f"{f', {ln / 60:.0f} min' if ln else ''}. Source: Voice Memos ({os.path.basename(p)}).\n"
            "# Machine transcript, never edited. Notes live beside it in the -notes.md file.\n\n")
    L.write_text(out, head + text.strip() + '\n')
    print(f"filed {L.rel(out)} ({len(text)} characters). Next: write the -notes.md beside it.")
    return 0


def main():
    cmd, args = (sys.argv[1], sys.argv[2:]) if len(sys.argv) > 1 else ('', [])
    fn = {'list': cmd_list, 'pull': cmd_pull, 'file': cmd_file}.get(cmd)
    if not fn:
        print(__doc__)
        return 2
    if not mac_only():
        return 1
    return fn(args) or 0


if __name__ == '__main__':
    sys.exit(main())
