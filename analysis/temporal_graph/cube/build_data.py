"""Data for the page "Cubing the circles", the cube of launch windows (Deep Space Strategy, 23 December 2026).

The cube: up = the place a ship starts from, across = the place it flies to, along = the day it leaves.
One cell = the lowest speed change of a flight that leaves on that day (the launch-window heatmap).
On top of it: the best journey from every place on every day, for two travellers.

Same data and cost as utility_graph.py (plain case): 14 places, flights without slingshots, hydrogen engine,
fuel at the seven places of stage 3 at one price, no waiting limit, cost = fuel + lambda * time.
For this view a ship stops only where it can refuel; the pass below is the plain additive one.
It is checked against utility_graph.Problem.solve and by replaying journeys from the stored moves.

Usage: python3.12 build_data.py <solmaps root>      writes data.js and build_report.txt next to this file
"""
import base64, gzip, json, pathlib, sys, time
import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent)); sys.dont_write_bytecode = True
import utility_graph as ug

INF = np.inf
TRAVELLERS = {'cargo': 0.5, 'crew': 10.0}                # value of one year, in kg of fuel per kg of ship and cargo
LABELS = {'earth': 'Earth', 'venus': 'Venus', 'mercury': 'Mercury', 'mars': 'Mars', 'ceres': 'Ceres', 'vesta': 'Vesta',
          'psyche': 'Psyche', '433': 'Eros', '101955': 'Bennu', '162173': 'Ryugu', 'jupiter': 'Jupiter', 'saturn': 'Saturn',
          'eml1': 'Earth\u2013Moon L1', 'moon': 'Moon'}
WHERE = {'earth': 'low orbit', 'moon': 'low orbit', 'mars': 'low orbit', 'venus': 'low orbit', 'mercury': 'low orbit',
         'jupiter': 'low orbit', 'saturn': 'low orbit', 'ceres': 'low orbit'}
# layers from the Sun outwards; the Earth-Moon system stays together
ORDER = ['mercury', 'venus', 'earth', 'eml1', 'moon', '101955', '162173', '433', 'mars', 'vesta', 'ceres', 'psyche', 'jupiter', 'saturn']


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


def main(root):
    t0 = time.time()
    P, base, jd0, n_start = ug.load_problem(root, None)
    ix = base.NODES.index; N, n, J = P.N, P.n, P.J
    fuel = [ix(p) for p in base.STAGES[3]]
    rep = [f'places {N}, days {n} (every {base.STEP} days from JD {jd0}), start dates {n_start}']

    # ---- heatmap: lowest speed change of a flight leaving on each day, in steps of 0.1 km/s (255 = no flight)
    fx = P.FX.min(-1)                                                    # (k, m, u)
    dv = np.where(np.isfinite(fx), ug.VE * np.log(np.where(np.isfinite(fx), fx, 1.0)), INF)
    heat = np.where(np.isfinite(dv), np.clip(np.round(dv / 0.1), 0, 254), 255).astype(np.uint8)
    rep.append(f'heatmap {heat.shape}, share of cells with a flight {np.isfinite(dv).mean():.3f}, cells above 25.4 km/s {(dv[np.isfinite(dv)] > 25.4).mean():.3f}')

    blobs = {'heat': heat.tobytes()}
    for name, lam in TRAVELLERS.items():
        C, NXT, DEP, OPT = policy(P, fuel, lam)
        ref = P.solve(fuel, [], lam, nonfuel_stops=False)                # the tested solver, same model
        f = np.isfinite(ref)
        assert (np.isfinite(C) == f).all()
        d_same = float(np.abs(C[f] - ref[f]).max())
        full = P.solve(fuel, [], lam, lmax=384)                          # with stops without refuelling
        E = len(base.ENDS)                                               # compare on what the page offers: journeys between the ends, start dates to 2077
        Cs, Fs = C[:, :E, :n_start], full[:, :E, :n_start]
        g = np.isfinite(Fs) & np.isfinite(Cs) & (np.arange(E)[None, :, None] != np.arange(J)[:, None, None])
        rel = (Cs[g] - Fs[g]) / Fs[g]
        ARR, TOF, DV = legs(P, NXT, DEP, OPT)
        rng = np.random.default_rng(5); worst = 0.0; checked = 0
        for _ in range(4000):                                            # replay journeys from the stored moves
            j = int(rng.integers(J)); k = int(rng.integers(N)); a = int(rng.integers(n_start))
            if k == P.dest[j] or not np.isfinite(C[j, k, a]):
                continue
            c, years, stops = replay(P, lam, int(P.dest[j]), k, a, NXT, DEP, ARR, TOF, DV, j)
            worst = max(worst, abs(c - C[j, k, a])); checked += 1
        rep.append(f'{name} (a year = {lam}): pass vs tested solver, largest difference {d_same:.2e}; replay of {checked} journeys, largest difference {worst:.2e}; '
                   f'against the model with stops without refuelling: mean {100 * rel.mean():.3f}% higher, worst {100 * rel.max():.2f}%, share above 0.1% {100 * (rel > 1e-3).mean():.2f}%')
        assert d_same < 1e-9 and worst < 1e-6
        assert ARR.max() < 65535 and DEP.max() < 65535
        tofq = np.clip(np.round(TOF), 0, 65535).astype('<u2'); dvq = np.clip(np.round(DV * 100), 0, 65535).astype('<u2')
        blobs[name] = NXT.tobytes() + DEP.astype('<u2').tobytes() + ARR.astype('<u2').tobytes() + tofq.tobytes() + dvq.tobytes()

    meta = {'nodes': base.NODES, 'labels': [LABELS[p] for p in base.NODES], 'where': [WHERE.get(p, '') for p in base.NODES],
            'order': [ix(p) for p in ORDER], 'ends': [ix(p) for p in base.ENDS], 'fuel': fuel,
            'jd0': jd0, 'step_days': base.STEP, 'days': n, 'start_days': n_start, 've': ug.VE,
            'travellers': TRAVELLERS, 'heat_step_kms': 0.1,
            'layout': {'heat': ['from', 'to', 'day'], 'policy': ['destination', 'place', 'day'],
                       'policy_arrays': ['next u8', 'departure day u16', 'arrival day u16', 'flight days u16', 'speed change in 0.01 km/s u16']}}
    out = {'meta': meta}
    for k, b in blobs.items():
        z = gzip.compress(b, 9)
        out[k] = base64.b64encode(z).decode()
        rep.append(f'{k}: {len(b) / 1e6:.2f} MB raw, {len(z) / 1e6:.2f} MB packed')
    js = 'window.CUBE_DATA = ' + json.dumps(out, separators=(',', ':')) + ';\n'
    (HERE / 'data.js').write_text(js)
    rep.append(f'data.js {len(js) / 1e6:.2f} MB')
    # an example for the report and for checking the page by hand
    j = base.ENDS.index('ceres'); k = ix('earth')
    for name, lam in TRAVELLERS.items():
        C, NXT, DEP, OPT = policy(P, fuel, lam); ARR, TOF, DV = legs(P, NXT, DEP, OPT)
        c, years, stops = replay(P, lam, int(P.dest[j]), k, 0, NXT, DEP, ARR, TOF, DV, j)
        rep.append(f'example Earth to Ceres, ready on day 0, {name}: cost {c:.2f}, {years:.2f} years, stops {[base.NODES[s] for s in stops]}')
    rep.append(f'=== Summary === built in {time.time() - t0:.0f} s')
    (HERE / 'build_report.txt').write_text('\n'.join(rep) + '\n')
    print('\n'.join(rep[-6:]))


if __name__ == '__main__':
    main(sys.argv[1])
