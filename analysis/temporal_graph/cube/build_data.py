"""Data for the page "Cubing the circles", the cube of launch windows (Deep Space Strategy, December 2026).

The cube: up = the place a ship starts from, across = the place it flies to, along = the day it leaves.
One cell = the lowest speed change of a flight that leaves on that day (the launch-window heatmap).
On top of it: the best journey from every place on every day, for two travellers.

Places: all 40 of the engine (30 bodies with daily flights, nine moons, Earth-Moon L1), or the 14 of the first analysis.
Model as in utility_graph.py (plain case): flights without slingshots, hydrogen engine, fuel at the seven places of
stage 3 at one price, no waiting limit, cost = fuel + lambda * time. A ship stops only where it can refuel.

Written files, next to this one:
  data.js                  the places and the heatmap (loaded when the page opens)
  journeys/<traveller>_<j>.js  the stored best moves towards destination j (loaded when a visitor picks that destination)
  build_report.txt         sizes and checks

Checks: journeys are replayed from the stored moves; with "check" the journeys that the 14-place problem also holds
are compared with it (that problem was checked against utility_graph.Problem.solve).

Usage: python3.12 build_data.py <solmaps root> [40|14] [check]
"""
import base64, gzip, json, pathlib, re, shutil, sys, time
import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent)); sys.path.insert(0, str(HERE.parents[2])); sys.dont_write_bytecode = True
import utility_graph as ug
from engine.conventions import MOONS, NAMES, helio

INF = np.inf
TRAVELLERS = {'cargo': 0.5, 'crew': 10.0}                # value of one year, in kg of fuel per kg of ship and cargo
LABELS = {'earth': 'Earth', 'venus': 'Venus', 'mercury': 'Mercury', 'mars': 'Mars', 'ceres': 'Ceres', 'vesta': 'Vesta',
          'psyche': 'Psyche', '433': 'Eros', '101955': 'Bennu', '162173': 'Ryugu', 'jupiter': 'Jupiter', 'saturn': 'Saturn',
          'eml1': 'Earth\u2013Moon L1', 'moon': 'Moon'}
# layers of the 14-place version, from the Sun outwards; the Earth-Moon system stays together (layer_order gives the same)
ORDER = ['mercury', 'venus', 'earth', 'eml1', 'moon', '101955', '162173', '433', 'mars', 'vesta', 'ceres', 'psyche', 'jupiter', 'saturn']
PLANETS = ['mercury', 'venus', 'earth', 'mars', 'jupiter', 'saturn', 'uranus', 'neptune']
MAJOR = PLANETS + ['pluto', 'ceres', 'moon']             # named wherever there is no room for all names


def short(p):
    """the name without its catalogue number: '16 Psyche' -> 'Psyche', '341843 (2008 EV5)' -> '2008 EV5'"""
    if p in LABELS:
        return LABELS[p]
    n = NAMES[p]; m = re.match(r'^\d+ \((.+)\)$', n) or re.match(r'^\d+ (.+)$', n)
    return m.group(1) if m else n


def layer_order(base):
    """from the Sun outwards; a planet's moons (and Earth-Moon L1) stay with it, from the inside out"""
    out = []
    for b in sorted(base.SITES, key=lambda x: base.A_AU[x]):
        out.append(b)
        if b == 'earth' and 'eml1' in base.NODES:
            out.append('eml1')
        out += [m for m in sorted(MOONS, key=lambda x: MOONS[x]['a']) if MOONS[m]['planet'] == b and m in base.NODES]
    assert sorted(out) == sorted(base.NODES)
    return out


def policy(P, fuel, lam):
    """backward pass: C[j, k, a] and the best move (next place, departure day, option) for every state"""
    N, n, K, J, dest, stepy = P.N, P.n, P.K, P.J, P.dest, P.stepy
    F = np.array(sorted(fuel)); ja = np.arange(J); MI = np.arange(N)[None, :, None]
    Val = np.full((J, N, n + 1), INF); Val[ja, dest, :] = 0.0
    C = np.full((J, N, n), INF)
    NXT = np.full((J, N, n), 255, np.uint8); DEP = np.zeros((J, N, n), np.int64); OPT = np.zeros((J, N, n), np.int64)
    pick = lambda a, i: np.take_along_axis(a, i[..., None], -1)[..., 0]
    for b in range(n - 1, -1, -1):
        arr = np.minimum(b + P.BIN[:, :, b, :], n)
        tdir = np.broadcast_to(P.BINY[:, :, b, :], (J, N, N, K)).copy()
        tdir[ja, :, dest, :] = P.TOFY[:, dest, b, :].transpose(1, 0, 2)
        flat = ((P.FX[:, :, b, :] - 1.0)[None] + lam * tdir + Val[:, MI, arr]).reshape(J, N, N * K)
        i1 = flat.argmin(-1); best = pick(flat, i1)
        nxt = np.where(np.isfinite(best), i1 // K, 255); dep = np.full((J, N), b); opt = i1 % K
        if b < n - 1:
            alt = C[:, :, b + 1] + lam * stepy
            wait = alt < best
            best = np.where(wait, alt, best)
            nxt = np.where(wait, NXT[:, :, b + 1], nxt); dep = np.where(wait, DEP[:, :, b + 1], dep); opt = np.where(wait, OPT[:, :, b + 1], opt)
        C[:, :, b] = best; NXT[:, :, b] = nxt; DEP[:, :, b] = dep; OPT[:, :, b] = opt
        Val[:, F, b] = best[:, F]; Val[ja, dest, b] = 0.0
    return C, NXT, DEP, OPT


def legs(P, NXT, DEP, OPT):
    """per state: arrival grid day of the next flight, its flight time in days and its speed change"""
    J, N, n = NXT.shape
    k = np.broadcast_to(np.arange(N)[None, :, None], NXT.shape)
    ok = NXT != 255; m = np.where(ok, NXT, 0).astype(np.int64)
    ARR = np.where(ok, DEP + P.BIN[k, m, DEP, OPT], 0)
    TOF = np.where(ok, P.TOFY[k, m, DEP, OPT] * 365.25, 0.0)
    fx = P.FX[k, m, DEP, OPT]
    DV = np.where(ok, ug.VE * np.log(np.where(ok, fx, 1.0)), 0.0)
    return ARR, TOF, DV


def replay(P, lam, dest_node, k, a, NXT, DEP, ARR, TOF, DV, j):
    """follow the stored moves from (k, a) to the destination, as the page does; returns cost, years, stops"""
    fuel = 0.0; stops = []; t0 = a
    for _ in range(40):
        m = int(NXT[j, k, a])
        if m == 255:
            return INF, 0.0, stops
        fuel += float(np.exp(DV[j, k, a] / ug.VE) - 1.0)
        if m == dest_node:
            years = (int(DEP[j, k, a]) - t0) * P.stepy + float(TOF[j, k, a]) / 365.25
            return fuel + lam * years, years, stops
        stops.append(m); k, a = m, int(ARR[j, k, a])
        if a >= P.n:
            return INF, 0.0, stops
    return INF, 0.0, stops


def main(root, which='40', check=False):
    t0 = time.time(); base = None
    if which == '40':
        import places40 as base
    P, base, jd0, n_start = ug.load_problem(root, None, base)
    ix = base.NODES.index; N, n, J = P.N, P.n, P.J
    fuel = [ix(p) for p in base.STAGES[3]]
    rep = [f'places {N}, routes {J * (J - 1)}, days {n} (every {base.STEP} days from JD {jd0}), start dates {n_start}']

    # ---- heatmap: lowest speed change of a flight leaving on each day, in steps of 0.1 km/s (255 = no flight)
    fx = P.FX.min(-1)                                                    # (k, m, u)
    dv = np.where(np.isfinite(fx), ug.VE * np.log(np.where(np.isfinite(fx), fx, 1.0)), INF)
    heat = np.where(np.isfinite(dv), np.clip(np.round(dv / 0.1), 0, 254), 255).astype(np.uint8)
    off = ~np.eye(N, dtype=bool)
    rep.append(f'heatmap {heat.shape}, share of route-days with a flight {np.isfinite(dv)[off].mean():.3f}, of these above 25.4 km/s {(dv[off][np.isfinite(dv[off])] > 25.4).mean():.3f}')

    pack = lambda b: base64.b64encode(gzip.compress(b, 9)).decode()
    parts = HERE / 'journeys'                                            # not data/: the repository ignores folders of that name
    if parts.exists():
        shutil.rmtree(parts)
    parts.mkdir()
    costs = {}; sizes = {}
    for name, lam in TRAVELLERS.items():
        C, NXT, DEP, OPT = policy(P, fuel, lam); costs[name] = C
        ARR, TOF, DV = legs(P, NXT, DEP, OPT)
        rng = np.random.default_rng(5); worst = 0.0; checked = 0
        for _ in range(6000):                                            # replay journeys from the stored moves
            j = int(rng.integers(J)); k = int(rng.integers(N)); a = int(rng.integers(n_start))
            if k == P.dest[j] or not np.isfinite(C[j, k, a]):
                continue
            c, years, stops = replay(P, lam, int(P.dest[j]), k, a, NXT, DEP, ARR, TOF, DV, j)
            worst = max(worst, abs(c - C[j, k, a])); checked += 1
        assert worst < 1e-6 and ARR.max() < 65535 and DEP.max() < 65535
        tofq = np.clip(np.round(TOF), 0, 65535).astype('<u2'); dvq = np.clip(np.round(DV * 100), 0, 65535).astype('<u2')
        total = 0; big = 0
        for j in range(J):                                               # one file per destination: next u8, then departure, arrival, flight days, speed change as u16
            blob = NXT[j].tobytes() + DEP[j].astype('<u2').tobytes() + ARR[j].astype('<u2').tobytes() + tofq[j].tobytes() + dvq[j].tobytes()
            js = f'window.CUBE_PART("{name}",{j},"{pack(blob)}");\n'
            (parts / f'{name}_{j}.js').write_text(js); total += len(js); big = max(big, len(js))
        sizes[name] = total
        rep.append(f'{name} (a year = {lam}): replay of {checked} journeys from the stored moves, largest difference {worst:.2e}; '
                   f'{J} files, {total / 1e6:.2f} MB in all, largest {big / 1e3:.0f} kB')
        e, c = ix('earth'), base.ENDS.index('ceres')
        cost, years, stops = replay(P, lam, int(P.dest[c]), e, 0, NXT, DEP, ARR, TOF, DV, c)
        rep.append(f'example Earth to Ceres, ready on day 0, {name}: cost {cost:.2f}, {years:.2f} years, stops {[base.NODES[s] for s in stops]}')

    if check and which == '40':                                          # the journeys both problems hold must cost the same
        P14, b14, _, _ = ug.load_problem(root, None)
        f14 = [b14.NODES.index(p) for p in b14.STAGES[3]]
        for name, lam in TRAVELLERS.items():
            C14 = policy(P14, f14, lam)[0]
            jj = np.array([base.ENDS.index(p) for p in b14.ENDS]); kk = np.array([ix(p) for p in b14.NODES])
            sub = costs[name][jj][:, kk]; both = np.isfinite(C14) & np.isfinite(sub)
            assert (np.isfinite(C14) == np.isfinite(sub)).all()
            rep.append(f'{name}: {int(both.sum())} journeys also held by the 14-place problem, largest difference in cost {float(np.abs(C14[both] - sub[both]).max()):.2e}')

    order = layer_order(base)
    meta = {'nodes': base.NODES, 'labels': [short(p) for p in base.NODES], 'order': [ix(p) for p in order], 'ends': [ix(p) for p in base.ENDS], 'fuel': fuel,
            'major': [p in MAJOR for p in base.NODES], 'parent': [ix(helio(p)) if helio(p) != p else -1 for p in base.NODES],
            'jd0': jd0, 'step_days': base.STEP, 'days': n, 'start_days': n_start, 've': ug.VE,
            'travellers': TRAVELLERS, 'heat_step_kms': 0.1, 'parts': 'journeys/',
            'layout': {'heat': ['from', 'to', 'day'], 'part': ['place', 'day'],
                       'part_arrays': ['next u8', 'departure day u16', 'arrival day u16', 'flight days u16', 'speed change in 0.01 km/s u16']}}
    js = 'window.CUBE_DATA = ' + json.dumps({'meta': meta, 'heat': pack(heat.tobytes())}, separators=(',', ':')) + ';\n'
    (HERE / 'data.js').write_text(js)
    rep.append(f'data.js {len(js) / 1e6:.2f} MB (places and heatmap); opening the page loads it and two journey files, about {(len(js) + sum(sizes.values()) / J) / 1e6:.2f} MB')
    rep.append('layers from the bottom: ' + ', '.join(short(p) for p in order))
    rep.append(f'=== Summary === built in {time.time() - t0:.0f} s')
    (HERE / 'build_report.txt').write_text('\n'.join(rep) + '\n')
    print('\n'.join(rep))


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else '40', len(sys.argv) > 3)
