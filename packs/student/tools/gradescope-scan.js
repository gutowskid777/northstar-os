// packs/student/tools/gradescope-scan.js: the browser half of the Gradescope scan (routines: school-scan.md, school-sync.md).
// Runs INSIDE the student's own signed-in Gradescope tab (Claude in Chrome, javascript tool, any gradescope.com page).
// Read only: it loads the account page and each course page with GET. Nothing is submitted or changed.
// It keeps statuses and dates only. A score on the page becomes the word "graded"; the number is never kept.
//
// Paste the output of `python3 packs/student/tools/gradescope-ingest.py js`. It answers "started" at once and keeps
// working. Poll window.__northstarGs.state ('running' | 'done' | 'error'), then read window.__northstarGs.summary.
// The full result is saved as ONE browser download, gradescope-scan-<stamp>.json, in Downloads.
// Optional, set before the script: window.__northstarGsTerm = 'Spring 2027' to pick a term by its heading.
window.__northstarGs = {state: 'running', started: new Date().toISOString()};
(async () => {
  const WANT = window.__northstarGsTerm || null;
  const out = {kind: 'gradescope-scan', version: 1, generated_at: new Date().toISOString(), origin: location.origin,
    term: null, terms_seen: [], courses: [], errors: []};
  const page = async (path) => {
    const r = await fetch(path, {credentials: 'include'});
    return {status: r.status, url: r.url, doc: new DOMParser().parseFromString(await r.text(), 'text/html')};
  };
  const account = location.pathname === '/account' ? {status: 200, url: location.href, doc: document} : await page('/account');
  if (/login/.test(account.url) || account.doc.querySelector('form[action*="login"], input[type="password"]')) {
    return {error: 'login', hint: 'Gradescope is not signed in. Stop and ask the user to sign in. Never type a password.'};
  }
  // Student courses only (a TA also has an instructor list), grouped under term headings, newest term first
  let scope = account.doc;
  for (const h of account.doc.querySelectorAll('h1, h2, .pageHeading')) {
    if (/student courses/i.test(h.textContent || '')) { scope = h.parentElement || scope; break; }
  }
  let blocks = [...scope.querySelectorAll('.courseList--coursesForTerm')];
  if (!blocks.length) blocks = [...account.doc.querySelectorAll('.courseList--coursesForTerm')];
  const termOf = (b) => (b.previousElementSibling ? b.previousElementSibling.textContent.trim() : '');
  out.terms_seen = blocks.map(termOf);
  const block = WANT ? blocks.find((b) => termOf(b) === WANT) : blocks[0];
  if (!block) return {error: 'no courses', terms_seen: out.terms_seen, hint: 'No course list found on the account page.'};
  out.term = termOf(block);
  for (const a of block.querySelectorAll('a.courseBox')) {
    const shortname = ((a.querySelector('.courseBox--shortname') || {}).textContent || '').trim();
    const name = ((a.querySelector('.courseBox--name') || {}).textContent || '').trim();
    const href = a.getAttribute('href') || '';
    const id = (href.match(/\/courses\/(\d+)/) || [null, null])[1];
    try {
      const {doc} = await page(href);
      const items = [...doc.querySelectorAll('#assignments-student-table tbody tr')].map((tr) => {
        const th = tr.querySelector('th');
        const link = th && th.querySelector('a');
        const cell = tr.querySelector('td.submissionStatus');
        const text = ((tr.querySelector('.submissionStatus--text') || {}).textContent || '').trim();
        const cellText = cell ? cell.textContent.replace(/\s+/g, ' ').trim() : '';
        const scored = /\d+(\.\d+)?\s*\/\s*\d+(\.\d+)?/.test(cellText);
        const status = scored ? 'graded' : /no submission/i.test(text || cellText) ? 'no submission'
          : /submitted/i.test(text || cellText) ? 'submitted' : (text || cellText).toLowerCase().slice(0, 40);
        const stamps = {};
        for (const t of tr.querySelectorAll('time')) {
          const label = (t.getAttribute('aria-label') || '').toLowerCase();
          const key = label.startsWith('released') ? 'released' : label.startsWith('late') ? 'late_due' : label.startsWith('due') ? 'due' : null;
          if (key && !stamps[key]) stamps[key] = t.getAttribute('datetime');
        }
        const btn = tr.querySelector('[data-assignment-id]');
        const aid = (btn && btn.dataset.assignmentId) || ((link && link.getAttribute('href') || '').match(/assignments\/(\d+)/) || [null, null])[1];
        return {id: aid, name: th ? th.textContent.replace(/\s+/g, ' ').trim() : '', status,
          url: link ? new URL(link.getAttribute('href'), location.origin).pathname : null,
          released: stamps.released || null, due: stamps.due || null, late_due: stamps.late_due || null};
      });
      out.courses.push({id, shortname, name, url: href, items});
    } catch (e) {
      out.errors.push(`${shortname}: ${e.message}`);
    }
  }
  window.__northstarGsData = out;
  const stamp = out.generated_at.replace(/[-:]/g, '').replace(/\.\d+Z$/, 'Z');
  const dl = document.createElement('a');
  dl.href = URL.createObjectURL(new Blob([JSON.stringify(out)], {type: 'application/json'}));
  dl.download = `gradescope-scan-${stamp}.json`;
  document.body.appendChild(dl); dl.click(); dl.remove();
  return {saved_as: `Downloads/gradescope-scan-${stamp}.json`, term: out.term, terms_seen: out.terms_seen, errors: out.errors,
    courses: out.courses.map((c) => [c.shortname, c.items.length, c.items.filter((i) => i.status === 'no submission').length])};
})().then((s) => { window.__northstarGs = {state: s && s.error ? 'error' : 'done', summary: s}; },
          (e) => { window.__northstarGs = {state: 'error', error: String((e && e.stack) || e)}; });
'started: poll window.__northstarGs.state, then read window.__northstarGs.summary';
