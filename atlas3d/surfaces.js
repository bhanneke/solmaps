/* ---------- surfaces ----------
Pictures on the planets, dwarf planets and larger moons, on the map and in the Moons view (first version: Hirte session,
December 2026). Files in docs/surfaces: planets, Sun, clouds, Saturn's rings and the imagined Eris, Haumea and Makemake from
Solar System Scope (CC BY 4.0, scaled down); moons, Pluto, Ceres and Vesta from USGS Astrogeology maps of NASA missions, blank
areas filled with terrain of the same body (atlas3d/surfaces_fill.py). They load after the map is up, one body at a time; a
body whose picture fails keeps its plain colour.
The bodies turn: axis, rotation angle for the date and rate from the IAU working group (WGCCRE reports 2009 and 2015), so the
right side faces the Sun. When the map plays so fast that a planet would whirl, it turns at a calm rate instead and finds its
true angle again when time slows down. Moons keep one face toward their planet, as the real ones do.
Close-ups: when a body fills enough of the screen, a sharp picture from docs/surfaces/hd replaces the small one
(atlas3d/surfaces_hd.py); Mars and the Moon also get relief from measured heights, Earth its city lights. */
const SK = { tex: {}, base: 'surfaces/', small: Math.min(innerWidth, innerHeight) < 600, ring: null, done: false };
const SK_FILE = { venus: 'venus_atmosphere', earth: 'earth_daymap' };
const SK_IDS = ['earth', 'mars', 'jupiter', 'saturn', 'venus', 'mercury', 'moon', 'uranus', 'neptune', 'pluto', 'ceres', 'io', 'europa', 'ganymede', 'callisto', 'titan', 'triton', 'enceladus', 'charon', 'eris', 'haumea', 'makemake', 'vesta', 'phobos', 'deimos'];
const SK_POLE = { mercury: [0.0914, -0.0816, 0.9925], venus: [0.0187, 0.0109, 0.9998], earth: [0, 0.3978, 0.9175], mars: [0.4462, -0.0555, 0.8932], jupiter: [-0.0146, -0.0358, 0.9993], saturn: [0.0855, 0.4624, 0.8825],
  uranus: [0.212, 0.968, -0.1344], neptune: [0.3559, -0.3068, 0.8827], pluto: [-0.678, 0.6245, -0.3878], ceres: [0.1441, 0.0285, 0.9892], vesta: [0.4663, -0.2603, 0.8455] };      // ecliptic J2000, as in moons.json; moons take their planet's
const SK_AIR = { earth: [0x6db3ff, 0.9], venus: [0xffe2a8, 0.5], mars: [0xffa57a, 0.3], uranus: [0xa8f0ff, 0.35], neptune: [0x7ea2ff, 0.45], titan: [0xffb85a, 0.6] };
const SK_ROT = { sun: [286.13, 63.87, 84.176, 14.1844], mercury: [281.0103, 61.4155, 329.5988, 6.1385108], venus: [272.76, 67.16, 160.20, -1.4813688], earth: [0, 90, 190.147, 360.9856235], mars: [317.68143, 52.8865, 176.630, 350.89198226],
  jupiter: [268.057, 64.495, 284.95, 870.536], saturn: [40.589, 83.537, 38.90, 810.7939024], uranus: [257.311, -15.175, 203.81, -501.1600928], neptune: [299.36, 43.46, 249.978, 541.1397757], pluto: [132.993, -6.163, 302.695, 56.3625225],
  ceres: [291.418, 66.764, 170.65, 952.1532], vesta: [309.031, 42.235, 285.39, 1617.3329428] };      // pole (RA, Dec), angle of the prime meridian at J2000 and degrees a day
const SK_FREE = { haumea: 360 / (3.9154 / 24), makemake: 360 / (22.8266 / 24), eris: 360 / 15.7859 };      // Haumea, Makemake: rate from JPL's Small-Body Database, axis upright by choice. Eris turns in step with its moon Dysnomia (arXiv 2211.07987, 2303.13445), axis = pole of that orbit
const SK_FREE_POLE = { eris: [0.57602, 0.664924, 0.475476] };
const SK_CAP = 45 * D2R, skUp = new THREE.Vector3(0, 1, 0), skQ = new THREE.Quaternion(), skM = new THREE.Matrix4(), skBase = {};
function skFrame(id) {                               // the body's frame at angle zero: x along the node of its equator, y along the pole, as the pictures are wrapped
  if (skBase[id]) return skBase[id]; const R = SK_ROT[id]; if (!R) { const q = new THREE.Quaternion(); if (SK_FREE_POLE[id]) q.setFromUnitVectors(skUp, moV(SK_FREE_POLE[id]).normalize()); return (skBase[id] = q); }
  const o = 23.43928 * D2R, a = R[0] * D2R, d = R[1] * D2R, v = (x, y, z) => moV([x, y * Math.cos(o) + z * Math.sin(o), -y * Math.sin(o) + z * Math.cos(o)]);
  const P = v(Math.cos(d) * Math.cos(a), Math.cos(d) * Math.sin(a), Math.sin(d)), N = v(-Math.sin(a), Math.cos(a), 0);
  return (skBase[id] = new THREE.Quaternion().setFromRotationMatrix(skM.makeBasis(N, P, new THREE.Vector3().crossVectors(N, P))));
}
const skRate = id => (SK_ROT[id] ? SK_ROT[id][3] : SK_FREE[id] || 0) * D2R, skAngle = (id, jd) => (((SK_ROT[id] ? SK_ROT[id][2] : 0) + skRate(id) / D2R * (jd - 2451545)) % 360) * D2R;
function skSpin(store, id, jd, dt, mesh) {           // the shown angle: the true one, or a calm turn while time races
  const w = skRate(id), s = store[id] || (store[id] = { a: skAngle(id, jd), jd }), step = w * (jd - s.jd), cap = (skCU && skCU.id === id ? 5 * D2R : SK_CAP) * Math.pow(Math.abs(w) / (360.98 * D2R), 0.35); s.jd = jd;
  if (dt > 0 && Math.abs(step) > cap * dt) s.a += Math.sign(step) * cap * dt;
  else { s.a += step; const e = skAngle(id, jd) - s.a; s.a += Math.atan2(Math.sin(e), Math.cos(e)) * Math.min(1, dt * 2.5); }
  mesh.quaternion.copy(skFrame(id)).multiply(skQ.setFromAxisAngle(skUp, s.a));
}
const skAx = {};
function skAxis(id) {                                // a moon's axis: square to its orbit, north end on its planet's north side (Triton's orbit is tilted); the Moon's: 1.5 degrees off the ecliptic pole, drawn on it
  if (skAx[id]) return skAx[id]; const y = moV(id === 'moon' ? [0, 0, 1] : SK_POLE[BY[id].parent]).normalize(), q = MOON_TRUE[id];
  if (id !== 'moon' && q) { const n = moV([q[4] * q[8] - q[5] * q[7], q[5] * q[6] - q[3] * q[8], q[3] * q[7] - q[4] * q[6]]).normalize(); y.copy(n.dot(y) < 0 ? n.negate() : n); }
  return (skAx[id] = y);
}
function skFace(id) {                                // a moon turns once per orbit: longitude zero looks at its planet
  const b = BY[id], o = objs[id], c = pos3[b.parent], p = pos3[id]; if (!c || !p) return;
  const y = skAxis(id), x = c.clone().sub(p); x.addScaledVector(y, -x.dot(y)).normalize();
  o.mesh.quaternion.setFromRotationMatrix(skM.makeBasis(x, y, new THREE.Vector3().crossVectors(x, y)));
}
const skShown = {}, skShownMo = {}, SK_LOCKED = MOONS.map(m => m.id).filter(id => id === 'moon' || SK_POLE[BY[id].parent]);
/* close-ups: sharp pictures near a body, and the camera flight of the "Close-up" button */
const SK_HD = { mercury: {}, venus: {}, earth: { clouds: 'earth_clouds', night: 'earth_night' }, moon: { relief: 'moon_relief' }, mars: { relief: 'mars_relief' }, jupiter: {}, saturn: {}, uranus: {}, neptune: {} };
const skSharp = {}, SK_SHARP_PX = 170, SK_SHARP_MAX = SK.small ? 1 : 3;          // radius on the screen from which the small picture looks soft; how many bodies stay sharp at once
let skCU = null, skCheck = 0, skShift = 0;
async function skPic(f) {                            // decoded before it is used, so the map does not stutter
  const im = new Image(); im.src = SK.base + 'hd/' + f + '.jpg'; await im.decode();
  let pic = im; if (SK.small) { pic = document.createElement('canvas'); pic.width = 2048; pic.height = 1024; pic.getContext('2d').drawImage(im, 0, 0, 2048, 1024); }      // phones: a quarter of the memory
  const t = new THREE.Texture(pic); t.anisotropy = SK.small ? 4 : 16; t.needsUpdate = true; return t;
}
function skNight(m, night) {                         // Earth: city lights where the Sun is down, a soft glint on the water
  m.onBeforeCompile = s => { s.uniforms.skNight = { value: night };
    s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nuniform sampler2D skNight;')
      .replace('#include <roughnessmap_fragment>', '#include <roughnessmap_fragment>\nroughnessFactor = mix(1., .48, smoothstep(.01, .1, diffuseColor.b - diffuseColor.r));')
      .replace('#include <emissivemap_fragment>', '#include <emissivemap_fragment>\nfloat skDay = dot(normal, normalize((viewMatrix * vec4(0., 0., 0., 1.)).xyz + vViewPosition)); vec3 skL = texture2D(skNight, vUv).rgb; totalEmissiveRadiance += skL * skL * vec3(2.6, 2.2, 1.7) * smoothstep(.06, -.16, skDay);'); };
  m.customProgramCacheKey = () => (night ? 'night' : 'day');
}
async function skSharpen(id) {
  if (skSharp[id] || !SK.tex[id] || (navigator.connection && navigator.connection.saveData)) return;
  const h = skSharp[id] = { at: performance.now(), t: {} }, X = SK_HD[id];
  try {
    const [map, relief, clouds, night] = await Promise.all([skPic(SK_FILE[id] || id), X.relief && skPic(X.relief), X.clouds && skPic(X.clouds), X.night && skPic(X.night)]);
    h.t = { map, relief, clouds, night };
  } catch (e) { h.failed = true; return; }           // the small picture stays
  const o = objs[id], m = o.mesh.material; h.ready = true;
  o.mesh.geometry.dispose(); o.mesh.geometry = new THREE.SphereGeometry(o.r, SK.small ? 96 : 192, SK.small ? 64 : 128);
  m.map = m.emissiveMap = h.t.map; if (h.t.relief) m.normalMap = h.t.relief; if (h.t.night) skNight(m, h.t.night);
  if (h.t.clouds && SK.clouds) { SK.clouds.material.alphaMap = h.t.clouds; SK.clouds.geometry.dispose(); SK.clouds.geometry = new THREE.SphereGeometry(o.r * 1.008, 128, 96); }
  m.needsUpdate = true; skSharpMoons();
}
function skSoften(id) {                              // back to the small picture, frees the memory of the big one
  const h = skSharp[id], o = objs[id], m = o.mesh.material; delete skSharp[id]; if (!h || !h.ready) return;
  o.mesh.geometry.dispose(); o.mesh.geometry = skBall(o.r); m.map = m.emissiveMap = SK.tex[id]; m.normalMap = null;
  if (h.t.night) { m.onBeforeCompile = () => {}; m.customProgramCacheKey = () => 'plain'; }
  if (h.t.clouds && SK.clouds) SK.clouds.material.alphaMap = SK.cloudTex;
  if (MO.planet && MO.planet.material.map === h.t.map) { MO.planet.material.map = SK.tex[id]; MO.planet.material.needsUpdate = true; }
  m.needsUpdate = true; for (const t of Object.values(h.t)) if (t) t.dispose();
}
function skSharpMoons() { const h = skSharp[MO.p]; if (MO.on && h && h.ready && MO.planet && MO.planet.userData.skin && MO.planet.material.map !== h.t.map) { MO.planet.material.map = h.t.map; MO.planet.material.needsUpdate = true; } }
const skFrustum = new THREE.Frustum();
const skInView = (p, r) => skFrustum.setFromProjectionMatrix(new THREE.Matrix4().multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse)).intersectsSphere(new THREE.Sphere(p, r));
function skNear(now) {                               // a few times a second: who is near enough for a sharp picture?
  if (now < skCheck) return; skCheck = now + 300;
  const want = (id, r, d, cam, px) => { const R = r / Math.max(1e-6, Math.sqrt(Math.max(0, d * d - r * r))) * px / 2 / Math.tan(cam.fov * D2R / 2); if (R > SK_SHARP_PX) { if (skSharp[id]) skSharp[id].at = now; else skSharpen(id); } };
  if (MO.on) { const D = MO.data && MO.data.planets[MO.p]; if (D && MO.planet && SK_HD[MO.p]) { want(MO.p, D.radius_km * MO.k, MO.cam.position.distanceTo(MO.planet.position), MO.cam, MO.r.domElement.height); skSharpMoons(); } }
  else for (const id in SK_HD) if (pos3[id] && objs[id] && skInView(pos3[id], objs[id].r)) want(id, objs[id].r, camera.position.distanceTo(pos3[id]), camera, renderer.domElement.height);
  if (!MO.on && !SK.sunHd && SK.done && skInView(sun.position, 2.4) && 2.4 / camera.position.length() * renderer.domElement.height / 2 / Math.tan(camera.fov * D2R / 2) > SK_SHARP_PX) { SK.sunHd = true; skPic('sun').then(t => { sun.material.map = t; sun.material.needsUpdate = true; }).catch(() => {}); }
  const held = Object.keys(skSharp).filter(id => skSharp[id].ready).sort((a, b) => skSharp[b].at - skSharp[a].at);
  held.forEach((id, i) => { if (now - skSharp[id].at > (i < SK_SHARP_MAX ? 60000 : 2000)) skSoften(id); });
  for (const id in skSharp) if (skSharp[id].failed && now - skSharp[id].at > 20000) delete skSharp[id];      // try again later
}
const skCan = id => !!(objs[id] && SK.tex[id]);
function skCloseUp(id) {                             // fly from where the camera is to a view that the body fills, a little beside the Sun so that the ground casts shadows
  const o = objs[id], p = pos3[id]; if (!o || !p) return;
  if (state.ride) endRide(); if (state.sel !== id) select(id); state.follow = id;
  const w = innerWidth, h = innerHeight, open = w > 820 && $('panel') && $('panel').offsetParent ? 0.72 : 1, fit = Math.tan(camera.fov * D2R / 2) * Math.min(1, w * open / h) * 0.8;
  const end = o.r / Math.sin(Math.atan(fit)), sun = p.clone().negate().normalize(), side = new THREE.Vector3(-sun.z, 0, sun.x).normalize(), ang = 52 * D2R;
  const dir = sun.clone().multiplyScalar(Math.cos(ang)).addScaledVector(side, Math.sin(ang)).add(new THREE.Vector3(0, 0.16, 0)).normalize(), from = camera.position.clone().sub(p);
  skCU = { id, t: 0, s: matchMedia('(prefers-reduced-motion: reduce)').matches ? 0.01 : 2.6, d0: from.length(), d1: end, a: from.normalize(), b: dir, sun };
  if (SK_HD[id]) skSharpen(id);
  controls.autoRotate = false;
}
function skFly(dt) {                                 // one step of the flight; afterwards the light stays as it is while the body moves on
  const c = skCU, p = pos3[c.id]; if (state.follow !== c.id || state.ride || !p) { skCU = null; return; }
  const sun = p.clone().negate().normalize(), turn = Math.atan2(sun.x, sun.z) - Math.atan2(c.sun.x, c.sun.z); c.sun = sun;
  if (c.t < 1) {
    c.b.applyAxisAngle(skUp, turn); c.t = Math.min(1, c.t + dt / c.s); const k = c.t * c.t * c.t * (c.t * (6 * c.t - 15) + 10);
    const q = new THREE.Quaternion().setFromUnitVectors(c.a, c.b), v = c.a.clone().applyQuaternion(new THREE.Quaternion().slerp(q, k)).multiplyScalar(c.d0 * Math.pow(c.d1 / c.d0, k));
    controls.target.copy(p); camera.position.copy(p).add(v);
  } else { const v = camera.position.clone().sub(controls.target).applyAxisAngle(skUp, turn); camera.position.copy(controls.target).add(v); if (v.length() > c.d1 * 5) skCU = null; }
}
$('panel').addEventListener('click', e => { const b = e.target.closest('[data-zoom]'); if (b) skCloseUp(b.dataset.zoom); });
let skLast = 0;
(function skLoop(now = 0) {
  const dt = Math.min(0.1, Math.max(0, (now - skLast) / 1000)); skLast = now; requestAnimationFrame(skLoop);
  if (MO.on) { if (MO.planet && MO.planet.userData.skin && skRate(MO.p)) skSpin(skShownMo, MO.p, MO.t / 864e5 + 2440587.5, dt, MO.planet); skNear(now); return; }      // the map is covered
  for (const id in SK_ROT) skSpin(skShown, id, state.jd, dt, id === 'sun' ? sun : objs[id].mesh);
  for (const id in SK_FREE) if (objs[id]) skSpin(skShown, id, state.jd, dt, objs[id].mesh);
  for (const id of SK_LOCKED) skFace(id);
  if (skCU) skFly(dt); skNear(now);
  const box = $('panelBox'), want = skCU && innerWidth > 820 && !box.hidden ? box.offsetWidth / 2 : 0; skShift += (want - skShift) * Math.min(1, dt * 3);      // the body sits in the part of the window the panel leaves free
  if (skShift > 0.5) camera.setViewOffset(innerWidth, innerHeight, skShift, 0, innerWidth, innerHeight); else if (camera.view && camera.view.enabled) camera.clearViewOffset();
  controls.minDistance = state.follow && objs[state.follow] ? Math.max(0.12, objs[state.follow].r * 1.3) : 0.8;
})();
const skBall = r => new THREE.SphereGeometry(r, r > 0.3 && !SK.small ? 64 : 40, r > 0.3 && !SK.small ? 48 : 28);
function skAir(r, hex, k) {                          // a thin glow at the edge, on the day side
  return new THREE.Mesh(new THREE.SphereGeometry(r, 96, 64), new THREE.ShaderMaterial({ transparent: true, depthWrite: false, side: THREE.BackSide, blending: THREE.AdditiveBlending, uniforms: { c: { value: new THREE.Color(hex) }, k: { value: k } },
    vertexShader: 'varying vec3 n, v, s; void main(){ vec4 p = modelViewMatrix * vec4(position, 1.); n = normalize(normalMatrix * normal); v = normalize(p.xyz); s = normalize((viewMatrix * vec4(0., 0., 0., 1.)).xyz - p.xyz); gl_Position = projectionMatrix * p; }',
    fragmentShader: 'uniform vec3 c; uniform float k; varying vec3 n, v, s; void main(){ float rim = pow(clamp(dot(n, v), 0., 1.) * 1.9, 2.2), day = smoothstep(-.35, .6, dot(n, s)); gl_FragColor = vec4(c, rim * day * k); }' }));
}
function skBand(r0, r1) {                            // Saturn's rings from one strip of picture, inner to outer edge
  const g = new THREE.RingGeometry(r0, r1, SK.small ? 72 : 128, 1), p = g.attributes.position, u = g.attributes.uv;
  for (let i = 0; i < p.count; i++) u.setXY(i, (Math.hypot(p.getX(i), p.getY(i)) - r0) / (r1 - r0), 0.5);
  return new THREE.Mesh(g, new THREE.MeshBasicMaterial({ map: SK.ring, side: THREE.DoubleSide, transparent: true, depthWrite: false }));
}
function skBody(id) {                                // one body of the map
  const o = objs[id], t = SK.tex[id]; if (!o || !t) return;
  const m = o.mesh.material; o.color = m.color.clone();      // the whole-network view keeps the plain colour
  o.mesh.geometry.dispose(); o.mesh.geometry = skBall(o.r);
  m.map = t; m.color.setScalar(id === 'venus' || id === 'saturn' || id === 'jupiter' ? 0.5 : 0.6); m.emissive.set(0xffffff); m.emissiveMap = t; m.emissiveIntensity = 0.06; m.roughness = 1; m.needsUpdate = true;
  if (SK_AIR[id]) o.mesh.add(skAir(o.r * 1.06, ...SK_AIR[id]));
}
function skRings() {
  const o = objs.saturn, old = o.mesh.children.find(c => c.geometry && c.geometry.type === 'RingGeometry'); if (old) { o.mesh.remove(old); old.geometry.dispose(); old.material.dispose(); }
  const b = skBand(o.r * 1.24, o.r * 2.27); b.rotation.x = -Math.PI / 2; o.mesh.add(b);
}
function skMoons() {                                 // the planet of the Moons view, built anew by every moPlanet()
  const id = MO.p, D = MO.data && MO.data.planets[id]; if (!D || !MO.planet || MO.planet.userData.skin) return;
  const t = SK.tex[id];
  if (t) { const m = MO.planet.material; MO.planet.geometry.dispose(); MO.planet.geometry = new THREE.SphereGeometry(D.radius_km * MO.k, SK.small ? 56 : 96, SK.small ? 36 : 64);
    MO.planet.quaternion.setFromUnitVectors(skUp, moV(D.pole).normalize()); delete skShownMo[id]; m.map = t; m.color.setScalar(0.84); m.needsUpdate = true; MO.planet.userData.skin = true; }
  if (id === 'saturn' && SK.ring && MO.rings && !MO.rings.userData.skin) { for (const c of [...MO.rings.children]) { MO.rings.remove(c); c.geometry.dispose(); c.material.dispose(); }
    MO.rings.add(skBand(74658 * MO.k, 136775 * MO.k)); MO.rings.userData.skin = true; }
}
async function skStart() {
  const L = new THREE.TextureLoader(), get = f => new Promise(ok => L.load(SK.base + f, t => { t.anisotropy = SK.small ? 2 : 8; ok(t); }, undefined, () => ok(null)));
  const later = () => new Promise(r => requestAnimationFrame(() => setTimeout(r, 0)));      // a frame between two bodies, so the map stays smooth
  const one = async id => { const t = await get((SK_FILE[id] || id) + '.jpg'); if (!t) return; await later(); SK.tex[id] = t; skBody(id); if (MO.on && MO.p === id) skMoons(); };
  const jobs = [get('sun.jpg').then(t => { if (t) { sun.material.map = t; sun.material.color.set(0xffffff); sun.material.needsUpdate = true; } }),
    get('ring.png').then(t => { if (t) { SK.ring = t; skRings(); if (MO.on) skMoons(); } })];
  const q = SK_IDS.slice(); await Promise.all([0, 1, 2, 3].map(async () => { while (q.length) await one(q.shift()); }));
  await Promise.all(jobs); const c = await get('earth_clouds.jpg');
  SK.cloudTex = c; if (c && SK.tex.earth) objs.earth.mesh.add(SK.clouds = new THREE.Mesh(skBall(objs.earth.r * 1.012), new THREE.MeshStandardMaterial({ alphaMap: c, color: 0x9a9a9a, transparent: true, depthWrite: false, roughness: 1 })));
  SK.done = true;
}
{ const r = objs.saturn.mesh.children.find(c => c.geometry && c.geometry.type === 'RingGeometry'); if (r) r.rotation.x = -Math.PI / 2; }      // the plain rings turn with the planet's axis now
if (document.readyState === 'complete') setTimeout(skStart, 400); else addEventListener('load', () => setTimeout(skStart, 400));
