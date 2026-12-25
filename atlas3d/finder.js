/* ---------- find an asteroid or comet ----------
Every object of JPL's Small-Body Database that the screening reached (data release v0.2, part D): a search over their names
and designations, the object on its orbit (two-body propagation of its SBDB elements, like the other small bodies), and its
cheapest transfer from and to Earth, Mars and Ceres. The files sit on Hugging Face next to the daily snapshots
(engine/finder_files.py): a manifest of name prefixes, one small index file per prefix, and object files of about 250
objects. "Show the flight" solves the transfer again between the drawn orbits for the published date and flight time. */
const FIND = { base: new URLSearchParams(location.search).get('finderbase') ||
               'https://huggingface.co/datasets/Deep-Space-Strategy/solmaps-transfers/resolve/main/api/v1/objects/',
               keys: null, shards: {}, files: {}, mesh: null, line: null, lastJd: null, seq: 0 };
const FIND_EXAMPLES = [['2026 QQ8', '2026qq8', 'the cheapest from Earth'], ['Apophis', 'apophis', 'Earth flyby in 2029'],
  ['2024 YR4', '2024yr4', 'briefly an impact risk'], ['Phaethon', 'phaethon', 'parent of the Geminids'], ["Halley's Comet", '1p', 'every 76 years'],
  ['2022 OL70', '2022ol70', 'the cheapest from Mars']];
const FIND_CLASS = { MBA: 'main-belt asteroid', IMB: 'inner main-belt asteroid', OMB: 'outer main-belt asteroid', APO: 'near-Earth asteroid (Apollo)',
  ATE: 'near-Earth asteroid (Aten)', AMO: 'near-Earth asteroid (Amor)', IEO: 'near-Earth asteroid (Atira)', MCA: 'Mars-crosser', TJN: 'Jupiter Trojan',
  CEN: 'Centaur', TNO: 'trans-Neptunian object', JFc: 'Jupiter-family comet', HTC: 'Halley-type comet', ETc: 'Encke-type comet',
  CTc: 'Chiron-type comet', COM: 'comet', AST: 'asteroid', PAR: 'comet, near-parabolic' };
const FIND_HUBS = [['earth', 'Earth'], ['mars', 'Mars'], ['ceres', 'Ceres']];
const findNorm = s => s.toLowerCase().replace(/[^0-9a-z]/g, '');
const findJSON = async u => { const r = await fetch(u); if (!r.ok) throw new Error(r.status); return r.json(); };
async function findKeys() {
  if (!FIND.keys) FIND.keys = Object.keys((await findJSON(FIND.base + 'index/manifest.json')).keys);
  return FIND.keys;
}
async function findLookup(q) {                       // matching objects for a typed text, brightest (largest) first
  q = findNorm(q); if (q.length < 2) return { res: [], more: false };
  const keys = await findKeys(), set = new Set(keys); let k = null;
  for (let L = Math.min(q.length, 10); L >= 2 && !k; L--) if (set.has(q.slice(0, L))) k = q.slice(0, L);
  const more = keys.some(x => x.length > q.length && x.startsWith(q));     // longer prefixes not loaded: type on
  if (!k) return { res: [], more };
  if (!FIND.shards[k]) FIND.shards[k] = await findJSON(FIND.base + `index/${k}.json`);
  const seen = new Set(), res = [];
  const hits = FIND.shards[k].filter(e => e[5].startsWith(q)).sort((a, b) => (b[5] === q) - (a[5] === q) || (a[2] ?? 99) - (b[2] ?? 99));
  for (const e of hits) if (!seen.has(e[0]) && res.length < 12) { seen.add(e[0]); res.push(e); }
  return { res, more };
}
/* Everything else on the site, searched on the page itself: bodies of the map, spacecraft, and the moons of the Moons view.
Each entry: name, what it is, words to match, rank (planets first) and what a click does. */
async function findLocal() {
  if (FIND.local) return FIND.local;
  const L = [], add = (n, what, rank, go, extra = []) => L.push({ n, what, rank, go, w: [...new Set([n, ...n.split(/[\s()\/-]+/), ...extra].map(findNorm).filter(Boolean))] });
  add('Sun', 'centre of the map', 0, () => { select(null); resetView(); });
  const KIND = { planet: ['planet', 0], dwarf: ['dwarf planet', 1], moon: ['moon', 2], asteroid: ['asteroid', 3], population: ['region', 4], lagrange: ['balance point', 5] };
  for (const b of BODIES) { const [k, r] = KIND[b.type] || [b.type, 6];
    add(b.name, b.type === 'moon' ? `moon of ${BY[b.parent].name}` : b.iau === false ? 'dwarf planet candidate' : k, r, () => select(b.id), [b.id]); }
  for (const m of LIVE_REG.missions) add(m.name, 'spacecraft', 2, () => liveSelect(m.id), [m.short || '']);
  try {                                              // constellations and named stars open in the Stars view
    const D = await stLoad(), home = {}; for (const c of Object.values(D.con)) { add(c.name, c.id === 'dipper' || c.id === 'zodiac' ? 'stars' : 'constellation', 3, () => stOpen(true, c.slug), [c.en.replace(/^the /, '')]); if (c.id !== 'zodiac') for (const i of c.stars) home[i] = home[i] || c; }
    for (const i in home) if (!/\d|^(Alpha|Beta|Gamma|Delta|Epsilon|Zeta|Eta|Theta|Iota|Kappa|Lambda|Mu|Nu|Xi|Omicron|Pi|Rho|Sigma|Tau|Upsilon|Phi|Chi|Psi|Omega) /.test(D.name[i])) add(D.name[i], `star in ${home[i].name}`, 5, async () => { await stOpen(true, home[i].slug); stStar(+i, true); });
  } catch (e) {}
  try {                                              // the small moons open in the Moons view
    const M = await findJSON('moons.json'), have = new Set(BODIES.filter(b => b.type === 'moon').map(b => b.parent + '|' + b.name));
    for (const [pid, v] of Object.entries(M.planets)) for (const m of v.moons) if (!have.has(pid + '|' + m.n))
      add(m.n, `moon of ${v.name}`, 4, async () => { await moOpen(true, pid); moPick(m.c, true); });
    FIND.local = L;
  } catch (e) {}                                     // without the moons this time; the next search tries again
  return L;
}
function findTypo(a, b) {                            // edits between two words (a swap of neighbours counts once), for "ploto"
  const D = Array.from({ length: a.length + 1 }, (_, i) => [i]); for (let j = 0; j <= b.length; j++) D[0][j] = j;
  for (let i = 1; i <= a.length; i++) for (let j = 1; j <= b.length; j++) {
    D[i][j] = Math.min(D[i - 1][j] + 1, D[i][j - 1] + 1, D[i - 1][j - 1] + (a[i - 1] !== b[j - 1]));
    if (i > 1 && j > 1 && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1]) D[i][j] = Math.min(D[i][j], D[i - 2][j - 2] + 1);
  }
  return D[a.length][b.length];
}
async function findOnSite(q) {                       // { hits: names starting with the text, near: close spellings }
  q = findNorm(q); if (q.length < 2) return { hits: [], near: [] };
  const L = await findLocal(), by = (a, b) => b.x - a.x || a.o.rank - b.o.rank || a.o.n.localeCompare(b.o.n, 'en', { numeric: true });
  const hits = L.filter(o => o.w.some(w => w.startsWith(q))).map(o => ({ o, x: o.w.includes(q) })).sort(by).slice(0, 8).map(h => h.o);
  const tol = q.length >= 8 ? 2 : 1, near = hits.length || q.length < 4 || /\d/.test(q) ? [] :
    L.map(o => ({ o, x: -Math.min(...o.w.filter(w => w.length > 3).map(w => findTypo(q, w)), 9) })).filter(h => h.x >= -tol).sort(by).slice(0, 4).map(h => h.o);
  return { hits, near };
}
function findGo(o) { state.find = false; o.go(); }
const FIND_ONMAP = { 20000001: 1, 20000004: 1, 20000016: 1, 20134340: 1, 20136199: 1, 20136108: 1, 20136472: 1, 20225088: 1, 20050000: 1, 20090482: 1, 20120347: 1 };   // catalogue entries of bodies with a name as id
const findTwin = e => FIND_ONMAP[e[0]] || (e[0] > 2e7 && BY[String(e[0] - 2e7)]);
function findShort(n) { return n.replace(/^\((.*)\)$/, '$1').replace(/^(\d+)\s+([^(]+?)\s*\(.*\)$/, '$1 $2'); }
async function findPick(e) {                         // e: an index entry [spkid, name, H, class, neo, word, file]
  if (!FIND.files[e[6]]) FIND.files[e[6]] = await findJSON(FIND.base + `obj/${e[6]}.json`);
  const rec = FIND.files[e[6]][String(e[0])]; if (!rec) return;
  const el = rec.el;
  BY.find = { id: 'find', name: findShort(rec.n), type: 'found', rec, spkid: e[0],
              orbit: { elements: { a_au: el[0], e: el[1], i_deg: el[2], node_deg: el[3], arg_peri_deg: el[4], M_deg: el[5], epoch_jd_tdb: el[6] } } };
  if (!FIND.mesh) {
    FIND.mesh = new THREE.Mesh(new THREE.SphereGeometry(0.11, 16, 12), new THREE.MeshBasicMaterial({ color: 0x9fe3ff }));
    FIND.mesh.userData.id = 'find'; scene.add(FIND.mesh);
    FIND.line = new THREE.Line(new THREE.BufferGeometry().setFromPoints(Array.from({ length: 181 }, () => new THREE.Vector3())),
                               new THREE.LineBasicMaterial({ color: 0x9fe3ff, transparent: true, opacity: 0.7 }));
    scene.add(FIND.line); objs.find = { mesh: FIND.mesh, r: 0.11, kind: 'found' };
  }
  if (!labels.find) makeLabel('find', BY.find.name, false); else labels.find.firstChild.textContent = BY.find.name;
  FIND.lastJd = null; findUpdate();
  state.find = false; select('find');
  try { history.replaceState(null, '', '#find=' + encodeURIComponent(e[5])); } catch (x) {}   // shareable: the matched word
}
function findUpdate() {                              // keep the found object and its orbit on the date shown
  if (!BY.find || FIND.lastJd === state.jd) return; FIND.lastJd = state.jd;
  const p = helio(BY.find, state.jd); if (!p) return;
  const v = S(p); FIND.mesh.position.copy(v); pos3.find = v;
  const pts = orbitPts(BY.find, state.jd), arr = FIND.line.geometry.attributes.position.array;
  pts.forEach((q, i) => { const w = S(q); arr[i * 3] = w.x; arr[i * 3 + 1] = w.y; arr[i * 3 + 2] = w.z; });
  FIND.line.geometry.attributes.position.needsUpdate = true;
}
(function findLoop() { findUpdate(); requestAnimationFrame(findLoop); })();
const findDate = day => isoOf(2461345.5 + day);
const findDur = d => d > 730 ? `${(d / 365.25).toFixed(1)} years` : `${Math.round(d)} days`;
function findSearchBox(val) {
  return `<label class="findbox">Find anything on the map<input type="search" id="findQ" placeholder="e.g. Mars, Titan, Voyager, Apophis" autocomplete="off" value="${esc(val || '')}"></label>
    <div id="findRes" class="findres" role="listbox"></div>`;
}
function findPanel() {
  return `<div><h2>Find</h2>
    <p class="caveat">Planets, moons, dwarf planets, constellations, spacecraft and ${'1,578,679'} asteroids and comets.</p>
    ${findSearchBox('')}
    <h3>Planets and Pluto</h3><div class="list">${BODIES.filter(b => b.type === 'planet' || b.id === 'pluto').map(b => `<button type="button" data-findbody="${esc(b.id)}">${esc(b.name)}</button>`).join('')}</div>
    <h3>Asteroids and comets to try</h3><div class="list findex">${FIND_EXAMPLES.map(([t, q, why]) => `<button type="button" data-findq="${q}">${esc(t)}<small>${esc(why)}</small></button>`).join('')}</div>
    <p class="caveat">Asteroids and comets come from JPL's Small-Body Database, as far as the solmaps screening reaches, with the cheapest transfer from and to Earth, Mars and Ceres between 2026 and 2100. The screening ranks objects: it moves them on two-body orbits from their catalogue elements, which drift over decades and ignore close encounters. Source: data release v0.2, part D (<a href="data.html#screening">Data page</a>).</p></div>`;
}
function findCard(b) {
  const r = b.rec, el = r.el, cls = FIND_CLASS[r.c] || r.c || (r.k[0] === 'c' ? 'comet' : 'asteroid');
  const size = r.d ? `${r.d < 10 ? r.d.toFixed(2) : Math.round(r.d)} km across` : r.H != null
    ? (() => { const d = p => 1329 / Math.sqrt(p) * Math.pow(10, -r.H / 5); const f = x => x < 1 ? `${Math.round(x * 1000)} m` : `${x.toFixed(1)} km`; return `about ${f(d(0.25))}–${f(d(0.05))} across (from its brightness)`; })() : 'size unknown';
  const rows = FIND_HUBS.map(([h, hn]) => [0, 1].map(dir => {
    const x = r.b[h] && r.b[h][dir]; const what = dir === 0 ? `${hn} → ${b.name}` : `${b.name} → ${hn}`;
    return x ? `<div class="r" style="border-left-color:#${rampColor(x[0]).getHexString()}"><div class="head"><span class="name">${esc(what)}</span><span class="vt" title="${esc(DV_TIP)}">${x[0].toFixed(2)} km/s</span></div>
      <div class="meta">leave ${findDate(x[1])} · ${findDur(x[2])} of flight</div>
      <div class="list"><button type="button" data-findfly="${h}:${dir}">Show the flight</button></div></div>`
      : `<div class="r"><div class="head"><span class="name">${esc(what)}</span></div><div class="meta">no transfer within 30 years of flight</div></div>`;
  }).join('')).join('');
  return `<div>${findSearchBox('')}
    <h2>${esc(b.name)}</h2><p class="caveat">${esc(cls)}${r.neo ? ' · near-Earth object' : ''}${r.pha ? ' · potentially hazardous' : ''} · ${esc(size)}</p>
    <p class="caveat">Orbit: ${el[0].toFixed(3)} AU semi-major axis, eccentricity ${el[1].toFixed(3)}, inclination ${el[2].toFixed(1)}°; closest to the Sun ${(el[0] * (1 - el[1])).toFixed(2)} AU, farthest ${(el[0] * (1 + el[1])).toFixed(2)} AU.</p>
    <h3>Cheapest transfers, 2026–2100</h3>
    <div class="res">${rows}</div>
    <p class="caveat">Speed change from and to a 300 km parking orbit at Earth and Mars and a low orbit at Ceres; a rendezvous at ${esc(b.name)}. ${DV_REF}</p>
    <p id="findMsg" class="caveat"></p>
    <p class="caveat">From the solmaps screening (data release v0.2, part D): two-body orbits from the catalogue elements, single-revolution transfers, flights up to 30 years. The numbers rank objects; plan with a full search. <a href="https://ssd.jpl.nasa.gov/tools/sbdb_lookup.html#/?sstr=${b.spkid}" target="_blank" rel="noopener">JPL data</a></p></div>`;
}
function findFly(h, dir) {
  const x = BY.find.rec.b[h][dir], jd = 2461345.5 + x[1], tof = x[2];
  const from = dir === 0 ? h : 'find', to = dir === 0 ? 'find' : h;
  const el = solveArc(from, to, jd, tof);
  if (!el) { const m = $('findMsg'); if (m) m.textContent = 'The page could not solve this transfer again between the drawn orbits.'; return; }
  for (const f of state.flights.filter(f => f.from === 'find' || f.to === 'find')) dropFlight(f);
  setJD(jd); launch({ from, to, dv: x[0], jdDep: jd, tof, el });
  const m = $('findMsg'); if (m) m.textContent = `Launch ${findDate(x[1])}: the ship flies ${findDur(tof)}. Play the date to follow it, or ride along from the trip list.`;
}
function bindFind() {
  const q = $('findQ'), out = $('findRes'); if (!q) return;
  const run = async () => {
    const my = ++FIND.seq, v = q.value;
    if (findNorm(v).length < 2) { out.innerHTML = ''; return; }
    const site = await findOnSite(v); if (my !== FIND.seq) return;       // a newer keystroke is on its way
    const row = (o, i, g) => `<button type="button" class="findhit" data-findsite="${g}${i}">${esc(o.n)}<small>${esc(o.what)}</small></button>`;
    const top = site.hits.map((o, i) => row(o, i, 'h')).join(''), near = site.near.length ? '<p class="caveat">Did you mean:</p>' + site.near.map((o, i) => row(o, i, 'n')).join('') : '';
    const show = (cat, r) => { out._site = site; out._hits = r ? r.res : [];
      out._first = site.hits[0] ? () => findGo(site.hits[0]) : r && r.res[0] ? () => findPick(r.res[0]) : site.near[0] ? () => findGo(site.near[0]) : null;
      out.innerHTML = (top || cat ? top + cat : '') + near; };
    show(top ? '<p class="caveat">Searching the asteroids and comets…</p>' : '', null);
    let r; try { r = await findLookup(v); } catch (e) { if (my === FIND.seq) show('<p class="caveat">The asteroid and comet files could not be loaded.</p>', null); return; }
    if (my !== FIND.seq) return;
    const cat = r.res.map(e => `<button type="button" class="findhit" data-findid="${e[0]}" data-findfile="${e[6]}">${esc(findShort(e[1]))}
        <small>${findTwin(e) ? 'catalogue entry with cheapest transfers' : esc(FIND_CLASS[e[3]] || e[3] || '') + (e[4] ? ' · near-Earth' : '')}</small></button>`).join('');
    show((top && cat ? '<h3>Asteroids and comets</h3>' : '') + cat
      + (r.more && r.res.length < 12 ? '<p class="caveat">Type more letters to see all matches.</p>' : !cat && !top && !near ? '<p class="caveat">No match.</p>' : ''), r);
  };
  FIND.run = run;
  q.addEventListener('input', run);
  q.addEventListener('keydown', async ev => { if (ev.key !== 'Enter') return; if (!out._first) await run(); if (out._first) out._first(); });
  out.addEventListener('click', ev => {
    const s = ev.target.closest('[data-findsite]'); if (s) { const k = s.dataset.findsite; findGo(out._site[k[0] === 'h' ? 'hits' : 'near'][+k.slice(1)]); return; }
    const b = ev.target.closest('[data-findid]'); if (b) findPick(out._hits.find(e => String(e[0]) === b.dataset.findid)); });
  const P = $('panel');
  P.querySelectorAll('[data-findq]').forEach(b => b.addEventListener('click', async () => {
    q.value = b.dataset.findq; await run(); if (out._hits && out._hits[0]) findPick(out._hits[0]);
  }));
  P.querySelectorAll('[data-findbody]').forEach(b => b.addEventListener('click', () => { state.find = false; select(b.dataset.findbody); }));
  P.querySelectorAll('[data-findfly]').forEach(b => b.addEventListener('click', () => { const [h, d] = b.dataset.findfly.split(':'); findFly(h, +d); }));
}
function findOpen() {
  for (const [b, v] of [['btnTable', state.tableView], ['btnNet3', state.net3d], ['btnNet', state.netView], ['btnTrade', state.tradeView], ['btnMission', state.mView], ['btnClose', CA.on], ['btnMoons', MO.on], ['btnStars', ST.on]]) if (v) $(b).click();      // the map has to be visible
  findLocal();
  state.find = true; state.sel = null; state.follow = null; state.journey = false; $('btnJourney').setAttribute('aria-pressed', false);
  openPanel(true); renderPanel(); const q = $('findQ'); if (q) q.focus();
}
$('btnFind').addEventListener('click', findOpen);
$('btnJourney').addEventListener('click', () => { if (state.find) { state.find = false; renderPanel(); } });
{ const m = location.hash.match(/^#find=([^&]+)/);                      // shared link: #find=apophis
  if (m) setTimeout(async () => { findOpen(); const q = $('findQ'); q.value = decodeURIComponent(m[1]); q.dispatchEvent(new Event('input'));
    const w = findNorm(q.value), s = await findOnSite(q.value); let r = { res: [] }; try { r = await findLookup(q.value); } catch (e) {}
    if (r.res[0] && (r.res[0][5] === w || !s.hits[0])) findPick(r.res[0]); else if (s.hits[0] || s.near[0]) findGo(s.hits[0] || s.near[0]); }, 1800); }
