/* ---------- moons ----------
Every known moon of the planets, and of the dwarf planets and asteroids with an orbit at JPL, one system at a time, at true scale.
Data: moons.json (atlas3d/fetch_moons.py: JPL's satellite tables and Horizons orbits for 2027-01-01, ecliptic J2000).
The scene scales each system so that its inner moons span about 10 units (MO.k, units per km); ecliptic north up. Orbits are fixed ellipses, so positions hold for the months around that date. */
const MO = { data: null, on: false, p: 'jupiter', sel: null, hover: null, t: 0, rate: 6, playing: true, zoom: 'inner', r: null, items: [], last: 0, tags: {}, sort: 'a' };
const MO_G = { regular: ['#3987e5', 'Regular', 'close in, near the planet\'s equator'], pro: ['#c98500', 'Distant, with the planets', 'far out, going round in the direction the planets circle the Sun'],
  retro: ['#d55181', 'Distant, against', 'going round the opposite way, a sign that the planet captured them'] };
const MO_COL = { earth: 0x5aa0ff, mars: 0xd98b5f, jupiter: 0xd9b48f, saturn: 0xe3cf9a, uranus: 0x9fdde3, neptune: 0x5b7fe8, pluto: 0xcbb29a };
const moColor = id => MO_COL[id] || 0xb9b2a6, moClose = m => m.g === 'regular' || m.n === 'Triton';
const moReach = id => id === 'saturn' ? 1.35e6 : Math.max(...MO.data.planets[id].moons.filter(moClose).map(m => m.el[0] * (1 + m.el[1]))) * 1.04;   // km: how far the inner view looks (Saturn: to Titan)
const MO_TAIL = 18, moV = p => new THREE.Vector3(p[0], p[2], -p[1]);
const moNum = x => Math.round(x).toLocaleString('en');
const moName = id => MO.data.planets[id].name;
const moKm = a => a < 10 ? `${a.toFixed(1)} km` : `${moNum(a)} km`;
const moPeriod = d => d < 2 ? `${(d * 24).toFixed(1)} hours` : d < 800 ? `${d.toFixed(d < 20 ? 1 : 0)} days` : `${(d / 365.25).toFixed(1)} years`;
function moAt(m, M, out) {                           // position for the mean anomaly M (radians), million km
  const [a, e] = m.el; let E = M + e * Math.sin(M);
  for (let i = 0; i < 12; i++) { const d = (E - e * Math.sin(E) - M) / (1 - e * Math.cos(E)); E -= d; if (Math.abs(d) < 1e-6) break; }
  return moE(m, E, out);
}
function moE(m, E, out) {
  const [a, e] = m.el, u = m.u, x = a * MO.k * (Math.cos(E) - e), y = a * MO.k * Math.sqrt(1 - e * e) * Math.sin(E);
  return out.set(x * u[0] + y * u[3], x * u[2] + y * u[5], -(x * u[1] + y * u[4]));
}
const moM = (m, ms) => (m.el[2] / 360 + (ms / 86400000 + 2440587.5 - MO.data.epoch_jd) / m.el[3]) % 1 * 2 * Math.PI;
function moInit() {
  const cv = $('moCanvas');
  MO.r = new THREE.WebGLRenderer({ canvas: cv, antialias: true, alpha: true, logarithmicDepthBuffer: true });
  MO.r.setPixelRatio(Math.min(2, devicePixelRatio));
  MO.scene = new THREE.Scene(); MO.cam = new THREE.PerspectiveCamera(42, 1, 0.001, 5000);
  MO.ctl = new THREE.OrbitControls(MO.cam, cv); MO.ctl.enableDamping = true; MO.ctl.enablePan = false; MO.ctl.maxDistance = 14000;
  const n = 1500, a = new Float32Array(n * 3);
  for (let i = 0; i < n; i++) { const u = Math.random() * 2 - 1, f = Math.random() * 2 * Math.PI, q = Math.sqrt(1 - u * u); a.set([30000 * q * Math.cos(f), 30000 * u, 30000 * q * Math.sin(f)], i * 3); }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(a, 3));
  MO.scene.add(new THREE.Points(g, new THREE.PointsMaterial({ color: 0x9aa6c0, size: 1.1, sizeAttenuation: false, transparent: true, opacity: 0.6 })));
  MO.scene.add(new THREE.AmbientLight(0xffffff, 0.35)); MO.light = new THREE.DirectionalLight(0xffffff, 1.1); MO.scene.add(MO.light);
  addEventListener('resize', moSize);
  let down = null;
  cv.addEventListener('pointerdown', e => { down = [e.clientX, e.clientY]; });
  cv.addEventListener('pointermove', e => { const it = moNear(e, 12); MO.hover = it; cv.style.cursor = it ? 'pointer' : ''; });
  cv.addEventListener('pointerleave', () => { MO.hover = null; });
  cv.addEventListener('pointerup', e => {             // a click, not a drag
    if (!down || Math.hypot(e.clientX - down[0], e.clientY - down[1]) > 5) return;
    const it = moNear(e, e.pointerType === 'touch' ? 24 : 14); if (it) moPick(it.m.c, true);
  });
}
function moSize() {
  if (!MO.r || !MO.on) return; const cv = $('moCanvas'), w = cv.clientWidth, h = cv.clientHeight;
  MO.r.setSize(w, h, false); MO.cam.aspect = w / Math.max(1, h); MO.cam.updateProjectionMatrix();
}
function moScreen(v) { const p = v.clone().project(MO.cam), cv = $('moCanvas'); return p.z > 1 ? null : [(p.x + 1) / 2 * cv.clientWidth, (1 - p.y) / 2 * cv.clientHeight]; }
function moNear(ev, px) {
  const b = $('moCanvas').getBoundingClientRect(); let best = null, bd = px;
  for (const it of MO.items) { if (!it.dot.visible) continue; const s = moScreen(it.dot.position); if (!s) continue;
    const d = Math.hypot(s[0] - ev.clientX + b.left, s[1] - ev.clientY + b.top); if (d < bd) { bd = d; best = it; } }
  return best;
}
function moRings(inner, outer, pole) {               // Saturn's main rings: C, B, A with the Cassini division
  const G = new THREE.Group();
  for (const [r0, r1, op] of [[74658, 92000, 0.16], [92000, 117580, 0.62], [122170, 136775, 0.42]])
    G.add(new THREE.Mesh(new THREE.RingGeometry(r0 * MO.k, r1 * MO.k, 160), new THREE.MeshBasicMaterial({ color: 0xd9c795, side: THREE.DoubleSide, transparent: true, opacity: op, depthWrite: false })));
  G.quaternion.setFromUnitVectors(new THREE.Vector3(0, 0, 1), pole); return G;
}
function moPlanet(id) {                              // build the scene of one planet
  MO.p = id; MO.reach = moReach(id); MO.k = 10 / MO.reach; MO.t = Date.now(); MO.sel = null; MO.hover = null; $('moFilter').value = '';
  if (MO.group) { MO.scene.remove(MO.group); MO.group.traverse(o => { if (o.geometry && !o.isSprite) o.geometry.dispose(); if (o.material) o.material.dispose(); }); }
  for (const k in MO.tags) { MO.tags[k].remove(); } MO.tags = {};
  const D = MO.data.planets[id], G = MO.group = new THREE.Group(), pole = moV(D.pole); MO.scene.add(G);
  MO.planet = new THREE.Mesh(new THREE.SphereGeometry(D.radius_km * MO.k, 48, 32), new THREE.MeshLambertMaterial({ color: moColor(id) }));
  MO.glow = caGlow(moColor(id), 0.75); G.add(MO.planet, MO.glow);
  MO.rings = null; if (id === 'saturn') G.add(MO.rings = moRings(0, 0, pole));
  if (typeof skMoons === 'function') skMoons();      // the surface, once its picture is there
  const v = new THREE.Vector3(), O = { regular: [], pro: [], retro: [], triton: [] };   // Triton: backward but close in, so its orbit shows in both zooms
  MO.items = D.moons.map(m => {
    let p = null; for (let i = 0; i <= 96; i++) { moE(m, i / 96 * 2 * Math.PI, v); const q = [v.x, v.y, v.z]; if (p) O[m.n === 'Triton' ? 'triton' : m.g].push(...p, ...q); p = q; }
    const big = (m.r || 0) > 190, dot = caGlow(MO_G[m.g][0]); G.add(dot); return { m, dot, big: big || D.total < 6, size: big ? 1.6 : (m.r || 0) > 60 ? 1.15 : 0.8 };
  });
  MO.lines = {};
  for (const k in O) { const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(O[k], 3));
    MO.lines[k] = new THREE.LineSegments(g, new THREE.LineBasicMaterial({ color: MO_G[k === 'triton' ? 'retro' : k][0], transparent: true, depthWrite: false })); G.add(MO.lines[k]); }
  const n = MO.items.length, tg = new THREE.BufferGeometry(), col = new Float32Array(n * MO_TAIL * 6), c = new THREE.Color(), bg = new THREE.Color(0x000000);
  tg.setAttribute('position', new THREE.BufferAttribute(new Float32Array(n * MO_TAIL * 6), 3));
  MO.items.forEach((it, i) => { for (let k = 0; k < MO_TAIL; k++) for (const e of [0, 1]) { c.set(MO_G[it.m.g][0]).lerp(bg, (k + e) / MO_TAIL); col.set([c.r, c.g, c.b], (i * MO_TAIL + k) * 6 + e * 3); } });
  tg.setAttribute('color', new THREE.BufferAttribute(col, 3));
  MO.tails = new THREE.LineSegments(tg, new THREE.LineBasicMaterial({ vertexColors: true, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending })); MO.tails.frustumCulled = false; G.add(MO.tails);
  MO.selLine = new THREE.Line(new THREE.BufferGeometry().setFromPoints(Array.from({ length: 257 }, () => new THREE.Vector3())), new THREE.LineBasicMaterial({ color: 0xffffff })); MO.selLine.visible = false; MO.selLine.frustumCulled = false; G.add(MO.selLine);
  const tag = (k, text, cls) => { const el = document.createElement('span'); el.className = 'calab ' + (cls || ''); el.textContent = text; el.hidden = true; $('moStage').appendChild(el); MO.tags[k] = el; };
  tag('planet', moName(id), ''); tag('sel', '', 'sel'); tag('hover', '', 'hover'); for (const it of MO.items) if (it.big) tag(it.m.c, it.m.n, 'moon');
  const c2 = k => D.moons.filter(m => m.g === k).length, far = c2('pro') + c2('retro') > 0;
  for (const b of $('moPlanets').querySelectorAll('[data-mp]')) b.setAttribute('aria-pressed', String(b.dataset.mp === id));
  $('moZoom').hidden = !D.moons.some(m => m.el[0] > MO.reach * 1.2);
  $('moMeta').innerHTML = esc(`${D.total} known moon${D.total === 1 ? '' : 's'} of ${moName(id)}. Source: JPL Solar System Dynamics, orbits from JPL Horizons for 1 January 2027.` + (D.no_orbit ? ` ${D.no_orbit.map(x => x.n).join(', ')} has no orbit in JPL's table, so the figure shows ${D.moons.length}.` : '')) + (BY[id] ? ` <button type="button" data-mobody="${esc(id)}">Show ${esc(moName(id))} on the map</button>` : '');
  $('moKey').innerHTML = D.kind !== 'planet' ? '' : Object.entries(MO_G).filter(([k]) => c2(k)).map(([k, g]) => `<span title="${esc(g[2])}"><i style="background:${g[0]}"></i>${esc(g[1])}: <b>${c2(k)}</b></span>`).join('');
  moZoom('inner'); moList(); moInfo(); if (D.moons.length === 1) moPick(D.moons[0].c);      // one moon: show it right away
}
function moZoom(z) {
  MO.zoom = z; const D = MO.data.planets[MO.p], R = z === 'inner' ? 10 : Math.max(...D.moons.map(m => m.el[0] * (1 + m.el[1]))) * 0.8 * MO.k;
  for (const b of $('moZoom').children) b.setAttribute('aria-pressed', String(b.dataset.mz === z));
  moSize(); const d = R * 2.75 / Math.min(1, MO.cam.aspect);
  MO.ctl.target.set(0, 0, 0); MO.ctl.minDistance = D.radius_km * 2.2 * MO.k;
  const dir = D.kind !== 'planet' || MO.p === 'uranus' ? moV(D.pole).multiplyScalar(0.8).add(new THREE.Vector3(0.45, 0.35, 0.3)).normalize() : MO.p === 'saturn' ? (() => { const n = moV(D.pole), x = new THREE.Vector3(0.25, 0, 1); x.addScaledVector(n, -x.dot(n)).normalize(); return x.multiplyScalar(0.87).addScaledVector(n, 0.5); })()   // 30 degrees above the rings
    : new THREE.Vector3(0.25, 0.5, 0.83).normalize();
  MO.cam.position.copy(dir).multiplyScalar(d); MO.ctl.update();
  const P0 = Math.min(...D.moons.map(m => m.el[3] > 0 && moClose(m) ? m.el[3] : 99)); MO.rate = z === 'all' ? 480 : D.total > 2 ? 6 : P0 > 8 ? 24 : P0 > 2 ? 6 : 1; $('moRate').value = String(MO.rate);
}
function moFrame(now) {
  if (!MO.on) return; requestAnimationFrame(moFrame);
  const dt = MO.last ? Math.min(0.1, (now - MO.last) / 1000) : 0; MO.last = now;
  if (MO.playing) MO.t += dt * MO.rate * CA_H;
  $('moTime').textContent = new Date(MO.t).toISOString().slice(0, MO.rate > 48 ? 10 : 16).replace('T', ' ') + (MO.rate > 48 ? '' : ' UTC');
  MO.ctl.update(); const D = MO.data.planets[MO.p], dist = MO.cam.position.length(), k = dist / 14, h = $('moCanvas').clientHeight, v = new THREE.Vector3();
  MO.cam.near = dist * 1e-3; MO.cam.far = dist + 60000; MO.cam.updateProjectionMatrix();
  const px = r => r / dist * h * 1.3;                // size on screen of a length at the planet
  const fit = 27.5 / Math.min(1, MO.cam.aspect), fade = $('moZoom').hidden ? 1 : Math.max(0, Math.min(1, (dist / fit - 1.25) / 1.5));   // distant moons fade in on the way out
  const pos = MO.tails.geometry.attributes.position, A = pos.array;
  MO.items.forEach((it, i) => {
    const m = it.m, M = moM(m, MO.t), hl = it.m.c === MO.sel, span = Math.min(0.9, Math.max(0.35, MO.rate / 24 / m.el[3] * 2));
    moAt(m, M, it.dot.position);
    it.dot.visible = hl || (px(m.el[0] * MO.k) > 5 && (moClose(m) || fade > 0.3));      // orbits that shrink into the planet's glow drop out
    it.dot.scale.setScalar(k * 0.26 * it.size * (hl ? 1.9 : 1)); it.dot.material.opacity = MO.sel && !hl ? 0.45 : 1;
    const a = it.dot.visible; let p = it.dot.position; const q = new THREE.Vector3();
    for (let j = 0; j < MO_TAIL; j++) { const o = (i * MO_TAIL + j) * 6; if (a) moAt(m, M - span * (j + 1) / MO_TAIL, q); else q.copy(p); A[o] = p.x; A[o + 1] = p.y; A[o + 2] = p.z; A[o + 3] = q.x; A[o + 4] = q.y; A[o + 5] = q.z; p = v.copy(q); }
  });
  pos.needsUpdate = true; MO.tails.material.opacity = MO.sel ? 0.4 : 0.95;
  const n = MO.items.length; for (const g in MO.lines) MO.lines[g].material.opacity = (g === 'regular' || g === 'triton' ? 0.45 : fade * (n > 200 ? 0.07 : n > 60 ? 0.11 : 0.35)) * (MO.sel ? 0.5 : 1);
  const ch = D.wobble && MO.items.find(i => i.m.n === 'Charon') || (D.wobble && MO.items[0]);     // Pluto, Patroclus and Didymos circle the centre they share with their moon
  MO.planet.position.set(0, 0, 0); if (ch) MO.planet.position.copy(ch.dot.position).multiplyScalar(-D.wobble);
  MO.glow.position.copy(MO.planet.position); MO.glow.scale.setScalar(Math.max(k * 0.55, D.radius_km * 2.9 * MO.k)); MO.glow.material.opacity = px(D.radius_km * MO.k) > 12 ? 0.28 : 0.85;
  if (MO.sun) MO.light.position.copy(MO.sun).multiplyScalar(100);
  MO.r.render(MO.scene, MO.cam);
  const used = [], put = (el, at, force) => {        // labels: the selected moon first, then the planet, then the large moons where there is room
    const s = at && moScreen(at), w = el.textContent.length * 7 + 12; el.hidden = true; if (!s) return;
    const x = s[0] + 8, y = s[1] - 8; if (!force && used.some(u => x < u[0] + u[2] && u[0] < x + w && Math.abs(y - u[1]) < 15)) return;
    used.push([x, y, w]); el.hidden = false; el.style.left = x + 'px'; el.style.top = y + 'px'; };
  const s = MO.items.find(i => i.m.c === MO.sel), hv = MO.hover; MO.tags.sel.textContent = s ? s.m.n : ''; MO.tags.hover.textContent = hv ? `${hv.m.n} · ${moPeriod(hv.m.P)}` : '';
  put(MO.tags.sel, s && s.dot.position, true); put(MO.tags.hover, hv && hv !== s && hv.dot.visible ? hv.dot.position : null, true); put(MO.tags.planet, MO.planet.position);
  for (const it of MO.items) if (it.big) put(MO.tags[it.m.c], it !== s && it !== hv && it.dot.visible ? it.dot.position : null);
}
function moList() {
  const D = MO.data.planets[MO.p], q = $('moFilter').value.trim().toLowerCase(), f = { n: (a, b) => a.n.localeCompare(b.n, 'en', { numeric: true }), a: (a, b) => a.a - b.a, y: (a, b) => a.y - b.y }[MO.sort];
  const L = D.moons.filter(m => !q || m.n.toLowerCase().replace(/[\s/]/g, '').includes(q.replace(/[\s/]/g, ''))).sort(f);
  const th = (k, t, tip) => `<th${k ? ` aria-sort="${MO.sort === k ? 'ascending' : 'none'}"` : ''}>${k ? `<button type="button" data-ms="${k}" title="${esc(tip)}">${t}${MO.sort === k ? ' ↑' : ''}</button>` : t}</th>`;
  $('moList').innerHTML = `<table class="ttab"><thead><tr>${th('n', 'Moon', 'sort by name')}${th('a', 'Distance', 'sort by mean distance from the planet')}${th('', 'Period')}${th('', 'Direction')}${th('y', 'Found', 'sort by year of discovery')}</tr></thead><tbody>${L.map(m =>
    `<tr data-mo="${m.c}" tabindex="0" class="${MO.sel === m.c ? 'sel' : ''}"><td><i style="background:${MO_G[m.g][0]}"></i><b>${esc(m.n)}</b></td><td class="num">${moKm(m.a)}</td><td class="num">${moPeriod(m.P)}</td><td>${MO.data.planets[MO.p].kind !== 'planet' ? '–' : m.g === 'regular' ? 'with the planet' : m.g === 'pro' ? 'forward' : 'backward'}</td><td class="num">${m.y || ''}</td></tr>`).join('')}</tbody></table>${L.length ? '' : '<p class="caveat">No moon matches.</p>'}`;
}
const moAtlas = m => BODIES.find(b => b.type === 'moon' && b.parent === MO.p && b.name === m.n);
function moInfo() {
  const D = MO.data.planets[MO.p], m = D.moons.find(x => x.c === MO.sel), P = moName(MO.p);
  if (!m) { $('moInfo').innerHTML = '<p>Click a moon in the figure or in the list. Drag to turn the view, scroll or pinch to zoom.</p>'; return; }
  const why = m.n === 'Moon' || D.kind !== 'planet' ? '' : m.g === 'regular' ? `It circles close in, in the direction ${P} spins.` : m.n === 'Triton' ? 'It circles close in but backward, which is why astronomers think Neptune captured it.' : m.g === 'pro' ? 'It belongs to the distant moons and goes round in the same direction as the planets circle the Sun.' : 'It belongs to the distant moons and goes round backward, opposite to the planets\' motion around the Sun.';
  const atlas = moAtlas(m);
  $('moInfo').innerHTML = `<h3>${esc(m.n)}</h3><p>${moKm(m.a)} from ${esc(P)} on average, once around in ${moPeriod(m.P)}. ${esc(why)}${m.approx ? ' JPL publishes no current position for it, so its place on the orbit is uncertain.' : ''}${atlas ? ` <button type="button" data-matlas="${esc(atlas.id)}">Resources and details</button>` : ''}</p>
    <div class="prof" data-prof="${esc(atlas ? atlas.id : 'm' + m.c)}"></div>`;
  pfFill();
}
function moPick(c, scroll) {
  MO.sel = MO.sel === c && !scroll ? null : c; const it = MO.items.find(i => i.m.c === MO.sel);
  for (const tr of $('moList').querySelectorAll('tr[data-mo]')) tr.classList.toggle('sel', tr.dataset.mo === MO.sel);
  MO.selLine.visible = !!it; moInfo(); if (!it) return;
  const v = new THREE.Vector3(), P = MO.selLine.geometry.attributes.position; for (let i = 0; i <= 256; i++) { moE(it.m, i / 256 * 2 * Math.PI, v); P.setXYZ(i, v.x, v.y, v.z); } P.needsUpdate = true; MO.selLine.material.color.set(MO_G[it.m.g][0]).lerp(new THREE.Color(0xffffff), 0.35);
  const far = it.m.el[0] > MO.reach * 1.2; if (!$('moZoom').hidden && (far ? 'all' : 'inner') !== MO.zoom) moZoom(far ? 'all' : 'inner');
  if (scroll) { let row = $('moList').querySelector(`[data-mo="${c}"]`); if (!row) { $('moFilter').value = ''; moList(); row = $('moList').querySelector(`[data-mo="${c}"]`); }
    const L = $('moList'); if (row && innerWidth > 820) L.scrollTo({ top: row.offsetTop - L.clientHeight / 2, behavior: 'smooth' }); }
}
async function moOpen(on, planet) {
  MO.on = on; $('btnMoons').setAttribute('aria-pressed', on); $('moonView').hidden = !on;
  if (!on) { if (location.hash.startsWith('#moons')) history.replaceState(null, '', location.pathname + location.search); return; }
  openPanel(false); if (CA.on) caOpen(false);
  for (const [b, v] of [['btnTable', state.tableView], ['btnNet3', state.net3d], ['btnNet', state.netView], ['btnTrade', state.tradeView], ['btnMission', state.mView]]) if (v) $(b).click();
  if (!MO.data) {
    $('moMeta').textContent = 'Loading the moons…';
    try { const r = await fetch('moons.json', { cache: 'no-cache' }); if (!r.ok) throw new Error(r.status); MO.data = await r.json(); }
    catch (e) { $('moMeta').textContent = 'The moon data did not load. Please reload the page.'; return; }
    if (!MO.on) return;
    moInit(); $('moPlanets').innerHTML = [['planet', 'Planets'], ['dwarf', 'Dwarf planets and candidates'], ['asteroid', 'Asteroids']].map(([k, t]) => `<span class="mogrp"><span class="lbl">${t}</span><span class="grp seg">${Object.entries(MO.data.planets).filter(([, v]) => v.kind === k).map(([id, v]) => `<button type="button" data-mp="${id}">${esc(v.name)} <small>${v.total}</small></button>`).join('')}</span></span>`).join('');
  }
  MO.t = Date.now(); moSize(); moPlanet(MO.data.planets[planet] ? planet : MO.p); moSun(); moHash(); MO.last = 0;
  if (!MO.loop) { MO.loop = true; } requestAnimationFrame(moFrame);
}
function moSun() {                                   // direction from the planet to the Sun, for the lit side
  const p = BY[MO.p] && helio(BY[MO.p], MO.t / 86400000 + 2440587.5); MO.sun = p ? moV(p.map(x => -x)).normalize() : MO.cam.position.clone().normalize(); }
function moHash() { try { history.replaceState(null, '', '#moons=' + MO.p); } catch (e) {} }
$('btnMoons').addEventListener('click', () => moOpen(!MO.on));
for (const id of ['btnAtlas', 'btnNet', 'btnNet3', 'btnTable', 'btnTrade', 'btnMission', 'btnClose', 'btnFind', 'btnJourney', 'btnLive', 'btnTour']) $(id).addEventListener('click', () => { if (MO.on) moOpen(false); });
$('moPlanets').addEventListener('click', e => { const b = e.target.closest('[data-mp]'); if (b) { moPlanet(b.dataset.mp); moSun(); moHash(); } });
$('moZoom').addEventListener('click', e => { const b = e.target.closest('[data-mz]'); if (b) moZoom(b.dataset.mz); });
$('moList').addEventListener('click', e => { const s = e.target.closest('[data-ms]'); if (s) { MO.sort = s.dataset.ms; moList(); return; } const r = e.target.closest('[data-mo]'); if (r) moPick(r.dataset.mo); });
$('moList').addEventListener('keydown', e => { const r = e.target.closest('tr[data-mo]'); if (r && e.key === 'Enter') moPick(r.dataset.mo); });
$('moFilter').addEventListener('input', moList);
$('moInfo').addEventListener('click', e => { const b = e.target.closest('[data-matlas]'); if (b) { moOpen(false); select(b.dataset.matlas); } });
$('moMeta').addEventListener('click', e => { const b = e.target.closest('[data-mobody]'); if (b) { moOpen(false); select(b.dataset.mobody); } });
$('moPlay').addEventListener('click', () => { MO.playing = !MO.playing; $('moPlay').textContent = MO.playing ? 'Pause' : 'Play'; });
$('moNow').addEventListener('click', () => { MO.t = Date.now(); });
$('moRate').addEventListener('change', e => { MO.rate = +e.target.value; });
$('panel').addEventListener('click', e => { const b = e.target.closest('[data-moons]'); if (b) moOpen(true, b.dataset.moons); });
{ const m = location.hash.match(/^#moons(?:=(\w+))?/); if (m) setTimeout(() => moOpen(true, m[1]), 600); }   // shared link: #moons=saturn
