/*
  dashboard/oracle-show/oracle-show.js: the Oracle tab's weekly show. The first time a new week's Oracle arrives, the
  tab plays it once (about 12 seconds), then shows the page as always. Replay next to the intro line plays it again;
  Skip, Esc or a tap jumps to the page. Reduced motion, no WebGL2 or no saved place to remember the week: no show.

  What it shows, from the tab's own data (dashboard/data/hq/oracle.json):
    READS   a rush through everything Oracle read this week (weekly.show.groups when your research run writes them,
            otherwise the sources of the threads in the file)
    CLICKS  the rush stops; only the items that fed this week's two picks (each pick's fed_by, otherwise its own links)
            light up, fly to the corners of a volume, and threads snap between them
    FORMS   the threads thicken into glass edges and the faces frost in between them, so the crystal is the shape of the
            connections. Light from each source writes ACTION, the action, THOUGHTS and the thought inside it, bent and
            split into colours by the glass
    BREAKS  the crystal breaks into facets that fly off; the words drop into their exact places on the page, glowing
    SETTLES the glow cools, the page colour opens out from the middle, and the clean page takes over

  Dependencies: three.js r169 (MIT, vendor/three with its LICENSE): core, EffectComposer, RenderPass, ShaderPass,
  UnrealBloomPass, ConvexHull. Everything else here is original code.

  Use:
    import { weekFrom, createOracleShow } from "./oracle-show.js";
    const show = await createOracleShow({ week: weekFrom(oracleData), targets: {wordA, titleA, wordT, titleT}, page, mount, onDone });
    show.play();
  The page decides whether to play and hides its words before the first paint, so they are never seen before the show.
*/
import * as THREE from "three";
import { EffectComposer } from "three/addons/postprocessing/EffectComposer.js";
import { RenderPass } from "three/addons/postprocessing/RenderPass.js";
import { UnrealBloomPass } from "three/addons/postprocessing/UnrealBloomPass.js";
import { ShaderPass } from "three/addons/postprocessing/ShaderPass.js";
import { ConvexHull } from "three/addons/math/ConvexHull.js";

export const SHOW_VERSION = "v10";
export const MAX_LIT = 6;

// =====================================================================================================================
// The week. Everything Oracle read is the pool; what fed each pick is the pick's own fed_by when the weekly writer saved
// one, otherwise its own links matched against the pool (plus hand matches). Nothing is drawn that is not in the pool.
// =====================================================================================================================
const keyOf = (k) => { const s = String(k || "").trim(), m = /^seed\s*:?\s*(\d+)$/i.exec(s); return m ? "seed:" + m[1] : s; };
const cleanWho = (s) => String(s || "").replace(/\s+interviews$/i, "").replace(/^Your seeds$/i, "Your seed")
  .replace(/^Your drop-ins$/i, "Your drop-in").replace(/, on X$/, ", on X").trim() || "Source";
// never the picks' own headlines: ACTION and THOUGHTS must not show anywhere before the show writes them
const hostOf = (u) => { try { return new URL(u).hostname.replace(/^www\./, ""); } catch (e) { return ""; } };
const shortWhat = (s, n) => { s = String(s || "").replace(/\s+/g, " ").trim(); if (s.length <= n) return s; const c = s.slice(0, n + 1); const i = c.lastIndexOf(" "); return (i > n * 0.5 ? c.slice(0, i) : s.slice(0, n)).replace(/[,;:.]$/, ""); };

export function weekFrom(src) {
  if (!src) return null;
  if (Array.isArray(src.groups) && src.edge && src.essay)   // the v4 data.js shape (window.ORACLE_WEEK)
    return normalize(src.week, src.groups, src.edge, src.essay, src.hand, src.labels);
  const W = src.weekly || {}, cur = W.current, S = W.show || {};
  if (!cur || !cur.edge || !cur.essay || !cur.edge.title || !cur.essay.title) return null;
  let groups = Array.isArray(S.groups) && S.groups.length ? S.groups : null;
  if (!groups) {
    // no pool baked in: build one from what the tab already carries (each thread's sources, the picks' sources, seeds)
    const order = [], map = new Map();
    const add = (name, it) => { name = name || "Oracle"; if (!map.has(name)) { map.set(name, []); order.push(name); }
      const L = map.get(name); if (it.id && !L.some((x) => x.id === it.id)) L.push(it); };
    for (const t of src.threads || []) {
      if (t && t.kind === "seed") { const n = String(t.id || "").replace(/\D/g, ""); if (n) add("Your seeds", { id: "seed:" + n, title: "Seed " + n + ": " + (t.claim || ""), link: "" }); }
      for (const s of (t && t.sources) || []) if (s && (s.link || s.what)) add(s.source, { id: s.link || "t:" + t.id + ":" + s.what, title: s.what || t.claim || "", link: s.link || "" });
    }
    for (const s of cur.essay.sources || []) if (s && s.link) add(s.source, { id: s.link, title: s.what || "", link: s.link });
    if (cur.edge.link) add(cur.edge.source, { id: cur.edge.link, title: hostOf(cur.edge.link), link: cur.edge.link });
    groups = order.map((name) => ({ name, items: map.get(name) }));
  }
  return normalize(cur.date || "", groups, cur.edge, cur.essay, S.hand, S.labels);
}

function normalize(week, groups, edge, essay, hand, labels) {
  const items = [], byId = new Map();
  groups.forEach((g, gi) => (g.items || []).forEach((it) => {
    if (!it || !it.id || byId.has(it.id)) return;
    const x = { group: gi, src: g.name, id: it.id, title: String(it.title || ""), link: it.link || "" };
    items.push(x); byId.set(x.id, x);
  }));
  const srcWhat = new Map((essay.sources || []).filter((s) => s && s.link).map((s) => [s.link, s]));
  const fedBy = (pick, kind) => {
    const keys = Array.isArray(pick.fed_by) && pick.fed_by.length ? pick.fed_by
      : (kind === "edge" ? [pick.link] : (pick.sources || []).map((s) => s && s.link)).concat(((hand || {})[kind]) || []);
    const list = [];
    for (const k of keys) { const it = byId.get(keyOf(k)); if (it && !list.includes(it)) list.push(it); }
    return list;
  };
  const FED = { a: fedBy(edge, "edge"), t: fedBy(essay, "essay") };
  // a pick whose sources are not in the pool still gets lights: its own named sources
  const synth = (id, title, src) => { if (!id || byId.has(id)) return byId.get(id); const x = { group: -1, src: src || "Source", id, title: title || "", link: /^https?:/.test(id) ? id : "" }; items.push(x); byId.set(id, x); return x; };
  if (!FED.a.length && edge.link) FED.a.push(synth(edge.link, hostOf(edge.link), edge.source));
  if (!FED.t.length) for (const s of (essay.sources || []).slice(0, 3)) if (s && s.link) FED.t.push(synth(s.link, s.what || hostOf(s.link), s.source));
  const lit = [];
  const put = (it) => { if (it && !lit.includes(it) && lit.length < MAX_LIT) lit.push(it); };
  FED.a.slice(0, 3).forEach(put); FED.t.forEach(put); FED.a.forEach(put);
  const L = labels || {};
  const labelOf = (it) => {
    const h = L[it.id]; if (h && h.who) return { who: h.who, what: h.what || "" };
    const s = srcWhat.get(it.id);
    return { who: cleanWho(it.src), what: shortWhat(s && s.what ? s.what : it.title, 44) };
  };
  return { week: String(week || ""), groups, items, byId, edge, essay, FED, lit, labelOf };
}

// =====================================================================================================================
// Timeline (seconds)
// =====================================================================================================================
export const TL = {
  fadeIn: [0.35, 1.0], stop: 5.0, ignite: 5.0, lines: [5.12, 5.7], flow: 5.85,
  tubes: [5.8, 6.6], faces: [6.0, 7.3],
  form: { wordA: [6.3, 0.3], titleA: [6.45, 0.95], wordT: [6.75, 0.3], titleT: [6.9, 0.95] }, dur: [0.6, 0.85],
  shatter: [9.0, 9.95], drop: [9.08, 10.3], settle: [10.0, 11.7], end: 11.9,
};

const clamp01 = (x) => Math.min(1, Math.max(0, x));
const smooth = (a, b, x) => { const t = clamp01((x - a) / (b - a)); return t * t * (3 - 2 * t); };
const easeInOut = (x) => { x = clamp01(x); return x < .5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2; };
const easeOut = (x) => 1 - Math.pow(1 - clamp01(x), 3);
function rng(seed) { let s = seed >>> 0; return () => { s += 0x6D2B79F5; let t = s; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }
function monotone(xs, ys) {
  const n = xs.length, d = [], m = new Array(n).fill(0);
  for (let i = 0; i < n - 1; i++) d.push((ys[i + 1] - ys[i]) / (xs[i + 1] - xs[i]));
  m[0] = d[0]; m[n - 1] = d[n - 2];
  for (let i = 1; i < n - 1; i++) m[i] = d[i - 1] * d[i] <= 0 ? 0 : (d[i - 1] + d[i]) / 2;
  for (let i = 0; i < n - 1; i++) { if (d[i] === 0) { m[i] = m[i + 1] = 0; continue; } const a = m[i] / d[i], b = m[i + 1] / d[i], s = a * a + b * b; if (s > 9) { const t = 3 / Math.sqrt(s); m[i] = t * a * d[i]; m[i + 1] = t * b * d[i]; } }
  return (x) => {
    if (x <= xs[0]) return ys[0]; if (x >= xs[n - 1]) return ys[n - 1];
    let i = 0; while (x > xs[i + 1]) i++;
    const h = xs[i + 1] - xs[i], t = (x - xs[i]) / h, t2 = t * t, t3 = t2 * t;
    return (2 * t3 - 3 * t2 + 1) * ys[i] + (t3 - 2 * t2 + t) * h * m[i] + (-2 * t3 + 3 * t2) * ys[i + 1] + (t3 - t2) * h * m[i + 1];
  };
}

const MONO = '"JetBrains Mono", ui-monospace, "SF Mono", Menlo, Consolas, monospace';
const CSS = `
.oshow{position:fixed;inset:0;z-index:1000;background:#000;display:block;overflow:hidden;touch-action:none;-webkit-user-select:none;user-select:none}
.oshow[hidden]{display:none}
.oshow canvas{position:absolute;inset:0;width:100%;height:100%;display:block}
.oshow-hud{position:absolute;inset:0;pointer-events:none;font:400 11px/1.35 ${MONO};color:#B8C6FF;letter-spacing:.08em;text-transform:uppercase}
.oshow-hud .tl{position:absolute;left:22px;top:20px}
.oshow-hud .bl{position:absolute;left:22px;bottom:20px}
.oshow-hud .br{position:absolute;right:22px;bottom:20px;text-align:right;max-width:44vw;white-space:nowrap;overflow:hidden}
.oshow-hud b{font-weight:700;color:#E8EDFF}
.oshow-hud .dim{color:#6F80C8}
.oshow-skip{position:absolute;top:16px;right:16px;min-height:36px;min-width:64px;border-radius:999px;border:1px solid rgba(160,175,255,.28);
  background:rgba(4,6,20,.5);color:#C3CCF5;font:700 11px/1 ${MONO};letter-spacing:.14em;text-transform:uppercase;padding:0 14px;opacity:.8;cursor:pointer}
.oshow-skip:hover{opacity:1}
.oshow-skip:focus-visible{outline:2px solid #9C86FF;outline-offset:3px}
@media (max-width:520px){.oshow-hud .br{display:none}.oshow-hud .tl{left:14px;top:16px}.oshow-hud .bl{left:14px;bottom:16px}}
`;

function fontsLink() {
  // the micro type is JetBrains Mono; a system mono stands in when there is no internet
  try {
    if (document.querySelector('link[href*="JetBrains+Mono"]')) return;
    const l = document.createElement("link"); l.rel = "stylesheet";
    l.href = "https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;700&display=swap";
    document.head.appendChild(l);
  } catch (e) {}
}
const timeout = (ms) => new Promise((r) => setTimeout(r, ms));

// =====================================================================================================================
// The show
// =====================================================================================================================
export async function createOracleShow(opts) {
  const WK = opts.week, T = opts.targets, page = opts.page || {};
  const mount = opts.mount || document.body;
  const debug = opts.debug || (window.__oshow = window.__oshow || {});
  if (!WK || !T || !T.wordA || !T.titleA || !T.wordT || !T.titleT) throw new Error("oracle show: missing week or targets");
  const FED = WK.FED, lit = WK.lit, labelOf = WK.labelOf, items = WK.items;
  lit.forEach((it, k) => { it.slot = k; });

  // ---- the overlay: its own element, styles and canvas ---------------------------------------------------------------
  const styleEl = document.createElement("style"); styleEl.textContent = CSS;
  (mount instanceof ShadowRoot ? mount : document.head).appendChild(styleEl);
  const root = document.createElement("div"); root.className = "oshow"; root.hidden = true;
  root.innerHTML = `<canvas aria-hidden="true"></canvas><div class="oshow-hud" aria-hidden="true"><div class="tl"><b>Oracle</b><br><span class="dim" data-w></span></div><div class="bl"><span data-st>Reading</span></div><div class="br" data-feed></div></div><button class="oshow-skip" type="button" aria-label="Skip the intro">Skip</button>`;
  mount.appendChild(root);
  const canvas = root.querySelector("canvas"), hud = root.querySelector(".oshow-hud"), skipEl = root.querySelector(".oshow-skip");
  const hudSt = root.querySelector("[data-st]"), hudFeed = root.querySelector("[data-feed]");
  if (WK.week) { const wk = new Date(WK.week + "T12:00:00"); if (!isNaN(wk)) root.querySelector("[data-w]").textContent = "Week of " + wk.toLocaleDateString("en-US", { month: "short", day: "numeric" }); }

  const gl2 = canvas.getContext("webgl2", { antialias: false, alpha: false, powerPreference: "high-performance" });
  if (!gl2) { root.remove(); styleEl.remove(); throw new Error("oracle show: no WebGL2"); }

  fontsLink();
  const fontList = ['700 52px "JetBrains Mono"', '400 26px "JetBrains Mono"'];
  for (const el of [T.wordA, T.titleA]) { const cs = getComputedStyle(el); fontList.push(`${cs.fontWeight} ${cs.fontSize} ${cs.fontFamily}`); }
  try { await Promise.race([Promise.all(fontList.map((f) => document.fonts.load(f))), timeout(1400)]); } catch (e) {}

  const R = rng(20261202);
  const renderer = new THREE.WebGLRenderer({ canvas, context: gl2, antialias: false, powerPreference: "high-performance" });
  renderer.setClearColor(0x000000, 1);
  renderer.autoClear = false;
  const mobile = () => Math.min(innerWidth, innerHeight) < 560;
  const fullPr = () => Math.min(devicePixelRatio || 1, 2);
  const fxPr = () => fullPr() * (mobile() ? 0.62 : 0.78);     // the heavy passes run at a lower resolution
  const MOB = mobile();

  const camera = new THREE.PerspectiveCamera(55, innerWidth / innerHeight, 0.05, 900);
  const scene = new THREE.Scene();            // space, debris, the stream, the ring
  const crystalBack = new THREE.Scene();      // the crystal's far faces and edges, drawn behind the words
  const glowScene = new THREE.Scene();        // the lit items, their labels and threads
  const inScene = new THREE.Scene();          // the words while inside the crystal, and the light that writes them
  const crystalFront = new THREE.Scene();     // the crystal's near faces, drawn over everything and bending it
  const topScene = new THREE.Scene();         // the words once they leave the crystal, at full resolution
  const ortho = new THREE.OrthographicCamera(0, 1, 0, -1, -10, 10);

  // ---- camera path: a rush down a corridor that stops dead at the click, then creeps on ----------------------------
  const ZT = [0, 0.4, 1.2, 2.2, 3.3, 4.3, 5.0, 5.45, 7.0, 9.5, 12];
  const ZV = [8, 8, 3.5, -12, -38, -78, -112, -116.2, -117.6, -118.6, -119.2];
  const zAt = monotone(ZT, ZV);
  const settleCam = (t) => smooth(TL.stop - 0.2, TL.stop + 0.6, t);
  function camAt(t, out) {
    const k = 1 - settleCam(t);
    const x = (1.7 * Math.sin(t * 0.83) + 0.6 * Math.sin(t * 2.1 + 1.3)) * k;
    const y = (0.75 * Math.sin(t * 0.61 + 0.7)) * k + 0.25 * (1 - k);
    const z = zAt(t);
    const roll = (0.16 * Math.sin(t * 1.05) + 0.34 * Math.exp(-Math.pow((t - 3.1) / 0.7, 2)) * Math.sign(Math.sin(1.3))) * k;
    const yaw = (0.10 * Math.sin(t * 0.7 + 0.4)) * k, pitch = (0.05 * Math.sin(t * 0.9)) * k;
    const sp = Math.abs(zAt(t + 0.02) - zAt(t - 0.02)) / 0.04;
    out.pos.set(x, y, z); out.roll = roll; out.yaw = yaw; out.pitch = pitch; out.fov = 50 + 16 * clamp01(sp / 45); out.speed = sp;
    return out;
  }
  const C = { pos: new THREE.Vector3(), roll: 0, yaw: 0, pitch: 0, fov: 55, speed: 0 };
  const eul = new THREE.Euler(0, 0, 0, "YXZ");
  function poseCamera(cam, t) {
    camAt(t, C);
    cam.position.copy(C.pos); eul.set(C.pitch, C.yaw, C.roll); cam.quaternion.setFromEuler(eul);
    cam.fov = C.fov; cam.updateProjectionMatrix(); cam.updateMatrixWorld();
    return C;
  }

  // ---- the crystal's frame: fixed a little ahead of where the rush stops, turning slowly ---------------------------
  const DC = 8.0;
  const RIG = new THREE.Object3D(), RIG0 = { pos: new THREE.Vector3(), quat: new THREE.Quaternion() };
  {
    const c0 = new THREE.PerspectiveCamera(55, 1.6, 0.05, 900); poseCamera(c0, TL.flow);
    RIG0.pos.copy(c0.position).addScaledVector(new THREE.Vector3(0, 0, -1).applyQuaternion(c0.quaternion), DC);
    RIG0.quat.copy(c0.quaternion);
  }
  const rigE = new THREE.Euler(0, 0, 0, "YXZ"), rigQ = new THREE.Quaternion();
  function rigAt(t) {
    const s = Math.max(0, t - TL.ignite);
    rigE.set(0.045 * Math.sin(0.33 * s + 0.6) - 0.02, -0.15 + 0.26 * (1 - Math.exp(-s / 2.6)), 0);
    RIG.position.copy(RIG0.pos); RIG.quaternion.copy(RIG0.quat).multiply(rigQ.setFromEuler(rigE));
    RIG.updateMatrixWorld(true);
  }

  // ---- sky: near black navy with a deep electric blue glow ahead ---------------------------------------------------
  const sky = new THREE.Mesh(new THREE.SphereGeometry(600, 48, 24), new THREE.ShaderMaterial({
    side: THREE.BackSide, depthWrite: false,
    uniforms: { uGlow: { value: 1 }, uTime: { value: 0 }, uPulse: { value: 0 } },
    vertexShader: `varying vec3 vDir; void main(){ vDir = normalize(position); gl_Position = projectionMatrix*modelViewMatrix*vec4(position,1.); }`,
    fragmentShader: `
      varying vec3 vDir; uniform float uGlow, uTime, uPulse;
      float h(vec3 p){ return fract(sin(dot(p, vec3(127.1,311.7,74.7)))*43758.5453); }
      float n3(vec3 p){ vec3 i=floor(p), f=fract(p); f=f*f*(3.-2.*f);
        return mix(mix(mix(h(i),h(i+vec3(1,0,0)),f.x),mix(h(i+vec3(0,1,0)),h(i+vec3(1,1,0)),f.x),f.y),
                   mix(mix(h(i+vec3(0,0,1)),h(i+vec3(1,0,1)),f.x),mix(h(i+vec3(0,1,1)),h(i+vec3(1,1,1)),f.x),f.y),f.z); }
      void main(){
        vec3 d = normalize(vDir);
        float c = max(dot(d, normalize(vec3(0.04, 0.06, -1.0))), 0.0);
        float neb = n3(d*3.2 + vec3(0., 0., uTime*0.03))*0.6 + n3(d*7.5 - uTime*0.02)*0.4;
        vec3 deep = vec3(0.0004, 0.0008, 0.006), blue = vec3(0.012, 0.045, 0.9);
        vec3 col = deep + blue * (pow(c, 3.0)*0.045 + pow(c, 10.0)*0.15 + pow(c, 45.0)*0.26) * (0.65 + 0.7*neb) * uGlow;
        col += vec3(0.35,0.55,1.0) * pow(c, 220.0) * 0.22 * uGlow;
        col += blue * uPulse * pow(c, 2.0) * 0.35;
        gl_FragColor = vec4(col, 1.0);
      }`,
  }));
  sky.renderOrder = -10; scene.add(sky);

  // ---- stars ---------------------------------------------------------------------------------------------------------
  let stars;
  {
    const N = MOB ? 2600 : 5200, pos = new Float32Array(N * 3), a = new Float32Array(N * 2);
    for (let i = 0; i < N; i++) {
      if (i < N * 0.55) { const u = R() * 2 - 1, th = R() * Math.PI * 2, r = 120 + R() * 260, s = Math.sqrt(1 - u * u);
        pos[i * 3] = r * s * Math.cos(th); pos[i * 3 + 1] = r * s * Math.sin(th); pos[i * 3 + 2] = -60 + r * u; }
      else { const th = R() * Math.PI * 2, r = 3 + Math.pow(R(), 0.7) * 28;
        pos[i * 3] = r * Math.cos(th); pos[i * 3 + 1] = r * Math.sin(th) * 0.8; pos[i * 3 + 2] = 10 - R() * 170; }
      a[i * 2] = R(); a[i * 2 + 1] = 0.4 + Math.pow(R(), 3) * 2.2;
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.BufferAttribute(pos, 3)); g.setAttribute("aS", new THREE.BufferAttribute(a, 2));
    stars = new THREE.ShaderMaterial({ transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
      uniforms: { uTime: { value: 0 }, uPx: { value: 1 }, uAlpha: { value: 1 } },
      vertexShader: `attribute vec2 aS; uniform float uTime, uPx; varying float vA;
        void main(){ vec4 mv = modelViewMatrix*vec4(position,1.); float d = -mv.z;
          float tw = 0.65 + 0.35*sin(uTime*(1.5+aS.x*4.) + aS.x*40.);
          vA = tw * clamp(1.2 - d/420., 0., 1.) * smoothstep(0.5, 3., d);
          gl_PointSize = clamp(aS.y * uPx * (60./d), 1., 5.*uPx); gl_Position = projectionMatrix*mv; }`,
      fragmentShader: `varying float vA; uniform float uAlpha; void main(){ float r = length(gl_PointCoord-.5); float a = smoothstep(.5,.0,r);
          gl_FragColor = vec4(vec3(0.75,0.85,1.0)*a*vA*uAlpha*0.95, 1.); }` });
    const pts = new THREE.Points(g, stars); pts.frustumCulled = false; scene.add(pts);
  }

  // ---- debris: dark faceted glass chunks with bright edges, at every depth -----------------------------------------
  function facetGeo(detail, jitter, seed) {
    const r = rng(seed);
    let g = new THREE.IcosahedronGeometry(1, detail); if (g.index) g = g.toNonIndexed();
    const p = g.attributes.position, map = new Map();
    for (let i = 0; i < p.count; i++) {
      const k = `${p.getX(i).toFixed(4)},${p.getY(i).toFixed(4)},${p.getZ(i).toFixed(4)}`;
      if (!map.has(k)) map.set(k, 1 + (r() - 0.5) * jitter);
      const s = map.get(k); p.setXYZ(i, p.getX(i) * s * 1.15, p.getY(i) * s * 0.8, p.getZ(i) * s);
    }
    g.computeVertexNormals();
    const bary = new Float32Array(p.count * 3);
    for (let i = 0; i < p.count; i++) bary[i * 3 + (i % 3)] = 1;
    g.setAttribute("aBary", new THREE.BufferAttribute(bary, 3));
    return g;
  }
  const debrisMat = new THREE.ShaderMaterial({
    uniforms: { uTime: { value: 0 }, uDim: { value: 1 }, uGlow: { value: 1 } },
    vertexShader: `
      attribute vec4 aRot; attribute vec3 aBary; uniform float uTime;
      varying vec3 vN; varying vec3 vV; varying vec3 vB; varying float vD;
      mat3 rotA(vec3 a, float r){ a = normalize(a); float s=sin(r), c=cos(r), o=1.-c;
        return mat3(o*a.x*a.x+c, o*a.x*a.y+a.z*s, o*a.z*a.x-a.y*s, o*a.x*a.y-a.z*s, o*a.y*a.y+c, o*a.y*a.z+a.x*s, o*a.z*a.x+a.y*s, o*a.y*a.z-a.x*s, o*a.z*a.z+c); }
      void main(){
        mat3 R = rotA(aRot.xyz, aRot.w + uTime*0.35*(0.3+fract(aRot.w*7.)));
        vec4 wp = modelMatrix*instanceMatrix*vec4(R*position, 1.);
        vN = normalize(mat3(modelMatrix*instanceMatrix)*(R*normal));
        vV = normalize(cameraPosition - wp.xyz); vB = aBary;
        vec4 mv = viewMatrix*wp; vD = -mv.z; gl_Position = projectionMatrix*mv; }`,
    fragmentShader: `
      varying vec3 vN; varying vec3 vV; varying vec3 vB; varying float vD; uniform float uDim, uGlow;
      void main(){
        vec3 n = normalize(vN); vec3 v = normalize(vV);
        float fr = pow(1.0 - abs(dot(n, v)), 3.0);
        float back = pow(max(dot(n, normalize(vec3(0.05, 0.1, -1.0))), 0.0), 3.0);
        float top = max(n.y, 0.0);
        float e = min(min(vB.x, vB.y), vB.z); float w = fwidth(e)*1.4; float edge = 1.0 - smoothstep(0.0, w, e);
        vec3 body = vec3(0.002, 0.003, 0.012) + vec3(0.01,0.02,0.09)*top;
        vec3 rim = vec3(0.05, 0.12, 0.7)*fr*0.9 + vec3(0.4, 0.55, 1.1)*back*0.12;
        vec3 col = body + (rim + vec3(0.3,0.45,1.1)*edge*fr*0.45) * uGlow;
        float fade = clamp(1.25 - vD/150.0, 0.0, 1.0) * smoothstep(0.2, 1.5, vD);
        gl_FragColor = vec4(col * fade * uDim, 1.0);
      }`,
  });
  {
    const N = MOB ? 380 : 760, geo = facetGeo(0, 0.55, 7);
    const mesh = new THREE.InstancedMesh(geo, debrisMat, N);
    const rot = new Float32Array(N * 4), m4 = new THREE.Matrix4(), q = new THREE.Quaternion(), v = new THREE.Vector3(), s = new THREE.Vector3();
    for (let i = 0; i < N; i++) {
      const th = R() * Math.PI * 2, near = R() < 0.12, r = near ? 2.2 + R() * 3 : 4 + Math.pow(R(), 0.8) * 34;
      v.set(r * Math.cos(th), r * Math.sin(th) * 0.75, 12 - Math.pow(R(), 0.85) * 175);
      let sc = near ? 0.12 + R() * 0.35 : 0.06 + Math.pow(R(), 2.5) * 1.6;
      if (Math.abs(v.z - RIG0.pos.z) < 7 && (v.x - RIG0.pos.x) ** 2 / 64 + (v.y - RIG0.pos.y) ** 2 / 30 < 1) sc = 0;   // keep the crystal clear
      if (v.z < RIG0.pos.z + 9 && v.z > RIG0.pos.z - 2 && (v.x - RIG0.pos.x) ** 2 + (v.y - RIG0.pos.y) ** 2 < 9) sc = 0; // and the view of it
      s.set(sc, sc * (0.6 + R() * 0.8), sc);
      m4.compose(v, q.identity(), s); mesh.setMatrixAt(i, m4);
      rot[i * 4] = R() - 0.5; rot[i * 4 + 1] = R() - 0.5; rot[i * 4 + 2] = R() - 0.5; rot[i * 4 + 3] = R() * 6.28;
    }
    geo.setAttribute("aRot", new THREE.InstancedBufferAttribute(rot, 4));
    mesh.frustumCulled = false; scene.add(mesh);
  }

  // ---- the stream: everything it read, as text ---------------------------------------------------------------------
  const ATL = 4096, ROWH = 48;
  const titleCv = document.createElement("canvas"); titleCv.width = ATL; titleCv.height = ATL;
  const tx = titleCv.getContext("2d"); tx.textBaseline = "middle";
  const slots = [];
  const streamItems = items.filter((it) => !lit.includes(it)).slice(0, 170);
  const filler = WK.groups.map((g) => ({ src: g.name, title: String(g.name || "Oracle") + " this week" }));
  (streamItems.length ? streamItems : filler.length ? filler : [{ src: "Oracle", title: "Reading the week" }]).forEach((it, i) => {
    const col = Math.floor(i / 85), row = i % 85, x0 = col * 2048 + 6, y0 = row * ROWH;
    tx.font = `700 22px ${MONO}`; const head = `${String(it.src).toUpperCase()} //`;
    tx.fillStyle = "rgba(255,255,255,0.62)"; tx.fillText(head, x0, y0 + ROWH / 2);
    const hw = tx.measureText(head + " ").width;
    tx.font = `400 26px ${MONO}`; tx.fillStyle = "#fff";
    let t = it.title; while (tx.measureText(t).width > 2030 - hw && t.length > 8) t = t.slice(0, -2);
    tx.fillText(t, x0 + hw, y0 + ROWH / 2);
    const w = Math.min(2040, hw + tx.measureText(t).width + 8);
    slots.push({ u0: (col * 2048) / ATL, v0: 1 - (y0 + ROWH) / ATL, u1: (col * 2048 + w) / ATL, v1: 1 - y0 / ATL, aspect: w / ROWH });
  });
  const titleTex = new THREE.CanvasTexture(titleCv); titleTex.anisotropy = 8; titleTex.minFilter = THREE.LinearMipmapLinearFilter;

  const words = [];
  for (const it of items) for (const w of it.title.split(/[^A-Za-z0-9$%'.-]+/)) if (w.length >= 3 && w.length <= 14) words.push(w);
  if (!words.length) words.push("ORACLE", "READING", "WEEK");
  const WC = document.createElement("canvas"); WC.width = 2048; WC.height = 2048;
  const wx = WC.getContext("2d"); wx.textBaseline = "middle";
  const wslots = [];
  for (let i = 0; i < 512; i++) {
    const w = words[Math.floor(R() * words.length)], up = R() < 0.4, txt = up ? w.toUpperCase() : w;
    const col = i % 8, row = Math.floor(i / 8), x0 = col * 256 + 4, y0 = row * 32;
    wx.font = up ? `700 20px ${MONO}` : `400 22px ${MONO}`; wx.fillStyle = "#fff"; wx.fillText(txt, x0, y0 + 16);
    const ww = Math.min(250, wx.measureText(txt).width + 6);
    wslots.push({ u0: (col * 256) / 2048, v0: 1 - (y0 + 32) / 2048, u1: (col * 256 + ww) / 2048, v1: 1 - y0 / 2048, aspect: ww / 32 });
  }
  const wordTex = new THREE.CanvasTexture(WC); wordTex.anisotropy = 8;

  const textMat = (tex) => new THREE.ShaderMaterial({
    transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, side: THREE.DoubleSide,
    uniforms: { uTex: { value: tex }, uTime: { value: 0 }, uDim: { value: 1 }, uGlitch: { value: 1 } },
    vertexShader: `
      attribute vec4 aUV; attribute vec4 aD;
      varying vec2 vUv; varying vec2 vLocal; varying float vA; varying vec4 vD;
      void main(){
        vUv = mix(aUV.xy, aUV.zw, uv); vLocal = uv; vD = aD;
        vec4 mv = modelViewMatrix*instanceMatrix*vec4(position,1.); float d = -mv.z;
        vA = smoothstep(52., 14., d) * smoothstep(0.9, 3.4, d);
        gl_Position = projectionMatrix*mv; }`,
    fragmentShader: `
      uniform sampler2D uTex; uniform float uTime, uDim, uGlitch; varying vec2 vUv; varying vec2 vLocal; varying float vA; varying vec4 vD;
      float h(float x){ return fract(sin(x*91.7)*43758.5453); }
      void main(){
        float slot = floor(uTime*(6.0 + vD.z*18.0) + vD.x*100.);
        float on = step(0.12*uGlitch, h(slot + vD.x*7.));
        float sl = floor(vLocal.y*6.0);
        float jit = (h(sl + slot*3.1) - 0.5) * 0.04 * step(0.82, h(slot*1.7 + vD.x)) * uGlitch;
        vec2 uv = vUv + vec2(jit, 0.);
        float a = texture2D(uTex, uv).a, ca = texture2D(uTex, uv + vec2(0.0025, 0.)).a;
        vec3 col = vec3(0.45, 0.62, 1.0)*a + vec3(0.25, 0.1, 0.9)*(ca - a)*0.8;
        gl_FragColor = vec4(col*vA*mix(on, 1.0, 0.25)*vD.y*uDim*0.85, 1.0);
      }`,
  });
  function streamMesh(list, tex, count, place) {
    const geo = new THREE.PlaneGeometry(1, 1);
    const mesh = new THREE.InstancedMesh(geo, textMat(tex), count);
    const uv = new Float32Array(count * 4), dd = new Float32Array(count * 4), m4 = new THREE.Matrix4(), q = new THREE.Quaternion(), e = new THREE.Euler(), v = new THREE.Vector3(), s = new THREE.Vector3();
    for (let i = 0; i < count; i++) {
      const sl = list[i % list.length], P = place(i);
      v.copy(P.p); e.set((R() - 0.5) * 0.5, (R() - 0.5) * 0.9 + P.yaw, (R() - 0.5) * 0.25); q.setFromEuler(e);
      s.set(P.h * sl.aspect, P.h, 1); m4.compose(v, q, s); mesh.setMatrixAt(i, m4);
      uv.set([sl.u0, sl.v0, sl.u1, sl.v1], i * 4); dd.set([R(), P.bright, R(), 0], i * 4);
    }
    geo.setAttribute("aUV", new THREE.InstancedBufferAttribute(uv, 4));
    geo.setAttribute("aD", new THREE.InstancedBufferAttribute(dd, 4));
    mesh.frustumCulled = false; scene.add(mesh); return mesh;
  }
  const corridor = (minR, maxR) => {
    const th = R() * Math.PI * 2, r = minR + Math.pow(R(), 1.4) * (maxR - minR);
    const p = new THREE.Vector3(r * Math.cos(th), r * Math.sin(th) * 0.7, 6 - 128 * Math.pow(R(), 0.7));
    return { p, yaw: -Math.atan2(p.x, 8) * 0.6 };
  };
  const titles = streamMesh(slots, titleTex, Math.max(60, slots.length * (MOB ? 2 : 3)), () => Object.assign(corridor(1.6, 9), { h: 0.16 + R() * 0.12, bright: 0.65 + R() * 0.5 }));
  const frags = streamMesh(wslots, wordTex, MOB ? 520 : 1100, () => Object.assign(corridor(1.2, 14), { h: 0.09 + R() * 0.16, bright: 0.4 + R() * 0.6 }));

  const GC = document.createElement("canvas"); GC.width = GC.height = 512;
  const gx = GC.getContext("2d"); const GLY = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789/<>[]{}=+-*#@%&$!?:;.,_|~^";
  gx.fillStyle = "#fff"; gx.textAlign = "center"; gx.textBaseline = "middle"; gx.font = `700 24px ${MONO}`;
  for (let i = 0; i < 256; i++) gx.fillText(GLY[i % GLY.length], (i % 16) * 32 + 16, Math.floor(i / 16) * 32 + 17);
  const glyphTex = new THREE.CanvasTexture(GC);
  let glyphMat;
  {
    const N = MOB ? 2200 : 5000, pos = new Float32Array(N * 3), a = new Float32Array(N * 2);
    for (let i = 0; i < N; i++) { const c = corridor(0.9, 12); pos.set([c.p.x, c.p.y, c.p.z], i * 3); a[i * 2] = R(); a[i * 2 + 1] = 0.5 + R(); }
    const g = new THREE.BufferGeometry(); g.setAttribute("position", new THREE.BufferAttribute(pos, 3)); g.setAttribute("aG", new THREE.BufferAttribute(a, 2));
    glyphMat = new THREE.ShaderMaterial({ transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
      uniforms: { uTex: { value: glyphTex }, uTime: { value: 0 }, uPx: { value: 1 }, uDim: { value: 1 } },
      vertexShader: `attribute vec2 aG; uniform float uTime, uPx; varying float vA; varying float vI;
        void main(){ vec4 mv = modelViewMatrix*vec4(position,1.); float d = -mv.z;
          vA = smoothstep(38., 10., d)*smoothstep(0.5, 2.2, d)*aG.y;
          vI = floor(mod(aG.x*256. + floor(uTime*(8.+aG.x*20.)), 64.));
          gl_PointSize = clamp(uPx*150./d, 1., 26.*uPx); gl_Position = projectionMatrix*mv; }`,
      fragmentShader: `uniform sampler2D uTex; uniform float uDim; varying float vA; varying float vI;
        void main(){ vec2 c = vec2(mod(vI,16.), floor(vI/16.)); vec2 uv = (c + vec2(gl_PointCoord.x, gl_PointCoord.y))/16.; uv.y = 1.-uv.y;
          float a = texture2D(uTex, uv).a; gl_FragColor = vec4(vec3(0.5,0.68,1.0)*a*vA*uDim*0.75, 1.); }` });
    const pts = new THREE.Points(g, glyphMat); pts.frustumCulled = false; scene.add(pts);
  }

  // ---- the lit items: the few that fed the picks; each becomes a corner of the crystal ------------------------------
  const radialTex = (stops) => { const cv = document.createElement("canvas"); cv.width = cv.height = 128; const g = cv.getContext("2d"), grd = g.createRadialGradient(64, 64, 0, 64, 64, 64);
    stops.forEach(([o, c]) => grd.addColorStop(o, c)); g.fillStyle = grd; g.fillRect(0, 0, 128, 128); return new THREE.CanvasTexture(cv); };
  const warmGlowTex = radialTex([[0, "rgba(255,190,120,1)"], [0.35, "rgba(255,140,60,.35)"], [1, "rgba(255,120,40,0)"]]);
  const starTex = (() => {
    const cv = document.createElement("canvas"); cv.width = cv.height = 128; const g = cv.getContext("2d");
    const grd = g.createRadialGradient(64, 64, 0, 64, 64, 64);
    grd.addColorStop(0, "rgba(255,255,255,1)"); grd.addColorStop(0.1, "rgba(255,240,220,.9)"); grd.addColorStop(0.35, "rgba(255,170,90,.16)"); grd.addColorStop(1, "rgba(255,140,60,0)");
    g.fillStyle = grd; g.fillRect(0, 0, 128, 128); g.globalCompositeOperation = "lighter";
    const ray = (x0, y0, x1, y1) => { const lg = g.createLinearGradient(x0, y0, x1, y1); lg.addColorStop(0, "rgba(255,220,180,0)"); lg.addColorStop(0.5, "rgba(255,244,228,.55)"); lg.addColorStop(1, "rgba(255,220,180,0)"); g.fillStyle = lg; };
    ray(0, 64, 128, 64); g.fillRect(0, 63, 128, 2.4); ray(64, 0, 64, 128); g.fillRect(63, 0, 2.4, 128);
    return new THREE.CanvasTexture(cv);
  })();
  const litObjs = lit.map((it, k) => {
    const L = labelOf(it);
    const cv = document.createElement("canvas"); cv.width = 1024; cv.height = 176;
    const c = cv.getContext("2d"); c.textAlign = "center"; c.textBaseline = "middle"; c.fillStyle = "#fff";
    c.font = `700 50px ${MONO}`; let who = L.who.toUpperCase(); while (c.measureText(who).width > 1000) who = who.slice(0, -1);
    c.fillText(who, 512, 52);
    c.font = `400 38px ${MONO}`; let what = L.what; while (c.measureText(what).width > 1000) what = what.slice(0, -1);
    c.globalAlpha = 0.85; c.fillText(what, 512, 128);
    const tex = new THREE.CanvasTexture(cv); tex.anisotropy = 8;
    const mat = new THREE.ShaderMaterial({ transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
      uniforms: { uTex: { value: tex }, uHeat: { value: 0 }, uA: { value: 1 }, uTime: { value: 0 }, uSeed: { value: k * 1.37 } },
      vertexShader: `varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix*modelViewMatrix*vec4(position,1.); }`,
      fragmentShader: `uniform sampler2D uTex; uniform float uHeat, uA, uTime, uSeed; varying vec2 vUv;
        float h(float x){ return fract(sin(x*91.7)*43758.5453); }
        void main(){ float sl = floor(vUv.y*8.); float g = (h(sl + floor(uTime*24.) + uSeed) - .5) * 0.03 * (1.-uHeat);
          float a = texture2D(uTex, vUv + vec2(g,0.)).a;
          vec3 cool = vec3(0.45,0.62,1.0), hot = mix(vec3(1.0,0.72,0.38), vec3(1.25,1.05,0.85), 0.55);
          gl_FragColor = vec4(mix(cool*0.85, hot*1.45, uHeat)*a*uA, 1.); }` });
    const plane = new THREE.Mesh(new THREE.PlaneGeometry(1, 176 / 1024), mat);
    const glow = new THREE.Sprite(new THREE.SpriteMaterial({ map: warmGlowTex, blending: THREE.AdditiveBlending, depthWrite: false, transparent: true, opacity: 0 }));
    const grp = new THREE.Group(); grp.add(glow); grp.add(plane); glowScene.add(grp);
    const node = new THREE.Group();
    const star = new THREE.Sprite(new THREE.SpriteMaterial({ map: starTex, blending: THREE.AdditiveBlending, depthWrite: false, depthTest: false, transparent: true, opacity: 0 }));
    node.add(star); glowScene.add(node);
    const th = (k / Math.max(1, lit.length)) * Math.PI * 2 + 0.6, r = 2.2 + (k % 2) * 1.4;
    const start = new THREE.Vector3(r * Math.cos(th), r * Math.sin(th) * 0.7, -126 - k * 3.5);
    return { it, k, grp, plane, glow, mat, node, star, start, screen: new THREE.Vector2(), lblOff: new THREE.Vector2(), hwN: 0.2, hhN: 0.05, width: 3, size: 0.5 };
  });

  // ---- the threads that snap between them at the click: exactly the crystal's edges ---------------------------------
  let pairs = [];
  const SEG = 24, MAXP = 28;
  const thrPos = new Float32Array(MAXP * SEG * 2 * 3), thrT = new Float32Array(MAXP * SEG * 2);
  for (let pi = 0; pi < MAXP; pi++) for (let s = 0; s < SEG; s++) { const o = (pi * SEG + s) * 2; thrT[o] = s / SEG; thrT[o + 1] = (s + 1) / SEG; }
  const thrGeo = new THREE.BufferGeometry();
  thrGeo.setAttribute("position", new THREE.BufferAttribute(thrPos, 3)); thrGeo.setAttribute("aT", new THREE.BufferAttribute(thrT, 1));
  const thrMat = new THREE.ShaderMaterial({ transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
    uniforms: { uDraw: { value: 0 }, uA: { value: 0 }, uTime: { value: 0 } },
    vertexShader: `attribute float aT; varying float vT; void main(){ vT = aT; gl_Position = projectionMatrix*modelViewMatrix*vec4(position,1.); }`,
    fragmentShader: `uniform float uDraw, uA, uTime; varying float vT;
      void main(){ if (vT > uDraw) discard; float pulse = 0.55 + 0.45*sin(vT*40. - uTime*14.);
        gl_FragColor = vec4(vec3(1.2,0.85,0.5)*uA*pulse*0.9, 1.); }` });
  const threads = new THREE.LineSegments(thrGeo, thrMat); threads.frustumCulled = false; glowScene.add(threads);

  const ringMat = new THREE.ShaderMaterial({ transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
    uniforms: { uP: { value: 0 } },
    vertexShader: `varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix*modelViewMatrix*vec4(position,1.); }`,
    fragmentShader: `uniform float uP; varying vec2 vUv; void main(){ float r = length(vUv-.5)*2.; float w = 0.04 + 0.1*uP;
      float a = smoothstep(w, 0., abs(r - uP)) * (1.-uP); gl_FragColor = vec4(vec3(0.75,0.85,1.3)*a*0.5, 1.); }` });
  const ring = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), ringMat); ring.visible = false; scene.add(ring);

  // ---- edges: glass rods along the crystal's edges -------------------------------------------------------------------
  const bgRT = new THREE.WebGLRenderTarget(4, 4, { type: THREE.HalfFloatType, depthBuffer: true });
  const TU = 40, TV = 8;
  const tubeBase = (() => {
    const n = (TU + 1) * TV, u = new Float32Array(n), ang = new Float32Array(n), idx = [];
    for (let i = 0; i <= TU; i++) for (let j = 0; j < TV; j++) { u[i * TV + j] = i / TU; ang[i * TV + j] = j / TV * Math.PI * 2; }
    for (let i = 0; i < TU; i++) for (let j = 0; j < TV; j++) { const a = i * TV + j, b = i * TV + (j + 1) % TV, c = a + TV, d = b + TV; idx.push(a, b, c, b, d, c); }
    return { pos: new THREE.BufferAttribute(new Float32Array(n * 3), 3), u: new THREE.BufferAttribute(u, 1), ang: new THREE.BufferAttribute(ang, 1), idx: new THREE.BufferAttribute(new Uint16Array(idx), 1) };
  })();
  const TUBE_VS = `
    attribute float aU, aAng; attribute vec3 iA, iB; attribute vec4 iP;
    uniform float uTime, uR0, uR1, uGlass, uRadMul;
    varying float vU, vL0, vL1, vDepth; varying vec3 vN; varying vec3 vV; varying vec4 vClip;
    void main(){
      vec3 D = iB - iA; float L = max(length(D), 1e-4); vec3 T = D / L;
      vec3 up = abs(T.y) < 0.92 ? vec3(0., 1., 0.) : vec3(1., 0., 0.);
      vec3 N = normalize(cross(T, up)), Bn = cross(T, N);
      float g = clamp((uTime - iP.z) / iP.w, 0., 1.);
      float l0 = g * 0.5, l1 = 1. - g * 0.5;
      float dist = aU <= 0.5 ? l0 - aU : aU - l1;
      float r = mix(uR0, uR1, uGlass) * uRadMul * mix(smoothstep(0., 0.05, dist), 1., smoothstep(0.9, 1., g));
      vec3 rn = N * cos(aAng) + Bn * sin(aAng);
      vec3 p = mix(iA, iB, aU) + rn * max(r, 0.);
      vN = rn; vV = normalize(cameraPosition - p); vU = aU; vL0 = l0; vL1 = l1;
      vec4 mv = viewMatrix * vec4(p, 1.); vDepth = -mv.z; vClip = projectionMatrix * mv; gl_Position = vClip;
    }`;
  const TUBE_FS = `
    uniform float uTime, uGlass, uA; uniform vec4 uClear;
    #ifdef REFRACT
    uniform sampler2D tBg;
    #endif
    varying float vU, vL0, vL1, vDepth; varying vec3 vN; varying vec3 vV; varying vec4 vClip;
    void main(){
      if (vU > vL0 && vU < vL1) discard;
      vec3 n = normalize(vN), v = normalize(vV);
      float fr = pow(1. - abs(dot(n, v)), 2.2);
      vec3 warm = vec3(1.25, 0.62, 0.28) * (0.42 + fr * 0.95);
      float spec = pow(max(dot(reflect(-v, n), normalize(vec3(0.3, 0.8, 0.5))), 0.), 30.);
      vec3 glass = vec3(0.012, 0.03, 0.16) + vec3(0.45, 0.65, 1.5) * fr * 0.95 + vec3(1.2, 1.3, 1.6) * spec * 0.9;
      float a = mix(0.95, 0.5 + 0.45 * fr, uGlass);
      vec2 ndc = vClip.xy / vClip.w;
      #ifdef REFRACT
        vec2 suv = ndc * 0.5 + 0.5; vec3 vn = normalize((viewMatrix * vec4(n, 0.)).xyz);
        vec2 off = vn.xy * 0.03;
        glass += vec3(texture2D(tBg, suv - off * 1.3).r, texture2D(tBg, suv - off).g, texture2D(tBg, suv - off * 0.7).b) * vec3(0.5, 0.68, 1.1);
        a = mix(0.95, 0.9, uGlass);
        float keep = 1.;
      #else
        // a far edge fades where it passes behind the words, so no line crosses them
        vec2 q = max(uClear.xy - ndc, ndc - uClear.zw); float outside = max(q.x, q.y);
        float keep = mix(0.08, 1., smoothstep(-0.02, 0.14, outside));
      #endif
      gl_FragColor = vec4(mix(warm, glass, uGlass), a * uA * keep * smoothstep(1.2, 4.2, vDepth));
    }`;
  const tubeUniforms = () => ({ uTime: { value: 0 }, uR0: { value: 0.03 }, uR1: { value: 0.05 }, uGlass: { value: 0 }, uRadMul: { value: 1 }, uA: { value: 0 }, uClear: { value: new THREE.Vector4(9, 9, -9, -9) } });
  const tubeBackMat = new THREE.ShaderMaterial({ transparent: true, depthWrite: true, uniforms: tubeUniforms(), vertexShader: TUBE_VS, fragmentShader: TUBE_FS });
  const tubeFrontMat = new THREE.ShaderMaterial({ transparent: true, depthWrite: true, defines: { REFRACT: 1 }, uniforms: Object.assign(tubeUniforms(), { tBg: { value: bgRT.texture } }), vertexShader: TUBE_VS, fragmentShader: TUBE_FS });
  const tubeBack = new THREE.Mesh(new THREE.InstancedBufferGeometry(), tubeBackMat); tubeBack.frustumCulled = false; tubeBack.renderOrder = 1; crystalBack.add(tubeBack);
  const tubeFront = new THREE.Mesh(tubeBack.geometry, tubeFrontMat); tubeFront.frustumCulled = false; tubeFront.renderOrder = 1; crystalFront.add(tubeFront);
  let tubesInfo = [];

  // ---- the crystal's faces: the convex hull of the corners, cut into facets ----------------------------------------
  // Every face of the hull is cut into irregular facets. Each facet bends what is behind it its own way (so the words
  // inside split into coloured copies, like a cut gem), the faces frost in from their edges, and at the break each
  // facet flies off as a shard.
  const FACE_VS = `
    attribute vec3 aCen, aDir, aSB, aBig, aH, aOut; attribute float aRnd, aGM; attribute vec2 aTilt;
    uniform float uShatter, uScale;
    varying vec3 vN, vV, vLP, vSB, vBig, vH, vOut; varying vec4 vClip; varying float vR, vGM, vDepth, vS; varying vec2 vTilt;
    mat3 rotA(vec3 a, float r){ a = normalize(a); float s=sin(r), c=cos(r), o=1.-c;
      return mat3(o*a.x*a.x+c, o*a.x*a.y+a.z*s, o*a.z*a.x-a.y*s, o*a.x*a.y-a.z*s, o*a.y*a.y+c, o*a.y*a.z+a.x*s, o*a.z*a.x+a.y*s, o*a.y*a.z-a.x*s, o*a.z*a.z+c); }
    void main(){
      float s = clamp(uShatter * (0.7 + aRnd * 0.75) * 1.25 - aRnd * 0.12, 0., 1.6);
      mat3 Rm = rotA(aDir + vec3(aRnd - 0.5, 0.35, 0.5 - aRnd), s * 3.2 * (aRnd - 0.5) * 2.);
      vec3 p = aCen + Rm * (position - aCen) * (1. - 0.35 * s) + aDir * s * (1.3 + aRnd * 2.4) * uScale + vec3(0., -1., 0.) * s * s * 0.7 * uScale;
      vec4 wp = modelMatrix * vec4(p, 1.);
      vN = normalize(mat3(modelMatrix) * (Rm * normal)); vV = normalize(cameraPosition - wp.xyz);
      vSB = aSB; vR = aRnd; vBig = aBig; vH = aH; vOut = aOut; vGM = aGM; vTilt = aTilt; vLP = position; vS = s;
      vec4 mv = viewMatrix * wp; vDepth = -mv.z; vClip = projectionMatrix * mv; gl_Position = vClip; }`;
  const FACE_FS = `
    uniform float uA, uTime, uRefr, uDisp, uFacet, uFill, uScale; uniform vec4 uClear; uniform vec2 uRes;
    #ifdef REFRACT
    uniform sampler2D tBg;
    #endif
    varying vec3 vN, vV, vLP, vSB, vBig, vH, vOut; varying vec4 vClip; varying float vR, vGM, vDepth, vS; varying vec2 vTilt;
    float tri(float x){ return abs(fract(x) - 0.5); }
    void main(){
      // distance to the face's outline, per pixel: each edge of the face's triangle that is part of the outline
      vec3 dd = vBig * vH + (1. - vOut) * 1e4;
      float vEW = min(min(dd.x, dd.y), dd.z), vDist = vEW / vGM;
      // the glass grows in from the face's edges, a frost-like jagged front, facet by facet
      float f = clamp(uFill * 1.4 - vR * 0.4, 0., 1.);
      float nz = (tri(dot(vLP, vec3(0.9, 0.4, 0.2)) * 2.2) + tri(dot(vLP, vec3(-0.3, 0.8, 0.5)) * 3.1) + tri(dot(vLP, vec3(0.5, -0.6, 0.7)) * 4.3) - 0.75) * 0.16;
      float reach = f * 1.12 - 0.03, ed = vDist + nz * smoothstep(0., 0.35, f) * (1. - f);
      if (ed > reach) discard;
      float front = smoothstep(reach - 0.08, reach, ed) * (1. - smoothstep(0.75, 1., f));
      vec3 n = normalize(vN); if (!gl_FrontFacing) n = -n;
      vec3 v = normalize(vV);
      float fr = pow(1. - abs(dot(n, v)), 2.6);
      float ew = fwidth(vEW) * 1.6 + 0.01 * uScale, edge = 1. - smoothstep(0., ew, vEW);
      float se = min(min(vSB.x, vSB.y), vSB.z), sl = 1. - smoothstep(0., fwidth(se) * 1.2, se);
      vec3 env = mix(vec3(0.01, 0.03, 0.25), vec3(0.6, 0.8, 1.6), smoothstep(-0.3, 0.9, n.y + 0.3 * n.x));
      float facet = 0.5 + 0.5 * sin(vR * 31.);
      float gone = 1. - smoothstep(0.25, 0.95, vS);
      vec2 ndc = vClip.xy / vClip.w;
      vec3 col; float a;
      #ifdef REFRACT
        vec2 suv = ndc * 0.5 + 0.5;
        vec3 vn = normalize((viewMatrix * vec4(n, 0.)).xyz);
        vec2 wave = vec2(sin(vLP.y * 2.3 + uTime * 0.7), cos(vLP.x * 1.9 - uTime * 0.6)) * 0.004;
        vec2 off = vn.xy * uRefr * (0.8 + 0.4 * vR) + vTilt * uFacet * sqrt(uRes.x * uRes.y) / uRes + wave;
        vec3 refr = vec3(texture2D(tBg, suv - off * (1. + uDisp)).r, texture2D(tBg, suv - off).g, texture2D(tBg, suv - off * (1. - uDisp)).b);
        float spec = pow(max(dot(reflect(-v, n), normalize(vec3(0.3, 0.8, 0.5))), 0.), 40.);
        col = refr * vec3(0.62, 0.76, 1.05) * (0.86 + 0.28 * facet) + env * (0.05 + fr * 0.7) + vec3(1.1, 1.2, 1.5) * spec
            + vec3(0.45, 0.65, 1.3) * edge * 0.55 + vec3(0.5, 0.7, 1.25) * sl * 0.07 + vec3(1.3, 1.1, 0.85) * front * 0.32;
        a = uA * 0.96 * gone * smoothstep(0.35, 2.4, vDepth);
      #else
        vec2 q = max(uClear.xy - ndc, ndc - uClear.zw); float keep = mix(0.15, 1., smoothstep(-0.02, 0.14, max(q.x, q.y)));
        col = env * fr * 0.22 + vec3(0.02, 0.05, 0.25) * facet * 0.9 + vec3(0.3, 0.5, 1.1) * edge * 0.3 * keep + vec3(1.2, 0.95, 0.7) * front * 0.22;
        a = uA * 0.5 * gone;
      #endif
      gl_FragColor = vec4(col, a);
    }`;
  const faceUniforms = () => ({ uA: { value: 0 }, uTime: { value: 0 }, uRefr: { value: 0.08 }, uDisp: { value: 0.45 }, uFacet: { value: 0.03 }, uFill: { value: 0 }, uShatter: { value: 0 }, uScale: { value: 1 }, uClear: { value: new THREE.Vector4(9, 9, -9, -9) }, uRes: { value: new THREE.Vector2(1, 1) } });
  const backMat = new THREE.ShaderMaterial({ transparent: true, depthWrite: false, depthTest: false, side: THREE.BackSide, uniforms: faceUniforms(), vertexShader: FACE_VS, fragmentShader: FACE_FS });
  const frontMat = new THREE.ShaderMaterial({ transparent: true, depthWrite: true, side: THREE.FrontSide, defines: { REFRACT: 1 }, uniforms: Object.assign(faceUniforms(), { tBg: { value: bgRT.texture } }), vertexShader: FACE_VS, fragmentShader: FACE_FS });
  const backMesh = new THREE.Mesh(new THREE.BufferGeometry(), backMat), frontMesh = new THREE.Mesh(backMesh.geometry, frontMat);
  for (const m of [backMesh, frontMesh]) { m.matrixAutoUpdate = false; m.frustumCulled = false; m.visible = false; }
  crystalBack.add(backMesh); crystalFront.add(frontMesh);
  let anchorsL = [], edges = [], vScreen = [], frontIdx = [];
  let SR = 1;

  // ---- the words: real text, drawn from the page's own fonts at the page's own positions ----------------------------
  const blocks = [
    { key: "wordA", el: T.wordA, feed: FED.a }, { key: "titleA", el: T.titleA, feed: FED.a },
    { key: "wordT", el: T.wordT, feed: FED.t }, { key: "titleT", el: T.titleT, feed: FED.t },
  ];
  function inkOf(el) {
    const cs = getComputedStyle(el), up = cs.textTransform === "uppercase", chars = [];
    const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT), rg = document.createRange();
    for (let nd = walker.nextNode(); nd; nd = walker.nextNode()) {
      for (let i = 0; i < nd.length; i++) {
        const ch = nd.data[i]; if (/\s/.test(ch)) continue;
        rg.setStart(nd, i); rg.setEnd(nd, i + 1); const r = rg.getBoundingClientRect();
        if (r.width === 0) continue;
        chars.push({ ch: up ? ch.toUpperCase() : ch, x: r.left, y: r.top, w: r.width, h: r.height });
      }
    }
    return { font: `${cs.fontStyle === "italic" ? "italic " : ""}${cs.fontWeight} ${cs.fontSize} ${cs.fontFamily}`, chars };
  }
  const PAD = 44;
  function blockTexture(b, S) {
    const ink = inkOf(b.el);
    let minX = 1e9, minY = 1e9, maxX = -1e9, maxY = -1e9;
    for (const c of ink.chars) { minX = Math.min(minX, c.x); minY = Math.min(minY, c.y); maxX = Math.max(maxX, c.x + c.w); maxY = Math.max(maxY, c.y + c.h); }
    if (!ink.chars.length) { const r = b.el.getBoundingClientRect(); minX = r.left; minY = r.top; maxX = r.left + 1; maxY = r.top + 1; }
    const x0 = minX - PAD, y0 = minY - PAD, bw = maxX - minX + PAD * 2, bh = maxY - minY + PAD * 2;
    const cw = Math.max(2, Math.ceil(bw * S)), ch = Math.max(2, Math.ceil(bh * S));
    const cv = document.createElement("canvas"); cv.width = cw; cv.height = ch * 2;
    const c = cv.getContext("2d", { willReadFrequently: true });
    c.font = ink.font; c.textBaseline = "alphabetic"; c.fillStyle = "#fff";
    c.font = ink.font.replace(/(\d+(\.\d+)?)px/, (m, n) => (parseFloat(n) * S) + "px");   // canvas pixels
    const drawS = (dy, dx) => { for (const k of ink.chars) { const asc = (c.measureText(k.ch).fontBoundingBoxAscent || k.h * 0.8 * S); c.fillText(k.ch, (k.x - x0) * S + dx, (k.y - y0) * S + asc + dy); } };
    drawS(0, 0);
    // the glow layer below it: the same text, blurred (a shadow cast from far off to the left, so only the blur lands)
    c.save(); c.beginPath(); c.rect(0, ch, cw, ch); c.clip();
    c.shadowColor = "#fff"; c.shadowOffsetX = cw + 200; c.shadowOffsetY = 0;
    c.globalAlpha = 0.55; c.shadowBlur = 24 * S; drawS(ch, -(cw + 200));
    c.globalAlpha = 0.8; c.shadowBlur = 9 * S; drawS(ch, -(cw + 200));
    c.globalAlpha = 1; c.shadowBlur = 3 * S; drawS(ch, -(cw + 200));
    c.restore();
    const lines = [...new Set(ink.chars.map((k) => Math.round(k.y - y0)))].sort((a, b) => a - b);
    const merged = []; for (const l of lines) if (!merged.length || l - merged[merged.length - 1] > 4) merged.push(l);
    const tex = new THREE.CanvasTexture(cv); tex.generateMipmaps = true; tex.minFilter = THREE.LinearMipmapLinearFilter; tex.anisotropy = 4;
    // where the ink is, for the light that writes it
    const px = c.getImageData(0, 0, cw, ch).data;
    return { cv, tex, S, cw, ch, x0, y0, bw, bh, lines: merged.slice(0, 4), tx0: minX - x0, tx1: maxX - x0, px, font: ink.font };
  }

  const WORD_FS = `
    uniform sampler2D uTex; uniform vec2 uPx; uniform vec4 uLines; uniform float uNL; uniform vec2 uTX; uniform vec2 uForm;
    uniform float uTime, uA, uSplit, uGlow, uCool, uTop, uBgMix, uAspect, uScaleNow; uniform vec3 uInk, uHot; uniform vec2 uRes;
    varying vec2 vUv; varying vec2 vScr;
    float crisp(vec2 uv){ return texture2D(uTex, vec2(uv.x, 0.5 + clamp(uv.y, 0.002, 0.998) * 0.5)).a; }
    float blur(vec2 uv){ return texture2D(uTex, vec2(uv.x, clamp(uv.y, 0.002, 0.998) * 0.5)).a; }
    float hash(vec2 p){ return fract(sin(dot(p, vec2(41.3, 289.1))) * 43758.5453); }
    void main(){
      vec2 lp = vec2(vUv.x, 1. - vUv.y) * uPx;
      float li = 0.;
      if (uNL > 1.5 && lp.y >= uLines.y - 2.) li = 1.;
      if (uNL > 2.5 && lp.y >= uLines.z - 2.) li = 2.;
      if (uNL > 3.5 && lp.y >= uLines.w - 2.) li = 3.;
      float order = (li + clamp((lp.x - uTX.x) / max(1., uTX.y - uTX.x), 0., 1.)) / max(1., uNL);
      float arr = uForm.x + order * uForm.y + 0.72 + (hash(floor(lp * 0.34)) - 0.5) * 0.2;
      float rev = smoothstep(arr - 0.14, arr + 0.1, uTime);
      float fresh = 1. - smoothstep(arr, arr + 0.75, uTime);
      vec2 sp = vec2(uSplit / uPx.x, uSplit * 0.18 / uPx.y);
      float r = crisp(vUv + sp), g = crisp(vUv), b = crisp(vUv - sp);
      float gr = blur(vUv + sp * 1.6), gg = blur(vUv), gb = blur(vUv - sp * 1.6);
      // refracted light: the red end bends one way, the blue end the other; a white-hot core where they meet
      vec3 spec = vec3(r * 1.05 + g * 0.18, g * 0.92, b * 1.2 + g * 0.22);
      vec3 hot = mix(uHot, vec3(1.3, 1.02, 0.66), fresh * (1. - uTop));
      vec3 halo = vec3(gr * 1.0, gg * 0.5, gb * 1.1) * vec3(1.0, 0.62, 1.12) * uGlow;
      vec3 glowCol = (spec * hot + halo) * rev;
      float cov = g * rev;
      if (uTop < 0.5) { gl_FragColor = vec4(glowCol * uA, 1.); return; }   // additive inside the crystal
      // out of the crystal: the glow cools to the page's ink, exactly as the page colour reaches it
      vec2 d = vScr - 0.5; vec2 dq = d * vec2(uAspect, 1.);
      float Rmax = length(vec2(0.5 * uAspect, 0.5)) + 0.75, Rw = uBgMix * Rmax;
      float wipe = 1. - smoothstep(Rw - 0.75, Rw, length(dq));
      // switch to the page's ink where the page colour is more than half there, so the words never go grey on grey
      wipe = smoothstep(0.38, 0.62, wipe * step(0.001, uBgMix));
      vec3 cooled = mix(mix(glowCol, vec3(0.93, 0.92, 0.96) * cov, uCool), uInk * cov, wipe);
      gl_FragColor = vec4(cooled * uA, cov * uA * wipe);
    }`;
  const WORD_VS = `varying vec2 vUv; varying vec2 vScr; uniform vec2 uRes;
    void main(){ vUv = uv; vec4 p = projectionMatrix * modelViewMatrix * vec4(position, 1.); vScr = p.xy / p.w * 0.5 + 0.5; gl_Position = p; }`;
  const wordUniforms = (bt, f) => ({
    uTex: { value: bt.tex }, uPx: { value: new THREE.Vector2(bt.bw, bt.bh) }, uLines: { value: new THREE.Vector4(...[0, 1, 2, 3].map((i) => bt.lines[i] ?? 9999)) },
    uNL: { value: bt.lines.length || 1 }, uTX: { value: new THREE.Vector2(bt.tx0, bt.tx1) }, uForm: { value: new THREE.Vector2(f[0], f[1]) },
    uTime: { value: 0 }, uA: { value: 0 }, uSplit: { value: 0 }, uGlow: { value: 1 }, uCool: { value: 0 }, uTop: { value: 0 }, uBgMix: { value: 0 },
    uAspect: { value: 1 }, uScaleNow: { value: 1 }, uInk: { value: new THREE.Vector3(0.93, 0.92, 0.96) }, uHot: { value: new THREE.Vector3(1.05, 0.98, 1.08) }, uRes: { value: new THREE.Vector2(1, 1) },
  });
  let W3 = null;   // the words' state: per block textures and meshes, the light particles, the stack

  const PART_VS = `
    attribute vec2 aStart, aTgt, aCtrl, aTm, aSd, aOff; uniform float uTime, uPx, uSize, uSF; uniform vec2 uC;
    varying float vA; varying float vHeat;
    void main(){
      float k = clamp((uTime - aTm.x) / aTm.y, 0., 1.);
      float e = k * k * (3. - 2. * k);
      vec2 inC = uC + (aTgt + aOff - uC) * uSF;
      vec2 a = mix(aStart, aCtrl, e), b = mix(aCtrl, inC, e), p = mix(a, b, e);
      float wob = (1. - e) * step(0.0001, k);
      p += vec2(sin(uTime * 9. + aSd.x * 40.), cos(uTime * 7. + aSd.x * 31.)) * 2.2 * wob;
      float after = uTime - (aTm.x + aTm.y);
      vA = step(0.0001, k) * (1. - smoothstep(0., 0.16, after)) * (0.55 + 0.45 * e);
      vHeat = 1. - e * 0.6;
      gl_PointSize = uPx * uSize * (1. + 0.9 * wob);
      gl_Position = projectionMatrix * modelViewMatrix * vec4(p.x, -p.y, 0., 1.);
    }`;
  const PART_FS = `varying float vA; varying float vHeat;
    void main(){ if (vA < 0.002) discard; float r = length(gl_PointCoord - .5); float a = smoothstep(.5, .1, r);
      vec3 col = mix(vec3(1.2, 0.95, 0.7), vec3(1.6, 0.85, 0.35), vHeat);
      gl_FragColor = vec4(col * a * vA * 0.75, 1.); }`;

  function frontPolygon() {
    // the near face on screen as the words form: the front corners, in order around their centre
    const P = frontIdx.map((i) => vScreen[i]).filter(Boolean);
    const c = P.reduce((s, p) => s.add(p), new THREE.Vector2()).multiplyScalar(1 / Math.max(1, P.length));
    return P.slice().sort((a, b) => Math.atan2(a.y - c.y, a.x - c.x) - Math.atan2(b.y - c.y, b.x - c.x));
  }
  function fitScale(rel, cx, cy, cap, floor) {
    // the largest scale (up to cap) at which every block's box stays inside the near face on screen
    const T2 = frontPolygon(); let s = cap;
    if (T2.length < 3) return s;
    const cen = T2.reduce((a, p) => a.add(p), new THREE.Vector2()).multiplyScalar(1 / T2.length);
    for (let i = 0; i < T2.length; i++) {
      const P = T2[i], Q = T2[(i + 1) % T2.length], ex = Q.x - P.x, ey = Q.y - P.y, L = Math.hypot(ex, ey) || 1, cr = (x, y) => (ex * y - ey * x) / L;
      const sg = Math.sign(cr(cen.x - P.x, cen.y - P.y)) || 1, d0 = sg * cr(cx - P.x, cy - P.y);
      for (const r of rel) for (const [rx, ry] of [[r[0], r[1]], [r[2], r[1]], [r[0], r[3]], [r[2], r[3]]]) { const k = sg * cr(rx, ry); if (k < 0) s = Math.min(s, (d0 - 14) / -k); }
    }
    return Math.max(floor, s);
  }
  function makeWords() {
    if (W3) { for (const b of W3.blocks) { inScene.remove(b.inMesh); topScene.remove(b.topMesh); b.bt.tex.dispose(); b.inMesh.material.dispose(); b.topMesh.material.dispose(); } inScene.remove(W3.points); W3.points.geometry.dispose(); }
    const W = innerWidth, H = innerHeight, S = fullPr();
    const bts = blocks.map((b) => blockTexture(b, S));
    // the four blocks stack inside the crystal, centred on its near face, as large as fits (never above page size)
    const gap = Math.max(6, H * 0.012);
    const hs = bts.map((bt) => bt.bh - PAD * 2), totalH = hs.reduce((a, b) => a + b, 0) + gap * 3;
    const tall = W / H < 1.05, cx = W * 0.5, cy = H * 0.5 * (1 - (tall ? 0.02 : 0.06));
    let yy = cy - totalH / 2;
    const offs = [], rel = [];
    bts.forEach((bt, i) => { const top = yy + (i === 2 ? gap * 0.8 : 0), bx0 = bt.x0 + PAD, bx1 = bt.x0 + bt.bw - PAD, by0 = bt.y0 + PAD;
      offs.push([cx - (bx0 + bx1) / 2, top - by0]); rel.push([-(bx1 - bx0) / 2, top - cy, (bx1 - bx0) / 2, top + hs[i] - cy]); yy += hs[i] + gap; });
    const sF = fitScale(rel, cx, cy, tall ? 0.92 : 0.9, tall ? 0.7 : 0.55);
    // the clear zone (no far edge crosses it), in clip space
    let mnx = 1e9, mny = 1e9, mxx = -1e9, mxy = -1e9;
    for (const r of rel) { mnx = Math.min(mnx, cx + r[0] * sF); mxx = Math.max(mxx, cx + r[2] * sF); mny = Math.min(mny, cy + r[1] * sF); mxy = Math.max(mxy, cy + r[3] * sF); }
    const clear = new THREE.Vector4((mnx - 18) / W * 2 - 1, 1 - (mxy + 14) / H * 2, (mxx + 18) / W * 2 - 1, 1 - (mny - 14) / H * 2);
    for (const m of [tubeBackMat, backMat]) m.uniforms.uClear.value.copy(clear);

    const out = bts.map((bt, bi) => {
      const f = TL.form[blocks[bi].key];
      const inMat = new THREE.ShaderMaterial({ transparent: true, depthWrite: false, depthTest: false, blending: THREE.AdditiveBlending, uniforms: wordUniforms(bt, f), vertexShader: WORD_VS, fragmentShader: WORD_FS });
      const topMat = new THREE.ShaderMaterial({ transparent: true, depthWrite: false, depthTest: false, uniforms: wordUniforms(bt, f), vertexShader: WORD_VS, fragmentShader: WORD_FS,
        blending: THREE.CustomBlending, blendEquation: THREE.AddEquation, blendSrc: THREE.OneFactor, blendDst: THREE.OneMinusSrcAlphaFactor });
      topMat.uniforms.uTop.value = 1;
      const geo = new THREE.PlaneGeometry(1, 1);
      const inMesh = new THREE.Mesh(geo, inMat), topMesh = new THREE.Mesh(geo, topMat);
      inMesh.frustumCulled = topMesh.frustumCulled = false;
      inScene.add(inMesh); topScene.add(topMesh);
      return { bt, inMesh, topMesh, off: offs[bi], cxp: bt.x0 + bt.bw / 2, cyp: bt.y0 + bt.bh / 2 };
    });

    // the light that writes them: sparks from each source to the ink, in reading order
    let total = 0; for (const bt of bts) { for (let i = 3; i < bt.px.length; i += 4) if (bt.px[i] > 110) total++; }
    total /= S * S;   // in page pixels
    const want = MOB ? 4200 : 8000, step = Math.max(1, Math.sqrt(total / want));
    const P = [];
    bts.forEach((bt, bi) => {
      const acc = new Set(), stepPx = step * bt.S;
      for (let y = 0; y < bt.ch; y++) for (let x = 0; x < bt.cw; x++) {
        if (bt.px[(y * bt.cw + x) * 4 + 3] <= 110) continue;
        const gx = Math.floor(x / stepPx), gy = Math.floor(y / stepPx), key = gx * 100003 + gy;
        if (acc.has(key)) continue; acc.add(key);
        const lx = (gx + 0.5) * stepPx / bt.S, ly = (gy + 0.5) * stepPx / bt.S;
        let li = 0; for (let i = 1; i < bt.lines.length; i++) if (ly >= bt.lines[i] - 2) li = i;
        const order = (li + clamp01((lx - bt.tx0) / Math.max(1, bt.tx1 - bt.tx0))) / Math.max(1, bt.lines.length);
        P.push({ bi, x: bt.x0 + lx, y: bt.y0 + ly, order });
      }
    });
    const n = P.length, start = new Float32Array(n * 2), tgt = new Float32Array(n * 2), ctrl = new Float32Array(n * 2), tm = new Float32Array(n * 2), sd = new Float32Array(n * 2), off = new Float32Array(n * 2);
    const r = rng(4242);
    P.forEach((p, i) => {
      const feed = blocks[p.bi].feed.length ? blocks[p.bi].feed : lit;
      const src = litObjs[lit.indexOf(feed[Math.floor(r() * feed.length)])] || litObjs[0];
      const sx = (src ? src.screen.x : cx) + (r() - 0.5) * 46, sy = (src ? src.screen.y : cy) + (r() - 0.5) * 8;
      start.set([sx, sy], i * 2); tgt.set([p.x, p.y], i * 2); off.set(out[p.bi].off, i * 2);
      const ex = cx + (p.x + out[p.bi].off[0] - cx) * sF, ey = cy + (p.y + out[p.bi].off[1] - cy) * sF;
      const mx = (sx + ex) / 2, my = (sy + ey) / 2, dx = ex - sx, dy = ey - sy, L = Math.hypot(dx, dy) || 1;
      const bend = (r() - 0.5) * L * 0.32 + ((src ? src.k : 0) % 2 ? 1 : -1) * L * 0.22;
      ctrl.set([mx - dy / L * bend, my + dx / L * bend - L * 0.12], i * 2);
      const f = TL.form[blocks[p.bi].key];
      tm.set([f[0] + p.order * f[1] + (r() - 0.5) * 0.12, TL.dur[0] + r() * (TL.dur[1] - TL.dur[0])], i * 2);
      sd.set([r(), p.bi], i * 2);
    });
    const g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.BufferAttribute(new Float32Array(n * 3), 3));
    g.setAttribute("aStart", new THREE.BufferAttribute(start, 2)); g.setAttribute("aTgt", new THREE.BufferAttribute(tgt, 2));
    g.setAttribute("aCtrl", new THREE.BufferAttribute(ctrl, 2)); g.setAttribute("aTm", new THREE.BufferAttribute(tm, 2));
    g.setAttribute("aSd", new THREE.BufferAttribute(sd, 2)); g.setAttribute("aOff", new THREE.BufferAttribute(off, 2));
    const pm = new THREE.ShaderMaterial({ transparent: true, depthWrite: false, depthTest: false, blending: THREE.AdditiveBlending,
      uniforms: { uTime: { value: 0 }, uPx: { value: 1 }, uSize: { value: Math.min(3.2, step * 1.1 + 0.9) }, uC: { value: new THREE.Vector2(cx, cy) }, uSF: { value: sF } },
      vertexShader: PART_VS, fragmentShader: PART_FS });
    const points = new THREE.Points(g, pm); points.frustumCulled = false; inScene.add(points);
    W3 = { blocks: out, points, pm, sF, cx, cy, n };
    debug.particles = n; debug.wordScale = +sF.toFixed(3);
  }

  // ---- post: bloom, then this page's own pass (zoom blur, colour split, grain, dither, vignette, the page wipe) ----
  const composer = new EffectComposer(renderer);
  const basePass = new ShaderPass({ uniforms: { tBg: { value: null }, tDiffuse: { value: null } },
    vertexShader: `varying vec2 vUv; void main(){ vUv = uv; gl_Position = vec4(position.xy, 0., 1.); }`,
    fragmentShader: `uniform sampler2D tBg; varying vec2 vUv; void main(){ gl_FragColor = texture2D(tBg, vUv); }` }, "tUnused");
  basePass.uniforms.tBg.value = bgRT.texture;
  composer.addPass(basePass);
  const crystalPass = new RenderPass(crystalFront, camera); crystalPass.clear = false; crystalPass.clearDepth = true;
  composer.addPass(crystalPass);
  const bloom = new UnrealBloomPass(new THREE.Vector2(256, 256), 0.85, 0.55, 0.4);
  composer.addPass(bloom);
  const fin = new ShaderPass({
    uniforms: { tDiffuse: { value: null }, uRes: { value: new THREE.Vector2(1, 1) }, uTime: { value: 0 }, uCA: { value: 0.004 },
      uZoom: { value: 0 }, uGrain: { value: 0.05 }, uFlash: { value: 0 }, uFade: { value: 0 }, uDither: { value: 0.03 }, uVig: { value: 1 }, uBg: { value: new THREE.Vector3() }, uBgMix: { value: 0 } },
    vertexShader: `varying vec2 vUv; void main(){ vUv = uv; gl_Position = vec4(position.xy, 0., 1.); }`,
    fragmentShader: `
      uniform sampler2D tDiffuse; uniform vec2 uRes; uniform float uTime, uCA, uZoom, uGrain, uFlash, uFade, uDither, uVig, uBgMix; uniform vec3 uBg; varying vec2 vUv;
      float h(vec2 p){ return fract(sin(dot(p, vec2(12.9898,78.233)))*43758.5453); }
      float bayer(vec2 p){ vec2 q = mod(floor(p), 4.0); float b = mod(q.x*2.0 + q.y*3.0, 4.0); return (mod(q.x + q.y*4.0 + b*5.0, 16.0) + 0.5)/16.0; }
      void main(){
        vec2 d = vUv - 0.5; float L = length(d);
        vec3 acc = vec3(0.);
        for (int i = 0; i < 9; i++) {
          float s = float(i)/8.0; vec2 uv = 0.5 + d*(1.0 - uZoom*s*0.09);
          vec2 ca = d * uCA * (0.4 + L*2.2);
          acc.r += texture2D(tDiffuse, uv + ca).r; acc.g += texture2D(tDiffuse, uv).g; acc.b += texture2D(tDiffuse, uv - ca).b;
        }
        vec3 col = acc/9.0;
        col *= mix(1.0, smoothstep(1.05, 0.22, L*1.25), uVig);
        col += uFlash * vec3(0.55, 0.68, 1.0) * (1.15 - L);
        col += (h(vUv*uRes + fract(uTime*7.3)*91.) - 0.5) * uGrain * (0.35 + col);
        col += (bayer(gl_FragCoord.xy) - 0.5) * uDither * (0.2 + col);
        // the page colour opens out from the middle, a soft edge
        float asp = uRes.x/uRes.y; vec2 dq = d * vec2(asp, 1.0);
        float Rmax = length(vec2(0.5*asp, 0.5)) + 0.75, Rw = uBgMix * Rmax;
        float wipe = (1.0 - smoothstep(Rw - 0.75, Rw, length(dq))) * step(0.001, uBgMix);
        gl_FragColor = vec4(mix(max(col, 0.0) * uFade, uBg, wipe), 1.0);
      }`,
  });
  composer.addPass(fin);
  const outPass = new ShaderPass({ uniforms: { tDiffuse: { value: null } },
    vertexShader: `varying vec2 vUv; void main(){ vUv = uv; gl_Position = vec4(position.xy, 0., 1.); }`,
    fragmentShader: `uniform sampler2D tDiffuse; varying vec2 vUv;
      vec3 srgb(vec3 c){ c = clamp(c, 0., 1.); return mix(c*12.92, 1.055*pow(c, vec3(1./2.4)) - 0.055, step(0.0031308, c)); }
      void main(){ gl_FragColor = vec4(srgb(texture2D(tDiffuse, vUv).rgb), 1.); }` });
  composer.addPass(outPass);

  // ---- layout: the crystal's corners, faces, facets and edges, and where the words will sit --------------------------
  // Corners as where they land on screen at the click (nx, ny) and a depth weight. Wide screens: three near corners make
  // one big front face, the rest sit further back around the rim. Phones: four near corners make one wide four-sided
  // front (all at one depth, so it is one flat face), the rest sit back, above, below and to the sides.
  const TPL = {
    wide: { nF: 3, F: [[-0.74, 0.45, 1.0], [0.76, 0.47, 0.82], [0.05, -0.8, 1.12]], B: [[0.22, 0.8, 1.0], [-0.93, -0.26, 0.85], [0.93, -0.22, 1.1], [-0.42, 0.84, 0.9], [0.6, -0.8, 1.0]] },
    tall: { nF: 4, F: [[-0.8, 0.5, 1], [0.8, 0.53, 1], [0.78, -0.5, 1], [-0.78, -0.47, 1]], B: [[0.05, 0.86, 1.0], [0.0, -0.85, 1.0], [-0.96, 0.02, 0.9], [0.96, 0.05, 0.9]] },
  };
  const LBL = { wide: [[-0.3, 1], [0.3, 1], [1, -0.1], [0, 1], [0, -1], [0, -1], [0, 1], [0.3, -1]], tall: [[0.2, 1], [-0.2, 1], [-0.2, -1], [0.2, -1], [0, 1], [0, -1], [0, 1], [0, -1]] };
  const tmpCam = camera.clone();
  let hullCen = new THREE.Vector3();
  function buildHull() {
    const pts = anchorsL;
    let hull = null;
    try { hull = new ConvexHull().setFromPoints(pts); } catch (e) { hull = null; }
    const tris = [];
    if (hull) for (const f of hull.faces) { const vs = []; let e = f.edge; do { vs.push(pts.indexOf(e.head().point)); e = e.next; } while (e !== f.edge); for (let i = 1; i + 1 < vs.length; i++) tris.push({ v: [vs[0], vs[i], vs[i + 1]], n: f.normal.clone() }); }
    // triangles lying in one plane are one face: group them, and keep only the outline as edges
    const parent = tris.map((_, i) => i), find = (i) => (parent[i] === i ? i : (parent[i] = find(parent[i])));
    const eKey = (a, b) => Math.min(a, b) * 64 + Math.max(a, b), eTris = new Map();
    tris.forEach((t, ti) => { for (let i = 0; i < 3; i++) { const k = eKey(t.v[i], t.v[(i + 1) % 3]); if (!eTris.has(k)) eTris.set(k, []); eTris.get(k).push(ti); } });
    for (const [, L] of eTris) if (L.length === 2 && tris[L[0]].n.dot(tris[L[1]].n) > 0.9995) parent[find(L[0])] = find(L[1]);
    edges = [];
    for (const [k, L] of eTris) if (!(L.length === 2 && find(L[0]) === find(L[1]))) edges.push({ a: Math.floor(k / 64), b: k % 64 });
    const outline = new Map();   // face group -> its boundary segments
    for (const [k, L] of eTris) for (const ti of L) { const gi = find(ti); if (L.length === 2 && find(L[0]) === find(L[1])) continue; if (!outline.has(gi)) outline.set(gi, []); outline.get(gi).push([pts[Math.floor(k / 64)], pts[k % 64]]); }
    hullCen.set(0, 0, 0); pts.forEach((p) => hullCen.add(p)); hullCen.multiplyScalar(1 / pts.length);
    const segDist = (p, a, b) => { const ab = tV.subVectors(b, a), t = clamp01(tW.subVectors(p, a).dot(ab) / Math.max(1e-9, ab.lengthSq())); return tX.copy(a).addScaledVector(ab, t).distanceTo(p); };
    const tV = new THREE.Vector3(), tW = new THREE.Vector3(), tX = new THREE.Vector3();
    const bdist = (p, gi) => { let m = 1e9; for (const [a, b] of outline.get(gi) || []) m = Math.min(m, segDist(p, a, b)); return m; };
    // each group's depth from its outline to its middle, to grow the frost evenly on big and small faces
    const gMax = new Map();
    tris.forEach((t, ti) => { const gi = find(ti), c = pts[t.v[0]].clone().add(pts[t.v[1]]).add(pts[t.v[2]]).multiplyScalar(1 / 3); gMax.set(gi, Math.max(gMax.get(gi) || 0, bdist(c, gi) * 1.25, 1e-3)); });
    const pos = [], nrm = [], cen = [], dir = [], sb = [], rnd = [], big = [], hh = [], outl = [], gm = [], tilt = [];
    const R2 = rng(77), Cc = new THREE.Vector3();
    tris.forEach((t, ti) => {
      const gi = find(ti), [a, b, c] = t.v.map((i) => pts[i]), n = t.n;
      // heights of the triangle (from each corner to the opposite edge) and which edges are on the face's outline
      const area2 = tV.subVectors(b, a).cross(tW.subVectors(c, a)).length();
      const H3 = [area2 / Math.max(1e-6, b.distanceTo(c)), area2 / Math.max(1e-6, c.distanceTo(a)), area2 / Math.max(1e-6, a.distanceTo(b))];
      const isOut = (i, j) => { const L = eTris.get(eKey(t.v[i], t.v[j])); return !(L && L.length === 2 && find(L[0]) === find(L[1])); };
      const O3 = [isOut(1, 2) ? 1 : 0, isOut(2, 0) ? 1 : 0, isOut(0, 1) ? 1 : 0];
      const Lmax = Math.max(a.distanceTo(b), b.distanceTo(c), c.distanceTo(a)), N = Math.max(2, Math.min(6, Math.round(Lmax / (1.3 * SR))));
      // a jittered triangular grid: interior points wander, points on the triangle's edges stay on them
      const grid = [];
      for (let i = 0; i <= N; i++) { grid.push([]); for (let j = 0; i + j <= N; j++) {
        let u = i / N, v = j / N; const interior = i > 0 && j > 0 && i + j < N;
        if (interior) { const hsh = Math.sin((a.x + b.y * 3 + c.z * 7) * 13.1 + i * 91.7 + j * 47.3) * 43758.5453; const fr = hsh - Math.floor(hsh); u += (fr - 0.5) * 0.55 / N; v += ((fr * 7.13) % 1 - 0.5) * 0.55 / N; }
        const q = new THREE.Vector3().copy(a).addScaledVector(tV.subVectors(b, a), u).addScaledVector(tW.subVectors(c, a), v);
        q.userData = [1 - u - v, u, v]; grid[i].push(q);
      } }
      const emit = (p0, p1, p2) => {
        Cc.copy(p0).add(p1).add(p2).multiplyScalar(1 / 3);
        const rv = R2(), tl = [R2() * 2 - 1, R2() * 2 - 1];
        // shards fly out from the middle, mostly sideways, a little toward the viewer
        const out = Cc.clone().sub(hullCen); out.z *= 0.35; out.normalize();
        const d = out.multiplyScalar(1).addScaledVector(n, 0.35 + rv * 0.3).add(new THREE.Vector3(R2() - 0.5, R2() - 0.5, R2() - 0.5).multiplyScalar(0.5)).normalize();
        [p0, p1, p2].forEach((p, j) => {
          pos.push(p.x, p.y, p.z); nrm.push(n.x, n.y, n.z); cen.push(Cc.x, Cc.y, Cc.z); dir.push(d.x, d.y, d.z);
          sb.push(j === 0 ? 1 : 0, j === 1 ? 1 : 0, j === 2 ? 1 : 0); rnd.push(rv); tilt.push(tl[0], tl[1]);
          big.push(...p.userData); hh.push(...H3); outl.push(...O3); gm.push(gMax.get(gi));
        });
      };
      for (let i = 0; i < N; i++) for (let j = 0; i + j < N; j++) {
        emit(grid[i][j], grid[i + 1][j], grid[i][j + 1]);
        if (i + j < N - 1) emit(grid[i + 1][j], grid[i + 1][j + 1], grid[i][j + 1]);
      }
    });
    const g = new THREE.BufferGeometry();
    const f32 = (a, k) => new THREE.BufferAttribute(new Float32Array(a), k);
    g.setAttribute("position", f32(pos, 3)); g.setAttribute("normal", f32(nrm, 3)); g.setAttribute("aCen", f32(cen, 3)); g.setAttribute("aDir", f32(dir, 3));
    g.setAttribute("aSB", f32(sb, 3)); g.setAttribute("aRnd", f32(rnd, 1)); g.setAttribute("aBig", f32(big, 3)); g.setAttribute("aH", f32(hh, 3)); g.setAttribute("aOut", f32(outl, 3)); g.setAttribute("aGM", f32(gm, 1)); g.setAttribute("aTilt", f32(tilt, 2));
    backMesh.geometry.dispose(); backMesh.geometry = g; frontMesh.geometry = g;
    debug.hull = { corners: pts.length, faces: new Set(tris.map((_, i) => find(i))).size, edges: edges.length, facets: pos.length / 9 };
  }
  function buildTubes() {
    const R3 = rng(5150), labeled = (j) => j < litObjs.length;
    tubesInfo = edges.map((e) => { const lab = labeled(e.a) && labeled(e.b); return { a: e.a, b: e.b, t0: lab ? -10 : TL.tubes[0] + R3() * 0.2, dur: lab ? 1 : 0.75 }; });
    const M = tubesInfo.length, g = new THREE.InstancedBufferGeometry();
    g.setIndex(tubeBase.idx); g.setAttribute("position", tubeBase.pos); g.setAttribute("aU", tubeBase.u); g.setAttribute("aAng", tubeBase.ang);
    const iP = new Float32Array(M * 4);
    tubesInfo.forEach((x, i) => iP.set([0, 0, x.t0, x.dur], i * 4));
    g.setAttribute("iA", new THREE.InstancedBufferAttribute(new Float32Array(M * 3), 3).setUsage(THREE.DynamicDrawUsage));
    g.setAttribute("iB", new THREE.InstancedBufferAttribute(new Float32Array(M * 3), 3).setUsage(THREE.DynamicDrawUsage));
    g.setAttribute("iP", new THREE.InstancedBufferAttribute(iP, 4));
    g.instanceCount = M;
    tubeBack.geometry.dispose(); tubeBack.geometry = g; tubeFront.geometry = g;
    for (const m of [tubeBackMat, tubeFrontMat]) { m.uniforms.uR0.value = 0.028 * SR; m.uniforms.uR1.value = 0.046 * SR; }
    pairs = edges.filter((e) => labeled(e.a) && labeled(e.b)).slice(0, MAXP).map((e) => [e.a, e.b]);
    thrGeo.setDrawRange(0, pairs.length * SEG * 2);
  }
  let pageBg = new THREE.Vector3(0.004, 0.004, 0.006), pageInkS = new THREE.Vector3(0.93, 0.92, 0.96);
  const cssRGB = (str) => { const m = /rgba?\(([^)]+)\)/.exec(str || ""); if (!m) return null; const p = m[1].split(/[ ,/]+/).filter(Boolean).map(parseFloat); return new THREE.Vector3(p[0] / 255, p[1] / 255, p[2] / 255); };
  function cssLinear(str) { const c = new THREE.Color(); try { const m = /rgba?\(([^)]+)\)/.exec(str); if (m) { const p = m[1].split(/[ ,/]+/).filter(Boolean).map(parseFloat); c.setRGB(p[0] / 255, p[1] / 255, p[2] / 255, THREE.SRGBColorSpace); } else c.setStyle(str); } catch (e) {} return new THREE.Vector3(c.r, c.g, c.b); }
  function pageColors() {
    let bg = page.bg ? page.bg() : "";
    if (!bg) { let el = T.wordA; while (el) { const b = getComputedStyle(el).backgroundColor; if (b && !/rgba\(.*,\s*0\)$/.test(b) && b !== "transparent") { bg = b; break; } el = el.parentElement || (el.getRootNode && el.getRootNode().host) || null; } }
    if (!bg) bg = getComputedStyle(document.body).backgroundColor || "rgb(11,10,16)";
    pageBg = cssLinear(bg); pageInkS = cssRGB(getComputedStyle(T.titleA).color) || pageInkS;
  }
  function layout() {
    const W = innerWidth, H = innerHeight;
    renderer.setPixelRatio(fullPr()); renderer.setSize(W, H, false);
    const pr = fxPr();
    composer.setPixelRatio(pr); composer.setSize(W, H);
    bgRT.setSize(Math.round(W * pr), Math.round(H * pr));
    fin.uniforms.uRes.value.set(W * pr, H * pr);
    for (const m of [backMat, frontMat]) m.uniforms.uRes.value.set(W, H);
    camera.aspect = W / H; camera.updateProjectionMatrix(); tmpCam.aspect = W / H;
    ortho.left = 0; ortho.right = W; ortho.top = 0; ortho.bottom = -H; ortho.updateProjectionMatrix();
    poseCamera(tmpCam, TL.flow);
    const th = Math.tan(tmpCam.fov * Math.PI / 360), asp = W / H, wide = asp > 1.05, tpl = wide ? TPL.wide : TPL.tall;
    SR = DC * th / 3.73;
    const depth = 0.42 * DC * th;
    const NV = Math.max(tpl.nF + (wide ? 1 : 2), Math.min(tpl.F.length + tpl.B.length, litObjs.length));
    frontIdx = Array.from({ length: tpl.nF }, (_, i) => i);
    anchorsL = [...tpl.F, ...tpl.B].slice(0, NV).map(([nx, ny, w], j) => {
      const z = (j < tpl.nF ? 1 : -1) * depth * w, d = DC - z; return new THREE.Vector3(nx * d * th * asp, ny * d * th, z); });
    buildHull(); buildTubes();
    const tf = TL.form.wordA[0] + 0.2;
    poseCamera(tmpCam, tf); rigAt(tf);
    vScreen = anchorsL.map((p) => { const v = RIG.localToWorld(p.clone()).project(tmpCam); return new THREE.Vector2((v.x * 0.5 + 0.5) * W, (0.5 - v.y * 0.5) * H); });
    const wPx = wide ? Math.min(290, W * 0.2) : W * 0.42, lbl = wide ? LBL.wide : LBL.tall;
    litObjs.forEach((o) => {
      const j = o.k, d = DC - anchorsL[j].z, back = j >= tpl.nF;
      o.screen.copy(vScreen[j]);
      o.width = (wPx / W) * 2 * d * th * asp * (back ? 0.88 : 1);
      o.hwN = (wPx * (back ? 0.88 : 1) / W); o.hhN = o.hwN * asp * (176 / 1024);
      const L = lbl[j] || [0, 1];
      o.lblOff.set(L[0] * (Math.abs(L[1]) > 0.5 ? 0.4 * o.hwN : o.hwN + 0.04), L[1] * (o.hhN + 0.05));
      o.size = 0.62 * SR * (back ? 0.9 : 1);
    });
    pageColors();
    fin.uniforms.uBg.value.copy(pageBg);
    makeWords();
    for (const b of W3.blocks) for (const m of [b.inMesh.material, b.topMesh.material]) { m.uniforms.uInk.value.copy(pageInkS); m.uniforms.uAspect.value = W / H; }
  }

  // ---- one frame at time t ------------------------------------------------------------------------------------------
  const fwdV = new THREE.Vector3(), tmpV = new THREE.Vector3(), cenV = new THREE.Vector3(), tmpP = new THREE.Vector3(), tmpQ = new THREE.Vector3(), tmpR = new THREE.Vector3(), tmpL = new THREE.Vector3();
  const vW = Array.from({ length: 10 }, () => new THREE.Vector3());
  const feedNames = WK.groups.map((g) => String(g.name).toUpperCase()).filter(Boolean);
  if (!feedNames.length) feedNames.push("ORACLE");
  let lastHud = "";
  const nodeOf = (j) => (j < litObjs.length ? litObjs[j].node.position : vW[j]);
  function labelPos(o, vw, fwd, out) {
    tmpP.copy(vw).project(camera);
    const nx = Math.min(1 - o.hwN - 0.03, Math.max(-1 + o.hwN + 0.03, tmpP.x + o.lblOff.x));
    const ny = Math.min(1 - o.hhN - 0.1, Math.max(-1 + o.hhN + 0.08, tmpP.y + o.lblOff.y));
    const d = tmpQ.copy(vw).sub(camera.position).dot(fwd);
    const ray = tmpR.set(nx, ny, 0.5).unproject(camera).sub(camera.position).normalize();
    return out.copy(camera.position).addScaledVector(ray, Math.max(0.1, d) / Math.max(0.05, ray.dot(fwd)));
  }
  let warming = false;
  function frame(t) {
    const fpr = fxPr();
    rigAt(t);
    const Cm = poseCamera(camera, t);
    sky.position.copy(camera.position);
    const intake = 1 - smooth(TL.stop - 0.15, TL.stop + 0.25, t);
    const sh = smooth(TL.shatter[0], TL.shatter[1], t);
    const shLin = clamp01((t - TL.shatter[0]) / (TL.shatter[1] - TL.shatter[0]));
    const s0 = TL.settle[0], s1 = TL.settle[1];
    const glowDown = 1 - smooth(s0 - 0.2, s0 + 0.9, t);

    // space
    const su = sky.material.uniforms; su.uTime.value = t; su.uGlow.value = 0.12 + 0.88 * glowDown;
    su.uPulse.value = Math.exp(-Math.pow((t - TL.ignite - 0.05) / 0.16, 2)) * 0.7 + Math.exp(-Math.pow((t - TL.shatter[0] - 0.08) / 0.2, 2)) * 0.35;
    stars.uniforms.uTime.value = t; stars.uniforms.uPx.value = fpr; stars.uniforms.uAlpha.value = 0.4 + 0.6 * glowDown;
    debrisMat.uniforms.uTime.value = t * (0.4 + 0.6 * intake);
    debrisMat.uniforms.uDim.value = (0.55 + 0.45 * intake) * (0.35 + 0.65 * glowDown); debrisMat.uniforms.uGlow.value = glowDown;
    const dimAfter = 0.08 + 0.92 * intake;
    for (const m of [titles.material, frags.material]) { m.uniforms.uTime.value = t; m.uniforms.uDim.value = dimAfter * smooth(TL.fadeIn[0], TL.fadeIn[1] + 0.3, t) * glowDown; m.uniforms.uGlitch.value = intake; }
    glyphMat.uniforms.uTime.value = t; glyphMat.uniforms.uPx.value = fpr; glyphMat.uniforms.uDim.value = dimAfter * 0.9 * glowDown;

    // the crystal's corners in the world
    for (let j = 0; j < anchorsL.length; j++) { vW[j].copy(anchorsL[j]); RIG.localToWorld(vW[j]); }
    const glassAmt = smooth(TL.tubes[0] + 0.25, TL.tubes[1] + 0.35, t);

    // the lit items fly from the stream to their corners; labels settle just outside; all go out as it breaks
    const fwd = fwdV.set(0, 0, -1).applyQuaternion(camera.quaternion);
    cenV.set(0, 0, 0);
    const lblOut = smooth(TL.shatter[0] - 0.2, TL.shatter[0] + 0.4, t);
    const nodeOut = smooth(TL.shatter[0] + 0.05, TL.shatter[0] + 0.5, t);
    const nodeFlash = Math.exp(-Math.pow((t - TL.shatter[0] - 0.06) / 0.12, 2));
    litObjs.forEach((o) => {
      const ig = smooth(TL.ignite + o.k * 0.07, TL.ignite + 0.35 + o.k * 0.07, t);
      const mv = easeInOut((t - TL.ignite) / 0.6);
      o.node.position.lerpVectors(o.start, vW[o.k], mv);
      labelPos(o, vW[o.k], fwd, tmpL);
      o.grp.position.lerpVectors(o.start, tmpL, mv);
      o.grp.quaternion.copy(camera.quaternion);
      const w = o.width * (0.75 + 0.25 * ig);
      o.plane.scale.set(w, w, 1);
      o.mat.uniforms.uHeat.value = ig; o.mat.uniforms.uTime.value = t;
      o.mat.uniforms.uA.value = (0.6 + 0.4 * ig) * (1 - lblOut) * smooth(TL.fadeIn[0], TL.fadeIn[1], t);
      o.glow.material.opacity = ig * 0.26 * (1 - 0.55 * smooth(TL.flow, TL.flow + 1.2, t)) * (1 - lblOut);
      o.glow.scale.set(w * 1.25, w * 0.42, 1);
      const tw = 1 + 0.12 * Math.sin(t * 3.1 + o.k * 1.7);
      o.star.material.opacity = ig * (1 - nodeOut);
      o.star.scale.setScalar(o.size * (1.6 - 0.6 * ig) * tw * (1 + 1.4 * nodeFlash));
      cenV.add(o.node.position);
    });
    cenV.multiplyScalar(1 / Math.max(1, litObjs.length));

    // threads, then the ring
    const draw = smooth(TL.lines[0], TL.lines[1], t), tubeGrow = smooth(TL.tubes[0], TL.tubes[1], t);
    pairs.forEach((p, pi) => {
      const a = nodeOf(p[0]), b = nodeOf(p[1]);
      for (let s = 0; s < SEG; s++) for (let e = 0; e < 2; e++) {
        const u = (s + e) / SEG, o = ((pi * SEG + s) * 2 + e) * 3;
        tmpV.lerpVectors(a, b, u); const sag = Math.sin(u * Math.PI) * 0.3 * (1 - tubeGrow);
        tmpV.addScaledVector(fwd, sag * 0.6); tmpV.y -= sag * 0.25;
        thrPos[o] = tmpV.x; thrPos[o + 1] = tmpV.y; thrPos[o + 2] = tmpV.z;
      }
    });
    thrGeo.attributes.position.needsUpdate = true;
    thrMat.uniforms.uDraw.value = draw; thrMat.uniforms.uTime.value = t;
    thrMat.uniforms.uA.value = draw * (1 - smooth(TL.tubes[0] + 0.15, TL.tubes[1] + 0.1, t));
    const rp = clamp01((t - TL.ignite) / 0.7);
    ring.visible = rp > 0 && rp < 1;
    ring.position.copy(cenV); ring.quaternion.copy(camera.quaternion);
    const rs = 1 + 14 * easeOut(rp); ring.scale.set(rs, rs, 1); ringMat.uniforms.uP.value = rp > 0 && rp < 1 ? easeOut(rp) : 1;

    // the glass edges
    const tg = tubeBack.geometry;
    if (tubesInfo.length && t > TL.ignite) {
      const iA = tg.attributes.iA.array, iB = tg.attributes.iB.array;
      tubesInfo.forEach((x, i) => { const a = nodeOf(x.a), b = nodeOf(x.b); iA[i * 3] = a.x; iA[i * 3 + 1] = a.y; iA[i * 3 + 2] = a.z; iB[i * 3] = b.x; iB[i * 3 + 1] = b.y; iB[i * 3 + 2] = b.z; });
      tg.attributes.iA.needsUpdate = true; tg.attributes.iB.needsUpdate = true;
    }
    const tubeA = 1 - smooth(TL.shatter[0] - 0.02, TL.shatter[0] + 0.28, t);
    for (const m of [tubeBackMat, tubeFrontMat]) { const u = m.uniforms; u.uTime.value = t; u.uGlass.value = glassAmt; u.uRadMul.value = tubeGrow; u.uA.value = t > TL.ignite ? tubeA : 0; }
    const fill = clamp01((t - TL.faces[0]) / (TL.faces[1] - TL.faces[0]));
    tubeFrontMat.uniforms.uA.value *= smooth(TL.faces[0] + 0.15, TL.faces[1] - 0.2, t);
    tubeBack.visible = t > TL.ignite && tubeA > 0.001; tubeFront.visible = tubeBack.visible && fill > 0;

    // the faces: frost in, bend the words (hardest while they form), then break
    const formed = smooth(TL.form.wordA[0], TL.form.titleT[0] + 1.6, t);
    for (const m of [backMat, frontMat]) { const u = m.uniforms; u.uFill.value = fill; u.uA.value = fill > 0 ? 1 : 0; u.uTime.value = t; u.uShatter.value = shLin;
      u.uScale.value = SR; u.uRefr.value = 0.08 + 0.05 * (1 - fill); u.uFacet.value = (0.03 - 0.009 * formed) * (1 - 0.5 * sh); u.uDisp.value = 0.5 - 0.1 * formed; }
    backMesh.matrix.copy(RIG.matrixWorld); frontMesh.matrix.copy(RIG.matrixWorld);
    backMesh.visible = fill > 0 && shLin < 0.999; frontMesh.visible = backMesh.visible;

    // the words
    if (W3) {
      const pu = W3.pm.uniforms; pu.uTime.value = t; pu.uPx.value = fpr;
      W3.points.visible = t > TL.form.wordA[0] - 0.05 && t < TL.form.titleT[0] + TL.form.titleT[1] + 1.2;
      const inA = 1 - smooth(TL.shatter[0] + 0.05, TL.shatter[0] + 0.45, t);
      const topIn = smooth(TL.shatter[0] - 0.02, TL.shatter[0] + 0.32, t);
      const cool = smooth(s0, s0 + 1.0, t), bgMix = smooth(s0 + 0.3, s0 + 1.4, t);
      const shimmer = 1 + 0.06 * Math.sin(t * 5.3);
      W3.blocks.forEach((b, bi) => {
        // drop: from the stack in the crystal to the exact place on the page, growing to page size
        const gs = TL.drop[0] + bi * 0.07, ge = TL.drop[1] - (3 - bi) * 0.05;
        const gk = clamp01((t - gs) / (ge - gs));
        const g = gk * gk * gk * (gk * (gk * 6 - 15) + 10);
        const hx = clamp01(gk / 0.84), hy = clamp01((gk - 0.12) / 0.88);
        const gx = hx * hx * hx * (hx * (hx * 6 - 15) + 10), gy = hy * hy * hy * (hy * (hy * 6 - 15) + 10);
        const sc = W3.sF + (1 - W3.sF) * g;
        const px = W3.cx + (b.cxp + b.off[0] * (1 - gx) - W3.cx) * sc, py = W3.cy + (b.cyp + b.off[1] * (1 - gy) - W3.cy) * sc;
        for (const m of [b.inMesh, b.topMesh]) { m.position.set(px, -py, 0); m.scale.set(b.bt.bw * sc, b.bt.bh * sc, 1); }
        const ui = b.inMesh.material.uniforms, ut = b.topMesh.material.uniforms;
        ui.uTime.value = ut.uTime.value = t;
        // inside: hot, split by the crystal's light
        ui.uA.value = inA * (bi % 2 ? 0.62 : 0.44) * shimmer; ui.uSplit.value = 3.2 + 1.2 * Math.sin(t * 2.1 + bi); ui.uGlow.value = 0.3;
        b.inMesh.visible = inA > 0.002 && t > TL.form.wordA[0];
        // out: still glowing with an offset colour split, then the glow cools to ink
        const split = (2.6 * (1 - smooth(TL.drop[0] + 0.3, s0 + 0.9, t)) + 1.4) * (1 - cool);
        ut.uA.value = topIn; ut.uSplit.value = split; ut.uGlow.value = (1.5 + 0.9 * (1 - g)) * (1 - cool) + 0.12 * (1 - bgMix); ut.uCool.value = cool * 0.999; ut.uBgMix.value = bgMix;
        ut.uHot.value.set(1.06, 0.97 - 0.05 * (1 - g), 0.94 + 0.06 * g);
        b.topMesh.visible = topIn > 0.002;
      });
    }

    // post
    const F = fin.uniforms;
    F.uTime.value = t;
    F.uZoom.value = clamp01(Cm.speed / 40) * 0.5 * intake;
    F.uCA.value = (0.002 + 0.006 * clamp01(Cm.speed / 45) + 0.022 * Math.exp(-Math.pow((t - TL.ignite - 0.04) / 0.12, 2)) + 0.01 * Math.exp(-Math.pow((t - TL.shatter[0] - 0.1) / 0.18, 2))) * (1 - smooth(s0, s0 + 0.8, t));
    F.uFlash.value = Math.exp(-Math.pow((t - TL.ignite - 0.02) / 0.05, 2)) * 0.24 + Math.exp(-Math.pow((t - TL.shatter[0] - 0.04) / 0.06, 2)) * 0.08;
    F.uFade.value = smooth(TL.fadeIn[0], TL.fadeIn[1], t);
    const settle = smooth(s0, s1, t);
    F.uGrain.value = 0.06 * (1 - settle); F.uDither.value = 0.035 * (1 - settle); F.uVig.value = 1 - smooth(s0 + 0.4, s1, t);
    F.uBgMix.value = smooth(s0 + 0.3, s0 + 1.4, t);
    bloom.strength = (0.85 + 0.55 * Math.exp(-Math.pow((t - TL.ignite) / 0.25, 2))) * (1 - 0.95 * smooth(s0, s0 + 0.9, t));

    // render: space, the far glass, the lit items and the words in the crystal into bgRT; the near glass over it, post;
    // then the words that have left the crystal, on top at full resolution
    renderer.setRenderTarget(bgRT); renderer.setClearColor(0x000000, 1); renderer.clear(true, true, true);
    renderer.render(scene, camera);
    renderer.render(crystalBack, camera);
    renderer.render(glowScene, camera);
    renderer.clearDepth(); renderer.render(inScene, ortho);
    renderer.setRenderTarget(null);
    composer.render();
    renderer.setRenderTarget(null); renderer.clearDepth(); renderer.render(topScene, ortho);

    if (warming) return;
    // the overlay lets go: the page underneath already shows the same words in the same places
    const let0 = TL.end - 0.5;
    root.style.opacity = String(1 - smooth(let0, TL.end, t));
    if (page.set) page.set(t >= let0 ? 1 : 0, smooth(let0, TL.end, t));
    skipEl.style.opacity = String(0.8 * (1 - smooth(s0, s0 + 0.5, t)));

    // hud
    const st = t < TL.stop - 0.05 ? "Reading" : t < TL.flow ? "It clicks" : t < TL.shatter[0] ? "Taking shape" : "Done";
    let parts, sep;
    if (t < TL.stop) { const i = Math.floor(t * 14) % feedNames.length; parts = [feedNames[i], feedNames[(i * 7 + 3) % feedNames.length]]; sep = "//"; }
    else { parts = lit.map((it) => labelOf(it).who.toUpperCase()); sep = "+"; }
    const hk = st + "|" + parts.join(sep);
    if (hk !== lastHud) {
      hudSt.textContent = st; hudFeed.textContent = "";
      parts.forEach((x, i) => { if (i) { const d = document.createElement("span"); d.className = "dim"; d.textContent = " " + sep + " "; hudFeed.append(d); } hudFeed.append(x); });
      lastHud = hk;
    }
    hud.style.opacity = String(smooth(0.5, 1.1, t) * (1 - smooth(TL.shatter[0], TL.shatter[0] + 0.5, t)));
  }

  // ---- playback -------------------------------------------------------------------------------------------------------
  let raf = 0, t0 = 0, playing = false, entered = false, prevOverflow = "", lastT = 0;
  const onKey = (e) => { if (e.key === "Escape" && playing) finish(); };
  const onResize = () => { if (entered) { layout(); if (!playing) frame(lastT); } };
  function enter() {
    if (entered) return; entered = true;
    root.hidden = false; root.style.opacity = "1";
    prevOverflow = document.documentElement.style.overflow; document.documentElement.style.overflow = "hidden";
    try { scrollTo(0, 0); } catch (e) {}
    addEventListener("keydown", onKey); addEventListener("resize", onResize);
  }
  function leave() {
    entered = false; root.hidden = true; root.style.opacity = "";
    document.documentElement.style.overflow = prevOverflow;
    removeEventListener("keydown", onKey); removeEventListener("resize", onResize);
    if (page.reset) page.reset();
  }
  function play() {
    cancelAnimationFrame(raf);
    enter(); if (page.set) page.set(0, 0); layout();
    playing = true; debug.state = "playing"; debug.frames = [];
    let last = 0; t0 = 0;
    const tick = (now) => {
      if (!t0) t0 = now;
      const t = (now - t0) / 1000;
      if (last) debug.frames.push(now - last); last = now;
      lastT = Math.min(t, TL.end); frame(lastT);
      if (t >= TL.end) { finish(); return; }
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
  }
  function finish() {
    const was = playing || entered;
    cancelAnimationFrame(raf); playing = false; leave();
    debug.state = "rest";
    if (was && opts.onDone) opts.onDone();
  }
  root.addEventListener("pointerdown", (e) => { if (e.target === skipEl) return; finish(); });
  skipEl.addEventListener("click", (e) => { e.stopPropagation(); finish(); });
  function renderAt(t) { enter(); if (!renderAt.laid) { if (page.set) page.set(0, 0); layout(); renderAt.laid = true; } lastT = t; frame(t); debug.state = "frame"; }
  // compile every shader before the first real frame, so nothing stalls mid-show when a new piece first appears
  try { warming = true; layout(); for (const t of [5.3, 7.2, TL.shatter[0] + 0.2]) frame(t); } catch (e) { } finally { warming = false; }
  const api = { play, finish, renderAt, frame, layout, playing: () => playing, end: TL.end, root };
  Object.assign(debug, { state: "ready", end: TL.end, play, skip: finish, renderAt, lit: lit.map((it) => labelOf(it).who) });
  return api;
}
