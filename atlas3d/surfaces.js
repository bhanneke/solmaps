/* ---------- surfaces ----------
Pictures on the planets, dwarf planets and larger moons, on the map and in the Moons view (first version: Hirte session,
December 2026). Files in docs/surfaces: planets, Sun, clouds, Saturn's rings and the imagined Eris, Haumea and Makemake from
Solar System Scope (CC BY 4.0, scaled down); moons, Pluto, Ceres and Vesta from USGS Astrogeology maps of NASA missions, blank
areas filled with terrain of the same body (atlas3d/surfaces_fill.py). They load after the map is up, one body at a time; a
body whose picture fails keeps its plain colour. The axes point the true way (IAU poles); the bodies do not turn. */
const SK = { tex: {}, base: 'surfaces/', small: Math.min(innerWidth, innerHeight) < 600, ring: null, done: false };
const SK_FILE = { venus: 'venus_atmosphere', earth: 'earth_daymap' };
const SK_IDS = ['earth', 'mars', 'jupiter', 'saturn', 'venus', 'mercury', 'moon', 'uranus', 'neptune', 'pluto', 'ceres', 'io', 'europa', 'ganymede', 'callisto', 'titan', 'triton', 'enceladus', 'charon', 'eris', 'haumea', 'makemake', 'vesta', 'phobos', 'deimos'];
const SK_POLE = { mercury: [0.0914, -0.0816, 0.9925], venus: [0.0187, 0.0109, 0.9998], earth: [0, 0.3978, 0.9175], mars: [0.4462, -0.0555, 0.8932], jupiter: [-0.0146, -0.0358, 0.9993], saturn: [0.0855, 0.4624, 0.8825],
  uranus: [0.212, 0.968, -0.1344], neptune: [0.3559, -0.3068, 0.8827], pluto: [-0.678, 0.6245, -0.3878], ceres: [0.1441, 0.0285, 0.9892], vesta: [0.4663, -0.2603, 0.8455] };      // ecliptic J2000, as in moons.json; moons take their planet's
const SK_AIR = { earth: [0x6db3ff, 0.9], venus: [0xffe2a8, 0.5], mars: [0xffa57a, 0.3], uranus: [0xa8f0ff, 0.35], neptune: [0x7ea2ff, 0.45], titan: [0xffb85a, 0.6] };
const skUp = new THREE.Vector3(0, 1, 0);
function skTurn(mesh, id) { const p = SK_POLE[id] || (id !== 'moon' && BY[id] && SK_POLE[BY[id].parent]); if (p) mesh.quaternion.setFromUnitVectors(skUp, moV(p).normalize()); }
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
    MO.planet.quaternion.setFromUnitVectors(skUp, moV(D.pole).normalize()); m.map = t; m.color.set(0xffffff); m.needsUpdate = true; MO.planet.userData.skin = true; }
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
for (const id in objs) if (objs[id].kind !== 'lagrange') skTurn(objs[id].mesh, id);
{ const r = objs.saturn.mesh.children.find(c => c.geometry && c.geometry.type === 'RingGeometry'); if (r) r.rotation.x = -Math.PI / 2; }      // the plain rings turn with the planet's axis now
if (document.readyState === 'complete') setTimeout(skStart, 400); else addEventListener('load', () => setTimeout(skStart, 400));
