/* ---------- profiles ----------
Picture, description, discovery, size and make-up of a body, for the cards on the map and in the Moons view.
Data: profiles.json and profiles/ (atlas3d/fetch_profiles.py: Wikipedia, Wikimedia Commons, JPL), loaded on first use. */
const PF = { data: null, load: null };
const PF_SPEC = [[/^(C|B|F|G)/, 'carbon-rich rock'], [/^(S|Q|A|K|L|O)/, 'stony: silicate minerals with some metal'], [/^V/, 'basalt, like cooled lava'], [/^(D|P|T)/, 'very dark and probably rich in organic material'],
  [/^(M|X|E)/, 'a type that covers metal-rich and other compositions']];
const pfNum = (x, u) => { const v = parseFloat(x); return `${v >= 100 ? Math.round(v).toLocaleString('en') : v >= 1 ? +v.toFixed(1) : v < 0.1 ? +v.toFixed(3) : +v.toFixed(2)} ${u}`; };
function pfHTML(id) {
  const p = PF.data[id]; if (!p) return '';
  const sp = p.spec && PF_SPEC.find(([r]) => r.test(p.spec)), rows = [];
  if (p.disc) rows.push(['Discovery', esc(p.disc)]);
  if (p.made) rows.push(['Made of', esc(p.made)]);
  else if (sp) rows.push(['Made of', `Spectral type ${esc(p.spec)} points to ${sp[1]}.`]);
  for (const [k, t] of [['built', 'Built by'], ['mass', 'Mass'], ['size', 'Size'], ['power', 'Power']]) if (p[k]) rows.push([t, esc(p[k])]);
  if (p.diam) rows.push(['Diameter', pfNum(p.diam, 'km')]);
  if (p.rho) rows.push(['Density', `${esc(String(p.rho))} g/cm³ (water: 1)`]);
  if (p.rot) rows.push(['Rotation', pfNum(p.rot, 'hours')]);
  const i = p.img, links = [p.u && [p.u, 'Wikipedia'], p.nasa && [p.nasa, 'NASA'], p.jpl && [p.jpl, 'JPL data']].filter(Boolean);
  return `${i ? `<figure><a href="${esc(i.u)}" target="_blank" rel="noopener"><img src="profiles/${esc(i.f)}" alt="${esc(p.t || '')}" loading="lazy"></a><figcaption>${i.d ? esc(i.d) + ' ' : ''}Picture: ${esc(i.c)} · ${esc(i.l)}</figcaption></figure>` : ''}
    ${p.x ? `<p>${esc(p.x)}</p>` : ''}${rows.length ? `<dl>${rows.map(r => `<dt>${r[0]}</dt><dd>${r[1]}</dd>`).join('')}</dl>` : ''}
    <p class="pfsrc">${links.map(l => `<a href="${esc(l[0])}" target="_blank" rel="noopener">${l[1]}</a>`).join(' · ')}${p.x ? ' · text from Wikipedia, CC BY-SA 4.0' : ''}</p>`;
}
async function pfFill() {                            // fill every placeholder on the page; loads the file once
  if (!document.querySelector('[data-prof]')) return;
  if (!PF.data) {
    PF.load = PF.load || fetch('profiles.json', { cache: 'no-cache' }).then(r => { if (!r.ok) throw new Error(r.status); return r.json(); });
    try { PF.data = await PF.load; } catch (e) { PF.load = null; return; }
  }
  for (const el of document.querySelectorAll('[data-prof]')) if (el.dataset.done !== el.dataset.prof) { el.innerHTML = pfHTML(el.dataset.prof); el.dataset.done = el.dataset.prof; }
}
