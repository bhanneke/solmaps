/* Film "Earth to Mars", played inside the 3D map: the whole system, a real flight from the solmaps data, close above Mars.
Every picture depends only on its time, so the recorder (record.mjs) can draw any frame, in any order. */
const FILM = { T: 27, fps: 30, from: 'earth', to: 'mars', tEarth: 6.4, tGo: 7.4, tEnd: 19.6 };
const sm = (a, b, x) => { const k = Math.min(1, Math.max(0, (x - a) / (b - a))); return k * k * k * (k * (6 * k - 15) + 10); };
const mixV = (a, b, k) => a.clone().lerp(b, k), UP = new THREE.Vector3(0, 1, 0), O3 = new THREE.Vector3();
const slerpV = (a, b, k) => a.clone().applyQuaternion(new THREE.Quaternion().slerp(new THREE.Quaternion().setFromUnitVectors(a, b), k));
async function filmInit(W, H, over = 1.5) {
  const idle = ms => new Promise(r => setTimeout(r, ms));
  tourUsed = true; while (!SK.done) await idle(200);
  await idle(1500); window.requestAnimationFrame = () => 0; await idle(200);      // the page stands still from here on, so it also keeps every sharp picture
  for (const id of ['earth', 'moon', 'mars', 'jupiter', 'saturn', 'venus', 'mercury']) await skSharpen(id);
  { const t = await skPic('sun'); sun.material.map = t; sun.material.needsUpdate = true; }
  for (const b of HELIO) if (b.type === 'planet') { objs[b.id].line.material.opacity = 0.95; objs[b.id].line.material.color.set(0x8496bd); } else objs[b.id].line.visible = false;
  await Promise.all(['700 80px "Saira Condensed"', '600 40px "Saira Condensed"', '400 30px "IBM Plex Sans"', '500 30px "IBM Plex Mono"'].map(f => document.fonts.load(f)));
  const w = windowsDirect(FILM.from, FILM.to, kNext(state.jd), 182).reduce((a, b) => b.dv < a.dv ? b : a);      // the cheapest window of the next five years
  const F = FILM; F.dep = jdOfK(w.k); F.tof = w.tof; F.dv = w.dv; F.el = solveArc(F.from, F.to, F.dep, F.tof); F.W = W; F.H = H;
  F.tall = W < H; F.q = F.tall ? 1.3 : 1; F.u = Math.min(W, H) / 1080;
  const n = 2000, c = [0]; for (let i = 1; i <= n; i++) { const t = F.T * i / n; c.push(c[i - 1] + sm(F.tGo, F.tGo + 3.4, t) * (1 - sm(F.tEnd - 3.8, F.tEnd, t))); } F.C = c.map(x => x / c[n]);
  F.arc = Array.from({ length: 401 }, (_, i) => S(arcAt(F.el, F.tof * i / 400)));
  renderer.setPixelRatio(over); renderer.setSize(W, H, false); camera.aspect = W / H; camera.fov = 46; camera.clearViewOffset(); camera.updateProjectionMatrix(); controls.enabled = false;
  for (const b of LAG) objs[b.id].mesh.visible = false; routeGroup.visible = false; $('labels').hidden = true;
  F.ship = shipMesh(0xf2b84b); F.ship.scale.setScalar(0.24); F.ship.traverse(o => { if (o.material && o.material.emissive && o.material.metalness) o.material.emissiveIntensity = 1.5; }); F.ship.children[F.ship.children.length - 1].visible = false; scene.add(F.ship);
  F.cv = document.createElement('canvas'); F.cv.width = W; F.cv.height = H; F.g = F.cv.getContext('2d');
  // where the ship leaves Earth's side and where it reaches Mars
  setJD(F.dep + 9); F.out = S(arcAt(F.el, 9)).sub(pos3.earth).normalize(); setJD(F.dep + F.tof - 9); F.in = S(arcAt(F.el, F.tof - 9)).sub(pos3.mars).normalize();
  F.tArr = F.T; for (let t = F.tEnd + 1; t > F.tGo; t -= 1 / 60) { const jd = filmJD(t); setJD(jd); if (S(arcAt(F.el, jd - F.dep)).distanceTo(pos3.mars) < 1.45 * objs.mars.r) F.tArr = t; else break; }
  F.tDep = F.tGo; for (let t = F.tGo; t < F.tGo + 5; t += 1 / 60) { const jd = filmJD(t); setJD(jd); if (S(arcAt(F.el, jd - F.dep)).distanceTo(pos3.earth) < 1.45 * objs.earth.r) F.tDep = t; else break; }
  // the ship's way in steps of 1/60 s, and a calmer copy for where it points and for the camera that follows it
  const raw = Array.from({ length: Math.round((F.T + 4) * 60) }, (_, i) => filmShip(i / 60 - 2)), calm = s => raw.map((_, i) => { const v = new THREE.Vector3(); let n = 0; for (let j = Math.max(0, i - 3 * s); j <= Math.min(raw.length - 1, i + 3 * s); j++) { const w = Math.exp(-((j - i) ** 2) / 2 / s / s); v.addScaledVector(raw[j], w); n += w; } return v.divideScalar(n); });
  F.nose = calm(9); F.at = (l, t) => { const x = (t + 2) * 60, i = Math.min(l.length - 2, Math.max(0, Math.floor(x))); return mixV(l[i], l[i + 1], x - i); };
  // the last view: over Valles Marineris, the Sun to the side, so the camera stands at 8 degrees south
  setJD(F.dep + F.tof); const s = pos3.mars.clone().setY(0).normalize().negate(), q = skFrame('mars').clone().invert(); let lo = -1.5, hi = 1.5;
  F.end = lift => s.clone().applyAxisAngle(UP, -58 * D2R).add(new THREE.Vector3(0, lift, 0)).normalize(); for (let i = 0; i < 40; i++) { const m = (lo + hi) / 2; if (F.end(m).applyQuaternion(q).y > Math.sin(-8 * D2R)) hi = m; else lo = m; } F.lift = lo;
  return JSON.stringify({ lift: +F.lift.toFixed(3), dep: isoOf(F.dep), arr: isoOf(F.dep + F.tof), days: F.tof, dv: +F.dv.toFixed(2), tDep: F.tDep, tArr: F.tArr });
}
function filmJD(t) {
  const F = FILM, x = Math.min(1, t / F.T) * (F.C.length - 1), i = Math.min(F.C.length - 2, Math.floor(x)), c = F.C[i] + (F.C[i + 1] - F.C[i]) * (x - i);
  return F.dep + F.tof * c - 50 * Math.pow(1 - Math.min(1, t / F.tGo), 2.2);
}
function filmShip(t) {                                  // leaves a parking orbit at Earth, follows the arc, enters an orbit at Mars (drawn far larger than true)
  const F = FILM, jd = filmJD(t), P = S(arcAt(F.el, Math.min(F.tof, Math.max(0, jd - F.dep)))), at = (id, v, a) => S(helio(BY[id], jd)).addScaledVector(v.clone().applyAxisAngle(UP, a), 1.45 * objs[id].r);
  if (t <= F.tDep) return at('earth', F.out, (t - F.tDep) * 0.55);
  if (t >= F.tArr) return at('mars', F.in, (t - F.tArr) * 0.34);
  return P;
}
function filmTurn(id, lon, view, drift) {               // longitude lon faces the direction "view", plus a slow turn
  const v = view.clone().applyQuaternion(skFrame(id).clone().invert()), a = Math.atan2(-v.z, v.x) - lon * D2R + drift;
  objs[id].mesh.quaternion.copy(skFrame(id)).multiply(new THREE.Quaternion().setFromAxisAngle(UP, a));
}
function filmFrame(t) {
  const F = FILM, jd = filmJD(t); setJD(jd); const E = pos3.earth.clone(), M = pos3.mars.clone(), rE = objs.earth.r, rM = objs.mars.r;
  const lit = (p, deg, lift) => { const s = p.clone().setY(0).normalize().negate(); return s.applyAxisAngle(UP, deg * D2R).add(new THREE.Vector3(0, lift, 0)).normalize(); };
  const P = filmShip(t), dir = (l, h) => F.at(l, t + h).sub(F.at(l, t - h)).normalize(), nose = dir(F.nose, 0.05), C = F.at(F.nose, t), x = Math.min(F.tof, Math.max(0, jd - F.dep)), d = S(arcAt(F.el, x + 2)).sub(S(arcAt(F.el, x - 2))).normalize();
  // three cameras, each tied to its subject
  const E0 = S(helio(BY.earth, F.dep)), wide = E0.clone().setY(0).normalize().applyAxisAngle(UP, 1.75 + 0.03 * t).multiplyScalar(62 * F.q).add(new THREE.Vector3(0, 46 * F.q, 0)), w0 = wide.clone().sub(E);
  const k = sm(1.0, F.tEarth + 0.9, t), eDir = slerpV(w0.clone().normalize(), lit(E, -50 - 5 * (t - 6), 0.28), sm(1.2, F.tEarth, t)), eDist = Math.exp(Math.log(w0.length()) * (1 - k) + Math.log(rE * 3.3 * F.q) * k);
  const camE = E.clone().addScaledVector(eDir, eDist), tgtE = mixV(O3, E, sm(0.4, 3.6, t));
  const out = C.clone().setY(0).normalize(), ph = (18 + 74 * sm(F.tGo + 1.5, F.tGo + 6, t)) * D2R, D = (0.5 + 0.55 * sm(F.tGo + 1, F.tGo + 5, t) - 0.4 * sm(F.tEnd - 6, F.tEnd - 2, t)) * F.q;
  const clear = (c, id, f) => { const v = c.clone().sub(pos3[id]), L = v.length(); return pos3[id].clone().addScaledVector(v, Math.sqrt(L * L + Math.pow(f * objs[id].r, 2)) / L); };      // never through a body
  const camS0 = C.clone().addScaledVector(d, -Math.cos(ph) * D).addScaledVector(out, Math.sin(ph) * D).add(new THREE.Vector3(0, 0.15 * D, 0)), tgtS = C.clone().addScaledVector(d, (F.tall ? 0.12 : 0.45) * D).add(new THREE.Vector3(0, 0.09 * D, 0)), push = clear(clear(camS0, 'mars', 1.7), 'earth', 1.3).sub(camS0), camS = camS0.clone().add(push); tgtS.add(push);
  const mk = sm(F.tEnd - 2.2, F.T - 2.2, t), mDir = lit(M, -46 - 12 * mk, 0.1 + (F.lift - 0.1) * mk), camM = M.clone().addScaledVector(mDir, Math.exp(Math.log(rM * 9 * F.q) * (1 - mk) + Math.log(rM * (F.tall ? 2.35 : 2.02)) * mk));
  const a = sm(F.tGo - 0.9, F.tGo + 4, t), b = sm(F.tEnd - 4.8, F.tEnd + 1.2, t);
  // from one camera to the next: the point it looks at glides, the line of sight turns evenly, the distance grows or shrinks by a steady factor
  const round = (a, b, k, side) => { const el = v => Math.asin(v.y), az = v => Math.atan2(v.z, v.x); let w = az(b) - az(a); w = Math.atan2(Math.sin(w), Math.cos(w)); if (w * side < -1) w += side * 2 * Math.PI;      // around the side, never over the top
    const e = el(a) + (el(b) - el(a)) * k, z = az(a) + w * k; return new THREE.Vector3(Math.cos(e) * Math.cos(z), Math.sin(e), Math.cos(e) * Math.sin(z)); };
  const pass = ([c0, t0], [c1, t1], k, side) => { const u = c0.clone().sub(t0), v = c1.clone().sub(t1), T = mixV(t0, t1, k), L = Math.exp(Math.log(u.length()) * (1 - k) + Math.log(v.length()) * k); return [T.clone().addScaledVector(round(u.normalize(), v.normalize(), k, side), L), T]; };
  const low = M.clone().add(new THREE.Vector3(0, (F.tall ? -0.42 : -0.16) * rM * mk, 0));      // room for the words at the bottom
  const [cam, look] = pass(pass([camE, tgtE], [camS, tgtS], a, 1), [camM, low], b, -1); camera.position.copy(cam); camera.lookAt(look); camera.updateMatrixWorld();
  // the bodies turn calmly; the two stars of the film show a chosen side
  for (const id in SK_ROT) if (id !== 'earth' && id !== 'mars') { const m = id === 'sun' ? sun : objs[id].mesh; m.quaternion.copy(skFrame(id)).multiply(new THREE.Quaternion().setFromAxisAngle(UP, 1 + t * 0.12 * Math.sign(skRate(id)))); }
  for (const id of SK_LOCKED) skFace(id);
  objs.mars.mesh.material.color.setScalar(0.74); filmTurn('earth', -30, lit(E, -50, 0), 0.07 * (t - 6.5)); filmTurn('mars', -76, F.end(F.lift), 0.03 * (t - F.T));
  F.ship.position.copy(P); F.ship.lookAt(P.clone().add(nose)); F.ship.visible = t > 3.5; F.ship.userData.ring.rotation.z = t * 1.4; F.ship.userData.glow.scale.setScalar(0.1 + 0.05 * (sm(F.tGo - 0.4, F.tGo + 0.6, t) * (1 - sm(F.tGo + 3, F.tGo + 5, t))) + 0.012 * Math.sin(t * 40));
  if (F.dry) return; glow.position.copy(sun.position); renderer.render(scene, camera);
  F.g.globalAlpha = 1; F.g.drawImage(renderer.domElement, 0, 0, F.W, F.H); filmInk(t, jd, E, M, P);
}
function filmInk(t, jd, E, M, P) {                      // flight path, names, date and words, drawn on top
  const F = FILM, g = F.g, W = F.W, H = F.H, u = F.u, cam = camera.position, balls = [[E, objs.earth.r], [M, objs.mars.r], [O3, 2.4]];
  const hid = p => balls.some(([c, r]) => { const v = p.clone().sub(cam), L = v.length(), n = v.divideScalar(L), m = c.clone().sub(cam), s = m.dot(n); return s > 0 && s < L && m.lengthSq() - s * s < r * r; });
  const px = p => { const v = p.clone().project(camera); return v.z > 1 || v.z < -1 ? null : [(v.x + 1) / 2 * W, (1 - v.y) / 2 * H]; };
  g.lineCap = 'round'; g.lineJoin = 'round';
  const gone = Math.min(1, Math.max(0, (jd - F.dep) / F.tof)), show = sm(1.0, 2.2, t) * (1 - sm(F.tEnd + 0.4, F.tEnd + 2.4, t));
  const way = F.arc.map((p, i) => [p, i / 400 < gone]), now = S(arcAt(F.el, gone * F.tof)), cut = way.findIndex(w => !w[1]); if (cut > 0) way.splice(cut, 0, [now, true], [now, false]);      // the trail ends at the ship
  for (let i = 0; i + 1 < way.length; i++) { const A = way[i][0], B = way[i + 1][0]; if (hid(A) || hid(B)) continue; const a = px(A), b = px(B); if (!a || !b) continue; const past = way[i + 1][1]; g.globalAlpha = show * (past ? 0.95 : 0.5);
    g.strokeStyle = past ? '#f2b84b' : '#cfd8ea'; g.lineWidth = (past ? 3 : 2) * u; g.beginPath(); g.moveTo(...a); g.lineTo(...b); g.stroke(); }
  const text = (s, x, y, font, color, al, align = 'left', sp = 0) => { if (al <= 0.003) return; g.globalAlpha = al; g.font = font; g.fillStyle = color; g.textAlign = align; g.letterSpacing = sp + 'px'; g.shadowColor = 'rgba(2,4,9,.9)'; g.shadowBlur = 16 * u; g.fillText(s, x, y); g.shadowBlur = 0; g.letterSpacing = '0px'; };
  const fade = (a, b, c = 0.7) => sm(a, a + c, t) * (1 - sm(b - c, b, t)), disp = (w, s) => `${w} ${s * u}px "Saira Condensed"`, body = s => `400 ${s * u}px "IBM Plex Sans"`, mono = s => `500 ${s * u}px "IBM Plex Mono"`, ink = '#e9edf5', dim = '#a9b4c8', gold = '#f2b84b', L = 80 * u;
  for (const [id, p, r] of [['Earth', E, objs.earth.r], ['Mars', M, objs.mars.r]]) { const q = px(p), dist = cam.distanceTo(p), al = sm(9, 16, dist) * sm(0.8, 1.6, t) * (1 - sm(F.tEnd - 5, F.tEnd - 3, t)); if (q && !hid(p.clone().addScaledVector(cam.clone().sub(p).normalize(), r * 1.1))) text(id, q[0] + r / dist * H + 16 * u, q[1] + 9 * u, body(27), ink, al); }
  const day = s => new Date(msOf(s)).toLocaleDateString('en-GB', { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' });
  text('EARTH TO MARS', L, H - 190 * u, disp(700, 104), ink, fade(0.5, 5.4), 'left', 2 * u); text('The cheapest direct flight before 2032', L, H - 130 * u, body(36), dim, fade(0.9, 5.4));
  const c = fade(F.tGo - 1.2, F.tEnd + 1.4); text(day(Math.max(F.dep, Math.min(jd, F.dep + F.tof))), L, H - 138 * u, mono(42), gold, c); text(`Day ${Math.floor(Math.min(F.tof, Math.max(0, jd - F.dep)))} of ${F.tof}`, L, H - 86 * u, mono(30), dim, c);
  const e = sm(F.tEnd + 1.6, F.tEnd + 2.6, t), e2 = sm(F.tEnd + 2.6, F.tEnd + 3.6, t), y0 = H - (F.tall ? 330 : 300) * u;
  if (e > 0) { const q = g.createLinearGradient(0, H - 560 * u, 0, H); q.addColorStop(0, 'rgba(2,4,9,0)'); q.addColorStop(1, 'rgba(2,4,9,.86)'); g.globalAlpha = e; g.fillStyle = q; g.fillRect(0, H - 560 * u, W, 560 * u); }
  text('MARS', L, y0, disp(700, 104), ink, e, 'left', 2 * u); text(`${day(F.dep + F.tof)} · ${F.tof} days · ${F.dv.toFixed(2)} km/s`, L, y0 + 54 * u, body(F.tall ? 31 : 36), dim, e);
  text('solmaps.deepspacestrategy.org', L, y0 + 138 * u, disp(600, 52), gold, e2, 'left', 1 * u); const s = ['Planets and ship drawn larger, distances compressed.', 'Surfaces: Solar System Scope (CC BY 4.0) and NASA, edited.'];
  if (F.tall) s.forEach((x, i) => text(x, L, y0 + (192 + 32 * i) * u, body(24), dim, e2)); else text(s.join(' '), L, y0 + 196 * u, body(24), dim, e2);
  const dark = Math.max(1 - sm(0, 0.7, t), sm(F.T - 0.5, F.T, t) * 0); if (dark > 0) { g.globalAlpha = dark; g.fillStyle = '#04060b'; g.fillRect(0, 0, W, H); } g.globalAlpha = 1;
}
function filmShot(t, type = 'image/jpeg', q = 0.96) { filmFrame(t); return FILM.cv.toDataURL(type, q).split(',')[1]; }
function filmJolts() {
  FILM.dry = true; try { return filmMeasure(); } finally { FILM.dry = false; }
}
function filmMeasure() {                                  // how evenly the camera moves: largest turn between two frames and largest change of that turn, in degrees
  const q = [], out = [], near = []; for (let i = 0; i < FILM.T * FILM.fps; i++) { filmFrame(i / FILM.fps); q.push(camera.quaternion.clone()); for (const id of ['earth', 'mars', 'moon', 'phobos', 'deimos', 'venus', 'mercury']) near.push([+(camera.position.distanceTo(pos3[id]) / objs[id].r).toFixed(2), id, +(i / FILM.fps).toFixed(1)]); }
  const turn = q.slice(1).map((x, i) => x.angleTo(q[i]) / D2R); turn.forEach((x, i) => { if (i) out.push([+(Math.abs(x - turn[i - 1])).toFixed(2), +((i + 1) / FILM.fps).toFixed(2)]); });
  return JSON.stringify({ fastest: turn.map((x, i) => [+x.toFixed(2), +((i + 1) / FILM.fps).toFixed(2)]).sort((a, b) => b[0] - a[0]).slice(0, 3), jolts: out.sort((a, b) => b[0] - a[0]).slice(0, 4), near: near.sort((a, b) => a[0] - b[0]).filter((x, i, l) => l.findIndex(y => y[1] === x[1]) === i) });
}
