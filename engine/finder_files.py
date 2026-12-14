"""Files for the 3D map's asteroid and comet search (network/api/v1/objects/, uploaded to Hugging Face like the snapshots).

index/manifest.json and index/<prefix>.json: every searchable word of every object's JPL name (number, name, provisional
designation without its space, comet designation) maps to the object. Shards split by prefix until each holds at most
LIMIT entries, so the page loads a few kB per keystroke. Entry: [spkid, display name, H, orbit class, NEO flag, word, file].
obj/<file>.json, about 250 objects each: per object the catalogue data, the osculating elements for two-body propagation
(a, e, i, node, argument of perihelion, mean anomaly, epoch JD TDB) and the screening's cheapest transfer for each hub and
direction [cost km/s, departure day since 2026-11-01, flight days, departure excess speed, arrival excess speed] (data
release v0.2, part D). Streams unit by unit, so it fits a small container.
Run in the container from /work with data/sbdb and data/screen_daily mounted: python -m engine.finder_files
"""
import collections, glob, gzip, json, os, re, shutil, tempfile
import numpy as np

SBDB, SCREEN = os.environ.get('SBDB', '/work/data/sbdb'), os.environ.get('SCREEN', '/work/data/screen_daily')
OUT = os.environ.get('FINDER_OUT', '/work/network/api/v1/objects')
LIMIT, PER_FILE = 3000, 250
norm = lambda s: re.sub(r'[^0-9a-z]', '', s.lower())

def words(full, pdes):
    """searchable words: each part of the name, the name without its number, the designation without spaces"""
    full = full.strip(); out = set()
    lead = re.match(r'^(\d+)\s', full)                          # an asteroid number leads the name: "99942 Apophis (2004 MN4)"
    for part in re.split(r'[\s()/]+', full):
        # a bare year ("2015" from "2015 KH162") would match 100,000 objects; the whole designation is indexed below
        if norm(part) and (not part.isdigit() or (lead and part == lead.group(1))): out.add(norm(part))
    for x in re.findall(r'\(([^)]+)\)', full) + [pdes or '']:   # "(2004 MN4)", "(2026 QQ8)"
        if norm(x): out.add(norm(x))
    m = re.match(r'^\d+\s+(.+?)(\s+\(.*\))?$', full)            # "99942 Apophis (2004 MN4)" -> "apophis"
    if m and norm(m.group(1)): out.add(norm(m.group(1)))
    return [w for w in out if len(w) >= 2]

def shard(prefix, entries, keys, write):
    if len(entries) <= LIMIT or len(prefix) >= 10:
        keys[prefix] = len(entries); write(prefix, entries); return
    exact = [e for e in entries if len(e[5]) == len(prefix)]
    groups = collections.defaultdict(list)
    for e in entries:
        if len(e[5]) > len(prefix): groups[e[5][:len(prefix) + 1]].append(e)
    if exact: keys[prefix] = len(exact); write(prefix, exact)
    for p, g in groups.items(): shard(p, g, keys, write)

def main():
    c = np.load(f'{SBDB}/catalog.npz', allow_pickle=True); cat = {k: c[k] for k in c.files}   # into memory once: an npz decompresses on every access
    row = {int(s): j for j, s in enumerate(cat['spkid'])}
    nm = json.load(gzip.open(f'{SBDB}/names.json.gz'))
    info = {s: (f.strip(), p, c) for s, f, p, c in zip(nm['spkid'], nm['full_name'], nm['pdes'], nm['class'])}; del nm
    for d in ('index', 'obj'): shutil.rmtree(f'{OUT}/{d}', ignore_errors=True); os.makedirs(f'{OUT}/{d}')
    tmp = tempfile.mkdtemp(); handles = {}; n_obj = n_words = 0
    f3 = lambda x: None if not np.isfinite(x) else round(float(x), 3)
    for ui, u in enumerate(sorted(glob.glob(f'{SCREEN}/unit_*.npz'))):
        d = np.load(u); hubs = d['hubs'].tolist(); recs = []
        for s, b in zip(d['spkid'].tolist(), d['best']):
            j = row.get(int(s))
            if j is None: continue
            full, pdes, cls = info.get(s, (str(s), '', ''))
            bb = {h: [None if not np.isfinite(b[i, k, 0]) else [round(float(b[i, k, 0]), 3), int(b[i, k, 1]), int(b[i, k, 2]),
                                                                 round(float(b[i, k, 3]), 3), round(float(b[i, k, 4]), 3)] for k in (0, 1)]
                  for i, h in enumerate(hubs)}
            if s == 20000001: bb['ceres'] = [None, None]          # Ceres is the hub itself
            if not any(v for pair in bb.values() for v in pair): continue
            recs.append((s, full, pdes, cls, j, bb))
        for start in range(0, len(recs), PER_FILE):
            fid = f'{ui:03d}_{start // PER_FILE}'; part = {}
            for s, full, pdes, cls, j, bb in recs[start:start + PER_FILE]:
                H = f3(cat['H'][j]); neo = bool(cat['neo'][j])
                part[str(s)] = {'n': full, 'k': str(cat['kind'][j]), 'c': cls, 'neo': neo, 'pha': bool(cat['pha'][j]), 'H': H,
                                'd': f3(cat['diameter'][j]),
                                'el': [float(cat['a'][j]), float(cat['e'][j]), float(cat['i'][j]), float(cat['om'][j]), float(cat['w'][j]),
                                       float(cat['ma'][j]), float(cat['epoch'][j])], 'b': bb}
                for w in words(full, pdes):
                    k2 = w[:2]
                    if k2 not in handles: handles[k2] = open(f'{tmp}/{k2}.jsonl', 'w')
                    handles[k2].write(json.dumps([s, full, H, cls, neo, w, fid], separators=(',', ':')) + '\n'); n_words += 1
            json.dump(part, open(f'{OUT}/obj/{fid}.json', 'w'), separators=(',', ':')); n_obj += len(part)
    for h in handles.values(): h.close()
    keys = {}
    def write(p, es):
        es.sort(key=lambda e: (e[2] if e[2] is not None else 99, e[1]))
        json.dump(es, open(f'{OUT}/index/{p}.json', 'w'), separators=(',', ':'))
    for k2 in sorted(handles):
        es = [json.loads(l) for l in open(f'{tmp}/{k2}.jsonl')]
        shard(k2, es, keys, write)
    shutil.rmtree(tmp)
    json.dump({'keys': keys, 'objects': n_obj, 'limit': LIMIT,
               'source': 'JPL Small-Body Database (fetched 2026-10-31) and the solmaps screening, data release v0.2 part D',
               'day0': '2026-11-01', 'hubs': ['earth', 'mars', 'ceres'],
               'best_fields': ['cost_kms', 'departure_day', 'flight_days', 'vinf_dep_kms', 'vinf_arr_kms'], 'directions': ['from_hub', 'to_hub']},
              open(f'{OUT}/index/manifest.json', 'w'), separators=(',', ':'))
    print(f'{n_obj} objects, {n_words} index words in {len(keys)} shards (largest {max(keys.values())}), '
          f'{len(os.listdir(OUT + "/obj"))} object files', flush=True)

if __name__ == '__main__':
    main()
