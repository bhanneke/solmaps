"""Profiles of the bodies on the 3D map: picture, description, discovery, size, make-up (docs/profiles.json, docs/profiles/*.jpg).

python atlas3d/fetch_profiles.py <cache folder>      (after fetch_moons.py and build.py)

Description: the opening of the English Wikipedia article, verbatim (CC BY-SA 4.0), cut at a sentence end, and for the main
bodies one verbatim sentence from the article on what they are made of. Both choices that need judgement, these sentences and
the pictures that replace a missing or unsuitable lead picture, sit in profiles_config.json. Pictures: the article's picture when Wikimedia Commons
hosts it under a public-domain or Creative Commons licence, with credit; diagrams and animations are left out. Needs macOS (sips) to scale the pictures.
Discovery, size, rotation and spectral type: JPL (satellite tables, Small-Body Database).
"""
import html, json, pathlib, re, subprocess, sys, time, urllib.error, urllib.parse, urllib.request
ROOT = pathlib.Path(__file__).resolve().parent.parent
UA = {'User-Agent': 'solmaps-build/0.3 (open dataset build script)'}
API = 'https://en.wikipedia.org/w/api.php?'
TITLE = {'mercury': 'Mercury (planet)', 'moon': 'Moon', 'phobos': 'Phobos (moon)', 'deimos': 'Deimos (moon)', 'io': 'Io (moon)', 'europa': 'Europa (moon)',
         'ganymede': 'Ganymede (moon)', 'callisto': 'Callisto (moon)', 'titan': 'Titan (moon)', 'triton': 'Triton (moon)', 'charon': 'Charon (moon)', 'ceres': 'Ceres (dwarf planet)', 'vesta': '4 Vesta',
         'nea': 'Near-Earth object', 'main_belt_inner': 'Asteroid belt', 'main_belt_outer': 'Asteroid belt', 'hildas': 'Hilda asteroid', 'jupiter_trojans': 'Jupiter trojan',
         'kuiper_belt': 'Kuiper belt', '341843': '(341843) 2008 EV5', '175706': '(175706) 1996 FG3', 'eris': 'Eris (dwarf planet)', 'haumea': 'Haumea', 'makemake': 'Makemake', 'gonggong': 'Gonggong (dwarf planet)', 'quaoar': 'Quaoar', 'orcus': '90482 Orcus', 'salacia': '120347 Salacia'}
SBDB = {'ceres': '1', 'vesta': '4', 'psyche': '16', 'pluto': '134340', 'eris': '136199', 'haumea': '136108', 'makemake': '136472', 'gonggong': '225088', 'quaoar': '50000', 'orcus': '90482', 'salacia': '120347'}
BAD = re.compile(r'orbit|diagram|animation|comparison|\.gif$|\.svg|\.webm|\.ogv|light.?curve|symbol|trajector|chart|plot|inclination|distribution', re.I)
CFG = json.load(open(ROOT / 'atlas3d' / 'profiles_config.json')) if (ROOT / 'atlas3d' / 'profiles_config.json').exists() else {}
SKIP, MADE, NASA, IMG = set(CFG.get('skip', [])), CFG.get('made', {}), CFG.get('nasa', {}), CFG.get('img', {})

def get(url, binary=False):
    for k in range(6):
        try:
            b = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60).read(); return b if binary else b.decode()
        except urllib.error.HTTPError as e:
            if e.code != 429 or k == 5: raise
            time.sleep(max(int(e.headers.get('Retry-After') or 0), 15 * (k + 1)))

def wiki(cache, key, pause=5, **q):
    f = cache / f'{key}.json'
    if not f.exists():
        f.write_text(get(API + urllib.parse.urlencode(dict(action='query', format='json', redirects=1, maxlag=5, **q)))); time.sleep(pause)
    j = json.loads(f.read_text())
    if 'query' not in j: f.unlink(); raise RuntimeError(str(j)[:300])
    return j['query']

def resolve(q, t):
    ch = {x['from']: x['to'] for x in q.get('normalized', []) + q.get('redirects', [])}
    for _ in range(4): t = ch.get(t, t)
    return next((p for p in q['pages'].values() if p['title'] == t and 'missing' not in p), None)

def lead(x, n=620):
    """whole sentences from the start, up to about n characters; pronunciation brackets dropped"""
    x = re.sub(r'\s*\((?:[^()]|\([^()]*\))*(?:pronounced|/|listen|symbol|[ˈə])(?:[^()]|\([^()]*\))*\)', '', x).replace('\n', ' '); x = re.sub(r'\s+([,.;])', r'\1', re.sub(r'\s+', ' ', x)).strip()
    x = re.sub(r'\s*\(\s*(?:[A-Za-z]+-[A-Za-z-]+[;,]?\s*)*\)', lambda m: '' if not re.search(r'[a-z]{4}', m.group(0)) or re.search(r'[A-Z]{2}|\(\s+', m.group(0)) else m.group(0), x)      # what is left of pronunciations: "( SY-kee)"
    x = x.replace(' ( or )', '').replace(' ()', '').replace('approximatly', 'approximately')
    out = ''
    for s in re.split(r'(?<=[a-z0-9)\]"%][.])\s+(?=[A-Z])', x):
        if out and len(out) + len(s) > n: break
        out += (' ' if out else '') + s
    return out

def craft(out, cache, clean, used):
    """the live missions: key p-<mission id>; pictures and technical facts chosen in profiles_config.json, the facts as given in the article's infobox"""
    ms = CFG['missions']; T = sorted({m['title'] for m in ms.values()}); files = sorted({m['img'] for m in ms.values()})
    q = wiki(cache, 'craft_lead', prop='extracts|info', exintro=1, explaintext=1, exlimit=20, inprop='url', titles='|'.join(T))
    im = {p['title'][5:]: p['imageinfo'][0] for p in wiki(cache, 'craft_img', prop='imageinfo', iiprop='url|extmetadata|mime', iiurlwidth=500, titles='|'.join('File:' + f for f in files))['pages'].values() if 'imageinfo' in p}
    for mid, m in ms.items():
        p = resolve(q, m['title']); x = re.sub(r'\s*\((?:Japanese|Chinese):[^)]*\)', '', p['extract']); o = out['p-' + mid] = {'t': p['title'], 'x': lead(x), 'u': p['fullurl'], **{k: m[k] for k in ('built', 'mass', 'size', 'power') if k in m}}
        i = im[m['img']]; e = {k: v['value'] for k, v in i['extmetadata'].items()}; lic = clean(e.get('LicenseShortName')); assert re.match(r'(public domain|cc0|cc by)', lic, re.I) and not re.search(r'\bN[CD]\b', lic), (mid, lic)
        name = re.sub(r'[^A-Za-z0-9]+', '-', pathlib.Path(m['img']).stem)[:60].strip('-').lower() + '.jpg'; raw, dst = cache / ('raw_' + name), ROOT / 'docs' / 'profiles' / name
        if not raw.exists(): raw.write_bytes(get(i['thumburl'], True)); time.sleep(1.5)
        if not dst.exists() and raw.read_bytes()[:4] == b'\x89PNG':       # cut-outs get the page's dark background (ffmpeg)
            subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', str(raw), '-filter_complex', 'color=0x0b1220:s=16x16[b];[b][0]scale2ref[c][i];[c][i]overlay=shortest=1,scale=480:-2', '-frames:v', '1', '-q:v', '4', str(dst)], check=True)
        if not dst.exists(): subprocess.run(['sips', '-s', 'format', 'jpeg', '-s', 'formatOptions', '72', '-Z', '480', str(raw), '--out', str(dst)], check=True, capture_output=True)
        used.add(name); o['img'] = {'f': name, 'c': m.get('credit') or clean(e.get('Artist'))[:140] or 'Wikimedia Commons', 'l': lic, 'u': i['descriptionurl'], 'd': m['caption']}

def main(cache):
    cache = pathlib.Path(cache); cache.mkdir(parents=True, exist_ok=True)
    h = (ROOT / 'atlas3d' / 'solar-system-3d.html').read_text(); i = h.index('[', h.find('"bodies":')); bodies, _ = json.JSONDecoder().raw_decode(h[i:])
    moons = json.load(open(ROOT / 'docs' / 'moons.json'))
    want = {}                                        # profile key -> candidate titles
    for b in bodies:
        if b['type'] != 'lagrange': want[b['id']] = [TITLE.get(b['id'], b['name'])]
    for pid in ('eris', 'quaoar', 'orcus', 'salacia'): want[pid] = [TITLE[pid]]
    names = {(b.get('parent'), b['name']): b['id'] for b in bodies if b['type'] == 'moon'}; MOON = {}
    for pid, v in moons['planets'].items():
        for m in v['moons']:
            k = names.get((pid, m['n']), 'm' + m['c']); MOON[k] = (pid, v, m)
            want.setdefault(k, [m['n']] if m['n'].startswith('S/') else [m['n'] + ' (moon)', m['n']])
    T = sorted({t for v in want.values() for t in v}); Q = {}
    for k in range(0, len(T), 20):
        q = wiki(cache, f'lead{k:04d}', prop='extracts|pageimages|description|info', exintro=1, explaintext=1, exlimit=20, piprop='name', pilimit=50, inprop='url', titles='|'.join(T[k:k + 20]))
        for t in T[k:k + 20]: Q[t] = resolve(q, t)
    out, imgs = {}, {}
    for key, titles in want.items():
        for t in titles:
            p = Q.get(t); d = ((p or {}).get('description') or '').lower()
            if not p or p['title'].lower().startswith(('moons of', 'list of')) or (key in MOON and key.startswith('m') and key[1:].isdigit() and not re.search(r'moon|satellite', d)): continue
            out[key] = {'t': p['title'], 'x': lead(p.get('extract', '')), 'u': p['fullurl']}
            if p.get('pageimage') and not BAD.search(p['pageimage']) and p['pageimage'] not in SKIP: imgs[key] = p['pageimage']
            break
    imgs.update({k: v for k, v in IMG.items() if k in out})
    files = sorted(set(imgs.values())); meta = {}
    for k in range(0, len(files), 25):
        q = wiki(cache, f'img{len(files)}_{k:04d}', prop='imageinfo', iiprop='url|extmetadata|mime', iiurlwidth=500, titles='|'.join('File:' + f for f in files[k:k + 25]))
        for f in files[k:k + 25]:
            for p in q['pages'].values():
                if p['title'].replace(' ', '_') == ('File:' + f).replace(' ', '_') and p.get('imagerepository') == 'shared' and 'imageinfo' in p: meta[f] = p['imageinfo'][0]
    (ROOT / 'docs' / 'profiles').mkdir(exist_ok=True); clean = lambda s: re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', s or ''))).strip()
    used = set()
    for key, f in imgs.items():
        m = meta.get(f)
        if not m: continue
        e = {k: v['value'] for k, v in m['extmetadata'].items()}; lic = CFG.get('licence', {}).get(f) or clean(e.get('LicenseShortName'))
        if f not in CFG.get('licence', {}) and (not re.match(r'(public domain|cc0|cc by|pd|attribution)', lic, re.I) or re.search(r'\bN[CD]\b', lic)): print('licence skipped', key, f, lic); continue
        name = re.sub(r'[^A-Za-z0-9]+', '-', pathlib.Path(f).stem)[:60].strip('-').lower() + '.jpg'; dst = ROOT / 'docs' / 'profiles' / name; raw = cache / ('raw_' + name)
        if not raw.exists(): raw.write_bytes(get(m['thumburl'], True)); time.sleep(1.5)
        if not dst.exists(): subprocess.run(['sips', '-s', 'format', 'jpeg', '-s', 'formatOptions', '72', '-Z', '480', str(raw), '--out', str(dst)], check=True, capture_output=True)
        cap = re.split(r'(?<=[a-z)][.])\s+(?=[A-Z])', re.sub(r'^English:\s*', '', clean(e.get('ImageDescription'))))[0]; cap = cap if 8 < len(cap) <= 170 else ''
        cap = CFG.get('caption', {}).get(key, cap)             # uploaders' notes and vandalised captions replaced or dropped
        used.add(name); out[key]['img'] = {'f': name, 'c': clean(e.get('Artist'))[:140] or 'Wikimedia Commons', 'l': lic, 'u': m['descriptionurl'], **({'d': cap} if cap else {})}
    for key in [b['id'] for b in bodies if b['type'] in ('asteroid', 'dwarf')] + ['eris', 'quaoar', 'orcus', 'salacia']:
        n = SBDB.get(key, key); f = cache / f'sbdb_{n}.json'
        if not f.exists(): f.write_text(get(f'https://ssd-api.jpl.nasa.gov/sbdb.api?sstr={n}&discovery=1&phys-par=1')); time.sleep(0.5)
        j = json.loads(f.read_text()); d = j.get('discovery') or {}; ph = {x['name']: x['value'] for x in j.get('phys_par', [])}; o = out.setdefault(key, {})
        if d.get('discovery'): o['disc'] = clean(d['discovery'])
        for a, b in (('diameter', 'diam'), ('rot_per', 'rot'), ('density', 'rho'), ('albedo', 'alb')):
            if ph.get(a): o[b] = ph[a]
        if ph.get('spec_B') or ph.get('spec_T'): o['spec'] = ph.get('spec_B') or ph['spec_T']
        o['jpl'] = f'https://ssd.jpl.nasa.gov/tools/sbdb_lookup.html#/?sstr={n}'
    for key, (pid, v, m) in MOON.items():
        o = out.setdefault(key, {})
        if m.get('d') and m['y']: o['disc'] = f"Discovered {m['y']} by {m['d']}." if v['kind'] == 'planet' or pid == 'pluto' else f"Discovered {m['y']} ({m['d']})."
        if m.get('r'): o['diam'] = round(2 * m['r'], 1)
    for key, s in MADE.items(): out[key]['made'] = s
    craft(out, cache, clean, used)
    for q in (ROOT / 'docs' / 'profiles').iterdir():
        if q.name not in used: q.unlink()
    for key, u in NASA.items(): out[key]['nasa'] = u
    (ROOT / 'docs' / 'profiles.json').write_text(json.dumps(out, ensure_ascii=False, separators=(',', ':')))
    print(len(want), 'bodies;', sum('x' in o for o in out.values()), 'descriptions;', sum('img' in o for o in out.values()), 'pictures in', len(used), 'files;', sum('disc' in o for o in out.values()), 'discoveries')
    print('no article:', [k for k in want if 'x' not in out.get(k, {})][:40])

if __name__ == '__main__':
    main(sys.argv[1])
