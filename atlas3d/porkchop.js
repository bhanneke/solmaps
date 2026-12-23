/* ---------- launch windows (porkchop chart) ----------
For one route, the speed change of every combination of departure day and flight time, computed in the browser with the
page's own engine: Lambert's problem, single revolution, prograde (network/engine.js), the bodies' positions as on the map,
and the same end states as the solmaps data (parking orbits of engine/conventions.py, rendezvous at small bodies). Flight
times run from 0.3 to 2.5 Hohmann times, the range of the data's classic flights. Gold valleys are launch windows. A click
on the chart launches that flight on the map. */
const PC = { on: false, from: 'earth', to: 'mars', years: 8, data: null, job: 0, hover: null, mins: [] };
const PC_PARK = { earth: [398600.4, 6678], venus: [324858.6, 6352], mercury: [22031.8, 2640], mars: [42828.4, 3696], jupiter: [126686534, 1882700],
  saturn: [37931187, 1221900], uranus: [5793939, 436298], neptune: [6836529, 354800], pluto: [869.6, 1288], ceres: [62.63, 520] };   // engine/conventions.py PARKING
const PC_NX = 520, PC_NY = 230, PC_SPAN = 6;           // grid; colours run from the route's best value to 6 km/s above it
const pcEnd = id => ({ body: BY[id], park: PC_PARK[id] ? { mu: PC_PARK[id][0], r: PC_PARK[id][1] } : null });
const pcA = id => { const k = BY[id] && elements(BY[id], state.jd); return k ? k.a : null; };
function pcHohmann(a, b) { const at = (pcA(a) + pcA(b)) / 2; return Math.PI * Math.sqrt(at * at * at / K2); }
function pcSynodic(a, b) { const P = x => 2 * Math.PI * Math.sqrt(pcA(x) ** 3 / K2); return 1 / Math.abs(1 / P(a) - 1 / P(b)); }
function pcBodies() {                                  // the 30 bodies of the transfer data, planets first
  const ids = (DATA.transfer_bodies && DATA.transfer_bodies.length ? DATA.transfer_bodies : NET.nodes.map(n => n.id)).filter(id => BY[id] && pcA(id));
  return ids.sort((a, b) => (BY[a].type !== 'planet') - (BY[b].type !== 'planet') || pcA(a) - pcA(b));
}
function pcColor(dv, best) {                           // gold (cheap) to red; dark beyond the span
  if (!isFinite(dv)) return [8, 10, 18];
  const t = (dv - best) / PC_SPAN;
  if (t > 1) { const f = Math.max(0, 1 - (t - 1) * 0.6); return [Math.round(40 * f + 12), Math.round(18 * f + 12), Math.round(26 * f + 22)]; }
  const c = new THREE.Color(); c.setHSL(0.14 - 0.14 * t, 0.95, 0.62 - 0.3 * t * t); return [c.r * 255, c.g * 255, c.b * 255];
}
function pcCompute() {                                 // fills the grid column by column, drawing as it goes
  const job = ++PC.job, from = PC.from, to = PC.to, A = pcEnd(from), B = pcEnd(to);
  const tH = pcHohmann(from, to), lo = Math.max(10, 0.3 * tH), hi = Math.min(36525, 2.5 * tH);
  const j0 = Math.min(Math.max(state.jd, jdOf(TODAY)), 2488433.5 - 366), j1 = Math.min(j0 + PC.years * 365.25, 2488433.5), step = (j1 - j0) / (PC_NX - 1);
  const tof = Array.from({ length: PC_NY }, (_, r) => lo * Math.pow(hi / lo, r / (PC_NY - 1)));
  const dv = new Float32Array(PC_NX * PC_NY).fill(Infinity);
  PC.data = { from, to, j0, j1, step, tof, dv, done: 0, best: Infinity, tH };
  PC.mins = []; $('pcInfo').innerHTML = ''; pcCaption();
  let c = 0;
  const run = () => {
    if (job !== PC.job || !PC.on) return;
    const t = performance.now();
    while (c < PC_NX && performance.now() - t < 12) {
      const jd = j0 + c * step;
      for (let r = 0; r < PC_NY; r++) { const l = ENG.leg(A, B, jd, tof[r]); if (l && isFinite(l.dv)) { dv[r * PC_NX + c] = l.dv; if (l.dv < PC.data.best) PC.data.best = l.dv; } }
      c++;
    }
    PC.data.done = c; pcDraw();
    if (c < PC_NX) requestAnimationFrame(run); else { pcWindows(); pcDraw(); pcCaption(); }
  };
  requestAnimationFrame(run);
}
function pcWindows() {                                 // the cheapest point of each launch window
  const D = PC.data, col = [];
  for (let c = 0; c < PC_NX; c++) { let b = Infinity, br = -1; for (let r = 0; r < PC_NY; r++) { const v = D.dv[r * PC_NX + c]; if (v < b) { b = v; br = r; } } col.push([b, br]); }
  const sep = Math.max(3, Math.round(0.45 * pcSynodic(D.from, D.to) / D.step)), out = [];
  for (let c = 0; c < PC_NX; c++) {
    const [b] = col[c]; if (!isFinite(b) || b > D.best + PC_SPAN) continue;
    let m = true; for (let k = Math.max(0, c - sep); k <= Math.min(PC_NX - 1, c + sep); k++) if (col[k][0] < b) { m = false; break; }
    if (m && (c > 0 || col[1][0] > b) && c < PC_NX - 1 &&      // the last day: the cost may still fall beyond the chart
       !out.some(o => Math.abs(o.c - c) < sep)) out.push({ c, r: col[c][1], dv: b });
  }
  PC.mins = out;
}
function pcDraw() {
  const cv = $('pcCanvas'), D = PC.data; if (!cv || !D) return;
  const ctx = cv.getContext('2d'), img = ctx.createImageData(PC_NX, PC_NY), best = isFinite(D.best) ? D.best : 0;
  for (let r = 0; r < PC_NY; r++) for (let c = 0; c < PC_NX; c++) {
    const v = D.dv[r * PC_NX + c], o = ((PC_NY - 1 - r) * PC_NX + c) * 4;
    let [R, G, B] = c < D.done ? pcColor(v, best) : [8, 10, 18];
    const band = x => Math.floor((x - best) / 0.5);          // a thin darker line every 0.5 km/s
    if (c < D.done && isFinite(v) && v < best + PC_SPAN && ((c + 1 < D.done && band(D.dv[r * PC_NX + c + 1]) !== band(v)) || (r + 1 < PC_NY && band(D.dv[(r + 1) * PC_NX + c]) !== band(v)))) { R *= 0.72; G *= 0.72; B *= 0.72; }
    img.data[o] = R; img.data[o + 1] = G; img.data[o + 2] = B; img.data[o + 3] = 255;
  }
  ctx.putImageData(img, 0, 0); pcOverlay();
}
function pcPos(c, r) { const cv = $('pcCanvas'), b = cv.getBoundingClientRect(); return [(c + 0.5) / PC_NX * b.width, (1 - (r + 0.5) / PC_NY) * b.height]; }
function pcOverlay() {                                 // axes, window marks and the hover cross, as HTML over the chart
  const D = PC.data, el = $('pcOver'), cv = $('pcCanvas'); if (!D || !el) return; const b = cv.getBoundingClientRect(); let h = '';
  const y0 = new Date(msOf(D.j0)).getUTCFullYear(), y1 = new Date(msOf(D.j1)).getUTCFullYear(), every = Math.max(1, Math.ceil((y1 - y0) / 10));
  for (let y = y0 + 1; y <= y1; y += every) { const jd = jdOf(Date.UTC(y, 0, 1)), x = (jd - D.j0) / (D.j1 - D.j0) * b.width; h += `<span class="pcx" style="left:${x}px">${y}</span><i class="pcg" style="left:${x}px"></i>`; }
  const ticks = D.tH > 1500 ? [1, 2, 3, 5, 8, 10, 15, 20, 30, 50, 80].map(y => [y * 365.25, `${y} y`]) : [30, 60, 100, 150, 200, 300, 400, 600, 800, 1000, 1500].map(d => [d, `${d} d`]);
  const lt = Math.log(D.tof[0]), ht = Math.log(D.tof[PC_NY - 1]);
  for (const [d, t] of ticks) { if (d < D.tof[0] || d > D.tof[PC_NY - 1]) continue; const y = (1 - (Math.log(d) - lt) / (ht - lt)) * b.height; if (y < 10 || y > b.height - 22) continue; h += `<span class="pcy" style="top:${y}px">${t}</span>`; }
  for (const m of PC.mins) { const [x, y] = pcPos(m.c, m.r); h += `<b class="pcm" style="left:${x}px;top:${y}px" title="best departure of this window"></b><span class="pcml" style="left:${x}px;top:${y}px">${m.dv.toFixed(1)}</span>`; }
  if (PC.hover) { const [x, y] = pcPos(PC.hover.c, PC.hover.r); h += `<i class="pch" style="left:${x}px"></i><i class="pcv" style="top:${y}px"></i>`; }
  el.innerHTML = h;
}
function pcCell(ev) {
  const D = PC.data, b = $('pcCanvas').getBoundingClientRect(); if (!D) return null;
  const c = Math.floor((ev.clientX - b.left) / b.width * PC_NX), r = PC_NY - 1 - Math.floor((ev.clientY - b.top) / b.height * PC_NY);
  if (c < 0 || c >= D.done || r < 0 || r >= PC_NY) return null;
  return { c, r, jd: D.j0 + c * D.step, tof: D.tof[r], dv: D.dv[r * PC_NX + c] };
}
const pcDur = d => d > 730 ? `${(d / 365.25).toFixed(1)} years` : `${Math.round(d)} days`;
function pcCaption() {
  const D = PC.data; if (!D) return; const n = id => esc(BY[id].name);
  const w = PC.mins.slice().sort((a, b) => a.dv - b.dv)[0];
  $('pcMeta').innerHTML = `${n(D.from)} to ${n(D.to)}, departures ${isoOf(D.j0)} to ${isoOf(D.j1)}. Each point is one flight: across, the day it leaves; up, how long it flies; colour, the speed change its engines must deliver.`
    + (w ? ` <b>Best in this period:</b> leave ${isoOf(D.j0 + w.c * D.step)}, ${pcDur(D.tof[w.r])} of flight, ${w.dv.toFixed(2)} km/s.` : D.done < PC_NX ? ' Computing…' : '');
}
function pcGo(cell) {                                  // close the chart and launch this flight on the map
  const D = PC.data; if (!cell || !isFinite(cell.dv)) return;
  const el = solveArc(D.from, D.to, cell.jd, cell.tof); pcOpen(false);
  setJD(cell.jd); const f = launch({ from: D.from, to: D.to, dv: cell.dv, jdDep: cell.jd, tof: Math.round(cell.tof), el });
  if (f && typeof ride === 'function') ride([f]);
}
function pcFill() {
  const ids = pcBodies(), opt = id => `<option value="${id}">${esc(BY[id].name)}</option>`;
  $('pcFrom').innerHTML = ids.map(opt).join(''); $('pcTo').innerHTML = ids.map(opt).join('');
  $('pcFrom').value = PC.from; $('pcTo').value = PC.to; $('pcYears').value = String(PC.years);
}
function pcHash() { try { history.replaceState(null, '', `#windows=${PC.from}-${PC.to}`); } catch (e) {} }
function pcOpen(on, from, to) {
  PC.on = on; $('btnWindows').setAttribute('aria-pressed', on); $('pcView').hidden = !on;
  if (!on) { PC.job++; if (location.hash.startsWith('#windows')) history.replaceState(null, '', location.pathname + location.search); return; }
  openPanel(false); if (CA.on) caOpen(false); if (MO.on) moOpen(false);
  for (const [b, v] of [['btnTable', state.tableView], ['btnNet3', state.net3d], ['btnNet', state.netView], ['btnTrade', state.tradeView], ['btnMission', state.mView]]) if (v) $(b).click();
  if (from && BY[from]) PC.from = from; if (to && BY[to] && to !== PC.from) PC.to = to;
  pcFill(); pcHash(); pcCompute();
}
$('btnWindows').addEventListener('click', () => pcOpen(!PC.on));
for (const id of ['btnAtlas', 'btnNet', 'btnNet3', 'btnTable', 'btnTrade', 'btnMission', 'btnClose', 'btnFind', 'btnJourney', 'btnLive', 'btnMoons', 'btnTour']) $(id).addEventListener('click', () => { if (PC.on) pcOpen(false); });
$('pcFrom').addEventListener('change', e => { PC.from = e.target.value; if (PC.to === PC.from) { PC.to = PC.from === 'earth' ? 'mars' : 'earth'; $('pcTo').value = PC.to; } pcHash(); pcCompute(); });
$('pcTo').addEventListener('change', e => { PC.to = e.target.value; if (PC.to === PC.from) { PC.from = PC.to === 'earth' ? 'mars' : 'earth'; $('pcFrom').value = PC.from; } pcHash(); pcCompute(); });
$('pcSwap').addEventListener('click', () => { [PC.from, PC.to] = [PC.to, PC.from]; $('pcFrom').value = PC.from; $('pcTo').value = PC.to; pcHash(); pcCompute(); });
$('pcYears').addEventListener('change', e => { PC.years = +e.target.value; pcCompute(); });
{ const cv = $('pcCanvas');
  cv.addEventListener('pointermove', ev => { const k = pcCell(ev); PC.hover = k; pcOverlay();
    $('pcInfo').innerHTML = k ? (isFinite(k.dv) ? `Leave <b>${isoOf(k.jd)}</b>, arrive ${isoOf(k.jd + k.tof)} · ${pcDur(k.tof)} · <b>${k.dv.toFixed(2)} km/s</b> · click to fly it` : `Leave ${isoOf(k.jd)}, ${pcDur(k.tof)}: no transfer`) : ''; });
  cv.addEventListener('pointerleave', () => { PC.hover = null; pcOverlay(); $('pcInfo').innerHTML = ''; });
  cv.addEventListener('click', ev => pcGo(pcCell(ev)));
  addEventListener('resize', () => { if (PC.on) pcOverlay(); }); }
$('panel').addEventListener('click', e => { const b = e.target.closest('[data-windows]'); if (b) { const [f, t] = b.dataset.windows.split('>'); pcOpen(true, f, t); } });
function pcLink() { const m = location.hash.match(/^#windows(?:=([\w]+)-([\w]+))?$/); if (m && !(PC.on && PC.from === m[1] && PC.to === m[2])) pcOpen(true, m[1], m[2]); }
addEventListener('hashchange', pcLink); if (/^#windows/.test(location.hash)) setTimeout(pcLink, 900);   // shared link: #windows=earth-mars, or #windows
