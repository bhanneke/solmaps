// Films a web page as the browser draws it: starts Chrome with an empty profile, drives the page through a list of
// scenes and saves what the browser shows, frame by frame. No extra software: Node talks to Chrome directly
// (Chrome DevTools Protocol over a WebSocket).
//
//   node capture.mjs <scenes.json> <out dir> [headless]
//
// scenes.json: { "url": "...", "width": 1920, "height": 1080, "ready": "<expression that is true once the page can be driven>",
//                "style": "<css added to the page>", "scenes": [ { "name": "...", "run": "<javascript>", "settle": 2, "seconds": 5 } ] }
// Each scene: run the javascript in the page, wait "settle" seconds, then keep the frames of the next "seconds" seconds.
// Written files: <out dir>/f000001.jpg ... and <out dir>/index.json (which frame belongs to which scene, with its time).
import { spawn } from 'node:child_process';
import { mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

const CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
const PORT = 9333, FPS = 30;
const [planPath, outDir, mode] = process.argv.slice(2);
const plan = JSON.parse(readFileSync(planPath, 'utf8'));
const W = plan.width || 1920, H = plan.height || 1080;
const sleep = s => new Promise(r => setTimeout(r, s * 1000));
mkdirSync(outDir, { recursive: true });

const profile = mkdtempSync(join(tmpdir(), 'film-profile-'));
const args = [`--user-data-dir=${profile}`, '--no-first-run', '--no-default-browser-check', `--remote-debugging-port=${PORT}`, '--remote-allow-origins=*',
  `--window-size=${W},${H + 90}`, '--hide-scrollbars', '--disable-background-timer-throttling', '--disable-renderer-backgrounding', '--disable-backgrounding-occluded-windows', 'about:blank'];
if (mode === 'headless') args.unshift('--headless=new', '--enable-unsafe-swiftshader');
const chrome = spawn(CHROME, args, { stdio: 'ignore' });
const watchdog = setTimeout(() => { console.error('stopped: the recording took longer than 15 minutes'); chrome.kill(); process.exit(1); }, 15 * 60 * 1000);

let target = null;
for (let i = 0; i < 60 && !target; i++) {                 // wait for Chrome to answer
  await sleep(0.5);
  try { target = (await (await fetch(`http://127.0.0.1:${PORT}/json/list`)).json()).find(t => t.type === 'page'); } catch { /* not up yet */ }
}
if (!target) { console.error('Chrome did not start'); chrome.kill(); process.exit(1); }

const ws = new WebSocket(target.webSocketDebuggerUrl);
await new Promise((res, rej) => { ws.onopen = res; ws.onerror = () => rej(new Error('no connection to Chrome')); });
let nextId = 1; const waiting = new Map(), listeners = new Map();
const send = (method, params = {}) => new Promise((res, rej) => { const id = nextId++; waiting.set(id, { res, rej }); ws.send(JSON.stringify({ id, method, params })); });
const on = (method, fn) => listeners.set(method, fn);
ws.onmessage = ev => {
  const m = JSON.parse(ev.data);
  if (m.id) { const w = waiting.get(m.id); waiting.delete(m.id); if (w) (m.error ? w.rej(new Error(m.error.message)) : w.res(m.result)); }
  else if (listeners.has(m.method)) listeners.get(m.method)(m.params);
};
const run = async js => {
  const r = await send('Runtime.evaluate', { expression: `(async () => { ${js} })()`, awaitPromise: true, returnByValue: true });
  if (r.exceptionDetails) throw new Error('in the page: ' + (r.exceptionDetails.exception?.description || r.exceptionDetails.text));
  return r.result.value;
};

const frames = []; let scene = null, last = 0, count = 0;
on('Page.screencastFrame', p => {
  send('Page.screencastFrameAck', { sessionId: p.sessionId }).catch(() => {});
  const t = p.metadata.timestamp;
  if (!scene || t - last < 1 / (FPS + 1)) return;        // keep at most FPS frames a second, and only while a scene records
  last = t; count++;
  const file = `f${String(count).padStart(6, '0')}.jpg`;
  writeFileSync(join(outDir, file), Buffer.from(p.data, 'base64'));
  frames.push({ file, t, scene });
});

try {
  await send('Page.enable'); await send('Runtime.enable');
  await send('Emulation.setDeviceMetricsOverride', { width: W, height: H, deviceScaleFactor: 1, mobile: false });
  const loaded = new Promise(res => on('Page.loadEventFired', res));
  await send('Page.navigate', { url: plan.url }); await loaded;
  let ready = false;
  for (let i = 0; i < 180 && !ready; i++) { await sleep(0.5); try { ready = await run(`return !!(${plan.ready || 'true'});`); } catch { ready = false; } }
  if (!ready) throw new Error('the page did not get ready: ' + plan.ready);
  if (plan.style) await run(`const s = document.createElement('style'); s.textContent = ${JSON.stringify(plan.style)}; document.head.append(s);`);
  await sleep(plan.warmup ?? 3);
  await send('Page.startScreencast', { format: 'jpeg', quality: 90, maxWidth: W, maxHeight: H, everyNthFrame: 1 });
  const report = [];
  for (const sc of plan.scenes) {
    const before = frames.length; let note = '';
    try { if (sc.run) await run(sc.run); } catch (e) { note = ' | ' + e.message.slice(0, 160); }
    await sleep(sc.settle ?? 1.5);
    scene = sc.name; last = 0; await sleep(sc.seconds); scene = null;
    const mine = frames.slice(before), span = mine.length > 1 ? mine[mine.length - 1].t - mine[0].t : 0;
    report.push(`${sc.name}: ${mine.length} frames in ${sc.seconds} s (${span ? ((mine.length - 1) / span).toFixed(1) : '0'} a second)${note}`);
  }
  await send('Page.stopScreencast');
  const size = await run('return [innerWidth, innerHeight, devicePixelRatio];');
  writeFileSync(join(outDir, 'index.json'), JSON.stringify({ url: plan.url, width: W, height: H, fps: FPS, page: size, frames }, null, 0));
  console.log(report.join('\n'));
  console.log(`=== Summary === ${frames.length} frames in ${outDir}; page size ${size.join(' x ')}`);
} catch (e) {
  console.error('FAILED: ' + e.message);
} finally {
  clearTimeout(watchdog);
  try { await send('Browser.close'); } catch { chrome.kill(); }
  await sleep(1); try { rmSync(profile, { recursive: true, force: true }); } catch { /* Chrome may still hold it for a moment */ }
  process.exit(0);
}
