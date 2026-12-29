/* ---------- live missions ----------
Spacecraft in flight, from JPL Horizons trajectories (flyby/fetch_missions.py, missions_tracks.json, loaded when the view
opens) and a hand-curated registry of facts with their sources (atlas3d/missions_registry.json, embedded). Each probe is a
marker at its position on the date shown; its path is solid where it has flown and dashed where Horizons holds the plan.
Selecting a probe opens its card and lets the camera follow it, like a body. The page never extends a trajectory beyond
the span Horizons holds: where it ends, the card says so. */
const LIVE_REG = JSON.parse(document.getElementById('live-data').textContent);
const LIVE = { tracks: null, loading: null, group: new THREE.Group(), items: {}, lastJd: null, full: true };       // full: every probe shows its whole path, not only the part around the date
scene.add(LIVE.group); LIVE.group.visible = false;
Object.assign(state, { live: false });
const LIVE_SIZE = 0.8;                                   // drawn width of a spacecraft model in scene units
const LIVE_ON = 0x4fd6e8, LIVE_SEL = 0xf2b84b;
const liveId = id => 'm:' + id, liveOf = key => LIVE_REG.missions.find(m => liveId(m.id) === key);
for (const m of LIVE_REG.missions) BY[liveId(m.id)] = { id: liveId(m.id), name: m.name, type: 'mission', mission: m };
const jdOfIso = s => jdOf(Date.parse((s.length === 7 ? s + '-01' : s.length === 4 ? s + '-07-01' : s) + 'T00:00:00Z'));
const liveFmt = s => s ? (s.length === 4 ? s : s.length === 7 ? new Date(s + '-01T00:00:00Z').toLocaleString('en', { month: 'long', year: 'numeric', timeZone: 'UTC' }) : s) : '';
function liveAt(t, jd) {                                 // position (AU) on the track at jd, or null outside the span
  if (jd < t.jd0 || jd > t.last_jd) return null;
  const u = (jd - t.jd0) / t.step_days, i = Math.min(t.n - 2, Math.floor(u)), f = u - i, x = t.xyz;
  return [0, 1, 2].map(k => x[3 * i + k] + f * (x[3 * (i + 1) + k] - x[3 * i + k]));
}
function liveFetch() {                                   // the page also calls this in the background, before the big network file
  if (!LIVE.loading) LIVE.loading = getJSON('missions_tracks.json').catch(e => { LIVE.loading = null; throw e; });      // a failure is forgotten, so the next click tries again
  return LIVE.loading;
}
async function liveLoad() {
  if (LIVE.tracks) return LIVE.tracks;
  const data = await liveFetch(); if (LIVE.tracks) return LIVE.tracks;                // a second click while loading: build the paths once
  LIVE.tracks = data;
  for (const m of LIVE_REG.missions) {
    const t = LIVE.tracks.tracks[m.id]; if (!t) continue;
    const pts = new Float32Array(t.n * 3);
    for (let i = 0; i < t.n; i++) { const v = S([t.xyz[3 * i], t.xyz[3 * i + 1], t.xyz[3 * i + 2]]); pts[3 * i] = v.x; pts[3 * i + 1] = v.y; pts[3 * i + 2] = v.z; }
    const g1 = new THREE.BufferGeometry(), g2 = new THREE.BufferGeometry();
    g1.setAttribute('position', new THREE.BufferAttribute(pts, 3)); g2.setAttribute('position', new THREE.BufferAttribute(pts.slice(), 3));
    const flown = new THREE.Line(g1, new THREE.LineBasicMaterial({ color: LIVE_ON, transparent: true, opacity: 0.7 }));
    const plan = new THREE.Line(g2, new THREE.LineDashedMaterial({ color: LIVE_ON, transparent: true, opacity: 0.55, dashSize: 0.25, gapSize: 0.18 }));
    plan.computeLineDistances();
    const dot = new THREE.Mesh(new THREE.SphereGeometry(0.07, 12, 8), new THREE.MeshBasicMaterial({ color: LIVE_ON }));
    const glowS = new THREE.Sprite(new THREE.SpriteMaterial({ map: glowTexture('rgba(150,240,255,0.9)', 'rgba(80,200,240,0)'), blending: THREE.AdditiveBlending, depthWrite: false, transparent: true }));
    glowS.scale.set(0.35, 0.35, 1); dot.add(glowS);
    const faint = line => { const g = new THREE.BufferGeometry(); for (const k in line.geometry.attributes) g.setAttribute(k, line.geometry.attributes[k]); return new THREE.Line(g, line.material.clone()); };      // same points, own draw range
    const past = faint(flown), ahead = faint(plan);
    LIVE.group.add(past, ahead, flown, plan, dot);
    const model = probeMesh(m.id); if (model) { model.scale.setScalar(LIVE_SIZE); model.visible = false; LIVE.group.add(model); }
    LIVE.items[m.id] = { t, flown, plan, past, ahead, dot, model, glowS };
    if (!labels[liveId(m.id)]) makeLabel(liveId(m.id), m.short || m.name, false).classList.add('live');
  }
  return LIVE.tracks;
}
function liveUpdate(force) {
  if (!state.live || !LIVE.tracks || (!force && LIVE.lastJd === state.jd)) return;
  LIVE.lastJd = state.jd;
  for (const m of LIVE_REG.missions) {
    const it = LIVE.items[m.id]; if (!it) continue;
    it.flown.visible = it.plan.visible = true;
    // overview: the whole path of each probe, faint, with a brighter half year behind and ahead of it; a selected probe shows its path in gold
    const t = it.t, i = Math.max(0, Math.min(t.n - 1, Math.floor((state.jd - t.jd0) / t.step_days)));
    const anySel = state.sel && state.sel.startsWith('m:'), sel = state.sel === liveId(m.id), col = sel ? LIVE_SEL : LIVE_ON;
    const tail = sel ? t.n : Math.max(2, Math.round(180 / t.step_days)), a = Math.max(0, i - tail);
    it.flown.geometry.setDrawRange(a, state.jd < t.jd0 ? 0 : i - a + 1); it.plan.geometry.setDrawRange(Math.min(i, t.n - 1), Math.min(tail, t.n - i));
    it.flown.material.color.setHex(col); it.plan.material.color.setHex(col); it.dot.material.color.setHex(col);
    it.flown.material.opacity = sel ? 1 : anySel ? 0.18 : 0.75; it.plan.material.opacity = sel ? 0.9 : anySel ? 0.12 : 0.5;
    it.past.visible = it.ahead.visible = LIVE.full && !sel;
    it.past.geometry.setDrawRange(0, state.jd < t.jd0 ? 0 : i + 1); it.ahead.geometry.setDrawRange(i, t.n - i);
    const far = t.step_days > 5 ? 0.5 : 0.22;          // the few long paths out of the system stand out from the many loops around the Sun
    it.past.material.opacity = anySel ? 0.06 : far; it.ahead.material.opacity = anySel ? 0.04 : far * 0.6;
    const p = liveAt(t, state.jd);
    it.dot.visible = !!p;
    if (p) { const v = liveClear(S(p)); it.dot.position.copy(v); pos3[liveId(m.id)] = v; } else delete pos3[liveId(m.id)];
  }
}
function liveClear(v) {                                  // planets are drawn far too large: a probe in orbit would sit inside, so it moves out to just above the drawn surface
  for (const b of HELIO) {
    const c = pos3[b.id], r = objs[b.id].r; if (!c || (b.note && b.id !== '65803')) continue;      // of the small asteroids only Didymos, where Hera is
    const need = r + LIVE_SIZE * (r < 0.3 ? 0.55 : 0.75), d = v.distanceTo(c); if (d >= need) continue;
    const u = d > 1e-6 ? v.clone().sub(c).divideScalar(d) : new THREE.Vector3(0, 1, 0); return c.clone().addScaledVector(u, need);
  }
  return v;
}
const LIVE_UP = new THREE.Vector3(0, 1, 0), LIVE_O = new THREE.Vector3();
function liveModels(now) {                               // near the camera a probe shows its shape, farther out the glowing dot
  if (!state.live || !LIVE.tracks) return;
  const f = innerHeight / 2 / Math.tan(camera.fov * D2R / 2), taken = [], sel = state.sel && liveOf(state.sel);
  for (const m of sel ? [sel, ...LIVE_REG.missions.filter(x => x !== sel)] : LIVE_REG.missions) {
    const it = LIVE.items[m.id]; if (!it || !it.model) continue; const p = it.dot.position, d = camera.position.distanceTo(p);
    const riding = state.flights.some(f => f.live && f.name === m.name); it.dot.scale.setScalar(Math.min(1, Math.max(0.1, d / 12)));
    const on = !riding && it.dot.visible && d < 22 && !taken.some(q => q.distanceTo(p) < LIVE_SIZE * 1.6);      // probes side by side: one shape, the others stay dots
    if (on) taken.push(p); const lab = labels[liveId(m.id)]; if (lab) lab.style.marginTop = on && d < 14 ? Math.round(LIVE_SIZE * 0.42 * f / d) + 'px' : '';
    it.model.visible = on; it.dot.material.visible = it.glowS.visible = !riding && !(on && d < 14); if (!on) continue;
    it.model.position.copy(p); it.model.up.copy(LIVE_UP);
    const u = it.model.userData; if (u.tumble) { it.model.rotation.set(0.25, now * 1e-3 * u.tumble, 0.18); continue; }
    it.model.lookAt(PB_SUN.has(m.id) || !pos3.earth ? LIVE_O : pos3.earth); if (u.spin) it.model.rotateZ(now * 1e-3 * u.spin);
  }
}
function liveLook(key) {                                 // camera close to a chosen probe, from its sunlit side
  const p = pos3[key]; if (!p) return; const sun = p.clone().negate().normalize(), side = new THREE.Vector3().crossVectors(LIVE_UP, sun).normalize();
  const shield = PB_SUN.has(key.slice(2)), k = shield ? [0.7, 1.5, 0.7] : [1.35, 1, 0.7], R = Math.hypot(...k) * LIVE_SIZE;
  const ideal = new THREE.Vector3().addScaledVector(sun, k[0]).addScaledVector(side, k[1]).addScaledVector(LIVE_UP, k[2]).normalize();
  const dish = shield || !pos3.earth ? sun : pos3.earth.clone().sub(p).normalize(), n = new THREE.Vector3();      // the model faces this way: never look at its panels edge-on
  const room = q => { const l = new THREE.Line3(q, p); let m = 9; for (const [id, o] of Object.entries(objs)) { const c = pos3[id]; if (c && id !== 'find') m = Math.min(m, l.closestPointToPoint(c, true, n).distanceTo(c) - o.r, q.distanceTo(c) - o.r * 1.2); } return m; };
  let best = null, bs = -1e9;                        // the planets are drawn so large that they can stand in the way: take the best free direction
  for (let i = -1; i < 160; i++) {
    const y = 1 - 2 * (i + 0.5) / 160, a = i * 2.39996, d = i < 0 ? ideal : new THREE.Vector3(Math.sqrt(1 - y * y) * Math.cos(a), y, Math.sqrt(1 - y * y) * Math.sin(a)); if (Math.abs(d.y) > 0.8) continue;
    const q = p.clone().addScaledVector(d, R), v = d.dot(ideal) + 0.9 * Math.min(0.6, Math.abs(d.dot(dish))) + 3 * Math.min(0, room(q) - LIVE_SIZE * 0.3) + (i < 0 ? 0.15 : 0);
    if (v > bs) { bs = v; best = q; }
  }
  controls.target.copy(p); camera.position.copy(best);
}
(function liveLoop(now) { liveUpdate(false); liveModels(now || 0); requestAnimationFrame(liveLoop); })();
function liveNext(m) {                                   // the next planned event from the date shown
  const until = e => jdOfIso(e.date) + (e.date.length === 7 ? 30 : e.date.length === 4 ? 365 : 0);   // a month or a year counts until its end
  const ev = (m.events || []).filter(e => e.date && until(e) >= state.jd).sort((a, b) => jdOfIso(a.date) - jdOfIso(b.date));
  return ev[0] || null;
}
function liveList() {
  const rows = LIVE_REG.missions.map(m => ({ m, n: liveNext(m), t: LIVE.tracks && LIVE.tracks.tracks[m.id] }))
    .sort((a, b) => (a.n ? jdOfIso(a.n.date) : Infinity) - (b.n ? jdOfIso(b.n.date) : Infinity));
  const days = d => { const x = Math.round(jdOfIso(d) - state.jd); return x > 730 ? `in ${(x / 365.25).toFixed(1)} years` : x > 1 ? `in ${x} days` : 'now'; };
  return `<div><h2>Live missions</h2><p class="caveat">Spacecraft in flight on ${isoOf(state.jd)}, sorted by their next event. Paths from JPL Horizons (fetched ${esc(LIVE.tracks ? LIVE.tracks.fetched : '…')}): solid where the probe has flown, dashed where the plan lies ahead. Click a probe for its card.</p>
    <div class="list"><button type="button" id="livePaths" aria-pressed="${LIVE.full}">Full paths</button></div></div>
    <div class="res">${rows.map(({ m, n, t }) => `<div class="r live"><div class="head"><span class="name">${esc(m.name)}</span><span class="vt">${esc((m.agencies || []).join(', '))}</span></div>
      <div class="meta">${n ? `${esc(n.what)}${n.body ? ' · ' + esc(n.body) : ''} · ${esc(liveFmt(n.date))} (${days(n.date)})` : esc(m.status || '')}${t ? '' : ' · no trajectory in Horizons'}</div>
      <div class="list"><button type="button" data-live="${esc(m.id)}">Show</button></div></div>`).join('')}</div>
    <p class="caveat">Mission facts from the agencies' pages (links on each card). ${esc(LIVE_REG.note || '')}</p>`;
}
function liveCard(b) {
  const m = b.mission, t = LIVE.tracks && LIVE.tracks.tracks[m.id];
  const ev = (m.events || []).slice().sort((a, c) => jdOfIso(a.date) - jdOfIso(c.date));
  const endTxt = t ? (t.last_jd < jdOfIso('2099-12-31') ? `The trajectory in Horizons runs to ${isoOf(t.last_jd)}; the map shows nothing beyond.` : '') : 'Horizons holds no trajectory for this probe, so the map cannot show it.';
  const cmp = MP && MP.bodies.includes(m.launch_body) && (m.targets || []).some(x => MP.bodies.includes(x));
  return `<div><h2>${esc(m.name)}</h2><p class="caveat">${esc((m.agencies || []).join(', '))} · ${esc(m.status || '')}${m.status_as_of ? ' (as of ' + esc(m.status_as_of) + ')' : ''}</p></div>
    <p>${esc(m.purpose || '')}</p>
    <div class="prof" data-prof="p-${esc(m.id)}"></div>
    <div class="kv"><span>Launch</span><b>${esc(liveFmt(m.launch_date))} from ${esc(BY[m.launch_body] ? BY[m.launch_body].name : m.launch_body || '')}</b>
      <span>Destination</span><b>${esc((m.target_names || m.targets || []).join(', '))}</b>
      <span>Path</span><b>${t ? `${isoOf(t.jd0)} to ${isoOf(t.last_jd)}` : 'not available'}</b></div>
    ${endTxt ? `<p class="caveat">${esc(endTxt)}</p>` : ''}
    <div><h3>Events</h3><div class="res">${ev.map(e => `<div class="r ${e.status === 'planned' ? 'planned' : ''}"><div class="head"><span class="name">${esc(e.what)}${e.body ? ' · ' + esc(e.body) : ''}</span><span class="vt">${esc(liveFmt(e.date))}</span></div>
      <div class="list">${t && jdOfIso(e.date) >= t.jd0 && jdOfIso(e.date) <= t.last_jd ? `<button type="button" data-livego="${esc(e.date)}">Go to this date</button>` : ''}${e.source ? `<a href="${esc(e.source)}" target="_blank" rel="noopener">source</a>` : ''}</div></div>`).join('')}</div></div>
    <div class="list">${t ? `<button type="button" id="liveFrame">Show the whole path</button><button type="button" id="liveRide">Ride along</button>` : ''}${cmp ? `<button type="button" id="liveCmp">This trip in solmaps, from ${isoOf(state.jd)}</button>` : ''}</div>
    ${cmp ? `<p class="caveat">The probe flies with ${esc(m.propulsion_note || 'its own engines and flybys')}; solmaps' transfer data assumes short burns at both ends, so the comparison shows what a direct trip would cost.</p>` : ''}
    <div><h3>Sources</h3><div class="list">${(m.sources || []).map(u => `<a href="${esc(u)}" target="_blank" rel="noopener">${esc(u.replace(/^https?:\/\/(www\.)?/, '').split('/')[0])}</a>`).join(' ')}</div></div>
    <p class="caveat">Trajectory: JPL Horizons, spacecraft ${esc(m.horizons_id || '–')}. Plans change after course corrections; the page refreshes the paths now and then.</p>
    <button type="button" id="liveBack">All live missions</button>`;
}
function liveFrame(m) {                                  // camera on the whole path
  const it = LIVE.items[m.id]; if (!it) return;
  it.flown.geometry.computeBoundingSphere(); const bs = it.flown.geometry.boundingSphere.clone();
  const a = it.flown.geometry.attributes.position.array; let c = new THREE.Vector3(), R = 0; const n = a.length / 3;
  for (let i = 0; i < n; i++) c.add(new THREE.Vector3(a[3 * i], a[3 * i + 1], a[3 * i + 2])); c.divideScalar(n);
  for (let i = 0; i < n; i++) R = Math.max(R, c.distanceTo(new THREE.Vector3(a[3 * i], a[3 * i + 1], a[3 * i + 2])));
  state.follow = null; controls.target.copy(c); camera.position.copy(c.clone().add(new THREE.Vector3(0, R * 1.3 + 4, R * 1.6 + 6)));
}
function liveRide(m) {
  const it = LIVE.items[m.id]; if (!it) return;
  const t = it.t, samples = []; for (let i = 0; i < t.n; i += Math.max(1, Math.round(5 / t.step_days))) samples.push([t.jd0 + i * t.step_days, t.xyz[3 * i], t.xyz[3 * i + 1], t.xyz[3 * i + 2]]);
  const start = Math.max(t.jd0, Math.min(state.jd, t.last_jd - 30)), stops = (m.events || []).filter(e => e.body_id && BY[e.body_id] && e.date).map(e => ({ id: e.body_id, jd: jdOfIso(e.date), fly: /flyby|swing-?by|gravity assist/i.test(e.what) }))
    .filter(s => s.jd >= start && s.jd <= t.last_jd);
  const own = probeMesh(m.id), ship = own || shipMesh(LIVE_ON); if (own) own.scale.setScalar(0.45); flightGroup.add(ship);
  const f = { from: m.launch_body, to: (m.targets || [])[0] || m.launch_body, name: m.name, dv: 0, jdDep: start, tof: t.last_jd - start, samples, ship, line: { material: { opacity: 1 } }, stops, live: true };
  state.flights.push(f); state.sel = null; renderPanel(); ride([f]);
}
function liveCompare(m) {                              // the same trip in solmaps' data, starting on the date shown
  const to = (m.targets || []).find(x => NODES12.some(n => n.id === x)) || (m.targets || []).find(x => MP.bodies.includes(x)); if (!to) return;
  if (NODES12.some(n => n.id === to) && NODES12.some(n => n.id === m.launch_body)) {
    if (!state.tradeView) $('btnTrade').click();
    $('xFrom').value = m.launch_body; $('xTo').value = to; $('xStart').value = isoOf(state.jd); $('xFrom').dispatchEvent(new Event('change'));
  } else routesFrom(m.launch_body).then(() => { const r = routeList.find(x => x.site === to); if (r) { state.hl = r.key; state.hlScroll = true; routeKey = ''; updateRoutes(); renderPanel(); } });
}
function bindLive() {
  const P = $('panel');
  P.querySelectorAll('[data-live]').forEach(el => el.addEventListener('click', () => liveSelect(el.dataset.live)));
  P.querySelectorAll('[data-livego]').forEach(el => el.addEventListener('click', () => setJD(jdOfIso(el.dataset.livego))));
  const sel = state.sel && BY[state.sel] && BY[state.sel].type === 'mission' ? BY[state.sel].mission : null;
  if (sel) {
    const f = P.querySelector('#liveFrame'); if (f) f.addEventListener('click', () => liveFrame(sel));
    const r = P.querySelector('#liveRide'); if (r) r.addEventListener('click', () => liveRide(sel));
    const c = P.querySelector('#liveCmp'); if (c) c.addEventListener('click', () => liveCompare(sel));
  }
  const lp = P.querySelector('#livePaths'); if (lp) lp.addEventListener('click', () => { LIVE.full = !LIVE.full; liveUpdate(true); lp.setAttribute('aria-pressed', LIVE.full); });
  const back = P.querySelector('#liveBack'); if (back) back.addEventListener('click', () => { state.sel = null; state.follow = null; renderPanel(); });
}
async function liveSet(on) {
  state.live = on; $('btnLive').setAttribute('aria-pressed', on); LIVE.group.visible = on;
  if (on) {
    openPanel(true); state.journey = false; $('btnJourney').setAttribute('aria-pressed', false);
    const now = jdOf(Math.min(Date.now(), DAY1)); if (Math.abs(state.jd - now) > 0.5) setJD(now);   // live means the real date
    if (!LIVE.tracks) $('panel').innerHTML = '<h2>Live missions</h2><p class="caveat">Loading the flight paths…</p>';
    try { await liveLoad(); } catch (e) {
      if (!state.live) return;
      $('panel').innerHTML = `<h2>Live missions</h2><p class="caveat">The flight paths did not load (${esc(e.message)}).</p><button type="button" id="liveAgain">Try again</button>`;
      $('liveAgain').addEventListener('click', () => liveSet(true)); return;
    }
    if (!state.live) return;                                                         // switched off while loading
    liveUpdate(true); state.sel = null; renderPanel();
  } else {
    for (const m of LIVE_REG.missions) delete pos3[liveId(m.id)];
    if (state.sel && state.sel.startsWith('m:')) { state.sel = null; state.follow = null; }
    renderPanel();
  }
}
async function liveSelect(id) { if (!state.live) await liveSet(true); liveUpdate(true); select(liveId(id)); }
$('btnLive').addEventListener('click', () => liveSet(!state.live));
/* Shortcut: typing "starman" anywhere, or opening #roadster, selects the Tesla Roadster from the live missions. */
const liveEgg = () => liveSelect('roadster');
let eggKeys = '';
addEventListener('keydown', e => {
  if (e.target && /^(INPUT|SELECT|TEXTAREA)$/.test(e.target.tagName)) return;
  eggKeys = (eggKeys + (e.key || '').toLowerCase()).slice(-7);
  if (eggKeys === 'starman') liveEgg();
});
if (/^#(roadster|starman)$/i.test(location.hash)) setTimeout(liveEgg, 1800);
// direct links: #live opens the list, #live=voyager-1 a spacecraft (#mission=<id>&date=<day> also sets the date)
function liveLink() {
  const m = location.hash.match(/^#live(?:=([\w-]+))?$/i); if (!m) return;
  const x = m[1] && LIVE_REG.missions.find(y => y.id === m[1].toLowerCase()); if (x) liveSelect(x.id); else if (!state.live) liveSet(true);
}
addEventListener('hashchange', liveLink); if (/^#live/i.test(location.hash)) setTimeout(liveLink, 1200);
if (/[#&]mission=/.test(location.hash)) setTimeout(openFromHash, 1200);      // on page load the handler above runs before this file is ready
