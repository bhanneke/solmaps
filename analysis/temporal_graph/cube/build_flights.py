"""Data for the cuts through the cube ("Cubing the circles"): the cheapest flight of every route in every year.

For each pair of places and each calendar year: the departure day (step of the cube's calendar), the flight time in
days and the speed change in 0.01 km/s. The page draws these flights when a visitor cuts the cube at a year.
Same flights as the heatmap (build_data.py); a route that costs the same on every day gets the middle of the year.

Written file: flights.js, next to data.js. Check: every value is compared with the heatmap in data.js.
Usage: python3.12 build_flights.py <solmaps root> [folder with data.js]
"""
import base64, gzip, json, pathlib, sys, time
import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent)); sys.path.insert(0, str(HERE.parents[2])); sys.dont_write_bytecode = True
import places40 as base

NONE = 65535


def main(root, folder):
    t0 = time.time(); folder = pathlib.Path(folder)
    text = (folder / 'data.js').read_text(); data = json.loads(text[text.index('{'):text.rindex('}') + 1]); meta = data['meta']
    N, n = len(base.NODES), meta['days']; assert meta['nodes'] == list(base.NODES)
    heat = np.frombuffer(gzip.decompress(base64.b64decode(data['heat'])), np.uint8).reshape(N, N, n)
    edges, jd0, n2 = base.load(root); assert (jd0, n2) == (meta['jd0'], n)
    years = (np.datetime64('1970-01-01') + (jd0 + np.arange(n) * base.STEP - 2440587.5).astype('timedelta64[D]')).astype('datetime64[Y]').astype(int) + 1970
    first, count = int(years[0]), int(years[-1] - years[0] + 1)
    DAY = np.full((N, N, count), NONE, '<u2'); TOF = np.zeros((N, N, count), '<u2'); DV = np.full((N, N, count), NONE, '<u2')
    differ = compared = 0
    for (a, b), (c, tof, _) in edges.items():
        i, j = base.NODES.index(a), base.NODES.index(b); k = c.argmin(1); best = c[np.arange(n), k]; t = np.broadcast_to(tof, c.shape)[np.arange(n), k]
        always = np.isfinite(best).all() and np.ptp(best) == 0
        q = np.where(np.isfinite(best), np.clip(np.round(np.where(np.isfinite(best), best, 0) / 0.1), 0, 254), 255)
        differ += int((np.abs(q - heat[i, j].astype(float)) > 1).sum()); compared += n          # one step of rounding is allowed
        for y in range(count):
            d = np.flatnonzero(years == first + y); x = best[d]
            if not np.isfinite(x).any():
                continue
            u = d[len(d) // 2] if always else d[int(np.argmin(x))]
            DAY[i, j, y], TOF[i, j, y], DV[i, j, y] = u, min(round(t[u]), NONE), min(round(best[u] * 100), NONE - 1)
    blob = DAY.tobytes() + TOF.tobytes() + DV.tobytes()
    js = 'window.CUBE_FLIGHTS=' + json.dumps({'first': first, 'years': count, 'none': NONE, 'data': base64.b64encode(gzip.compress(blob, 9)).decode()}, separators=(',', ':')) + ';\n'
    (HERE / 'flights.js').write_text(js)
    have = DV != NONE; land = DAY.astype(int) + TOF / base.STEP
    print(f'routes {len(edges)}, years {first} to {first + count - 1}, flights {int(have.sum())}, longest {TOF[have].max() / 365.25:.1f} years, landing after 2100 {int((land[have] > n).sum())}')
    print(f'compared with the heatmap: {compared} cells, {differ} differ by more than one step of 0.1 km/s')
    ix = base.NODES.index
    for a, b, y in (('earth', 'mars', 2033), ('earth', 'mars', 2028), ('mars', 'earth', 2035), ('earth', 'moon', 2030), ('earth', 'neptune', 2050)):
        i, j = ix(a), ix(b); u = DAY[i, j, y - first]
        print(f"{a} to {b} {y}: leaves {np.datetime64('1970-01-01') + np.timedelta64(int(jd0 + u * base.STEP - 2440587.5), 'D')}, {TOF[i, j, y - first]} days, {DV[i, j, y - first] / 100:.2f} km/s")
    print(f'=== Summary === flights.js {len(js) / 1e6:.2f} MB, {time.time() - t0:.0f} s')
    assert differ == 0


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else HERE)
