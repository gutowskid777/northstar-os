#!/usr/bin/env python3
"""packs/student/fixtures/fake-canvas.py: a tiny local stand-in for a Canvas server, for the token-scan test.

  python3 packs/student/fixtures/fake-canvas.py <port> [unused]
Answers a handful of Canvas API paths for one fictional course (HIST 1500, id 1003, plus three catch-all
courses the scan must skip) on 127.0.0.1 only,
and only for the header "Authorization: Bearer fixture-token". Every other path is a 404, the way a
turned-off Canvas tab looks. Test data only; it has nothing to do with any real school.
"""
import http.server
import json
import sys
from datetime import datetime, timedelta, timezone
from urllib.parse import urlparse

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
H = f"http://127.0.0.1:{PORT}"
PERP = {'id': 88, 'name': 'Perpetual Term', 'start_at': '2018-06-01T00:00:00Z', 'end_at': '2099-06-01T00:00:00Z'}
NOEND = {'id': 89, 'name': 'Ongoing', 'start_at': '2026-09-01T00:00:00Z', 'end_at': None}
_now = datetime.now(timezone.utc)
TERM = {'id': 77, 'name': 'This Term', 'start_at': (_now - timedelta(days=60)).strftime('%Y-%m-%dT%H:%M:%SZ'),
        'end_at': (_now + timedelta(days=60)).strftime('%Y-%m-%dT%H:%M:%SZ')}    # live today, a normal length
ROUTES = {
    '/api/v1/courses': [{'id': 1003, 'name': 'HIST 1500 Modern World History', 'course_code': 'HIST 1500', 'term': TERM,
                         'enrollments': [{'type': 'student'}],
                         'syllabus_body': '<p>Modern World History. Essays 40 percent. <a href="/courses/1003/files/9301">Week 9</a></p>'},
                        # must be skipped: a perpetual 2018 to 2099 term (trainings) and a term with no end date
                        {'id': 2001, 'name': 'Campus Safety Training', 'course_code': '2026-2027 Campus Safety for New Students',
                         'term': PERP, 'enrollments': [{'type': 'student'}]},
                        {'id': 2002, 'name': 'Toolkit', 'course_code': 'Toolkit', 'term': PERP, 'enrollments': [{'type': 'student'}]},
                        {'id': 2003, 'name': 'Open Studio', 'course_code': 'Global-Programs ', 'term': NOEND, 'enrollments': [{'type': 'student'}]}],
    '/api/v1/courses/1003/assignment_groups': [{'id': 8, 'name': 'Essays', 'group_weight': 40, 'assignments': [
        {'id': 7005, 'name': 'Essay 3', 'due_at': '2026-12-12T04:59:00Z', 'published': True, 'submission_types': ['online_upload'],
         'html_url': f"{H}/courses/1003/assignments/7005", 'submission': {'workflow_state': 'unsubmitted'}}]}],
    '/api/v1/courses/1003/files': [{'id': 9301, 'folder_id': 1}],
    '/api/v1/courses/1003/folders': [{'id': 1, 'full_name': 'course files/Week 9'}],
    '/api/v1/courses/1003/files/9301': {'id': 9301, 'display_name': 'Week 9 slides.pdf', 'filename': 'week9.pdf', 'size': 20,
                                        'updated_at': '2026-11-18T10:00:00Z', 'content-type': 'application/pdf', 'url': f"{H}/download/9301"},
    '/api/v1/files/9301/public_url': {'public_url': f"{H}/download/9301"},
    '/api/v1/courses/1003/modules': [],
    '/api/v1/courses/1003/pages': [],
    '/api/v1/announcements': [],
    '/api/v1/users/self/missing_submissions': [],
}


class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        path = urlparse(self.path).path
        if path == '/download/9301':
            body = b'%PDF-1.4 fixture\n'
            self.send_response(200)
            self.send_header('Content-Type', 'application/pdf')
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if self.headers.get('Authorization') != 'Bearer fixture-token':
            self.send_response(401)
            self.end_headers()
            return
        if path not in ROUTES:
            self.send_response(404)
            self.end_headers()
            return
        body = json.dumps(ROUTES[path]).encode()
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == '__main__':
    http.server.HTTPServer(('127.0.0.1', PORT), Handler).serve_forever()
