/* ---------- stars and constellations ----------
Two uses of one file, stars.json (atlas3d/make_stars.py: HYG catalogue v4.1, CC BY-SA 4.0; lines of d3-celestial, BSD):
1. The sky behind the map and the Moons view: every star down to magnitude 6 in its true direction, with constellation lines
   and names on request. stars.json loads after the map; until then, or without it, the scattered dots stay.
2. The Stars view: a constellation as seen from Earth, and from the side with every star at its distance.
The Stars view works in light-years with the Sun at the centre and celestial north up; the map has the ecliptic as its floor. */
const ST = { data: null, on: false, sel: 'Ori', star: -1, hover: -1, k: 0, to: 0, look: new THREE.Vector3(0, 0, -1), fov: 40, yaw: 1.35, pit: 0.12, rad: 1, all: true, sort: 'm', tags: [], sky: { on: false, names: [] }, last: 0 };
const ST_OB = 23.43928 * D2R, ST_FAR = 3000;         // light-years for background stars without a measured distance
const ST_ZOD = ['Psc', 'Ari', 'Tau', 'Gem', 'Cnc', 'Leo', 'Vir', 'Lib', 'Sco', 'Oph', 'Sgr', 'Cap', 'Aqr'];
const ST_DIPPER = ['Alkaid', 'Mizar', 'Alioth', 'Megrez', 'Phecda', 'Merak', 'Dubhe', 'Megrez'];
const ST_CHIPS = [['Ori', 'Orion'], ['dipper', 'Big Dipper'], ['Cas', 'Cassiopeia'], ['Gem', 'Gemini'], ['zodiac', 'Zodiac']];
const ST_PL = { sun: ['Sun', 0xffd27a], mercury: ['Mercury', 0xc9c3b8], venus: ['Venus', 0xfff0c9], mars: ['Mars', 0xff8a5c], jupiter: ['Jupiter', 0xf0d3ae], saturn: ['Saturn', 0xf1dfa8] };
const stSlug = n => n.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[^a-z]+/g, '-');
const stLy = d => !d ? 'not measured' : 'about ' + (d < 10 ? d.toFixed(1) : d < 100 ? String(Math.round(d)) : (d < 995 ? Math.round(d / 10) * 10 : Math.round(d / 100) * 100).toLocaleString('en'));
const stTint = ci => ci < 0 ? [0.66, 0.77, 1] : ci < 0.4 ? [0.87, 0.91, 1] : ci < 0.9 ? [1, 0.96, 0.86] : ci < 1.3 ? [1, 0.84, 0.6] : [1, 0.67, 0.43];
const stEcl = u => moV([u[0], u[1] * Math.cos(ST_OB) + u[2] * Math.sin(ST_OB), -u[1] * Math.sin(ST_OB) + u[2] * Math.cos(ST_OB)]);      // equatorial direction -> the map's axes
const stEq = u => moV(u);

function stLoad() {
  return ST.load || (ST.load = (async () => {
    const r = await fetch('stars.json'); if (!r.ok) throw new Error(r.status); const j = await r.json(), s = j.s, n = s.length / 5, D = { n, u: [], mag: new Float32Array(n), tint: new Float32Array(n * 3), d: new Float32Array(n), name: j.n, con: {}, order: [] };
    for (let i = 0; i < n; i++) { const a = s[i * 5] / 1000 * D2R, d = s[i * 5 + 1] / 1000 * D2R; D.u.push([Math.cos(d) * Math.cos(a), Math.cos(d) * Math.sin(a), Math.sin(d)]); D.mag[i] = s[i * 5 + 2] / 100; D.tint.set(stTint(s[i * 5 + 3] / 100), i * 3); D.d[i] = s[i * 5 + 4]; }
    for (const [id, name, en, lines] of j.c) { D.con[id] = { id, name, en, lines, slug: stSlug(name) }; D.order.push(id); }
    const by = {}; for (const i in D.name) by[D.name[i]] = +i;
    D.con.dipper = { id: 'dipper', name: 'Big Dipper', en: 'seven stars of the Great Bear', lines: [ST_DIPPER.map(x => by[x])], slug: 'big-dipper' };
    D.con.zodiac = { id: 'zodiac', name: 'Zodiac', en: 'the constellations on the Sun\'s path', lines: ST_ZOD.flatMap(c => D.con[c].lines), slug: 'zodiac' };
    for (const c of Object.values(D.con)) { c.stars = [...new Set(c.lines.flat())].sort((a, b) => D.mag[a] - D.mag[b]); const m = [0, 0, 0]; for (const i of c.stars) D.u[i].forEach((v, q) => { m[q] += v; }); const l = Math.hypot(...m); c.mid = m.map(v => v / l);
      c.ang = Math.max(...c.stars.map(i => Math.acos(Math.min(1, D.u[i].reduce((a, v, q) => a + v * c.mid[q], 0))))); c.max = Math.max(...c.stars.map(i => D.d[i])); }
    return (ST.data = D);
  })().catch(e => { ST.load = null; throw e; }));
}

/* the drawing of stars and lines */
const ST_SIZE = 'float stS(float m){ return clamp(1.7 * pow(1.3, 4.5 - m), 1.1, 9.); } ';
const ST_FRAG = 'varying vec3 c; varying float a; void main(){ float r = length(gl_PointCoord - .5) * 2.; if (r > 1.) discard; gl_FragColor = vec4(c, a * (smoothstep(.4, .24, r) + .4 * pow(1. - r, 3.))); }';
const ST_FIRST = { depthTest: false, depthWrite: false, transparent: false, blending: THREE.AdditiveBlending };      // drawn before everything else, so planets cover the sky
function stSkyDots(D, turn, dim, size = 2.3) {                   // stars infinitely far away: only the direction of view counts
  const g = new THREE.BufferGeometry(), p = new Float32Array(D.n * 3); D.u.forEach((u, i) => { const v = turn(u); p.set([v.x, v.y, v.z], i * 3); });
  g.setAttribute('position', new THREE.BufferAttribute(p, 3)); g.setAttribute('mag', new THREE.BufferAttribute(D.mag, 1)); g.setAttribute('tint', new THREE.BufferAttribute(D.tint, 3));
  const o = new THREE.Points(g, new THREE.ShaderMaterial({ ...ST_FIRST, uniforms: { px: { value: Math.min(2, devicePixelRatio || 1) }, dim: { value: dim } }, fragmentShader: ST_FRAG,
    vertexShader: ST_SIZE + `attribute float mag; attribute vec3 tint; uniform float px, dim; varying vec3 c; varying float a; void main(){ vec4 p = projectionMatrix * vec4(mat3(viewMatrix) * position, 1.); p.z = 0.; gl_Position = p; gl_PointSize = stS(mag) * ${size.toFixed(2)} * px; c = tint; a = dim * clamp(1.1 - mag * .12, .35, 1.); }` }));
  o.frustumCulled = false; o.renderOrder = -10; o.raycast = () => {}; return o;
}
function stSkyLines(D, ids, turn, hex, k) {
  const p = []; for (const id of ids) for (const l of D.con[id].lines) for (let i = 1; i < l.length; i++) for (const q of [l[i - 1], l[i]]) { const v = turn(D.u[q]); p.push(v.x, v.y, v.z); }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(p, 3));
  const o = new THREE.LineSegments(g, new THREE.ShaderMaterial({ ...ST_FIRST, uniforms: { c: { value: new THREE.Color(hex) }, k: { value: k } }, fragmentShader: 'uniform vec3 c; uniform float k; void main(){ gl_FragColor = vec4(c, k); }',
    vertexShader: 'void main(){ vec4 p = projectionMatrix * vec4(mat3(viewMatrix) * position, 1.); p.z = 0.; gl_Position = p; }' }));
  o.frustumCulled = false; o.renderOrder = -9; o.raycast = () => {}; return o;
}
function stRibbon(pairs, hex, width, dash) {         // lines with a width in pixels, between points [x, y, z]
  const A = [], B = [], S = [], ix = []; pairs.forEach(([a, b], n) => { for (const [p, q, e] of [[a, b, 0], [b, a, 1]]) for (const s of [-1, 1]) { A.push(p.x, p.y, p.z); B.push(q.x, q.y, q.z); S.push(e ? -s : s, e); } const o = n * 4; ix.push(o, o + 1, o + 2, o + 2, o + 1, o + 3); });
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(A, 3)); g.setAttribute('other', new THREE.Float32BufferAttribute(B, 3)); g.setAttribute('side', new THREE.Float32BufferAttribute(S, 2)); g.setIndex(ix);
  const o = new THREE.Mesh(g, new THREE.ShaderMaterial({ depthTest: false, depthWrite: false, transparent: true, side: THREE.DoubleSide, uniforms: { c: { value: new THREE.Color(hex) }, k: { value: 1 }, w: { value: width }, view: { value: new THREE.Vector2(1, 1) }, dash: { value: dash ? 1 : 0 } },
    vertexShader: `attribute vec3 other; attribute vec2 side; uniform float w; uniform vec2 view; varying float t; varying float q;
      vec4 at(vec3 p, vec3 o){ vec4 a = projectionMatrix * modelViewMatrix * vec4(p, 1.), b = projectionMatrix * modelViewMatrix * vec4(o, 1.); float e = 1e-3; return a.w < e && b.w > e ? mix(a, b, (e - a.w) / (b.w - a.w)) : a; }
      void main(){ vec4 a = at(position, other), b = at(other, position); vec2 pa = a.xy / a.w * view, pb = b.xy / b.w * view, d = pb - pa; float l = max(length(d), 1e-4); d /= l; if (a.w <= 0. || b.w <= 0.) d = vec2(0.);
        a.xy += vec2(-d.y, d.x) * side.x * w / view * a.w; a.z = 0.; gl_Position = a; t = side.y > .5 ? l : 0.; q = 1.; }`,
    fragmentShader: 'uniform vec3 c; uniform float k, dash; varying float t; varying float q; void main(){ if (dash > .5 && mod(t, 18.) > 6.) discard; gl_FragColor = vec4(c, k); }' }));
  o.frustumCulled = false; return o;
}

/* 1. the sky behind the map and the Moons view */
function stBehind(host, old, dim) { stLoad().then(D => { host.add(stSkyDots(D, stEcl, dim)); host.remove(old); old.geometry.dispose(); old.material.dispose(); }).catch(() => {}); }
const stGo = () => setTimeout(() => stBehind(scene, skyDots, 0.62), 900); if (document.readyState === 'complete') stGo(); else addEventListener('load', stGo);
async function stSky(on, sel) {                      // constellation lines and names on the map
  const Y = ST.sky; let D; try { D = await stLoad(); } catch (e) { return; }
  Y.on = on; $('btnSky').setAttribute('aria-pressed', String(on)); $('skyLabs').hidden = !on;
  if (!Y.lines && on) { Y.lines = stSkyLines(D, D.order, stEcl, 0x6f86b8, 0.42); scene.add(Y.lines);
    for (const id of D.order) { const el = document.createElement('div'); el.className = 'sklab'; el.textContent = D.con[id].name; $('skyLabs').appendChild(el); Y.names.push([id, el, stEcl(D.con[id].mid)]); } }
  if (Y.lines) Y.lines.visible = on;
  if (Y.hot) { scene.remove(Y.hot); Y.hot.geometry.dispose(); Y.hot.material.dispose(); Y.hot = null; } Y.sel = on ? sel || null : null;
  if (Y.sel) { Y.hot = stSkyLines(D, [Y.sel], stEcl, 0xffcf6b, 0.95); Y.hot.renderOrder = -8; scene.add(Y.hot); }
  if (on && !Y.loop) { Y.loop = true; stNames(); }
}
function stNames() {
  const Y = ST.sky; if (!Y.on) { Y.loop = false; return; } requestAnimationFrame(stNames);
  const R = new THREE.Matrix4().extractRotation(camera.matrixWorldInverse), v = new THREE.Vector4(), w = innerWidth, h = innerHeight, top = 1 - 2 * (document.querySelector('header.top').offsetHeight + 10) / h;
  for (const [id, el, u] of Y.names) { v.set(u.x, u.y, u.z, 1).applyMatrix4(R).applyMatrix4(camera.projectionMatrix); const x = v.x / v.w, y = v.y / v.w, ok = v.w > 0 && Math.abs(x) < 1 && y > -1 && y < top;
    el.hidden = !ok; if (ok) { el.style.left = (x + 1) / 2 * w + 'px'; el.style.top = (1 - y) / 2 * h + 'px'; el.classList.toggle('hot', id === Y.sel || (Y.sel === 'dipper' && id === 'UMa') || (Y.sel === 'zodiac' && ST_ZOD.includes(id))); } }
}
$('btnSky').addEventListener('click', () => stSky(!ST.sky.on));
async function stOnMap(id) {                         // the constellation behind Earth, on the map
  stOpen(false); await stSky(true, id); if (!ST.data) return; select(null); openPanel(false);
  const u = stEcl(id === 'zodiac' ? ST.data.con.Oph.mid : ST.data.con[id].mid), E = pos3.earth, side = new THREE.Vector3(0, 1, 0).cross(u).normalize();
  controls.target.copy(E); camera.position.copy(E).addScaledVector(u, -9).addScaledVector(side, 2.2).add(new THREE.Vector3(0, 1.6, 0)); state.follow = 'earth'; controls.update();
}

/* 2. the Stars view */
const stEase = t => t <= 0 ? 0 : t >= 1 ? 1 : t * t * t * (t * (6 * t - 15) + 10), stCon = () => ST.data.con[ST.sel];
const stAt = i => { const D = ST.data, d = D.d[i] || (stCon().stars.includes(i) ? stCon().max : ST_FAR); return stEq(D.u[i]).multiplyScalar(d); };
function stInit() {
  const cv = $('stCanvas'), D = ST.data; ST.r = new THREE.WebGLRenderer({ canvas: cv, antialias: true, alpha: true }); ST.r.setPixelRatio(Math.min(2, devicePixelRatio || 1));
  ST.scene = new THREE.Scene(); ST.cam = new THREE.PerspectiveCamera(40, 1, 0.01, 1e6);
  const g = new THREE.BufferGeometry(), p = new Float32Array(D.n * 3); for (let i = 0; i < D.n; i++) { const v = stEq(D.u[i]).multiplyScalar(D.d[i] || ST_FAR); p.set([v.x, v.y, v.z], i * 3); }
  g.setAttribute('position', new THREE.BufferAttribute(p, 3)); g.setAttribute('mag', new THREE.BufferAttribute(D.mag, 1)); g.setAttribute('tint', new THREE.BufferAttribute(D.tint, 3)); g.setAttribute('own', new THREE.BufferAttribute(new Float32Array(D.n), 1));
  ST.dots = new THREE.Points(g, new THREE.ShaderMaterial({ depthTest: false, depthWrite: false, transparent: true, blending: THREE.AdditiveBlending, uniforms: { px: { value: ST.r.getPixelRatio() }, near: { value: 1 }, rest: { value: 1 } }, fragmentShader: ST_FRAG,
    vertexShader: ST_SIZE + 'attribute float mag, own; attribute vec3 tint; uniform float px, near, rest; varying vec3 c; varying float a; void main(){ vec4 v = modelViewMatrix * vec4(position, 1.); float m = own > .5 ? mag : max(mag + 5. * log(length(v.xyz) / length(position)) / 2.302585, min(mag, 1.5)); vec4 p = projectionMatrix * v; p.z = 0.; gl_Position = p; gl_PointSize = stS(m) * 3. * px * near * (own > .5 ? 1.25 : 1.); c = tint; a = own > .5 ? 1. : rest * clamp(1.15 - m * .14, .12, 1.); }' }));
  ST.dots.frustumCulled = false; ST.dots.renderOrder = 3; ST.scene.add(ST.dots);
  const pr = []; for (const id of D.order) for (const l of D.con[id].lines) for (let i = 1; i < l.length; i++) pr.push(...[l[i - 1], l[i]].map(q => stEq(D.u[q]).multiplyScalar(100)));      // the other figures, seen from Earth only
  ST.rest = new THREE.LineSegments(new THREE.BufferGeometry().setFromPoints(pr), new THREE.LineBasicMaterial({ color: 0x6f86b8, transparent: true, depthTest: false })); ST.rest.frustumCulled = false; ST.scene.add(ST.rest);
  ST.here = caGlow(0x5aa0ff); ST.here.material.depthTest = false; ST.here.renderOrder = 4; ST.scene.add(ST.here);
  for (let i = 0; i < 26; i++) { const el = document.createElement('span'); el.className = 'calab stlab'; el.hidden = true; $('stStage').appendChild(el); el.pin = document.createElement('i'); el.pin.className = 'stpin'; el.pin.hidden = true; $('stStage').appendChild(el.pin); ST.tags.push(el); }
  const P = new Map(); let moved = 0, gap = 0;
  const spread = () => { const [a, b] = [...P.values()]; return Math.hypot(a[0] - b[0], a[1] - b[1]); };
  cv.addEventListener('pointerdown', e => { cv.setPointerCapture(e.pointerId); P.set(e.pointerId, [e.clientX, e.clientY]); if (P.size === 1) moved = 0; if (P.size === 2) gap = spread(); });
  cv.addEventListener('pointermove', e => {
    const o = P.get(e.pointerId); if (!o) { ST.hover = stNear(e, 14); cv.style.cursor = ST.hover >= 0 ? 'pointer' : 'grab'; return; }
    const dx = e.clientX - o[0], dy = e.clientY - o[1]; P.set(e.pointerId, [e.clientX, e.clientY]); moved += Math.hypot(dx, dy);
    if (P.size === 2) { const s = spread(); if (gap) stZoom(gap / s); gap = s; return; } if (moved < 4) return; stTurn(dx, dy);
  });
  const up = e => { const one = P.size === 1; P.delete(e.pointerId); gap = 0; if (one && moved < 5 && e.type === 'pointerup') stClick(e); };
  cv.addEventListener('pointerup', up); cv.addEventListener('pointercancel', up); cv.addEventListener('pointerleave', () => { ST.hover = -1; });
  cv.addEventListener('wheel', e => { e.preventDefault(); stZoom(Math.exp(Math.max(-60, Math.min(60, e.deltaY)) * 0.0025)); }, { passive: false });
  addEventListener('resize', stSize);
}
function stTurn(dx, dy) {
  if (ST.k > 0) { ST.yaw -= dx * 0.006; ST.pit = Math.max(-1.45, Math.min(1.45, ST.pit + dy * 0.006)); return; }
  ST.goal = null; const a = ST.fov * D2R / $('stCanvas').clientHeight, l = ST.look, lat = Math.max(-1.55, Math.min(1.55, Math.asin(l.y) + dy * a)), lon = Math.atan2(l.z, l.x) - dx * a / Math.max(0.15, Math.cos(Math.asin(l.y)));
  l.set(Math.cos(lat) * Math.cos(lon), Math.sin(lat), Math.cos(lat) * Math.sin(lon));
}
function stZoom(f) { if (ST.k > 0) { const m = stCon().max; ST.rad = Math.max(m * 0.08, Math.min(m * 25, ST.rad * f)); } else { if (ST.goal) ST.goal = null; ST.fov = Math.max(6, Math.min(115, ST.fov * f)); } }
function stSize() { if (!ST.r || !ST.on) return; const cv = $('stCanvas'), w = cv.clientWidth, h = Math.max(1, cv.clientHeight); ST.r.setSize(w, h, false); ST.cam.aspect = w / h; }
const stFit = c => { const a = Math.min(1, ST.cam.aspect); return c.id === 'zodiac' ? 78 : Math.max(16, Math.min(100, 2 * Math.atan(Math.tan(Math.min(1.1, c.ang * 1.22 + 0.02)) / a) / D2R)); };
function stScreen(v) { const p = v.clone().applyMatrix4(ST.cam.matrixWorldInverse); if (p.z > -1e-6) return null; p.applyMatrix4(ST.cam.projectionMatrix); const cv = $('stCanvas'); return [(p.x + 1) / 2 * cv.clientWidth, (1 - p.y) / 2 * cv.clientHeight]; }
function stNear(e, px, all) {                        // the star of the figure under the pointer, or of any figure
  const b = $('stCanvas').getBoundingClientRect(), D = ST.data; let best = -1, bd = px;
  for (const i of all ? Object.keys(D.name).map(Number) : stCon().stars) { const s = stScreen(all && !stCon().stars.includes(i) ? stEq(D.u[i]).multiplyScalar(D.d[i] || ST_FAR) : stAt(i)); if (!s) continue; const d = Math.hypot(s[0] - e.clientX + b.left, s[1] - e.clientY + b.top); if (d < bd) { bd = d; best = i; } }
  return best;
}
function stClick(e) {
  const t = e.pointerType === 'touch' ? 26 : 16, i = stNear(e, t); if (i >= 0) { stStar(ST.star === i ? -1 : i, true); return; }
  if (ST.k > 0) return; const j = stNear(e, t * 1.6, true); if (j < 0) return;
  const id = ST.data.order.find(c => ST.data.con[c].stars.includes(j)); if (id) stShow(id);
}
function stGroup() {                                 // lines and markers of the chosen figure
  const D = ST.data, c = stCon(), own = ST.dots.geometry.attributes.own, pos = ST.dots.geometry.attributes.position; own.array.fill(0);
  for (let i = 0; i < D.n; i++) if (!D.d[i]) { const v = stEq(D.u[i]).multiplyScalar(ST_FAR); pos.setXYZ(i, v.x, v.y, v.z); }
  for (const i of c.stars) { own.array[i] = 1; const v = stAt(i); pos.setXYZ(i, v.x, v.y, v.z); } own.needsUpdate = pos.needsUpdate = true;
  for (const o of [ST.fig, ST.rays, ST.path, ST.wander]) if (o) { ST.scene.remove(o); o.geometry.dispose(); o.material.dispose(); } ST.path = ST.wander = null;
  const pr = []; for (const l of c.lines) for (let i = 1; i < l.length; i++) pr.push([stAt(l[i - 1]), stAt(l[i])]);
  ST.fig = stRibbon(pr, 0xffcf6b, 1.6); ST.fig.renderOrder = 2; ST.scene.add(ST.fig);
  ST.rays = stRibbon(c.stars.map(i => [new THREE.Vector3(), stAt(i)]), 0x7fb4ff, 1.1, true); ST.rays.renderOrder = 1; ST.scene.add(ST.rays);
  if (c.id !== 'zodiac') return;
  const eq = (x, y, z) => stEq([x, y * Math.cos(ST_OB) - z * Math.sin(ST_OB), y * Math.sin(ST_OB) + z * Math.cos(ST_OB)]), R = 50, L = [];
  for (let i = 0; i < 180; i++) L.push([0, 1].map(e => { const a = (i + e) / 90 * Math.PI; return eq(Math.cos(a), Math.sin(a), 0).multiplyScalar(R); }));
  ST.path = stRibbon(L, 0x5fd0c0, 1.3); ST.scene.add(ST.path);      // the Sun's yearly path, and where Sun and planets stand today
  const jd = Date.now() / 864e5 + 2440587.5, E = helio(BY.earth, jd), g = new THREE.BufferGeometry(), p = [], t = [], m = []; ST.pl = [];
  for (const id in ST_PL) { const q = id === 'sun' ? [0, 0, 0] : helio(BY[id], jd), v = eq(q[0] - E[0], q[1] - E[1], q[2] - E[2]).normalize().multiplyScalar(R), k = new THREE.Color(ST_PL[id][1]); p.push(v.x, v.y, v.z); t.push(k.r, k.g, k.b); m.push(id === 'sun' ? -2.5 : -0.8); ST.pl.push([ST_PL[id][0], v]); }
  g.setAttribute('position', new THREE.Float32BufferAttribute(p, 3)); g.setAttribute('tint', new THREE.Float32BufferAttribute(t, 3)); g.setAttribute('mag', new THREE.Float32BufferAttribute(m, 1)); g.setAttribute('own', new THREE.Float32BufferAttribute(m.map(() => 1), 1));
  ST.wander = new THREE.Points(g, ST.dots.material.clone()); ST.wander.frustumCulled = false; ST.wander.renderOrder = 4; ST.scene.add(ST.wander);
}
function stMode(side, now) {
  if (ST.sel === 'zodiac') side = false; ST.to = side ? 1 : 0; const c = stCon();
  if (side && ST.k === 0) { ST.yaw = 1.35; ST.pit = 0.12; ST.goal = null; const t = Math.tan(20 * D2R); ST.rad = Math.max(c.max * 0.7 / t / ST.cam.aspect, c.max * Math.tan(Math.min(1, c.ang)) * 0.9 / t); }
  if (now || matchMedia('(prefers-reduced-motion: reduce)').matches) ST.k = ST.to;
  if (!side) { ST.look.copy(stEq(c.mid)); ST.fov = stFit(c); }
  for (const b of $('stMode').children) b.setAttribute('aria-pressed', String(+b.dataset.sk === ST.to)); stHash();
}
function stShow(id, side) {
  const from = ST.look.clone(), first = !ST.fig; ST.sel = id; ST.star = ST.hover = -1; const c = stCon(); ST.k = ST.to = 0; stGroup();
  const to = stEq(id === 'zodiac' ? [Math.cos(255 * D2R) * Math.cos(20 * D2R), Math.sin(255 * D2R) * Math.cos(20 * D2R), -Math.sin(20 * D2R)] : c.mid);
  ST.goal = first || matchMedia('(prefers-reduced-motion: reduce)').matches ? null : { from, to, f0: ST.fov, f1: stFit(c), t: 0 }; if (!ST.goal) { ST.look.copy(to); ST.fov = stFit(c); }
  for (const b of $('stChips').children) b.setAttribute('aria-pressed', String(b.dataset.st === id)); $('stSel').value = ST.data.order.includes(id) ? id : '';
  $('stMode').hidden = id === 'zodiac'; for (const b of $('stMode').children) b.setAttribute('aria-pressed', String(b.dataset.sk === '0'));
  stInfo(); stList(); stHash(); clearTimeout(ST.later); if (side && id !== 'zodiac') ST.later = setTimeout(() => { if (ST.on && ST.sel === id) stMode(true); }, 1600);
}
function stFrame(now) {
  if (!ST.on) return; requestAnimationFrame(stFrame); const dt = ST.last ? Math.min(0.1, (now - ST.last) / 1000) : 0; ST.last = now;
  const c = stCon(), D = ST.data, cam = ST.cam;
  if (ST.goal) { const g = ST.goal; g.t += dt / 1.3; const e = stEase(g.t), w = Math.acos(Math.max(-1, Math.min(1, g.from.dot(g.to)))); ST.fov = g.f0 * Math.pow(g.f1 / g.f0, e) * (1 + 0.35 * Math.sin(Math.PI * e) * Math.min(1, w));
    if (w < 1e-4 || w > 3.1) ST.look.copy(e < 0.5 && w > 3.1 ? g.from : g.to); else ST.look.copy(g.from).multiplyScalar(Math.sin((1 - e) * w) / Math.sin(w)).addScaledVector(g.to, Math.sin(e * w) / Math.sin(w)).normalize(); if (g.t >= 1) ST.goal = null; }
  if (ST.k !== ST.to) ST.k = ST.to ? Math.min(1, ST.k + dt / 4.2) : Math.max(0, ST.k - dt / 2.6);
  const k = stEase(ST.k), m = stEq(c.mid), up0 = Math.abs(m.y) > 0.995 ? new THREE.Vector3(1, 0, 0) : new THREE.Vector3(0, 1, 0), r0 = m.clone().cross(up0).normalize(), ax = r0.clone().cross(m).normalize(), half = c.max / 2;
  const a = k * ST.yaw, p = k * ST.pit, d = m.clone().multiplyScalar(-Math.cos(a) * Math.cos(p)).addScaledVector(r0, Math.sin(a) * Math.cos(p)).addScaledVector(ax, Math.sin(p)), C = m.clone().multiplyScalar(half);
  cam.position.copy(C).addScaledVector(d, half + (ST.rad - half) * k); if (k === 0) cam.position.set(0, 0, 0);
  const look = ST.look.clone().lerp(d.clone().negate(), Math.min(1, k * 4)).normalize(); cam.up.copy(up0).lerp(ax, k).normalize(); cam.fov = ST.fov * Math.pow(40 / ST.fov, k); cam.lookAt(cam.position.clone().add(look)); cam.updateProjectionMatrix(); cam.updateMatrixWorld();
  const cv = $('stCanvas'), w = cv.clientWidth, h = cv.clientHeight; for (const o of [ST.fig, ST.rays, ST.path]) if (o) o.material.uniforms.view.value.set(w, h);
  ST.fig.material.uniforms.k.value = c.id === 'zodiac' ? 0.75 : 0.85; ST.rays.visible = k > 0.35; ST.rays.material.uniforms.k.value = Math.max(0, (k - 0.35) / 0.65) * 0.55;
  ST.rest.visible = ST.all && k < 0.3; ST.rest.material.opacity = 0.3 * (1 - k / 0.3); ST.dots.material.uniforms.rest.value = 1 - 0.45 * k; ST.dots.material.uniforms.near.value = k > 0 ? 1 : Math.max(1, Math.min(1.5, Math.pow(40 / ST.fov, 0.35)));
  ST.here.visible = k > 0.35; ST.here.position.set(0, 0, 0); ST.here.scale.setScalar(cam.position.length() * 0.05 * Math.tan(cam.fov * D2R / 2) / Math.tan(20 * D2R));
  ST.r.render(ST.scene, cam);
  const ys = c.stars.map(i => stScreen(stAt(i))).filter(Boolean).map(s => s[1]).sort((a, b) => a - b), mid = ys[ys.length >> 1] || h / 2, used = []; let n = 0;                // labels: the chosen star first, then by brightness, where there is room
  const side = k > 0.6, add = (v, html, wd, cls, force) => { if (n >= ST.tags.length) return; const s = stScreen(v), hh = side ? 30 : 16; if (!s || s[0] < -20 || s[0] > w + 20 || s[1] < 0 || s[1] > h) return;
    const X = [[s[0] + 10, s[1] - hh / 2], [s[0] - 10 - wd, s[1] - hh / 2], [s[0] - wd / 2, s[1] - hh - 9], [s[0] - wd / 2, s[1] + 9]]; if (side) { X.length = 0; const up = s[1] < mid ? -1 : 1; for (const o of [26, 62, 98, 134, 170]) for (const u of [up, -up]) for (const q of [0, -wd * 0.32, wd * 0.32]) X.push([s[0] - wd / 2 + q, u < 0 ? s[1] - hh - o : s[1] + o]); }
    const at = X.find(q => q[0] > 2 && q[0] + wd < w - 2 && q[1] > 34 && q[1] + hh < h - 44 && !used.some(u => q[0] < u[0] + u[2] && u[0] < q[0] + wd && q[1] < u[1] + u[3] && u[1] < q[1] + hh)) || (force ? X[0] : null); if (!at) return;
    used.push([at[0], at[1], wd, hh]); if (side) used.push([s[0] - 3, Math.min(s[1], at[1]), 6, Math.abs(at[1] - s[1])]); const el = ST.tags[n++], key = html + cls; if (el.dataset.k !== key) { el.dataset.k = key; el.innerHTML = html; el.className = 'calab stlab ' + cls; } el.hidden = false; el.style.left = at[0] + 'px'; el.style.top = at[1] + 'px';
    el.pin.hidden = !side; if (side) { const up = at[1] < s[1], y0 = up ? at[1] + hh + 1 : s[1] + 5, y1 = up ? s[1] - 5 : at[1] - 1; el.pin.style.cssText = `left:${s[0]}px;top:${y0}px;height:${Math.max(0, y1 - y0)}px`; } };
  const star = (i, cls, force) => { const t = D.name[i] || '', x = stLy(D.d[i]) + (D.d[i] ? ' light-years' : ''); add(stAt(i), side ? `<b>${esc(t)}</b><br><small>${esc(D.d[i] ? x : 'distance not measured')}</small>` : `<b>${esc(t)}</b>`, side ? Math.max(t.length * 7.2, x.length * 6) + 8 : t.length * 7.2 + 8, cls, force); };
  if (k < 0.1 || side) {
    if (side) add(new THREE.Vector3(), '<b>You are here</b>', 92, 'here', true);
    if (ST.star >= 0) star(ST.star, 'sel', true); if (ST.hover >= 0 && ST.hover !== ST.star) star(ST.hover, 'hov', true);
    if (c.id === 'zodiac') { for (const [t, v] of ST.pl) add(v, `<b>${t}${t === 'Sun' ? ' today' : ''}</b>`, t.length * 7.4 + (t === 'Sun' ? 44 : 8), 'pl'); for (const id of ST_ZOD) add(stEq(D.con[id].mid), `<b>${esc(D.con[id].name)}</b>`, D.con[id].name.length * 7.4 + 8, 'con'); }
    else { const plain = i => /^[^\s\d]+( [A-Z][a-z]+)?$/.test(D.name[i]) && !/^(Alpha|Beta|Gamma|Delta|Epsilon|Zeta|Eta|Theta|Iota|Kappa|Lambda|Mu|Nu|Xi|Omicron|Pi|Rho|Sigma|Tau|Upsilon|Phi|Chi|Psi|Omega|HR|HIP) /.test(D.name[i]);
      for (const i of c.stars.filter(plain).slice(0, side ? 8 : 12)) if (i !== ST.star && i !== ST.hover) star(i, ''); }
    if (!side && ST.all && ST.fov > 24) for (const id of D.order) if (id !== c.id && !(c.id === 'zodiac' && ST_ZOD.includes(id)) && !(c.id === 'dipper' && id === 'UMa')) add(stEq(D.con[id].mid), esc(D.con[id].name), D.con[id].name.length * 6.6 + 8, 'other');
  }
  for (; n < ST.tags.length; n++) ST.tags[n].hidden = ST.tags[n].pin.hidden = true;
}
function stInfo() {
  const D = ST.data, c = stCon(), known = c.stars.filter(i => D.d[i]).sort((a, b) => D.d[a] - D.d[b]), lo = known[0], hi = known[known.length - 1], nm = i => esc(D.name[i]);
  const body = c.id === 'zodiac' ? `<p>Seen from Earth, the Sun crosses 13 constellations in a year. The green line is its path; the Sun and the planets stand where they are today. Astrology uses twelve signs and leaves out Ophiuchus, the Serpent Bearer.</p>`
    : c.id === 'dipper' ? `<p>The Big Dipper is part of the Great Bear. Five of its seven stars stand close together, about 80 to 90 light-years away. Dubhe and Alkaid, at its two ends, stand farther.</p>`
    : `<p>${esc(c.en[0].toUpperCase() + c.en.slice(1))}. ${c.stars.length} stars draw the figure. The nearest, ${nm(lo)}, is ${stLy(D.d[lo])} light-years away, the farthest, ${nm(hi)}, ${stLy(D.d[hi])}.</p>`;
  $('stInfo').innerHTML = `<h3>${esc(c.name)}</h3>${body}${c.id === 'zodiac' ? '' : '<p>The figure exists only from our direction. From the side, its stars stand at very different distances.</p>'}<p><button type="button" data-stmap="${esc(c.id)}">Show it on the map</button></p>`;
}
function stList() {
  const D = ST.data, c = stCon();
  if (c.id === 'zodiac') { $('stList').innerHTML = `<div class="list">${ST_ZOD.map(id => `<button type="button" data-stcon="${id}">${esc(D.con[id].name)}</button>`).join('')}</div>`; return; }
  const L = [...c.stars].sort(ST.sort === 'd' ? (a, b) => (D.d[a] || 1e9) - (D.d[b] || 1e9) : (a, b) => D.mag[a] - D.mag[b]), th = (k, t, tip) => `<th aria-sort="${ST.sort === k ? 'ascending' : 'none'}"><button type="button" data-ss="${k}" title="${tip}">${t}${ST.sort === k ? ' ↑' : ''}</button></th>`;
  $('stList').innerHTML = `<table class="ttab"><thead><tr><th>Star</th>${th('d', 'Light-years', 'sort by distance')}${th('m', 'Magnitude', 'sort by brightness; a smaller number is a brighter star')}</tr></thead><tbody>${L.map(i => `<tr data-star="${i}" tabindex="0" class="${ST.star === i ? 'sel' : ''}"><td><i style="background:rgb(${[0, 1, 2].map(q => Math.round(D.tint[i * 3 + q] * 255)).join(',')})"></i><b>${esc(D.name[i])}</b></td><td class="num">${stLy(D.d[i])}</td><td class="num">${D.mag[i].toFixed(1)}</td></tr>`).join('')}</tbody></table>`;
}
function stStar(i, scroll) { ST.star = i; for (const tr of $('stList').querySelectorAll('tr[data-star]')) { const on = +tr.dataset.star === i; tr.classList.toggle('sel', on); const L = $('stList'); if (on && scroll && innerWidth > 820) L.scrollTo({ top: tr.offsetTop - L.clientHeight / 2, behavior: 'smooth' }); } }
function stHash() { try { history.replaceState(null, '', '#stars=' + stCon().slug + (ST.to ? '/side' : '')); } catch (e) {} }
async function stOpen(on, id, side) {
  if (on) viewsOff();
  ST.on = on; $('btnStars').setAttribute('aria-pressed', String(on)); $('starView').hidden = !on; clearTimeout(ST.later);
  if (!on) { if (location.hash.startsWith('#stars')) history.replaceState(null, '', location.pathname + location.search); return; }
  openPanel(false); if (CA.on) caOpen(false); if (MO.on) moOpen(false); if (PC.on) pcOpen(false);
  if (!ST.r) {
    $('stInfo').innerHTML = '<p>Loading the stars…</p>'; let D; try { D = await stLoad(); } catch (e) { $('stInfo').innerHTML = '<p>The star data did not load. Please reload the page.</p>'; return; }
    if (!ST.on) return; if (!ST.r) { stInit(); $('stChips').innerHTML = ST_CHIPS.map(([k, t]) => `<button type="button" data-st="${k}" aria-pressed="false">${t}</button>`).join(''); $('stSel').innerHTML = '<option value="">All 88 constellations</option>' + D.order.map(k => `<option value="${k}">${esc(D.con[k].name)}</option>`).join(''); }
  }
  const q = stSlug(id || ''), hit = Object.values(ST.data.con).find(c => c.slug === q || c.id.toLowerCase() === q); stSize(); stShow(hit ? hit.id : ST.sel, side); ST.last = 0; requestAnimationFrame(stFrame);
}
$('btnStars').addEventListener('click', () => stOpen(!ST.on));
for (const id of ['btnAtlas', 'btnNet', 'btnNet3', 'btnTable', 'btnTrade', 'btnMission', 'btnClose', 'btnWindows', 'btnMoons', 'btnFind', 'btnJourney', 'btnLive', 'btnTour']) $(id).addEventListener('click', () => { if (ST.on) stOpen(false); });
$('stChips').addEventListener('click', e => { const b = e.target.closest('[data-st]'); if (b) stShow(b.dataset.st); });
$('stSel').addEventListener('change', e => { if (e.target.value) stShow(e.target.value); });
$('stMode').addEventListener('click', e => { const b = e.target.closest('[data-sk]'); if (b) { clearTimeout(ST.later); stMode(b.dataset.sk === '1'); } });
$('stAll').addEventListener('click', () => { ST.all = !ST.all; $('stAll').setAttribute('aria-pressed', String(ST.all)); });
$('stInfo').addEventListener('click', e => { const b = e.target.closest('[data-stmap]'); if (b) stOnMap(b.dataset.stmap); });
$('stList').addEventListener('click', e => { const s = e.target.closest('[data-ss]'), c = e.target.closest('[data-stcon]'), r = e.target.closest('[data-star]'); if (s) { ST.sort = s.dataset.ss; stList(); } else if (c) stShow(c.dataset.stcon); else if (r) stStar(ST.star === +r.dataset.star ? -1 : +r.dataset.star); });
$('stList').addEventListener('keydown', e => { const r = e.target.closest('tr[data-star]'); if (r && e.key === 'Enter') stStar(+r.dataset.star); });
function stLink() { const m = location.hash.match(/^#stars(?:=([^/]+))?(\/side)?$/i); if (!m) return; const q = stSlug(decodeURIComponent(m[1] || '')); if (!(ST.on && ST.data && stCon().slug === q && !!m[2] === !!ST.to)) stOpen(true, q, !!m[2]); }
addEventListener('hashchange', stLink); if (/^#stars/i.test(location.hash)) setTimeout(stLink, 500);      // shared links: #stars=orion, #stars=orion/side, #stars=big-dipper, #stars=zodiac
