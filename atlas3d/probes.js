/* ---------- spacecraft models ----------
Simple shapes of the live missions, built in code after the agencies' renderings (pictures and credits on each card). Parts are
in metres and roughly to scale within one craft; long booms are shortened. +z is the side with the dish, or the heat shield,
x runs along the solar wings. The map draws every craft enormously enlarged, all about the same size. */
const PB = { mats: null, tex: {} };
function pbTex(kind) {                               // solar cells: a grid, or the twelve sectors of a round fan
  if (PB.tex[kind]) return PB.tex[kind];
  const c = document.createElement('canvas'); c.width = c.height = 128; const x = c.getContext('2d'); x.fillStyle = '#fff'; x.fillRect(0, 0, 128, 128);
  x.strokeStyle = kind === 'fan' ? '#ffb347' : 'rgba(0,0,0,.55)'; x.lineWidth = kind === 'fan' ? 5 : 3;
  if (kind === 'fan') { x.fillStyle = '#6b4630'; x.fillRect(0, 0, 128, 128); x.beginPath(); for (let i = 0; i < 12; i++) { x.moveTo(64, 64); x.lineTo(64 + 90 * Math.cos(i * Math.PI / 6), 64 + 90 * Math.sin(i * Math.PI / 6)); } x.stroke(); }
  else { x.beginPath(); for (let i = 0; i <= 128; i += 21.33) { x.moveTo(i, 0); x.lineTo(i, 128); x.moveTo(0, i); x.lineTo(128, i); } x.stroke(); }
  return (PB.tex[kind] = new THREE.CanvasTexture(c));
}
function pbMats() {
  if (PB.mats) return PB.mats;
  const M = (color, o = {}) => new THREE.MeshStandardMaterial({ color, metalness: 0.15, roughness: 0.6, emissive: color, emissiveIntensity: 0.1, side: THREE.DoubleSide, ...o });
  PB.mats = { gold: M(0xd9a32e, { metalness: 0.35, roughness: 0.4 }), silver: M(0xb9bec6), white: M(0xf1f3f6), dark: M(0x3b3f47), black: M(0x1b1d22, { emissiveIntensity: 0.5 }), copper: M(0xa8663a), red: M(0xb3202a, { roughness: 0.3 }), glass: M(0x27323f),
    blue: M(0x2f49a8, { map: pbTex('grid') }), violet: M(0x4a3f7d, { map: pbTex('grid') }), brown: M(0x7a5844, { map: pbTex('grid') }), slate: M(0x39414f, { map: pbTex('grid') }), fan: M(0xffffff, { map: pbTex('fan'), emissive: 0x3a2416 }) };
  for (const k in PB.mats) PB.mats[k].color.multiplyScalar(0.46);      // the map's Sun is bright: keep white parts from washing out
  return PB.mats;
}
function probeMesh(id) {
  const m = pbMats(), G = new THREE.Group(), C = new THREE.Group(); G.add(C);
  const put = (geo, mat, p = [0, 0, 0], r = [0, 0, 0]) => { const o = new THREE.Mesh(geo, m[mat]); o.position.set(...p); o.rotation.set(...r); C.add(o); return o; };
  const box = (w, h, d, mat, p, r) => put(new THREE.BoxGeometry(w, h, d), mat, p, r);
  const cyl = (r1, r2, h, mat, p, n = 20) => put(new THREE.CylinderGeometry(r1, r2, h, n), mat, p, [Math.PI / 2, 0, 0]);   // axis along z, r1 at the +z end
  const rod = (a, b, t = 0.05, mat = 'silver') => { const A = new THREE.Vector3(...a), B = new THREE.Vector3(...b), o = put(new THREE.CylinderGeometry(t, t, A.distanceTo(B), 6), mat); o.position.copy(A).add(B).multiplyScalar(0.5); o.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), B.sub(A).normalize()); return o; };
  const dish = (r, z, mat = 'white', p = [0, 0]) => {  // an open bowl facing +z with its small second mirror
    const R = r * 1.5, t = Math.asin(1 / 1.5), o = put(new THREE.SphereGeometry(R, 28, 8, 0, 2 * Math.PI, 0, t), mat, [p[0], p[1], z + R], [-Math.PI / 2, 0, 0]);
    const rim = z + R - R * Math.cos(t); for (let i = 0; i < 3; i++) { const a = i * 2.094 + 0.5; rod([p[0] + r * 0.8 * Math.cos(a), p[1] + r * 0.8 * Math.sin(a), rim - r * 0.08], [p[0], p[1], rim + r * 0.45], r * 0.02); } put(new THREE.SphereGeometry(r * 0.1, 10, 8), 'silver', [p[0], p[1], rim + r * 0.45]); return o; };
  const wing = (s, x0, n, w, h, mat, z = 0) => { rod([0, 0, z], [s * x0, 0, z], 0.07, 'dark'); for (let i = 0; i < n; i++) box(w * 0.96, h, 0.06, mat, [s * (x0 + w * (i + 0.5)), 0, z]); };
  const both = f => { f(1); f(-1); };
  const cross = (s, x0, w, h, mat) => { wing(s, x0, 3, w, h, mat); both(u => box(w * 0.96, h * 0.96, 0.06, mat, [s * (x0 + w * 1.5), u * h, 0])); };      // five panels in a cross
  const B = {
    psyche() { box(2.2, 2.2, 2.6, 'silver'); box(2.3, 1.2, 1.2, 'dark', [0, 0, -0.9]); dish(1.15, 1.35); both(s => cross(s, 2.4, 3, 2.9, 'violet')); rod([0, 1, -1], [0, 3.2, -2], 0.05); },
    lucy() { box(1.8, 3, 1.6, 'gold'); dish(1.05, 0.9); box(0.9, 0.9, 0.9, 'silver', [0, 2, 0]); both(s => { rod([s * 0.9, 0, 0], [s * 1.6, 0, 0], 0.1, 'dark'); put(new THREE.CylinderGeometry(3.65, 3.65, 0.06, 12), 'fan', [s * 5.1, 0, 0], [Math.PI / 2, 0, 0]); }); },
    hera() { box(1.6, 1.6, 1.7, 'gold'); box(1.2, 1.2, 0.25, 'silver', [0, 0, -0.95]); dish(0.6, 0.9); both(s => wing(s, 1.4, 3, 1.5, 1.5, 'blue')); },
    juice() { box(2.6, 2.9, 2.6, 'silver'); dish(1.3, 1.35); both(s => cross(s, 2.4, 2.5, 3.5, 'slate')); rod([0, -7, -1], [0, 7, -1], 0.04, 'white'); rod([1, 1.3, -1.2], [5, 5, -4], 0.06, 'dark'); },
    'europa-clipper'() { dish(1.55, 0.9); box(1.8, 1.8, 1.4, 'gold', [0, -0.9, 0]); put(new THREE.CylinderGeometry(0.8, 0.8, 3, 18), 'silver', [0, 0.9, -0.2]); both(s => { wing(s, 1.8, 5, 2.4, 4.1, 'brown', -0.2); rod([s * 9, 2, -0.2], [s * 9, 8, -0.2], 0.04); rod([s * 9, -2, -0.2], [s * 9, -8, -0.2], 0.04); }); rod([0, 2.4, -0.2], [0, 8, -1.5], 0.07, 'white'); },
    bepicolombo() { box(2.4, 2.2, 1.7, 'white'); box(0.1, 1.9, 1.5, 'dark', [1.25, 0, 0]); wing(-1, 1.8, 3, 1.6, 1.5, 'slate'); dish(0.5, 0.9, 'copper'); rod([1, 1, 0], [2.4, 4.2, 0], 0.04);
      const z = [4.6, 1.6, 0.4]; put(new THREE.CylinderGeometry(0.9, 0.9, 1.1, 8), 'blue', z); put(new THREE.CylinderGeometry(0.92, 0.92, 0.35, 8), 'gold', z); rod([4.6, 2.1, 0.4], [4.6, 3.2, 0.4], 0.06); both(s => rod([4.6 + s * 0.8, 1.6, 0.4], [4.6 + s * 3, 1.6, 0.4], 0.03)); },      // MPO, with Mio flying free beside it
    'osiris-apex'() { box(2.2, 2.2, 2, 'silver'); dish(1.05, 1.05); both(s => { rod([s, 0.6, 0], [s * 1.6, 0.9, 0.2], 0.08, 'dark'); for (const i of [0, 1]) box(1.5, 2.1, 0.06, 'violet', [s * (2.3 + i * 1.5), 1 + i * 0.35, 0.35 + i * 0.2], [0, -s * 0.13, s * 0.23]); }); rod([0.4, -1.1, -0.6], [0.6, -2.6, -1.6], 0.07); rod([0.6, -2.6, -1.6], [0.5, -4.1, -1.2], 0.07); put(new THREE.CylinderGeometry(0.28, 0.28, 0.12, 14), 'gold', [0.5, -4.15, -1.2]); },
    hayabusa2() { box(1.6, 1, 1.25, 'gold'); both(s => { wing(s, 1, 3, 0.75, 1.3, 'blue', 0.35); cyl(0.42, 0.42, 0.05, 'white', [s * 0.42, 0, 0.72]); }); cyl(0.12, 0.2, 1, 'silver', [0.3, 0, -1.1]); both(s => cyl(0.12, 0.16, 0.2, 'dark', [-0.9, s * 0.25, -0.1])); },
    juno() { cyl(1.75, 1.75, 1.6, 'gold', [0, 0, 0], 6); dish(1.3, 0.85); box(1, 1, 0.7, 'silver', [0, 0, 0.5]); for (let k = 0; k < 3; k++) { const a = k * 2.0944 + Math.PI / 2, c = Math.cos(a), s = Math.sin(a), n = k ? 4 : 3; for (let i = 0; i < n; i++) box(2.1, i ? 2.65 : 2.1, 0.06, 'brown', [c * (3 + i * 2.15), s * (3 + i * 2.15), 0], [0, 0, a]); if (!k) both(u => rod([u * 0.6, 8.4, 0], [u * 0.25, 10.2, 0], 0.07, 'white')); } G.userData.spin = 0.25; },
    'new-horizons'() { const t = put(new THREE.CylinderGeometry(1.25, 1.25, 0.75, 3), 'gold', [0, 0, 0], [Math.PI / 2, 0, 0]); t.scale.set(1.15, 1, 0.95); dish(1.05, 0.4); cyl(0.2, 0.2, 0.3, 'silver', [-0.6, 0.3, -0.5]);
      rod([0.6, -0.2, 0], [1.5, -0.4, 0], 0.16, 'dark'); rod([1.4, -0.38, 0], [2.5, -0.62, 0], 0.22, 'black'); for (let i = 0; i < 4; i++) { const f = box(1, 0.75, 0.03, 'dark', [1.95, -0.5, 0], [i * Math.PI / 4, 0, -0.215]); f.rotation.order = 'ZXY'; } },
    voyager() { cyl(0.9, 0.9, 0.5, 'black', [0, 0, 0], 10); cyl(0.93, 0.93, 0.14, 'gold', [0, 0, 0], 10); dish(1.85, 0.35); rod([0.8, 0, 0], [7.5, -1.6, -1], 0.06, 'silver'); rod([-0.8, 0, 0], [-2.6, 0.7, -0.2], 0.07); box(0.7, 0.6, 0.6, 'silver', [-2.9, 0.8, -0.2]); box(0.4, 0.35, 0.5, 'gold', [-2.9, 1.35, -0.1]);
      rod([0, -0.8, -0.1], [0.3, -1.6, -0.3], 0.07); rod([0.3, -1.6, -0.3], [0.55, -3.1, -0.6], 0.2, 'black'); rod([-0.3, -0.8, -0.3], [-3.6, -4.8, -1], 0.025); rod([0.3, -0.8, -0.3], [2.6, -5, -1], 0.025); cyl(0.11, 0.11, 0.05, 'gold', [0.5, 0.76, 0.1]); },
    parker() { cyl(1.15, 1.15, 0.14, 'white', [0, 0, 1.6], 26); cyl(1.13, 0.6, 1, 'black', [0, 0, 1.02], 6); cyl(0.55, 0.55, 1.2, 'gold', [0, 0, -0.1], 6); both(s => { rod([s * 0.5, 0, 0.1], [s * 0.9, 0, -0.1], 0.04); box(1.1, 0.65, 0.04, 'blue', [s * 1.4, 0, -0.35], [0, s * 0.45, 0]); }); for (let i = 0; i < 4; i++) { const a = i * Math.PI / 2 + 0.785; rod([0.8 * Math.cos(a), 0.8 * Math.sin(a), 1.2], [2.6 * Math.cos(a), 2.6 * Math.sin(a), 0.5], 0.025, 'silver'); } rod([0, 0, -0.7], [0, 0, -3], 0.04, 'white'); },
    'solar-orbiter'() { box(3.1, 2.5, 0.3, 'black', [0, 0, 1.4]); box(2, 1.9, 2, 'copper'); both(s => wing(s, 1.8, 3, 2.1, 1.2, 'slate', -0.2)); rod([0, 0.9, 0], [0, 6, 0.2], 0.03); rod([1, -0.9, 0], [4.2, -4.6, 0], 0.03); rod([-1, -0.9, 0], [-4.2, -4.6, 0], 0.03); rod([0, 0, -1], [0, -0.5, -4.4], 0.06); dish(0.55, -1.4, 'black', [0, -1.6]); },
    escapade() { box(1.1, 1.2, 0.9, 'gold'); dish(0.35, 0.45); both(s => wing(s, 0.7, 2, 0.85, 0.75, 'slate')); rod([-0.3, 0.6, 0], [-1.1, 2.4, -0.3], 0.03, 'white'); cyl(0.12, 0.22, 0.3, 'silver', [0, 0, -0.6]); },
    mmx() { box(2.1, 2.1, 1.7, 'gold', [0, -0.9, 0]); box(1.7, 1.5, 1.5, 'silver', [0, 0.9, 0]); put(new THREE.CylinderGeometry(0.5, 0.7, 1.1, 16), 'white', [0, 2.2, 0]); dish(0.6, 0.9, 'white', [0, 0.9]); both(s => { wing(s, 1.5, 2, 1.9, 3.2, 'violet'); both(u => { rod([s * 0.9, -1.6, u * 0.7], [s * 2, -3.6, u * 1.7], 0.08); put(new THREE.CylinderGeometry(0.3, 0.3, 0.08, 12), 'silver', [s * 2, -3.65, u * 1.7]); }); }); },
    'tianwen-2'() { box(1.9, 2, 1.8, 'gold'); dish(0.75, 0.95); box(1.1, 0.5, 1.1, 'white', [0, 1.25, 0]); both(s => { rod([s * 0.9, 0, 0], [s * 1.6, 0, 0], 0.1, 'dark'); put(new THREE.CylinderGeometry(2.6, 2.6, 0.06, 12), 'fan', [s * 4.1, 0, 0], [Math.PI / 2, 0, 0]); }); },
    roadster() { box(3.95, 0.42, 1.75, 'red', [0, 0, 0]); box(1.15, 0.3, 1.6, 'red', [1.2, 0.28, 0], [0, 0, -0.12]); box(0.85, 0.42, 1.6, 'red', [-1.4, 0.35, 0], [0, 0, 0.08]); box(1.4, 0.14, 1.35, 'black', [-0.2, 0.24, 0]); box(0.05, 0.55, 1.4, 'glass', [0.62, 0.55, 0], [0, 0, 0.7]);
      for (const x of [1.25, -1.2]) both(s => { put(new THREE.CylinderGeometry(0.33, 0.33, 0.22, 20), 'black', [x, -0.18, s * 0.82], [Math.PI / 2, 0, 0]); put(new THREE.CylinderGeometry(0.19, 0.19, 0.24, 12), 'silver', [x, -0.18, s * 0.82], [Math.PI / 2, 0, 0]); });
      box(0.3, 0.55, 0.42, 'white', [-0.4, 0.5, -0.36], [0, 0, 0.2]); put(new THREE.SphereGeometry(0.17, 16, 12), 'white', [-0.42, 0.93, -0.36]); put(new THREE.SphereGeometry(0.13, 14, 10), 'black', [-0.35, 0.94, -0.36]); rod([-0.3, 0.6, -0.2], [0.35, 0.5, -0.3], 0.06, 'white'); box(0.6, 0.06, 0.3, 'white', [0, 0.36, -0.36]); G.userData.tumble = 0.2; },      // driver on the left, as in the photo from orbit
  };
  const key = /^voyager/.test(id) ? 'voyager' : /^escapade/.test(id) ? 'escapade' : id; if (!B[key]) return null; B[key]();
  const b = new THREE.Box3().setFromObject(C), size = b.getSize(new THREE.Vector3()), k = 1 / Math.max(size.x, size.y, size.z);
  C.position.copy(b.getCenter(new THREE.Vector3())).multiplyScalar(-k); C.scale.setScalar(k); return G;      // one unit across, centred
}
const PB_SUN = new Set(['parker', 'solar-orbiter']);   // these hold their shield to the Sun; the others point the dish to Earth
