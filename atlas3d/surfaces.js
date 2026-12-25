/* ---------- surfaces ----------
Pictures on the planets, dwarf planets and larger moons, on the map and in the Moons view (first version: Hirte session,
December 2026). Files in docs/surfaces: planets, Sun, clouds, Saturn's rings and the imagined Eris, Haumea and Makemake from
Solar System Scope (CC BY 4.0, scaled down); moons, Pluto, Ceres and Vesta from USGS Astrogeology maps of NASA missions, blank
areas filled with terrain of the same body (atlas3d/surfaces_fill.py). They load after the map is up, one body at a time; a
body whose picture fails keeps its plain colour.
The bodies turn: axis, rotation angle for the date and rate from the IAU working group (WGCCRE reports 2009 and 2015), so the
right side faces the Sun. When the map plays so fast that a planet would whirl, it turns at a calm rate instead and finds its
true angle again when time slows down. Moons keep one face toward their planet, as the real ones do. */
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
  const w = skRate(id), s = store[id] || (store[id] = { a: skAngle(id, jd), jd }), step = w * (jd - s.jd), cap = SK_CAP * Math.pow(Math.abs(w) / (360.98 * D2R), 0.35); s.jd = jd;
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
let skLast = 0;
(function skLoop(now = 0) {
  const dt = Math.min(0.1, Math.max(0, (now - skLast) / 1000)); skLast = now; requestAnimationFrame(skLoop);
  if (MO.on) { if (MO.planet && MO.planet.userData.skin && skRate(MO.p)) skSpin(skShownMo, MO.p, MO.t / 864e5 + 2440587.5, dt, MO.planet); return; }      // the map is covered
  for (const id in SK_ROT) skSpin(skShown, id, state.jd, dt, id === 'sun' ? sun : objs[id].mesh);
  for (const id in SK_FREE) if (objs[id]) skSpin(skShown, id, state.jd, dt, objs[id].mesh);
  for (const id of SK_LOCKED) skFace(id);
})();
const skBall = r => new THREE.SphereGeometry(r, r > 0.3 && !SK.small ? 64 : 40, r > 0.3 && !SK.small ? 48 : 28);
function skAir(r, hex, k) {                          // a thin glow at the edge, on the day side
  return new THREE.Mesh(new THREE.SphereGeometry(r, 48, 32), new THREE.ShaderMaterial({ transparent: true, depthWrite: false, side: THREE.BackSide, blending: THREE.AdditiveBlending, uniforms: { c: { value: new THREE.Color(hex) }, k: { value: k } },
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
  m.map = t; m.color.setScalar(id === 'venus' || id === 'saturn' ? 0.5 : 0.6); m.emissive.set(0xffffff); m.emissiveMap = t; m.emissiveIntensity = 0.06; m.roughness = 1; m.needsUpdate = true;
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
    MO.planet.quaternion.setFromUnitVectors(skUp, moV(D.pole).normalize()); delete skShownMo[id]; m.map = t; m.color.set(0xffffff); m.needsUpdate = true; MO.planet.userData.skin = true; }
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
  if (c && SK.tex.earth) objs.earth.mesh.add(new THREE.Mesh(skBall(objs.earth.r * 1.012), new THREE.MeshStandardMaterial({ alphaMap: c, color: 0x9a9a9a, transparent: true, depthWrite: false, roughness: 1 })));
  SK.done = true;
}
{ const r = objs.saturn.mesh.children.find(c => c.geometry && c.geometry.type === 'RingGeometry'); if (r) r.rotation.x = -Math.PI / 2; }      // the plain rings turn with the planet's axis now
if (document.readyState === 'complete') setTimeout(skStart, 400); else addEventListener('load', () => setTimeout(skStart, 400));
