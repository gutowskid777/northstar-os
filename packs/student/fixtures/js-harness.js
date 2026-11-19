// packs/student/fixtures/js-harness.js: runs canvas-scan.js in Node against a fake Canvas, to test its logic.
//   node packs/student/fixtures/js-harness.js <the output of `canvas-ingest.py js`, saved to a file> <out.json> [live|fallback|optin]
// live: one real term is live; two "perpetual" 2018 to 2099 trainings, a no-end-date course, an old term and the
// default term must all be skipped. fallback: no real term is live; the most common term wins, but never the
// perpetual one even though it has the most courses. optin: the student opted three skipped courses in by id,
// which proves the class codes for free-text course codes.
// Stubs: fetch (a made-up canvas.example.edu with paging, a turned-off Files tab, a past term and a
// default term), DOMParser (enough to find links), and the download click (the saved JSON is written to
// <out.json>). It checks the course pick, the BIO1010 / BIO2200 codes, files from every place, no scores, and
// that KNOWN files get no new link. Prints PASS or FAIL lines; exit 1 on any FAIL. Test data only.
const fs = require('fs');
const vm = require('vm');
const [script, outPath, MODE = 'live'] = process.argv.slice(2);
const O = 'https://canvas.example.edu';
const now = Date.now();
const iso = (d) => new Date(now + d * 864e5).toISOString();
const LIVE = MODE === 'fallback' ? {id: 7, name: 'Summer Term', start_at: iso(-200), end_at: iso(-100)}
  : {id: 7, name: 'This Term', start_at: iso(-60), end_at: iso(60)};
const PERP = {id: 8, name: 'Perpetual Term', start_at: '2018-06-01T00:00:00Z', end_at: '2099-06-01T00:00:00Z'};
const NOEND = {id: 9, name: 'Ongoing', start_at: iso(-30), end_at: null};
const OLD = {id: 6, name: 'Last Term', start_at: iso(-300), end_at: iso(-150)};
const DEF = {id: 1, name: 'Default Term', start_at: null, end_at: null};
const stu = [{type: 'student'}];
const routes = {
  '/api/v1/courses?enrollment_state=active&include[]=term&include[]=syllabus_body&per_page=100': {
    body: [{id: 11, name: 'BIO 1010 Intro Biology', course_code: 'BIO 1010', term: LIVE, enrollments: stu,
            syllabus_body: '<p>Syllabus. <a href="/courses/11/files/501">Syllabus PDF</a></p>'},
           {id: 12, name: 'BIO 2200 Genetics', course_code: 'BIO 2200', term: LIVE, enrollments: stu, syllabus_body: null}],
    link: `<${O}/api/v1/courses?page=2>; rel="next"`},
  [`${O}/api/v1/courses?page=2`]: {body: [{id: 13, name: 'Old Class', course_code: 'OLD 100', term: OLD, enrollments: stu},
                                          {id: 14, name: 'Orientation', course_code: '', term: DEF, enrollments: stu},
                                          {id: 15, access_restricted_by_date: true},
                                          {id: 16, name: 'Campus Safety Training', course_code: '2026-2027 Campus Safety for New Students', term: PERP, enrollments: stu},
                                          {id: 17, name: 'Toolkit', course_code: 'Toolkit', term: PERP, enrollments: stu},
                                          {id: 19, name: 'Library Skills', course_code: 'LIB 100 (2026-2027)', term: PERP, enrollments: stu},
                                          {id: 18, name: 'Open Studio', course_code: 'Global-Programs ', term: NOEND, enrollments: stu}]},
  '/api/v1/courses/11/assignment_groups?include[]=assignments&include[]=submission&per_page=100': {body: [
    {id: 1, name: 'Homework', group_weight: 40, assignments: [
      {id: 901, name: 'Problem Set 1', due_at: iso(3), published: true, submission_types: ['online_upload'], html_url: `${O}/courses/11/assignments/901`,
       description: '<a href="/courses/11/files/502/download">PS1 prompt</a>', submission: {workflow_state: 'graded', score: 9, grade: 'A', submitted_at: iso(-1)}}]},
    {id: 2, name: 'Participation', group_weight: 10, assignments: []}]},
  '/api/v1/courses/12/assignment_groups?include[]=assignments&include[]=submission&per_page=100': {body: [
    {id: 3, name: 'Labs', group_weight: 20, assignments: [{id: 902, name: 'Lab 1', due_at: null, published: true, submission: {}}]}]},
  '/api/v1/courses/11/files?per_page=100': {body: [{id: 503, folder_id: 1}]},
  '/api/v1/courses/11/folders?per_page=100': {body: [{id: 1, full_name: 'course files/Week 1'}]},
  '/api/v1/courses/12/files?per_page=100': {status: 403, body: {errors: [{message: 'unauthorized'}]}},
  '/api/v1/courses/11/modules?include[]=items&per_page=100': {body: [{id: 1, name: 'Week 1', items: [
    {type: 'File', content_id: 504, title: 'Lecture 1'}, {type: 'Page', page_url: 'readings', title: 'Readings'},
    {type: 'ExternalUrl', external_url: 'https://docs.google.com/document/d/x', title: 'Notebook'}]}]},
  '/api/v1/courses/12/modules?include[]=items&per_page=100': {body: []},
  '/api/v1/courses/11/pages/readings': {body: {body: '<a href="/courses/11/files/505">Chapter 1</a>'}},
  '/api/v1/courses/11/pages?per_page=100': {body: [{url: 'readings', title: 'Readings'}]},
  '/api/v1/courses/12/pages?per_page=100': {status: 404, body: {}},
};
for (const cid of [11, 12]) {
  routes[`/api/v1/announcements?context_codes[]=course_${cid}&start_date=${LIVE.start_at.slice(0, 10)}&end_date=${iso(365).slice(0, 10)}&per_page=100`] =
    {body: cid === 11 ? [{id: 1, title: 'Welcome', posted_at: iso(-2), message: '<p>Hi</p>', html_url: `${O}/x`, author: {display_name: 'Dr. Example'},
                          attachments: [{id: 506, display_name: 'rules.pdf'}]}] : []};
}
for (const fid of [501, 502, 503, 504, 505, 506]) {
  routes[`/api/v1/courses/11/files/${fid}`] = {body: {id: fid, display_name: `file-${fid}.pdf`, filename: `f${fid}.pdf`, size: 1000,
    updated_at: '2026-11-01T12:00:00Z', 'content-type': 'application/pdf', locked_for_user: false}};
  routes[`/api/v1/files/${fid}/public_url`] = {body: {public_url: `https://files.example.edu/${fid}?verifier=fake`}};
}
routes['/api/v1/users/self/missing_submissions?include[]=course&filter[]=submittable&per_page=100'] = {body: [{id: 903, course_id: 12, name: 'Lab 0', due_at: iso(-5)}]};
const calls = [];
global.fetch = async (path, opts) => {
  calls.push([path, (opts && opts.method) || 'GET']);
  const r = routes[path] || {status: 404, body: {errors: []}};
  return {status: r.status || 200, headers: {get: (k) => (k === 'link' ? r.link || '' : null)}, text: async () => 'while(1);' + JSON.stringify(r.body)};
};
class FakeEl {
  constructor(attrs, text) { this.attrs = attrs; this.textContent = text; }
  getAttribute(k) { return this.attrs[k] ?? null; }
  append() {} prepend() {} replaceWith() {}
}
global.DOMParser = class {
  parseFromString(html) {
    const els = [...html.matchAll(/<(a|iframe|img)\s+[^>]*(href|src)="([^"]*)"[^>]*>([^<]*)/g)].map((m) => new FakeEl({[m[2]]: m[3]}, m[4]));
    return {querySelectorAll: (sel) => (sel.includes('a[href], iframe') ? els : sel === 'a[href]' ? els.filter((e) => e.attrs.href) : []),
            body: {textContent: html.replace(/<[^>]+>/g, ' ')}};
  }
};
let saved = null;
global.window = global;
global.location = {origin: O, host: 'canvas.example.edu', pathname: '/', href: O + '/'};
global.URL.createObjectURL = (b) => { saved = b; return 'blob:fake'; };
global.document = {createElement: () => ({click() {}, remove() {}}), body: {appendChild() {}}};
let fails = 0;
const check = (name, ok) => { console.log(`${ok ? 'PASS' : 'FAIL'}  js: ${name}`); if (!ok) fails++; };
if (MODE === 'optin') global.__northstarCourses = [11, 12, 16, 17, 18];
vm.runInThisContext(fs.readFileSync(script, 'utf8').replace('window.__northstarKnown = {', 'window.__northstarKnown = {"504":1793534400,'));
(async () => {
  for (let i = 0; i < 100 && window.__northstarScan.state === 'running'; i++) await new Promise((r) => setTimeout(r, 20));
  const s = window.__northstarScan;
  check('scan finished', s.state === 'done');
  if (s.state !== 'done') { console.log(JSON.stringify(s).slice(0, 600)); process.exit(1); }
  const data = JSON.parse(await saved.text());
  fs.writeFileSync(outPath, JSON.stringify(data));
  const ids = data.courses.map((c) => c.id).join();
  const codes = data.courses.map((c) => c.short).join();
  const skipped = s.summary.skipped_courses.map((c) => c[0]);
  if (MODE === 'optin') {
    check('optin: exactly the five opted-in courses', ids === '11,12,16,17,18');
    check('optin: codes BIO1010, BIO2200, CAMPUS, TOOLKIT, GLOBAL', codes === 'BIO1010,BIO2200,CAMPUS,TOOLKIT,GLOBAL');
    process.exit(fails ? 1 : 0);
  }
  if (MODE === 'fallback') {
    check('fallback: no live real term, the most common real term wins over the bigger perpetual term', ids === '11,12' && data.how_courses_were_found === 'most common term');
    process.exit(fails ? 1 : 0);
  }
  check('picked the two live-term courses; skipped old, default, locked, perpetual and no-end-date ones', ids === '11,12' && data.how_courses_were_found === 'term dates');
  check('summary lists the skipped courses (id, code, name), perpetual and no-end-date included', [13, 14, 16, 17, 18, 19].every((id) => skipped.includes(id)) && s.summary.skipped_courses.every((c) => c.length === 3)
    && s.summary.courses.map((c) => c[0]).join() === '11,12');
  check('codes BIO1010 and BIO2200 (they share a subject)', codes === 'BIO1010,BIO2200');
  check('files found in syllabus, assignment, Files tab, module, page, announcement', [501, 502, 503, 504, 505, 506].every((id) => data.files.some((f) => f.id === id)));
  check('a KNOWN file (same updated_at) got no link, the others did', !data.files.find((f) => f.id === 504).download_url && !!data.files.find((f) => f.id === 501).download_url);
  check('no score or grade anywhere in the saved file', !/"score"|"grade"|computed_current/.test(JSON.stringify(data)));
  check('graded state kept as a word', data.assignments.find((a) => a.id === 901).state === 'graded');
  check('turned-off Files tab is an error line, not a crash', data.errors.some((e) => e.short === 'BIO2200' && e.status === 403));
  check('missing list mapped to BIO2200', data.missing[0].short === 'BIO2200');
  check('summary has no links', !/https?:\/\/files\./.test(JSON.stringify(s.summary)) && s.summary.links_made === 5);
  check('only GET requests', calls.length > 10 && calls.every((c) => c[1] === 'GET'));
  process.exit(fails ? 1 : 0);
})();
