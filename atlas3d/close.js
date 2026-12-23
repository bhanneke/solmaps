/* ---------- close approaches ----------
The near-Earth objects that pass within 0.05 AU of Earth from three days ago to 60 days ahead, around Earth with the
Moon's orbit for scale. Data: close_approaches.json (flyby/fetch_close.py: JPL's close-approach service for the list,
JPL Horizons for geocentric paths, refreshed daily). Unit in the scene: one lunar distance (LD, 384,400 km). Earth and
Moon are drawn at true size and marked with a ring, since at this scale they are smaller than a pixel. */
const CA = { data: null, on: false, sel: null, t: 0, rate: 6, playing: true, r: null, scene: null, cam: null, ctl: null, items: [], last: 0 };
const CA_H = 3600e3;
const caMs = s => Date.parse(s.replace(' ', 'T') + ':00Z');
const caFmt = ms => new Date(ms).toISOString().slice(0, 16).replace('T', ' ') + ' UTC';
function caAt(start, stepH, path, ms) {             // position at time ms by linear interpolation, or null outside the path
  const x = (ms - caMs(start)) / (stepH * CA_H), i = Math.floor(x);
  if (i < 0 || i >= path.length - 1) return null;
  const a = path[i], b = path[i + 1], f = x - i;
  return new THREE.Vector3(a[0] + (b[0] - a[0]) * f, a[2] + (b[2] - a[2]) * f, -(a[1] + (b[1] - a[1]) * f));   // ecliptic z up
}
const caV = p => new THREE.Vector3(p[0], p[2], -p[1]);
function caColor(ld) { const t = Math.min(1, Math.max(0, (ld - 0.3) / 18)), c = new THREE.Color(); c.setHSL(0.13 - 0.13 * t, 0.9, 0.62 - 0.12 * t); return c; }
function caRing(r, color) {                          // a flat marker ring in the camera's view, so tiny true-size bodies stay findable
  const m = new THREE.Mesh(new THREE.RingGeometry(r * 0.82, r, 40), new THREE.MeshBasicMaterial({ color, transparent: true, opacity: 0.9, side: THREE.DoubleSide }));
  m.userData.ring = r; return m;
}
let CA_GLOW = null;
function caGlow(color, opacity = 1) {                // a soft round sprite: bodies and objects stay visible against the black
  if (!CA_GLOW) {
    const c = document.createElement('canvas'); c.width = c.height = 64; const g = c.getContext('2d');
    const r = g.createRadialGradient(32, 32, 0, 32, 32, 32);
    r.addColorStop(0, 'rgba(255,255,255,1)'); r.addColorStop(0.25, 'rgba(255,255,255,0.85)'); r.addColorStop(0.5, 'rgba(255,255,255,0.25)'); r.addColorStop(1, 'rgba(255,255,255,0)');
    g.fillStyle = r; g.fillRect(0, 0, 64, 64); CA_GLOW = new THREE.CanvasTexture(c);
  }
  return new THREE.Sprite(new THREE.SpriteMaterial({ map: CA_GLOW, color, transparent: true, opacity, depthWrite: false }));
}
function caSunLon(ms) {                              // the Sun's ecliptic longitude seen from Earth (low-precision formula, about 0.01°)
  const d = ms / 86400000 + 2440587.5 - 2451545.0, g = (357.529 + 0.98560028 * d) * Math.PI / 180;
  return ((280.459 + 0.98564736 * d) + 1.915 * Math.sin(g) + 0.020 * Math.sin(2 * g)) * Math.PI / 180;
}
const caDir = lon => new THREE.Vector3(Math.cos(lon), 0, -Math.sin(lon));   // ecliptic direction in scene axes (see caV)
function caTag(text, cls) { const el = document.createElement('span'); el.className = 'calab' + (cls ? ' ' + cls : ''); el.textContent = text; el.hidden = true; document.querySelector('.castage').appendChild(el); return el; }
function caBuild() {
  const cv = $('caCanvas');
  CA.r = new THREE.WebGLRenderer({ canvas: cv, antialias: true, alpha: true });
  CA.r.setPixelRatio(Math.min(2, devicePixelRatio));
  CA.scene = new THREE.Scene();
  CA.cam = new THREE.PerspectiveCamera(45, 1, 0.001, 500); CA.cam.position.set(0, 17, 27);
  CA.ctl = new THREE.OrbitControls(CA.cam, cv); CA.ctl.enableDamping = true; CA.ctl.minDistance = 0.05; CA.ctl.maxDistance = 120;
  CA.scene.add(new THREE.AmbientLight(0xffffff, 0.8));
  const earth = new THREE.Mesh(new THREE.SphereGeometry(6371 / 384400, 24, 16), new THREE.MeshBasicMaterial({ color: 0x5aa0ff }));
  CA.earthRing = caRing(0.12, 0x5aa0ff); CA.earthRing.visible = false; CA.scene.add(earth, CA.earthRing);
  CA.earthGlow = caGlow(0x5aa0ff); CA.scene.add(CA.earthGlow);
  { const n = 1800, a = new Float32Array(n * 3);      // a fixed starfield far outside the scene
    for (let i = 0; i < n; i++) { const u = Math.random() * 2 - 1, f = Math.random() * 2 * Math.PI, r = 420, q = Math.sqrt(1 - u * u);
      a[i * 3] = r * q * Math.cos(f); a[i * 3 + 1] = r * u; a[i * 3 + 2] = r * q * Math.sin(f); }
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(a, 3));
    CA.scene.add(new THREE.Points(g, new THREE.PointsMaterial({ color: 0x9aa6c0, size: 1.1, sizeAttenuation: false, transparent: true, opacity: 0.7 }))); }
  CA.tags = [];
  for (const r of [5, 10, 20]) {                     // distance rings in the plane of Earth's orbit
    const pts = []; for (let i = 0; i <= 128; i++) { const f = i / 128 * 2 * Math.PI; pts.push(new THREE.Vector3(r * Math.cos(f), 0, r * Math.sin(f))); }
    CA.scene.add(new THREE.Line(new THREE.BufferGeometry().setFromPoints(pts), new THREE.LineBasicMaterial({ color: 0x51607a, transparent: true, opacity: 0.35 })));
    CA.tags.push({ el: caTag(`${r} LD`, 'ring'), at: () => new THREE.Vector3(r * Math.SQRT1_2, 0, r * Math.SQRT1_2) });
  }
  CA.path = new THREE.Line(new THREE.BufferGeometry().setFromPoints([new THREE.Vector3(-24, 0, 0), new THREE.Vector3(24, 0, 0)]),
                           new THREE.LineDashedMaterial({ color: 0x5aa0ff, dashSize: 0.6, gapSize: 0.4, transparent: true, opacity: 0.7 }));
  CA.path.computeLineDistances(); CA.scene.add(CA.path);
  CA.arrow = new THREE.Mesh(new THREE.ConeGeometry(0.35, 1.1, 16), new THREE.MeshBasicMaterial({ color: 0x5aa0ff })); CA.scene.add(CA.arrow);
  CA.sun = new THREE.Line(new THREE.BufferGeometry().setFromPoints([new THREE.Vector3(), new THREE.Vector3(24, 0, 0)]),
                          new THREE.LineBasicMaterial({ color: 0xffc94d, transparent: true, opacity: 0.55 })); CA.scene.add(CA.sun);
  CA.sunGlow = caGlow(0xffc94d, 0.9); CA.scene.add(CA.sunGlow);
  CA.tags.push({ el: caTag("Earth's path", 'earth'), at: () => CA.arrow.position });
  CA.tags.push({ el: caTag('toward the Sun', 'sun'), at: () => CA.sunGlow.position });
  CA.cp = new THREE.Mesh(new THREE.SphereGeometry(0.05, 12, 8), new THREE.MeshBasicMaterial({ color: 0xffffff })); CA.cp.visible = false; CA.scene.add(CA.cp);
  CA.cpTag = caTag('', 'cp'); CA.hoverTag = caTag('', 'hover');
  const D = CA.data, mp = D.moon.path;
  const moonLine = new THREE.Line(new THREE.BufferGeometry().setFromPoints(mp.map(caV)), new THREE.LineBasicMaterial({ color: 0x8d99b0, transparent: true, opacity: 0.45 }));
  CA.moon = new THREE.Mesh(new THREE.SphereGeometry(1737 / 384400, 16, 12), new THREE.MeshBasicMaterial({ color: 0xd8d8d8 }));
  CA.moonRing = caRing(0.08, 0xd8d8d8); CA.moonRing.visible = false; CA.moonGlow = caGlow(0xd8d8d8, 0.8); CA.scene.add(moonLine, CA.moon, CA.moonRing, CA.moonGlow);
  for (const o of D.objects) {
    const col = caColor(o.dist_ld);
    const pts = o.path.map(caV);
    const line = new THREE.Line(new THREE.BufferGeometry().setFromPoints(pts), new THREE.LineBasicMaterial({ color: col, transparent: true, opacity: 0.16 }));
    const trail = new THREE.Line(new THREE.BufferGeometry().setFromPoints(pts), new THREE.LineBasicMaterial({ color: col, transparent: true, opacity: 0.75 }));
    const dot = caGlow(col);
    o.name = o.name.replace(/^\((.*)\)$/, '$1');
    o.cp = pts.reduce((a, b) => b.length() < a.length() ? b : a);
    CA.scene.add(line, trail, dot); CA.items.push({ o, line, trail, dot });
  }
  addEventListener('resize', caSize); caSize();
}
function caSize() {
  if (!CA.r) return; const cv = $('caCanvas'), w = cv.clientWidth, h = cv.clientHeight;
  CA.r.setSize(w, h, false); CA.cam.aspect = w / Math.max(1, h); CA.cam.updateProjectionMatrix();
}
function caPlace(el, v) {                           // a label element at the screen position of v
  if (!v) { el.hidden = true; return; }
  const p = v.clone().project(CA.cam), cv = $('caCanvas');
  if (p.z > 1) { el.hidden = true; return; }
  el.hidden = false; el.style.left = ((p.x + 1) / 2 * cv.clientWidth + 8) + 'px'; el.style.top = ((1 - p.y) / 2 * cv.clientHeight - 8) + 'px';
}
function caNear(ev, px) {                            // the object dot nearest to the pointer, within px pixels
  const cv = $('caCanvas'), b = cv.getBoundingClientRect(), x = ev.clientX - b.left, y = ev.clientY - b.top; let best = null, bd = px;
  for (const it of CA.items) {
    if (!it.dot.visible) continue;
    const p = it.dot.position.clone().project(CA.cam); if (p.z > 1) continue;
    const d = Math.hypot((p.x + 1) / 2 * b.width - x, (1 - p.y) / 2 * b.height - y); if (d < bd) { bd = d; best = it; }
  }
  return best;
}
function caLabel(id, v) {                            // an HTML label at the screen position of v
  const el = $(id); if (!v) { el.hidden = true; return; }
  const p = v.clone().project(CA.cam), cv = $('caCanvas');
  if (p.z > 1) { el.hidden = true; return; }
  el.hidden = false; el.style.left = ((p.x + 1) / 2 * cv.clientWidth + 8) + 'px'; el.style.top = ((1 - p.y) / 2 * cv.clientHeight - 8) + 'px';
}
function caFrame(now) {
  if (!CA.on) return;
  requestAnimationFrame(caFrame);
  const dt = CA.last ? Math.min(0.1, (now - CA.last) / 1000) : 0; CA.last = now;
  const [w0, w1] = CA.data.window.map(caMs);
  if (CA.playing) { CA.t += dt * CA.rate * CA_H; if (CA.t > w1) CA.t = w0; }
  $('caTime').textContent = caFmt(CA.t);
  $('caSlider').value = Math.round((CA.t - w0) / CA_H);
  const m = caAt(CA.data.moon.start, CA.data.moon.step_h, CA.data.moon.path, CA.t);
  CA.moon.visible = CA.moonGlow.visible = !!m; if (m) { CA.moon.position.copy(m); CA.moonGlow.position.copy(m); }
  const scale = CA.cam.position.distanceTo(CA.ctl.target) / 14;   // dots and glows keep their screen size as the camera zooms
  const lon = caSunLon(CA.t), sun = caDir(lon), mov = caDir(lon - Math.PI / 2);   // Earth moves 90° behind the Sun's direction
  CA.sun.geometry.attributes.position.setXYZ(1, sun.x * 17, 0, sun.z * 17); CA.sun.geometry.attributes.position.needsUpdate = true;
  CA.sunGlow.position.copy(sun).multiplyScalar(17); CA.sunGlow.scale.setScalar(scale * 1.4);
  CA.path.rotation.y = Math.atan2(-mov.z, mov.x);
  CA.arrow.position.copy(mov).multiplyScalar(14); CA.arrow.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), mov);
  CA.earthGlow.scale.setScalar(scale * 0.9); CA.moonGlow.scale.setScalar(scale * 0.45);
  for (const it of CA.items) {
    const p = caAt(it.o.start, it.o.step_h, it.o.path, CA.t), hl = CA.sel === it.o.des;
    it.dot.visible = !!p; if (p) it.dot.position.copy(p);
    it.dot.scale.setScalar(scale * (hl ? 0.75 : 0.42));
    const k = Math.floor((CA.t - caMs(it.o.start)) / (it.o.step_h * CA_H)) + 1;   // the part of the path already flown
    const k0 = Math.max(0, k - Math.round(48 / it.o.step_h)), k1 = Math.max(0, Math.min(it.o.path.length, k));   // a two-day tail
    it.trail.geometry.setDrawRange(k0, Math.max(0, k1 - k0));
    it.line.material.opacity = CA.sel ? (hl ? 0.6 : 0.04) : 0.1;
    it.trail.material.opacity = CA.sel ? (hl ? 1 : 0.15) : 0.75;
  }
  for (const r of [CA.earthRing, CA.moonRing]) { r.scale.setScalar(scale); r.quaternion.copy(CA.cam.quaternion); }
  CA.ctl.update(); CA.r.render(CA.scene, CA.cam);
  const s = CA.items.find(i => i.o.des === CA.sel);
  caLabel('caLabSel', s && s.dot.visible ? s.dot.position : null); if (s) $('caLabSel').textContent = s.o.name;
  caLabel('caLabMoon', m); caLabel('caLabEarth', new THREE.Vector3());
  for (const t of CA.tags) caPlace(t.el, t.at());
  CA.cp.visible = !!s; if (s) { CA.cp.position.copy(s.o.cp); CA.cp.scale.setScalar(scale); CA.cpTag.textContent = `closest: ${s.o.dist_ld.toFixed(2)} LD, ${s.o.closest.slice(0, 10)}`; }
  caPlace(CA.cpTag, s ? s.o.cp : null);
  const h = CA.hover && CA.items.find(i => i.o.des === CA.hover && i.dot.visible); caPlace(CA.hoverTag, h && h.o.des !== CA.sel ? h.dot.position : null);
}
function caList() {
  const D = CA.data, now = Date.now();
  const rows = D.objects.slice().sort((a, b) => caMs(a.closest) - caMs(b.closest)).map(o => {
    const past = caMs(o.closest) < now, sz = o.size_m ? (o.size_m[0] === o.size_m[1] ? `${o.size_m[0]} m` : `${o.size_m[0]}–${o.size_m[1]} m`) : '?';
    return `<tr data-ca="${esc(o.des)}" class="${CA.sel === o.des ? 'sel' : ''}${past ? ' past' : ''}"><td class="num">${esc(o.closest.slice(0, 10))}</td><td><b>${esc(o.name)}</b></td>
      <td class="num" data-l="closest">${o.dist_ld.toFixed(2)} LD</td><td class="num" data-l="speed">${o.v_rel.toFixed(1)} km/s</td><td class="num" data-l="size">${sz}</td>
      <td class="num" data-l="to reach" title="${esc(CA_DV_TIP)}">${o.reach_dv.toFixed(1)} km/s</td></tr>`;
  }).join('');
  $('caList').innerHTML = `<table class="ttab"><thead><tr><th>Closest</th><th>Object</th><th title="lunar distances; the Moon orbits at 1">Distance</th><th>Speed</th><th title="from its brightness, for dark to bright surfaces">Size</th><th title="${esc(CA_DV_TIP)}">To reach</th></tr></thead><tbody>${rows}</tbody></table>`;
}
const CA_DV_TIP = 'speed change (Δv) from a 300 km Earth orbit to leave Earth at the object\'s own speed and meet it near the flyby; a first estimate';
function caPick(des) {
  CA.sel = CA.sel === des ? null : des; caList();
  const o = CA.data.objects.find(x => x.des === des);
  if (CA.sel && o) { CA.cam.position.setLength(Math.max(1.6, Math.min(40, o.dist_ld * 4))); CA.ctl.target.set(0, 0, 0);
    CA.t = caMs(o.closest) - 36 * CA_H; CA.playing = true; $('caPlay').textContent = 'Pause'; CA.rate = Math.max(2, Math.min(12, o.dist_ld * 1.5)); $('caRate').value = String(CA.rate); }
  $('caInfo').innerHTML = CA.sel && o ? `<b>${esc(o.name)}</b> passes Earth on ${esc(caFmt(caMs(o.closest)))} at ${o.dist_ld.toFixed(2)} lunar distances
    (${Math.round(o.dist_ld * 384400).toLocaleString('en')} km), ${o.v_rel.toFixed(1)} km/s relative to Earth. Size from its brightness: ${o.size_m ? `${o.size_m[0]}–${o.size_m[1]} m` : 'unknown'}.
    To reach it from Earth orbit: about ${o.reach_dv.toFixed(1)} km/s (for comparison: the departure burn from the same orbit out to the Moon's distance is about 3.1 km/s). <a href="https://ssd.jpl.nasa.gov/tools/sbdb_lookup.html#/?sstr=${encodeURIComponent(o.des)}" target="_blank" rel="noopener">JPL data</a>` : CA_INTRO;
}
const CA_INTRO = 'Click an object in the figure or in the list to follow its pass. Colours run from gold (closest) to red (farthest); each dot trails the last two days of its path. The grey ring is the Moon\'s orbit, the dashed blue line Earth\'s path around the Sun, the yellow line points to the Sun.';
function viewsOff() {                                // leave the table, network, trade-off and mission views; their buttons also close the caller, so this runs before it opens
  for (const [b, v] of [['btnTable', state.tableView], ['btnNet3', state.net3d], ['btnNet', state.netView], ['btnTrade', state.tradeView], ['btnMission', state.mView]]) if (v) $(b).click();
}
async function caOpen(on) {
  if (on) viewsOff();
  CA.on = on; $('btnClose').setAttribute('aria-pressed', on); $('caView').hidden = !on;
  if (!on) return;
  openPanel(false); if (ST.on) stOpen(false);
  if (!CA.data) {
    $('caInfo').textContent = 'Loading the close approaches…';
    try { const r = await fetch('close_approaches.json', { cache: 'no-cache' }); if (!r.ok) throw new Error(r.status); CA.data = await r.json(); }
    catch (e) { $('caInfo').textContent = 'The close-approach data is not available here.'; return; }
    const [w0, w1] = CA.data.window.map(caMs);
    $('caSlider').max = Math.round((w1 - w0) / CA_H); CA.t = Math.min(Math.max(Date.now(), w0), w1);
    $('caMeta').textContent = `${CA.data.objects.length} objects within ${CA.data.max_au} AU (${Math.round(CA.data.max_au * 149597870.7 / 384400)} lunar distances) of Earth, ${CA.data.window[0].slice(0, 10)} to ${CA.data.window[1].slice(0, 10)}. Source: ${CA.data.source}, fetched ${CA.data.fetched}.`;
    caBuild(); caList(); $('caInfo').textContent = CA_INTRO;
    { const sun = caDir(caSunLon(CA.t)); CA.cam.position.set(-sun.x * 26, 15, -sun.z * 26); }   // from the night side: the Sun lies beyond Earth
  }
  caSize(); CA.last = 0; requestAnimationFrame(caFrame);
}
$('btnClose').addEventListener('click', () => caOpen(!CA.on));
{ const cv = $('caCanvas'); let down = null;
  cv.addEventListener('pointerdown', e => { down = [e.clientX, e.clientY]; });
  cv.addEventListener('pointermove', e => { if (!CA.data) return; const it = caNear(e, 14); CA.hover = it ? it.o.des : null; cv.style.cursor = it ? 'pointer' : '';
    if (it) CA.hoverTag.textContent = `${it.o.name} · ${it.o.dist_ld.toFixed(2)} LD on ${it.o.closest.slice(0, 10)}`; });
  cv.addEventListener('pointerup', e => {             // a click, not a drag: pick the object under the pointer
    if (!down || Math.hypot(e.clientX - down[0], e.clientY - down[1]) > 5 || !CA.data) return;
    const it = caNear(e, e.pointerType === 'touch' ? 24 : 16); if (!it) return;
    if (CA.sel !== it.o.des) caPick(it.o.des);
    const row = $('caList').querySelector(`[data-ca="${CSS.escape(it.o.des)}"]`);
    if (row && innerWidth > 760) row.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
  }); }
for (const id of ['btnAtlas', 'btnNet', 'btnNet3', 'btnTable', 'btnTrade', 'btnMission']) $(id).addEventListener('click', () => { if (CA.on) caOpen(false); });
$('caList').addEventListener('click', e => { const r = e.target.closest('[data-ca]'); if (r) caPick(r.dataset.ca); });
$('caPlay').addEventListener('click', () => { CA.playing = !CA.playing; $('caPlay').textContent = CA.playing ? 'Pause' : 'Play'; });
$('caNow').addEventListener('click', () => { CA.t = Date.now(); });
$('caRate').addEventListener('change', e => { CA.rate = +e.target.value; });
$('caSlider').addEventListener('input', e => { CA.t = caMs(CA.data.window[0]) + (+e.target.value) * CA_H; });
// direct links: #close opens the view, #close=2026 XN7 picks an object; the list covers about two months, so an old link says when its object has left it
async function caLink() {
  const m = location.hash.match(/^#close(?:=(.+))?$/i); if (!m) return;
  if (!CA.on) await caOpen(true); if (!m[1] || !CA.data) return;
  let t = m[1]; try { t = decodeURIComponent(t); } catch (e) {} t = t.replace(/\+/g, ' '); const k = x => x.toLowerCase().replace(/[^0-9a-z]/g, '');
  const o = CA.data.objects.find(x => k(x.des) === k(t) || k(x.name) === k(t));
  if (!o) { $('caInfo').textContent = `${t} is not in the current list, which runs from three days ago to 60 days ahead. ${CA_INTRO}`; return; }
  if (CA.sel !== o.des) caPick(o.des);
  const row = $('caList').querySelector(`[data-ca="${CSS.escape(o.des)}"]`); if (row && innerWidth > 760) row.scrollIntoView({ block: 'nearest' });
}
addEventListener('hashchange', caLink); if (/^#close/i.test(location.hash)) setTimeout(caLink, 600);
