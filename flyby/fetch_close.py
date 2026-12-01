"""Close approaches: the near-Earth objects that pass within 0.05 AU of Earth from three days ago to 60 days ahead (JPL's
close-approach service), each with its geocentric path from JPL Horizons over seven days either side of the closest
approach, hourly, plus the Moon over the whole span. Writes docs/close_approaches.json, which the 3D map loads at runtime,
so a daily refresh needs no site build (.github/workflows/close-approaches.yml).

Distances are in lunar distances (LD, 384,400 km), positions geocentric in the ecliptic J2000 frame. The speed change to
reach an object is a first estimate: leave a 300 km Earth orbit on the escape path whose speed far from Earth equals the
object's own (v_inf, from the close-approach service), timed so the ship meets it near the flyby and moves with it.
Run: python3 flyby/fetch_close.py   (standard library only)"""
import datetime, json, math, pathlib, time, urllib.parse, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / 'docs' / 'close_approaches.json'
CAD = 'https://ssd-api.jpl.nasa.gov/cad.api?'
HZN = 'https://ssd.jpl.nasa.gov/api/horizons.api?'
LD = 384400.0                      # km
MU, R_LEO = 398600.4418, 6378.137 + 300.0      # Earth GM (km^3/s^2) and the radius of a 300 km orbit (km)
DAYS_BEFORE, DAYS_AHEAD, HALF, MAX_AU = 3, 60, 7, 0.05

def get(url):
    for attempt in range(4):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'solmaps-fetch'}), timeout=120).read().decode()
        except Exception:
            time.sleep(5 * (attempt + 1))
    raise RuntimeError('no answer from ' + url.split('?')[0])

def vectors(command, start, stop, step):
    """geocentric x, y, z in km per step, from Horizons (CSV vector table)"""
    txt = get(HZN + urllib.parse.urlencode({
        'format': 'text', 'COMMAND': f"'{command}'", 'OBJ_DATA': 'NO', 'MAKE_EPHEM': 'YES', 'EPHEM_TYPE': 'VECTORS',
        'CENTER': "'500@399'", 'REF_PLANE': "'ECLIPTIC'", 'REF_SYSTEM': "'ICRF'", 'OUT_UNITS': "'KM-S'", 'VEC_TABLE': "'1'",
        'CSV_FORMAT': "'YES'", 'START_TIME': f"'{start}'", 'STOP_TIME': f"'{stop}'", 'STEP_SIZE': f"'{step}'"}))
    if '$$SOE' not in txt:
        raise RuntimeError(txt.strip().splitlines()[-1][:160] if txt.strip() else 'empty answer')
    rows = []
    for line in txt.split('$$SOE')[1].split('$$EOE')[0].strip().splitlines():
        p = [v.strip() for v in line.split(',')]
        rows.append([round(float(p[2]) / LD, 4), round(float(p[3]) / LD, 4), round(float(p[4]) / LD, 4)])
    return rows

def reach_dv(v_inf):
    """km/s from a 300 km Earth orbit onto an escape path with speed v_inf far from Earth"""
    return math.sqrt(v_inf ** 2 + 2 * MU / R_LEO) - math.sqrt(MU / R_LEO)

def size_m(h):
    """diameter range in metres for albedo 0.25 (bright) to 0.05 (dark), from the absolute magnitude H"""
    d = lambda p: 1329e3 / math.sqrt(p) * 10 ** (-h / 5)
    return [round(d(0.25)), round(d(0.05))]

def main():
    now = datetime.datetime.now(datetime.timezone.utc).replace(minute=0, second=0, microsecond=0)
    t0, t1 = now - datetime.timedelta(days=DAYS_BEFORE), now + datetime.timedelta(days=DAYS_AHEAD)
    cad = json.loads(get(CAD + urllib.parse.urlencode({'date-min': t0.strftime('%Y-%m-%d'), 'date-max': t1.strftime('%Y-%m-%d'),
                                                       'dist-max': str(MAX_AU), 'sort': 'date', 'fullname': 'true'})))
    f = {k: i for i, k in enumerate(cad['fields'])}
    fmt = '%Y-%m-%d %H:%M'
    objs, failed = [], []
    for r in cad.get('data', []):
        des = r[f['des']]; when = datetime.datetime.strptime(r[f['cd']], '%Y-%b-%d %H:%M').replace(tzinfo=datetime.timezone.utc)
        a, b = when - datetime.timedelta(days=HALF), when + datetime.timedelta(days=HALF)
        try:
            path = vectors(f'DES={des};', a.strftime(fmt), b.strftime(fmt), '1 h')
        except Exception as e:
            failed.append(f'{des}: {e}'); continue
        v_inf = float(r[f['v_inf']]); h = float(r[f['h']]) if r[f['h']] else None
        objs.append({'des': des, 'name': (r[f['fullname']] or des).strip(), 'closest': when.strftime(fmt),
                     'dist_ld': round(float(r[f['dist']]) * 149597870.7 / LD, 3), 'v_rel': round(float(r[f['v_rel']]), 2),
                     'v_inf': round(v_inf, 2), 'h': h, 'size_m': size_m(h) if h is not None else None,
                     'reach_dv': round(reach_dv(v_inf), 2), 'start': a.strftime(fmt), 'step_h': 1, 'path': path})
        time.sleep(0.5)
    moon = vectors('301', (t0 - datetime.timedelta(days=HALF)).strftime(fmt), (t1 + datetime.timedelta(days=HALF)).strftime(fmt), '3 h')
    out = {'fetched': now.strftime(fmt) + ' UTC', 'source': 'JPL CNEOS close-approach data and JPL Horizons',
           'frame': 'geocentric, ecliptic J2000; unit = lunar distance (384,400 km)', 'max_au': MAX_AU,
           'window': [t0.strftime(fmt), t1.strftime(fmt)], 'leo_km': 300,
           'moon': {'start': (t0 - datetime.timedelta(days=HALF)).strftime(fmt), 'step_h': 3, 'path': moon},
           'objects': objs, 'failed': failed}
    OUT.write_text(json.dumps(out, separators=(',', ':')))
    print(f'{len(objs)} objects, {len(failed)} failed, {OUT.stat().st_size / 1024:.0f} KB -> {OUT.relative_to(ROOT)}')
    for x in failed: print('  failed', x)

if __name__ == '__main__':
    main()
