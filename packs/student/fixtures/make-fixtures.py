#!/usr/bin/env python3
"""packs/student/fixtures/make-fixtures.py: writes the synthetic test data for the student pack.

Everything here is made up: a fictional student at a fictional school (canvas.example.edu) with three
classes, BIO 1010, BIO 2200 (two courses that share a subject, so their codes are BIO1010 and BIO2200) and
HIST 1500 (a unique subject, so its code is HIST). File records carry
"fixture": true, so ingest writes small placeholder files instead of downloading anything.

  python3 packs/student/fixtures/make-fixtures.py [OUT_DIR]     default: this folder
Writes canvas-scan-1.json (first scan), canvas-scan-2.json (the next day: a moved date, a newly graded
item, a new and a changed file, a late syllabus, a new announcement, one assignment gone from Canvas), gradescope-scan.json,
calendar.ics, and voice-memo/20261118 101500-FIXTURE1.m4a (a fake recording with a transcript inside).
"""
import copy
import json
import os
import struct
import sys
from datetime import datetime, timedelta, timezone

OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__))
O = 'https://canvas.example.edu'
# The first scan only reports announcements posted in the last 3 days, so the fresh one is dated relative to
# today. A fixed date here made the test fail once the calendar moved past it.
RECENT = (datetime.now(timezone.utc) - timedelta(days=1)).strftime('%Y-%m-%dT13:00:00Z')


def course(cid, short, code, name, syl):
    return {'id': cid, 'short': short, 'course_code': code, 'name': name, 'syllabus_text': syl, 'url': f"{O}/courses/{cid}"}


def asg(cid, short, aid, name, group, weight, due, state=None, submitted=False, missing=False, published=True):
    return {'cid': cid, 'short': short, 'id': aid, 'name': name, 'group': group, 'group_weight': weight, 'due_at': due,
            'lock_at': None, 'types': ['online_upload'], 'published': published, 'omit': False,
            'url': f"{O}/courses/{cid}/assignments/{aid}", 'state': state or 'unsubmitted', 'submitted': submitted,
            'missing': missing, 'late': False, 'excused': False}


def fil(cid, short, fid, name, updated, sources, size=120000, locked=False):
    return {'key': f"c:{fid}", 'cid': cid, 'short': short, 'id': fid, 'name': name, 'filename': name, 'size': size,
            'updated_at': updated, 'ctype': 'application/pdf', 'locked': locked, 'sources': sources,
            'download_url': f"{O}/files/{fid}/public-fixture", 'fixture': True}


BIO_SYL = ('BIO 1010 Intro Biology, Fall. Instructor: Dr. Example. Grading: homework 30 percent, two exams 50 percent, '
           'participation 20 percent. Late homework loses 10 percent per day. Exam 1 covers cells and DNA.')

scan1 = {
    'kind': 'canvas-scan', 'version': 1, 'generated_at': '2026-11-17T14:00:00Z', 'origin': O, 'fixture': True,
    'how_courses_were_found': 'term dates',
    'term': {'id': 77, 'name': 'Fall 2026', 'start_at': '2026-08-24T04:00:00Z', 'end_at': '2026-12-20T05:00:00Z'},
    'other_courses': [{'id': 900, 'code': 'ORIENT', 'name': 'New Student Orientation', 'term': 'Default Term'}],
    'courses': [course(1001, 'BIO1010', 'BIO 1010', 'BIO 1010 Intro Biology', BIO_SYL),
                course(1002, 'BIO2200', 'BIO 2200', 'BIO 2200 Genetics', ''),
                course(1003, 'HIST', 'HIST 1500', 'HIST 1500 Modern World History', '')],
    'groups': [
        {'cid': 1001, 'short': 'BIO1010', 'id': 1, 'name': 'Homework', 'weight': 30},
        {'cid': 1001, 'short': 'BIO1010', 'id': 2, 'name': 'Exams', 'weight': 50},
        {'cid': 1001, 'short': 'BIO1010', 'id': 3, 'name': 'Participation', 'weight': 20},
        {'cid': 1002, 'short': 'BIO2200', 'id': 4, 'name': 'Problem Sets', 'weight': 40},
        {'cid': 1002, 'short': 'BIO2200', 'id': 5, 'name': 'Labs', 'weight': 20},
        {'cid': 1002, 'short': 'BIO2200', 'id': 6, 'name': 'Midterm', 'weight': 40},
        {'cid': 1003, 'short': 'HIST', 'id': 7, 'name': 'Reading Responses', 'weight': 30},
        {'cid': 1003, 'short': 'HIST', 'id': 8, 'name': 'Essays', 'weight': 40},
        {'cid': 1003, 'short': 'HIST', 'id': 9, 'name': 'Final', 'weight': 30}],
    'assignments': [
        asg(1001, 'BIO1010', 5001, 'Problem Set 1', 'Homework', 30, '2026-11-10T04:59:00Z', 'graded', True),
        asg(1001, 'BIO1010', 5002, 'Problem Set 2', 'Homework', 30, '2026-11-20T04:59:00Z'),
        asg(1001, 'BIO1010', 5003, 'Exam 1', 'Exams', 50, '2026-11-25T15:00:00Z'),
        asg(1001, 'BIO1010', 5004, 'Problem Set 3 (draft)', 'Homework', 30, '2026-12-02T04:59:00Z', published=False),
        asg(1002, 'BIO2200', 6001, 'PS 1', 'Problem Sets', 40, '2026-11-12T04:59:00Z', 'submitted', True),
        asg(1002, 'BIO2200', 6002, 'Lab 1', 'Labs', 20, None),
        asg(1002, 'BIO2200', 6003, 'Lab 2', 'Labs', 20, None),
        asg(1002, 'BIO2200', 6004, 'Midterm', 'Midterm', 40, '2026-12-01T14:00:00Z'),
        asg(1002, 'BIO2200', 6005, 'PS 2', 'Problem Sets', 40, '2026-11-05T04:59:00Z', missing=True),
        asg(1003, 'HIST', 7001, 'Reading Response 1', 'Reading Responses', 30, None),
        asg(1003, 'HIST', 7002, 'Essay 1', 'Essays', 40, '2026-11-21T04:59:00Z'),
        asg(1003, 'HIST', 7003, 'Final Exam', 'Final', 30, '2026-12-15T14:00:00Z')],
    'files': [
        fil(1001, 'BIO1010', 9001, 'Lecture 1 Cells.pdf', '2026-09-01T12:00:00Z', [{'type': 'module', 'where': 'Week 1', 'label': 'Lecture 1'}]),
        fil(1001, 'BIO1010', 9002, 'Problem Set 2.pdf', '2026-11-10T12:00:00Z', [{'type': 'assignment', 'where': 'Problem Set 2', 'label': ''}]),
        fil(1001, 'BIO1010', 9003, 'Exam 1 Practice.pdf', '2026-11-11T12:00:00Z', [{'type': 'files', 'where': 'course files/Exams'}]),
        fil(1001, 'BIO1010', 9004, 'misc-0042.pdf', '2026-11-11T12:00:00Z', [{'type': 'files', 'where': 'course files'}]),
        fil(1001, 'BIO1010', 9005, 'Lab safety rules.pdf', '2026-11-16T12:00:00Z', [{'type': 'announcement', 'where': 'Lab safety', 'label': 'Lab safety rules.pdf'}]),
        fil(1002, 'BIO2200', 9101, 'Genetics Syllabus Fall.pdf', '2026-08-20T12:00:00Z', [{'type': 'files', 'where': 'course files'}]),
        fil(1002, 'BIO2200', 9102, 'Chapter 3.pdf', '2026-10-01T12:00:00Z', [{'type': 'module', 'where': 'Readings', 'label': 'Chapter 3'}]),
        fil(1002, 'BIO2200', 9103, 'Lecture recording.mp4', '2026-10-02T12:00:00Z', [{'type': 'module', 'where': 'Week 6'}], size=900_000_000),
        fil(1003, 'HIST', 9201, 'Week 2 slides.pptx', '2026-09-08T12:00:00Z', [{'type': 'module', 'where': 'Week 2', 'label': 'Slides'}]),
        fil(1003, 'HIST', 9202, 'Answer key.pdf', '2026-09-08T12:00:00Z', [{'type': 'module', 'where': 'Week 2'}], locked=True)],
    'externals': [
        {'key': 'x:docs.google.com/document/d/abc', 'cid': 1001, 'short': 'BIO1010', 'kind': 'google', 'host': 'docs.google.com',
         'label': 'Lab notebook template', 'url': 'https://docs.google.com/document/d/abc', 'sources': [{'type': 'module', 'where': 'Week 1'}]},
        {'key': 'x:www.youtube.com/watch', 'cid': 1003, 'short': 'HIST', 'kind': 'video', 'host': 'www.youtube.com',
         'label': 'Documentary', 'url': 'https://www.youtube.com/watch', 'sources': [{'type': 'page', 'where': 'Films'}]}],
    'announcements': [
        {'cid': 1001, 'short': 'BIO1010', 'id': 301, 'title': 'Welcome to BIO 1010', 'posted_at': '2026-08-24T13:00:00Z',
         'author': 'Dr. Example', 'url': f"{O}/courses/1001/discussion_topics/301", 'text': 'Welcome. The syllabus is on the Syllabus page.', 'attachments': []},
        {'cid': 1001, 'short': 'BIO1010', 'id': 302, 'title': 'Lab safety', 'posted_at': RECENT,
         'author': 'Dr. Example', 'url': f"{O}/courses/1001/discussion_topics/302", 'text': 'Read the attached rules before lab.', 'attachments': ['Lab safety rules.pdf']},
        {'cid': 1003, 'short': 'HIST', 'id': 303, 'title': 'Essay 1 prompt posted', 'posted_at': '2026-11-01T13:00:00Z',
         'author': 'Prof. Sample', 'url': f"{O}/courses/1003/discussion_topics/303", 'text': 'The prompt is on the assignment page.', 'attachments': []}],
    'missing': [{'cid': 1002, 'short': 'BIO2200', 'id': 6005, 'name': 'PS 2', 'due_at': '2026-11-05T04:59:00Z', 'url': f"{O}/courses/1002/assignments/6005"}],
    'errors': [{'cid': 1003, 'short': 'HIST', 'what': 'files tab (often turned off for students, that is normal)', 'status': 403}],
}

scan2 = copy.deepcopy(scan1)
scan2['generated_at'] = '2026-11-18T14:00:00Z'
for a in scan2['assignments']:
    if a['id'] == 5002:
        a['due_at'] = '2026-11-22T04:59:00Z'           # moved: Problem Set 2 (the test touches this row first)
    if a['id'] == 6001:
        a['state'] = 'graded'                          # newly graded, no score anywhere
    if a['id'] == 7002:
        a['due_at'] = '2026-11-23T04:59:00Z'           # moved: Essay 1 (not touched)
scan2['assignments'] = [a for a in scan2['assignments'] if a['id'] != 5003]   # Exam 1 gone from Canvas: the row must stay
scan2['assignments'].append(asg(1003, 'HIST', 7004, 'Essay 2', 'Essays', 40, '2026-12-05T04:59:00Z'))
for f in scan2['files']:
    if f['id'] == 9001:
        f['updated_at'] = '2026-11-18T09:00:00Z'       # Canvas replaced the file
scan2['files'].append(fil(1001, 'BIO1010', 9006, 'Lecture 2 DNA.pdf', '2026-11-18T09:00:00Z', [{'type': 'module', 'where': 'Week 2', 'label': 'Lecture 2'}]))
scan2['files'].append(fil(1003, 'HIST', 9203, 'HIST 1500 Syllabus.pdf', '2026-11-18T09:00:00Z', [{'type': 'files', 'where': 'course files'}]))
scan2['announcements'].append({'cid': 1001, 'short': 'BIO1010', 'id': 304, 'title': 'Problem Set 2 extended to Saturday',
                               'posted_at': '2026-11-18T12:00:00Z', 'author': 'Dr. Example',
                               'url': f"{O}/courses/1001/discussion_topics/304", 'text': 'Extended by two days.', 'attachments': []})

gradescope = {
    'kind': 'gradescope-scan', 'version': 1, 'generated_at': '2026-11-18T14:05:00Z', 'origin': 'https://www.gradescope.com',
    'fixture': True, 'term': 'Fall 2026', 'terms_seen': ['Fall 2026', 'Spring 2026'], 'errors': [],
    'courses': [
        {'id': '4401', 'shortname': 'BIO 2200', 'name': 'Genetics', 'url': '/courses/4401', 'items': [
            {'id': '81', 'name': 'PS 1', 'status': 'graded', 'url': '/courses/4401/assignments/81',
             'released': '2026-11-01 09:00:00 -0500', 'due': '2026-11-11 23:59:00 -0500', 'late_due': None},
            {'id': '82', 'name': 'Problem Set 3', 'status': 'no submission', 'url': '/courses/4401/assignments/82',
             'released': '2026-10-10 09:00:00 -0400', 'due': '2026-10-20 23:59:00 -0400', 'late_due': '2026-10-22 23:59:00 -0400'},
            {'id': '83', 'name': 'Problem Set 4', 'status': 'no submission', 'url': '/courses/4401/assignments/83',
             'released': '2026-11-15 09:00:00 -0500', 'due': '2027-01-10 23:59:00 -0500', 'late_due': None}]},
        {'id': '4402', 'shortname': 'CHEM 1100', 'name': 'Chemistry Lab', 'url': '/courses/4402', 'items': [
            {'id': '91', 'name': 'Lab Report 1', 'status': 'submitted', 'url': '/courses/4402/assignments/91',
             'released': '2026-11-01 09:00:00 -0500', 'due': '2026-11-14 17:00:00 -0500', 'late_due': None}]}],
}

ICS = """BEGIN:VCALENDAR
VERSION:2.0
PRODID:-//Example University//Canvas Fixture//EN
BEGIN:VEVENT
UID:event-assignment-5002
DTSTART:20261124T045900Z
SUMMARY:Problem Set 2 [BIO 1010 Intro Biology]
URL:https://canvas.example.edu/courses/1001/assignments/5002
END:VEVENT
BEGIN:VEVENT
UID:event-calendar-event-77
DTSTART;VALUE=DATE:20261119
SUMMARY:Essay workshop [HIST 1500 Modern World History]
END:VEVENT
BEGIN:VEVENT
UID:event-assignment-8801
DTSTART:20261203T170000Z
SUMMARY:Poster draft [ART 1200 Studio Drawing,
  Section 2]
END:VEVENT
END:VCALENDAR
"""


def fake_recording():
    """A fake .m4a: an mvhd box with a 50 minute length, then a tsrp transcript block like Voice Memos writes."""
    mvhd = b'mvhd' + bytes([0, 0, 0, 0]) + struct.pack('>IIII', 0, 0, 1000, 50 * 60 * 1000)
    tx = json.dumps({'attributedString': {'runs': ['Today we start DNA replication. ', {'a': 1},
                                                   'The key enzyme is helicase.', {'a': 2}]}}).encode()
    return struct.pack('>I', len(mvhd) + 4) + mvhd + b'\x00' * 64 + b'tsrp' + tx + b'\x00' * 16


def main():
    os.makedirs(os.path.join(OUT, 'voice-memo'), exist_ok=True)
    for name, obj in (('canvas-scan-1.json', scan1), ('canvas-scan-2.json', scan2), ('gradescope-scan.json', gradescope)):
        with open(os.path.join(OUT, name), 'w', encoding='utf-8') as f:
            json.dump(obj, f, indent=1)
            f.write('\n')
    with open(os.path.join(OUT, 'calendar.ics'), 'w', encoding='utf-8', newline='') as f:
        f.write(ICS.replace('\n', '\r\n'))
    with open(os.path.join(OUT, 'voice-memo', '20261118 101500-FIXTURE1.m4a'), 'wb') as f:
        f.write(fake_recording())
    with open(os.path.join(OUT, 'schedule.json'), 'w', encoding='utf-8') as f:
        json.dump({'_what': 'fixture class times', 'classes': [
            {'class': 'BIO1010', 'days': ['Mon', 'Wed', 'Fri'], 'start': '10:10', 'end': '11:00'},
            {'class': 'HIST', 'days': ['Tue', 'Thu'], 'start': '13:00', 'end': '14:15'}]}, f, indent=1)
    print(f"fixtures written to {OUT}")


if __name__ == '__main__':
    main()
