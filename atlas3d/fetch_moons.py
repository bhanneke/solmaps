"""Moons of the planets, dwarf planets and asteroids for the Moons view (docs/moons.json).

python atlas3d/fetch_moons.py <cache folder>

Sources, all JPL Solar System Dynamics: the mean-element table (names, distance, sidereal period, reference frame), the
discovery table (year, full list), the physical table (mean radius) and Horizons: osculating elements around the planet,
ecliptic J2000, at EPOCH. Horizons anchors the positions; propagating the table itself from its epochs (2000 to 2025)
leaves many moons anywhere on their orbits today. The distant moons move with their osculating period. For the regular
moons that period is biased by the planet's flattening and the table's is rounded, so their period comes from the angle
they cover between EPOCH and 20 days later (Horizons vectors), with the table's period counting the full turns.
Pluto's moons circle the common centre of Pluto and Charon: their orbits refer to it, and Pluto moves opposite Charon.
Moons without a Horizons ephemeris at EPOCH keep the table's orbit and carry "approx": 1.
"""
import html, json, math, pathlib, re, sys, time, urllib.parse, urllib.request
ROOT = pathlib.Path(__file__).resolve().parent.parent
EPOCH = 2461406.5                                    # 2027-01-01 00:00 TDB
CENTER = {'Earth': 399, 'Mars': 499, 'Jupiter': 599, 'Saturn': 699, 'Uranus': 799, 'Neptune': 899, 'Pluto': 999}
# spin axes (right ascension, declination, IAU 2015; Uranus as JPL's satellite tables use it, along its angular momentum)
POLE = {'Earth': (0.0, 90.0), 'Mars': (317.681, 52.887), 'Jupiter': (268.057, 64.495), 'Saturn': (40.589, 83.537), 'Uranus': (77.311, 15.175), 'Neptune': (299.36, 43.46), 'Pluto': (132.993, -6.163)}
RADIUS = {'Earth': 6378.1, 'Mars': 3396.2, 'Jupiter': 71492, 'Saturn': 60268, 'Uranus': 25559, 'Neptune': 24764, 'Pluto': 1188.3}
OBL = math.radians(23.43928)
BASE = 'https://ssd.jpl.nasa.gov/'

def get(url):
    for k in range(4):
        try: return urllib.request.urlopen(url, timeout=60).read().decode()
        except Exception as e:
            if k == 3: raise
            time.sleep(5 * (k + 1))

def rows(text):
    return [[html.unescape(re.sub(r'<[^>]+>', '', c)).strip() for c in re.findall(r'<t[dh][^>]*>(.*?)(?=<t[dh]|</tr|$)', r, re.S)]
            for r in re.findall(r'<tr.*?(?=<tr|</table)', text, re.S)]

num = lambda x: float(x) if re.match(r'^-?[\d.]+$', x or '') else 0.0
norm = lambda s: re.sub(r'[^a-z0-9]', '', s.lower())
FIX = {'magaclite': 'megaclite', 'philophrosyn': 'philophrosyne'}        # spelling in the element table

def eq2ecl(v):
    return [v[0], v[1] * math.cos(OBL) + v[2] * math.sin(OBL), -v[1] * math.sin(OBL) + v[2] * math.cos(OBL)]

def unit(ra, de):
    ra, de = math.radians(ra), math.radians(de); return [math.cos(de) * math.cos(ra), math.cos(de) * math.sin(ra), math.sin(de)]

def cross(a, b): return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]

def basis(i, node, w, frame=None):
    """unit vectors toward periapsis and 90 degrees ahead, ecliptic J2000; frame: pole (ra, dec) of the reference plane"""
    i, n, w = (math.radians(x) for x in (i, node, w))
    P = [math.cos(n) * math.cos(w) - math.sin(n) * math.sin(w) * math.cos(i), math.sin(n) * math.cos(w) + math.cos(n) * math.sin(w) * math.cos(i), math.sin(w) * math.sin(i)]
    Q = [-math.cos(n) * math.sin(w) - math.sin(n) * math.cos(w) * math.cos(i), -math.sin(n) * math.sin(w) + math.cos(n) * math.cos(w) * math.cos(i), math.cos(w) * math.sin(i)]
    if frame is None: return P, Q
    z = unit(*frame); x = [-math.sin(math.radians(frame[0])), math.cos(math.radians(frame[0])), 0]; y = cross(z, x)
    return tuple(eq2ecl([v[0] * x[k] + v[1] * y[k] + v[2] * z[k] for k in range(3)]) for v in (P, Q))

def horizons(code, center, cache):
    f = cache / f'{code}.txt'
    if not f.exists():
        q = dict(format='text', COMMAND=f"'{code}'", CENTER=f"'500@{center}'", EPHEM_TYPE="'ELEMENTS'", TLIST=f"'{EPOCH}'",
                 REF_PLANE="'ECLIPTIC'", OUT_UNITS="'KM-D'", CSV_FORMAT="'YES'")
        f.write_text(get(BASE + 'api/horizons.api?' + urllib.parse.urlencode(q))); time.sleep(0.2)
    m = re.search(r'\$\$SOE\s*(.*?)\s*\$\$EOE', f.read_text(), re.S)
    if not m: return None
    v = [x.strip() for x in m.group(1).split(',')]   # JDTDB, date, EC, QR, IN, OM, W, Tp, N, MA, TA, A, AD, PR
    e = dict(zip(('e', 'q', 'i', 'node', 'w', 'tp', 'n', 'M', 'ta', 'a', 'ad', 'P'), map(float, v[2:14])))
    return e if 0 <= e['e'] < 1 else None

def angle_after(code, center, cache, days, P, Q):
    """the moon's angle from direction P toward Q, `days` after EPOCH"""
    f = cache / f'{code}_v{days}.txt'
    if not f.exists():
        q = dict(format='text', COMMAND=f"'{code}'", CENTER=f"'500@{center}'", EPHEM_TYPE="'VECTORS'", TLIST=f"'{EPOCH + days}'",
                 REF_PLANE="'ECLIPTIC'", OUT_UNITS="'KM-S'", VEC_TABLE="'1'", CSV_FORMAT="'YES'")
        f.write_text(get(BASE + 'api/horizons.api?' + urllib.parse.urlencode(q))); time.sleep(0.2)
    v = [float(x) for x in re.search(r'\$\$SOE\s*(.*?)\s*\$\$EOE', f.read_text(), re.S).group(1).split(',')[2:5]]
    d = lambda a: sum(x * y for x, y in zip(a, v)); return math.degrees(math.atan2(d(Q), d(P)))

# dwarf planets and asteroids whose moon has an orbit in Horizons: SBDB number -> (moon, page id, kind)
SMALL = {'136199': ('Dysnomia', 'eris', 'dwarf'), '50000': ('Weywot', 'quaoar', 'dwarf'), '90482': ('Vanth', 'orcus', 'dwarf'),
         '120347': ('Actaea', 'salacia', 'dwarf'), '617': ('Menoetius', '617', 'asteroid'), '65803': ('Dimorphos', '65803', 'asteroid')}

# km, where SBDB has none: Eris, Sicardy et al. 2011 (Nature 478, 493); the others as given in their Wikipedia articles, December 2026
DIAMETER = {'136199': 2326, '50000': 1116, '90482': 910, '120347': 838}

def small(out, cache):
    """the moons of small bodies, from Horizons states of the moon and its primary around their common centre"""
    for n, (moon, pid, kind) in SMALL.items():
        f = cache / f'sbdb_{n}.json'
        if not f.exists(): f.write_text(get(f'https://ssd-api.jpl.nasa.gov/sbdb.api?sstr={n}&sat=1&phys-par=1'))
        j = json.loads(f.read_text()); ph = {x['name']: x['value'] for x in j['phys_par']}; sats = j.get('satellites') or j['sat']; sat = sats[0]
        st = []
        for code in ('120' + n.zfill(6), '920' + n.zfill(6)):
            g = cache / f'{code}_s.txt'
            if not g.exists():
                q = dict(format='text', COMMAND=f"'{code}'", CENTER=f"'500@20{n.zfill(6)}'", EPHEM_TYPE="'VECTORS'", TLIST=f"'{EPOCH}','{EPOCH + 1}','{EPOCH + 20}'",
                         REF_PLANE="'ECLIPTIC'", OUT_UNITS="'KM-D'", VEC_TABLE="'2'", CSV_FORMAT="'YES'")
                g.write_text(get(BASE + 'api/horizons.api?' + urllib.parse.urlencode(q))); time.sleep(0.2)
            st.append([[float(x) for x in l.split(',')[2:8]] for l in re.search(r'\$\$SOE\s*(.*?)\s*\$\$EOE', g.read_text(), re.S).group(1).splitlines()])
        rel = [[a - b for a, b in zip(m, q)] for m, q in zip(*st)]; r, v = rel[0][:3], rel[0][3:]      # moon relative to its primary
        R, W = math.hypot(*r), cross(r, v); W = [x / math.hypot(*W) for x in W]; P = [x / R for x in r]
        share = math.hypot(*st[1][0][:3]) / R                       # the primary's distance from the common centre
        period = 2 * math.pi * R / math.hypot(*v)                # these orbits are nearly circular: a circle through the state at EPOCH,
        for k, days in ((1, 1), (2, 20)):                        # its period refined with the angle covered after 1 and 20 days
            S = cross(W, P); d = lambda a: sum(x * y for x, y in zip(a, rel[k][:3])); got, want = math.atan2(d(S), d(P)), 2 * math.pi * days / period
            period = 2 * math.pi * days / (want + (got - want + math.pi) % (2 * math.pi) - math.pi)
        el, u = [round(R * (1 - share), 4), 0, 0, round(period, 6)], [round(x, 5) for x in P + cross(W, P)]
        h = horizons('120' + n.zfill(6), '920' + n.zfill(6), cache) if n != '617' else None
        if h and h['e'] > 0.05:                                  # Weywot: JPL's orbit is clearly elongated, so keep the ellipse
            Pv, Qv = basis(h['i'], h['node'], h['w']); R, period = h['a'], h['P']; el, u = [round(R, 3), round(h['e'], 5), round(h['M'], 3), round(period, 6)], [round(x, 5) for x in Pv + Qv]
        out[n] = {'id': pid, 'name': j['object']['shortname'].split(' ', 1)[1], 'kind': kind, 'radius_km': float(ph.get('diameter') or DIAMETER[n]) / 2, 'total': len(sats),
                  'pole': [round(x, 6) for x in W], 'wobble': round(share / (1 - share), 5) if share > 1e-4 else 0,
                  'moons': [{'n': moon, 'c': '120' + n.zfill(6), 'a': round(R, 2), 'P': round(period, 5), 'i': round(math.degrees(math.acos(W[2])), 1), 'y': int(sat['year']),
                             'd': sat['ref'], 'g': 'regular', 'el': el, 'u': u}]}

CHARON_SHARE = 106.1 / (869.3 + 106.1)               # Charon's share of the system's mass (GM, JPL PLU060 via Horizons)

def main(cache):
    cache = pathlib.Path(cache); cache.mkdir(parents=True, exist_ok=True)
    pages = {}
    for k, u in (('elem', 'sats/elem/'), ('phys', 'sats/phys_par/'), ('disc', 'sats/discovery.html')):
        f = cache / f'{k}.html'
        if not f.exists(): f.write_text(get(BASE + u))
        pages[k] = rows(f.read_text())
    radius = {r[2]: num(r[6]) for r in pages['phys'] if len(r) >= 7 and r[2].isdigit()}
    disc, cur, total = {}, None, {}
    disc[('Earth', 'moon')] = dict(name='Moon', prov='', year=None, who='', seen=False); total['Earth'] = 1
    for r in pages['disc']:
        m = re.match(r'Satellites of\s+(?:Dwarf Planet )?(\w+):\s*(\d+)', r[0])
        if m: cur = m.group(1); total[cur] = int(m.group(2))
        elif cur in CENTER and len(r) >= 5: disc[(cur, norm(r[1] or r[2]))] = dict(name=r[1] or re.sub(r'(\D)(\d+)$', r'\1 \2', r[2]), prov=r[2], year=int(r[3][:4]), who=r[4], seen=False)
    by_prov = {(p, norm(d['prov'])): d for (p, _), d in disc.items() if d['prov']}
    out = {p: {'radius_km': RADIUS[p], 'total': total[p], 'pole': [round(x, 6) for x in eq2ecl(unit(*POLE[p]))], 'moons': []} for p in CENTER}
    done = set()
    for r in pages['elem']:
        if len(r) < 19 or r[1] not in CENTER or r[3] in done: continue
        done.add(r[3]); p = r[1]; key = FIX.get(norm(r[2]), norm(r[2]))
        d = disc.get((p, key)) or by_prov.get((p, key)); assert d, r[:4]
        d['seen'] = True
        a, e, w, M, i, node, P = (num(x) for x in r[7:14])
        center = 9 if p == 'Pluto' and r[2] != 'Charon' else CENTER[p]; h = horizons(r[3], center, cache)
        frame = None if r[5] == 'ecliptic' else POLE[p] if r[5] == 'equatorial' else (num(r[16]), num(r[17]))
        far = p != 'Earth' and (r[5] == 'ecliptic' or i > 90)
        if h: Pv, Qv = basis(h['i'], h['node'], h['w']); el = [h['a'], h['e'], h['M'], h['P'] if far else P]
        if h and not far:
            E = angle_after(r[3], center, cache, 20, Pv, Qv); e1 = h['e']      # true angle -> mean anomaly
            E = 2 * math.atan2(math.sqrt(1 - e1) * math.sin(math.radians(E) / 2), math.sqrt(1 + e1) * math.cos(math.radians(E) / 2))
            M1 = math.degrees(E - e1 * math.sin(E)); want = h['M'] + 360 / P * 20
            el[3] = 360 * 20 / (want - h['M'] + (M1 - want + 180) % 360 - 180)
        if h and r[2] == 'Charon': el[0] *= 1 - CHARON_SHARE
        if not h:
            Pv, Qv = basis(i, node, w, frame); y, mo, dd = r[6].split('-')
            ep = 367 * int(y) - 7 * (int(y) + (int(mo) + 9) // 12) // 4 + 275 * int(mo) // 9 + float(dd) + 1721013.5
            el = [a, e, (M + 360 / P * (EPOCH - ep)) % 360, P]
        if p == 'Earth':                             # the Sun disturbs the Moon strongly: mean shape and period, with the phase and the direction of
            c, s = math.cos(math.radians(29)), math.sin(math.radians(29))      # perigee fitted to Horizons, December 2026 to June 2027 (0.9 degrees off on average)
            Pv, Qv = [x * c + y * s for x, y in zip(Pv, Qv)], [y * c - x * s for x, y in zip(Pv, Qv)]; el = [a, 0.0549, 84.0, 27.321661]
        W = cross(Pv, Qv)                            # orbit normal: its tilt to the ecliptic says which way the moon goes round
        tilt = math.degrees(math.acos(max(-1, min(1, W[2]))))
        m = {'n': d['name'], 'c': r[3], 'a': a, 'P': P, 'i': round(tilt, 1), 'y': d['year'], 'd': d['who'], 'g': 'regular' if not far else 'retro' if tilt > 90 else 'pro',
             'el': [round(el[0], 1), round(el[1], 5), round(el[2], 3), round(el[3], 6)], 'u': [round(x, 5) for x in Pv + Qv]}
        if radius.get(r[3]): m['r'] = radius[r[3]]
        if not h: m['approx'] = 1
        out[p]['moons'].append(m)
    for (p, _), d in disc.items():
        if not d['seen']: out[p].setdefault('no_orbit', []).append({'n': d['name'], 'y': d['year']})
    for p in out:
        out[p]['name'] = p; out[p]['kind'] = 'dwarf' if p == 'Pluto' else 'planet'
        out[p]['moons'].sort(key=lambda m: m['a'])
        assert len(out[p]['moons']) + len(out[p].get('no_orbit', [])) == out[p]['total'], p
    out['Pluto']['wobble'] = round(CHARON_SHARE / (1 - CHARON_SHARE), 5)      # Pluto sits at -wobble x Charon's position
    small(out, cache)
    out = {'epoch_jd': EPOCH, 'source': 'JPL Solar System Dynamics: satellite tables and Horizons', 'planets': {v.pop('id', p.lower()): v for p, v in out.items()},
           'no_orbit_bodies': ['Haumea (2 moons)', 'Makemake (1)', 'Gonggong (1)']}
    (ROOT / 'docs' / 'moons.json').write_text(json.dumps(out, ensure_ascii=False, separators=(',', ':')))
    for p, v in out['planets'].items():
        g = [m['g'] for m in v['moons']]
        print(p, v['total'], {k: g.count(k) for k in ('regular', 'pro', 'retro')}, 'table orbit only:', [m['n'] for m in v['moons'] if m.get('approx')], 'no orbit:', v.get('no_orbit'))

if __name__ == '__main__':
    main(sys.argv[1])
