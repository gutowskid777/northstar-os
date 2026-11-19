// packs/student/tools/canvas-scan.js: the browser half of the Canvas scan (packs/student/routines/school-scan.md).
// Runs INSIDE the student's own signed-in Canvas tab (Claude in Chrome, javascript tool) at any school. It uses
// location.origin, so there is no school address in it. Read only: GET requests only. Nothing is submitted,
// clicked or changed, and no grade or score is kept (the tracker carries statuses, never numbers).
//
// What it collects, per course of the current term: the syllabus page text, every file it can find (Files tab,
// Modules, Pages, assignment descriptions, announcements, the syllabus page), external links, announcements,
// assignments with due dates and the student's submission state, assignment group weights, and Canvas's
// missing list. It saves the full result as ONE browser download, canvas-scan-<stamp>.json, in Downloads. That
// file holds short-lived links (about a day) for new or changed files, so links never pass through the chat.
//
// Do not paste this file by hand. Run `python3 packs/student/tools/canvas-ingest.py js` and paste its output: it
// puts window.__northstarKnown (files already on disk) and window.__northstarCodes (class codes already used)
// in front of this script, so a repeat run only links new or changed files and the codes never shift.
// Optional, set before the script: window.__northstarCourses = [12345, 67890] to scan exactly those course ids.
//
// It answers "started" at once and keeps working in the page (one to three minutes; the javascript tool itself
// gives up after about 45 seconds). Poll with a second call:
//   window.__northstarScan.state     'running' | 'done' | 'error'
//   window.__northstarScan.progress  what it is reading now
//   window.__northstarScan.summary   counts, missing work, newest announcements, skipped_courses, saved_as (no links)
window.__northstarScan = {state: 'running', started: new Date().toISOString(), progress: 'courses'};
(async () => {
  const SAVE = true;                                   // false = dry run, no download
  const MAX_BYTES = 60 * 1024 * 1024;                  // bigger files stay on Canvas
  const KNOWN = window.__northstarKnown || {};         // {file id: updated_at epoch seconds} already on disk
  const CODES = window.__northstarCodes || {};         // {course id: class code} from earlier scans
  const ONLY = (window.__northstarCourses || []).map(Number);
  const say = (p) => { window.__northstarScan.progress = p; };

  const parse = (t) => JSON.parse(t.startsWith('while(1);') ? t.slice(9) : t);
  async function get(path) {
    try {
      const r = await fetch(path, {credentials: 'include', headers: {Accept: 'application/json'}});
      const t = await r.text();
      let data = null;
      try { data = parse(t); } catch (e) { data = null; }
      return {status: r.status, link: r.headers.get('link') || '', data};
    } catch (e) {
      return {status: 0, link: '', data: null};
    }
  }
  async function all(path) {
    let out = [], url = path, n = 0;
    while (url && n < 40) {
      n++;
      const r = await get(url);
      if (r.status !== 200 || !Array.isArray(r.data)) return n === 1 ? {error: r.status} : out;
      out = out.concat(r.data);
      const next = r.link.split(',').find((s) => s.includes('rel="next"'));
      url = next ? next.match(/<([^>]+)>/)[1] : null;
    }
    return out;
  }
  const ok = (x) => Array.isArray(x);

  function htmlText(html) {
    if (!html) return '';
    const doc = new DOMParser().parseFromString(html, 'text/html');
    doc.querySelectorAll('a[href]').forEach((a) => {
      let href = a.getAttribute('href') || '';
      href = href.replace(/([?&])verifier=[^&]*&?/g, '$1').replace(/[?&]$/, '');
      const txt = (a.textContent || '').trim();
      if (href && !href.startsWith('#') && txt !== href) a.textContent = `${txt} (${href.startsWith('/') ? location.origin + href : href})`;
    });
    doc.querySelectorAll('br').forEach((b) => b.replaceWith('\n'));
    doc.querySelectorAll('p,div,li,h1,h2,h3,h4,h5,h6,tr,table,ul,ol').forEach((el) => el.append('\n'));
    doc.querySelectorAll('li').forEach((el) => el.prepend('- '));
    return (doc.body.textContent || '').replace(/ /g, ' ').replace(/[ \t]+\n/g, '\n').replace(/\n{3,}/g, '\n\n').trim();
  }
  function linksIn(html) {
    const files = [], ext = [];
    if (!html) return {files, ext};
    const doc = new DOMParser().parseFromString(html, 'text/html');
    doc.querySelectorAll('a[href], iframe[src], img[src]').forEach((a) => {
      const raw = a.getAttribute('href') || a.getAttribute('src') || '';
      const label = (a.textContent || a.getAttribute('title') || a.getAttribute('alt') || '').replace(/ /g, ' ').trim();
      let u;
      try { u = new URL(raw, location.origin); } catch (e) { return; }
      const m = u.pathname.match(/\/files\/(\d+)/);
      if (u.host === location.host && m) files.push({id: Number(m[1]), label});
      else if (/^https?:$/.test(u.protocol) && u.host !== location.host) ext.push({url: u.href, label});
    });
    const ep = [...html.matchAll(/data-api-endpoint="[^"]*\/files\/(\d+)"/g)].map((m) => ({id: Number(m[1]), label: ''}));
    return {files: files.concat(ep), ext};
  }
  // Class codes (studentlib.parse_code and assign_codes are the same rule). The subject alone when it is unique
  // among the chosen courses (BIO, HIST); subject plus number for every course that shares a subject (ECON2100,
  // ECON2240); a numbered suffix when there is a clash and no number. Codes already saved in CODES never change.
  function parseCode(courseCode, name) {
    for (const s of [courseCode || '', name || '']) {
      const m = s.match(/^\s*([A-Za-z]{2,8})[\s\-_.]*(\d{2,5})(?!\d)/);
      if (m) return {subject: m[1].toUpperCase(), number: m[2]};
    }
    for (const s of [courseCode || '', name || '']) {
      const w = (s.match(/[A-Za-z]{2,}/g) || [])[0];
      if (w) return {subject: w.slice(0, 8).toUpperCase(), number: null};
    }
    return {subject: 'CLASS', number: null};
  }
  function uniq(base, taken) {
    let code = base, n = 2;
    while (taken.has(code)) code = /\d$/.test(base) ? `${base}-${n++}` : `${base}${n++}`;
    return code;
  }
  function assignCodes(courses, saved) {
    const parsed = new Map(courses.map((c) => [c.id, parseCode(c.course_code, c.name)]));
    const count = {};
    parsed.forEach((p) => { count[p.subject] = (count[p.subject] || 0) + 1; });
    const taken = new Set(Object.values(saved));
    const codes = new Map();
    courses.forEach((c) => { if (saved[c.id]) codes.set(c.id, saved[c.id]); });
    courses.forEach((c) => {
      if (codes.has(c.id)) return;
      const p = parsed.get(c.id);
      const base = count[p.subject] > 1 && p.number ? `${p.subject}${p.number}` : p.subject;
      const k = uniq(base, taken);
      taken.add(k);
      codes.set(c.id, k);
    });
    return codes;
  }
  // A real academic term is live by its dates and lasts 370 days or less. A term with no dates, no end, or a
  // longer span (a "perpetual" term for trainings and orientation) is a catch-all.
  const DAY = 864e5;
  const catchAll = (t) => !t || !t.start_at || !t.end_at || /default/i.test(t.name || '')
    || (Date.parse(t.end_at) - Date.parse(t.start_at)) > 370 * DAY;

  // 1. This term's courses, found without being told the term
  const raw = await all('/api/v1/courses?enrollment_state=active&include[]=term&include[]=syllabus_body&per_page=100');
  if (!ok(raw)) return {error: 'courses', status: raw.error, hint: 'This tab is not signed in to Canvas, or it is not a Canvas site. Stop and ask the user to sign in.'};
  const usable = raw.filter((c) => c && c.id && !c.access_restricted_by_date && c.name);
  const asStudent = usable.filter((c) => (c.enrollments || []).some((e) => /student/i.test(e.type || e.role || '')));
  const pool = asStudent.length ? asStudent : usable;
  let chosen;
  let how;
  if (ONLY.length) {
    chosen = usable.filter((c) => ONLY.includes(c.id));
    how = 'course ids given';
  } else {
    const nowMs = Date.now();
    const live = pool.filter((c) => !catchAll(c.term) && Date.parse(c.term.start_at) <= nowMs + 14 * DAY
      && Date.parse(c.term.end_at) >= nowMs);
    if (live.length) {
      const liveTerms = new Set(live.map((c) => c.term.id));
      chosen = pool.filter((c) => c.term && liveTerms.has(c.term.id));
      how = 'term dates';
    } else {
      // no live real term: the most common term among the student's courses, skipping catch-all terms if any other exists
      const key = (c) => (c.term ? c.term.id : 'none');
      const count = {};
      pool.forEach((c) => { count[key(c)] = (count[key(c)] || 0) + 1; });
      const real = pool.filter((c) => !catchAll(c.term));
      const src = real.length ? real : pool;
      const best = src.map(key).sort((a, b) => count[b] - count[a])[0];
      chosen = pool.filter((c) => key(c) === best);
      how = 'most common term';
    }
  }
  const term = (chosen.find((c) => c.term) || {}).term || {};
  const codeOf = assignCodes(chosen, CODES);

  const fileRefs = new Map();
  const externals = new Map();
  const addFile = (id, cid, short, source) => {
    if (!id) return;
    if (!fileRefs.has(id)) fileRefs.set(id, {cid, short, sources: []});
    fileRefs.get(id).sources.push(source);
  };
  const addExt = (url, cid, short, source) => {
    const key = url.split('#')[0];
    if (!externals.has(key)) externals.set(key, {cid, short, url: key, sources: []});
    externals.get(key).sources.push(source);
  };
  const scan = (html, cid, short, source) => {
    const {files, ext} = linksIn(html);
    files.forEach((f) => addFile(f.id, cid, short, {...source, label: f.label}));
    ext.forEach((e) => addExt(e.url, cid, short, {...source, label: e.label}));
  };

  const out = {kind: 'canvas-scan', version: 1, generated_at: new Date().toISOString(), origin: location.origin,
    how_courses_were_found: how, term: {id: term.id || null, name: term.name || '', start_at: term.start_at || null, end_at: term.end_at || null},
    other_courses: usable.filter((c) => !chosen.includes(c)).map((c) => ({id: c.id, code: c.course_code || '', name: c.name, term: (c.term || {}).name || ''})),
    courses: [], files: [], externals: [], announcements: [], assignments: [], groups: [], missing: [], errors: []};
  const annStart = term.start_at ? term.start_at.slice(0, 10) : new Date(Date.now() - 200 * 864e5).toISOString().slice(0, 10);
  const annEnd = new Date(Date.now() + 365 * 864e5).toISOString().slice(0, 10);

  for (const c of chosen) {
    const cid = c.id, short = codeOf.get(cid);
    say(`${short}: assignments`);
    out.courses.push({id: cid, short, course_code: c.course_code || '', name: c.name || '',
      syllabus_text: htmlText(c.syllabus_body), url: `${location.origin}/courses/${cid}`});

    // assignments + the student's own submission state (no scores), with group weights
    const groups = await all(`/api/v1/courses/${cid}/assignment_groups?include[]=assignments&include[]=submission&per_page=100`);
    if (ok(groups)) {
      for (const g of groups) {
        out.groups.push({cid, short, id: g.id, name: g.name, weight: g.group_weight ?? null});
        for (const a of g.assignments || []) {
          const s = a.submission || {};
          out.assignments.push({cid, short, id: a.id, name: a.name, group: g.name, group_weight: g.group_weight ?? null,
            due_at: a.due_at || null, lock_at: a.lock_at || null, unlock_at: a.unlock_at || null,
            types: a.submission_types || [], published: a.published !== false, omit: !!a.omit_from_final_grade,
            graded_kind: a.grading_type || null, url: a.html_url || null,
            state: s.workflow_state || null, submitted: !!s.submitted_at, missing: !!s.missing, late: !!s.late,
            excused: !!s.excused});
          scan(a.description, cid, short, {type: 'assignment', where: a.name});
        }
      }
    } else out.errors.push({cid, short, what: 'assignment_groups', status: groups.error});

    say(`${short}: files`);
    const files = await all(`/api/v1/courses/${cid}/files?per_page=100`);
    if (ok(files)) {
      const folders = await all(`/api/v1/courses/${cid}/folders?per_page=100`);
      const fname = new Map(ok(folders) ? folders.map((f) => [f.id, f.full_name]) : []);
      files.forEach((f) => addFile(f.id, cid, short, {type: 'files', where: fname.get(f.folder_id) || ''}));
    } else out.errors.push({cid, short, what: 'files tab (often turned off for students, that is normal)', status: files.error});

    say(`${short}: modules`);
    const mods = await all(`/api/v1/courses/${cid}/modules?include[]=items&per_page=100`);
    if (ok(mods)) {
      for (const m of mods) {
        let items = m.items;
        if (!items) { const r = await all(`/api/v1/courses/${cid}/modules/${m.id}/items?per_page=100`); items = ok(r) ? r : []; }
        for (const i of items) {
          const src = {type: 'module', where: m.name, label: i.title};
          if (i.type === 'File') addFile(i.content_id, cid, short, src);
          else if (i.type === 'ExternalUrl' && i.external_url) addExt(i.external_url, cid, short, src);
          else if (i.type === 'Page' && i.page_url) {
            const p = await get(`/api/v1/courses/${cid}/pages/${encodeURIComponent(i.page_url)}`);
            if (p.data) scan(p.data.body, cid, short, {type: 'page', where: `${m.name} / ${i.title}`});
          }
        }
      }
    }

    say(`${short}: pages`);
    const pages = await all(`/api/v1/courses/${cid}/pages?per_page=100`);
    if (ok(pages)) {
      for (const p of pages) {
        const d = await get(`/api/v1/courses/${cid}/pages/${encodeURIComponent(p.url)}`);
        if (d.data) scan(d.data.body, cid, short, {type: 'page', where: p.title});
      }
    }
    scan(c.syllabus_body, cid, short, {type: 'syllabus', where: 'Syllabus page'});

    say(`${short}: announcements`);
    const ann = await all(`/api/v1/announcements?context_codes[]=course_${cid}&start_date=${annStart}&end_date=${annEnd}&per_page=100`);
    if (ok(ann)) {
      for (const a of ann) {
        out.announcements.push({cid, short, id: a.id, title: a.title, posted_at: a.posted_at || a.delayed_post_at || a.created_at,
          author: (a.author || {}).display_name || a.user_name || '', url: a.html_url, text: htmlText(a.message),
          attachments: (a.attachments || []).map((x) => x.display_name)});
        scan(a.message, cid, short, {type: 'announcement', where: a.title});
        (a.attachments || []).forEach((x) => addFile(x.id, cid, short, {type: 'announcement', where: a.title, label: x.display_name}));
      }
    } else out.errors.push({cid, short, what: 'announcements', status: ann.error});
  }

  // 2. Every file id to its real name, size, date and, when new or changed, a short-lived link (eight at a time)
  const ids = [...fileRefs.keys()];
  for (let i = 0; i < ids.length; i += 8) {
    say(`files ${i} of ${ids.length}`);
    await Promise.all(ids.slice(i, i + 8).map(async (id) => {
      const ref = fileRefs.get(id);
      let r = await get(`/api/v1/courses/${ref.cid}/files/${id}`);
      if (r.status !== 200) r = await get(`/api/v1/files/${id}`);
      const f = r.data || {};
      if (r.status !== 200 || !f.id) { out.errors.push({cid: ref.cid, short: ref.short, what: 'file', id, status: r.status}); return; }
      const rec = {key: `c:${id}`, cid: ref.cid, short: ref.short, id, name: f.display_name, filename: f.filename, size: f.size,
        updated_at: f.updated_at, ctype: f['content-type'], locked: !!f.locked_for_user, sources: ref.sources, download_url: null};
      if (!rec.locked && (rec.size || 0) <= MAX_BYTES && KNOWN[id] !== Math.floor(Date.parse(rec.updated_at) / 1000)) {
        const pu = await get(`/api/v1/files/${id}/public_url`);
        rec.download_url = (pu.data && pu.data.public_url) || null;
        if (!rec.download_url) out.errors.push({cid: ref.cid, short: ref.short, what: 'public_url', id, status: pu.status});
      }
      out.files.push(rec);
    }));
  }
  for (const e of externals.values()) {
    let u;
    try { u = new URL(e.url); } catch (x) { continue; }
    const kind = /dropbox\.com$/.test(u.hostname) ? 'dropbox' : /(^|\.)box\.com$/.test(u.hostname) ? 'box'
      : /drive\.google\.com|docs\.google\.com/.test(u.hostname) ? 'google' : /youtube\.com|youtu\.be|vimeo\.com/.test(u.hostname) ? 'video' : 'web';
    out.externals.push({key: `x:${u.hostname}${u.pathname}`, cid: e.cid, short: e.short, kind, host: u.hostname,
      label: (e.sources.find((s) => s.label) || {}).label || '', url: `${u.origin}${u.pathname}`, sources: e.sources});
  }

  say('missing list');
  const miss = await all('/api/v1/users/self/missing_submissions?include[]=course&filter[]=submittable&per_page=100');
  if (ok(miss)) out.missing = miss.map((a) => ({cid: a.course_id, short: codeOf.get(a.course_id) || '', id: a.id, name: a.name,
    due_at: a.due_at, url: a.html_url}));

  window.__northstarScanData = out;                   // stays in the page, for a re-save if the download did not land
  const stamp = out.generated_at.replace(/[-:]/g, '').replace(/\.\d+Z$/, 'Z');
  if (SAVE) {
    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([JSON.stringify(out)], {type: 'application/json'}));
    a.download = `canvas-scan-${stamp}.json`;
    document.body.appendChild(a); a.click(); a.remove();
    out.saved_as = `Downloads/canvas-scan-${stamp}.json`;
  }

  // 3. The summary that comes back to the chat: no links at all
  const per = {};
  out.courses.forEach((c) => { per[c.short] = {name: c.name, files: 0, announcements: 0, dated: 0, undated_graded: 0, syllabus_text: c.syllabus_text.length > 40}; });
  out.files.forEach((f) => per[f.short] && per[f.short].files++);
  out.announcements.forEach((x) => per[x.short] && per[x.short].announcements++);
  out.assignments.forEach((x) => {
    if (!per[x.short] || !x.published) return;
    if (x.due_at) per[x.short].dated++;
    else if (x.group_weight) per[x.short].undated_graded++;
  });
  return {
    saved_as: out.saved_as || null, generated_at: out.generated_at, term: out.term.name, how_courses_were_found: how,
    courses: out.courses.map((c) => [c.id, c.short, c.name]), per_course: per, errors: out.errors.length,
    skipped_courses: out.other_courses.slice(0, 30).map((c) => [c.id, c.code, c.name]),
    missing_canvas: out.missing.map((m) => [m.short, m.name, m.due_at]),
    newest_announcements: out.announcements.slice().sort((x, y) => (y.posted_at || '').localeCompare(x.posted_at || '')).slice(0, 10)
      .map((a) => [a.short, a.posted_at, a.title]),
    links_made: out.files.filter((f) => f.download_url).length,
  };
})().then((s) => { window.__northstarScan = {state: s && s.error ? 'error' : 'done', summary: s}; },
          (e) => { window.__northstarScan = {state: 'error', error: String((e && e.stack) || e)}; });
'started: poll window.__northstarScan.state, then read window.__northstarScan.summary';
