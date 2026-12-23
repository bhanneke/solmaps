// Check of the page's data path and journey logic without a browser:
// runs the first part of the page script (unpacking, stored moves, journey) on data.js and prints two journeys.
// Usage: node check_logic.js      Expected (build_report.txt): Earth to Ceres from day 0, cargo 4.60 years via L1 and Mars, crew 0.99 years via L1.
const fs = require('fs'), vm = require('vm'), path = require('path');
const html = fs.readFileSync(path.join(__dirname, 'index.html'), 'utf8');
const script = html.split('<script>\n')[1].split('</script>')[0];
const head = script.split('/* ------------------------------------------------------------------ scene */')[0];
const ctx = { window: {}, console, atob, Blob, Response, DecompressionStream, Uint8Array, Uint16Array, Math, Date, Set };
ctx.window = ctx; vm.createContext(ctx);
vm.runInContext(fs.readFileSync(path.join(__dirname, 'data.js'), 'utf8'), ctx);
const test = `
(async () => {
  const heat = await unpack(DATA.heat);
  const out = ['heat bytes ' + heat.length + ' (expected ' + N * N * DAYS + ')'];
  for (const tr of TRAVELLERS) {
    const mv = moves(await unpack(DATA[tr.id]));
    const earth = META.nodes.indexOf('earth'), ceres = META.nodes.indexOf('ceres');
    const jr = journey(mv, earth, ceres, 0);
    out.push(tr.id + ': ' + (jr.days / 365.25).toFixed(2) + ' years, fuel ' + jr.fuel.toFixed(2) + ', cost ' + (jr.fuel + META.travellers[tr.id] * jr.days / 365.25).toFixed(2)
      + ', flights ' + jr.legs.map(l => META.labels[l.from] + ' > ' + META.labels[l.to] + ' leaving ' + fmtDate(l.dep) + ' (' + l.dv.toFixed(2) + ' km/s, ' + fmtDays(l.tof) + ')').join('; '));
    let n = 0, none = 0;
    for (const a of ENDS) for (const b of ENDS) if (a !== b) for (let d = 0; d < STARTS; d += 37) { n++; if (!journey(mv, a, b, d)) none++; }
    out.push(tr.id + ': ' + n + ' journeys followed over all pairs, without a result ' + none);
  }
  const q = heat[(META.nodes.indexOf('earth') * N + META.nodes.indexOf('mars')) * DAYS + 0];
  out.push('Earth to Mars, leaving ' + fmtDate(0) + ': ' + (q * 0.1).toFixed(1) + ' km/s');
  return out.join('\\n');
})()`;
vm.runInContext(head + test, ctx).then(text => console.log(text + '\n=== Summary === page logic ran')).catch(e => { console.error('FAILED', e); process.exit(1); });
