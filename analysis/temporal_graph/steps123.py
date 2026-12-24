"""Temporal graph analysis, steps 1 and 2 of the brief (Deep Space Strategy, 17 December 2026).

Which refuelling places do journeys between the 12 sites (plus Earth-Moon L1) depend on?

Graph: nodes = the 12 sites, Earth-Moon L1 and the Moon (the Moon only as a stop). Edges = the daily options of
data/daily_final on every tenth departure day, each leg capped at the search limit of 2.5 Hohmann times for its pair
(the daily data holds flights of up to 100 years). Planet-side burns as in engine/conventions (impulsive, propulsive).
Journeys are time-respecting: a leg leaves on a grid day at or after the ship's arrival; at the start and at every stop
the ship may wait up to W days.

Step 1: cost = total delta-v, stops allowed anywhere (up to 4 legs). Share of journeys whose cheapest version stops.
Step 2: measure A = the largest leg, with refuelling at stops; stops only at places that supply fuel in the stage.
  Every sequence of up to 3 stops from the 7 fuel places is costed per start date, so detour cost (best journey
  without v), betweenness (share of near-cheapest journeys that stop at v) and the stages all come from one table.

Usage: python3.12 steps123.py <solmaps root with data/daily_final> <out.json> [wait_days ...]
"""
import itertools, json, math, sys, pathlib
import numpy as np

HERE = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(HERE)); sys.dont_write_bytecode = True
from engine.conventions import planet_side_arr, local_transfer, helio, NAMES

STEP = 10                                        # days between departure dates
SITES = ['earth', 'venus', 'mercury', 'mars', 'ceres', 'vesta', 'psyche', '433', '101955', '162173', 'jupiter', 'saturn']
ENDS = SITES + ['eml1']                           # origins and destinations
NODES = ENDS + ['moon']                           # the Moon only as a stop
STAGES = {1: ['earth'], 2: ['earth', 'eml1', 'moon'], 3: ['earth', 'eml1', 'moon', 'mars', 'ceres', '101955', '162173']}
FUEL = STAGES[3]
A_AU = {'earth': 1.0, 'venus': 0.7233, 'mercury': 0.3871, 'mars': 1.5237, 'ceres': 2.767, 'vesta': 2.362, 'psyche': 2.924,
        '433': 1.458, '101955': 1.126, '162173': 1.190, 'jupiter': 5.203, 'saturn': 9.537}
TOL = 0.1                                        # km/s: near-ties for betweenness, and "changes" for detour cost

def jd_of(y, m, d):
    a = (14 - m) // 12; yy = y + 4800 - a; mm = m + 12 * a - 3
    return d + (153 * mm + 2) // 5 + 365 * yy + yy // 4 - yy // 100 + yy // 400 - 32045 - 0.5

def cap_days(a, b, a_au=None):
    """search limit: 2.5 Hohmann times between the two bodies' heliocentric orbits"""
    t = A_AU if a_au is None else a_au
    x, y = t[helio(a)], t[helio(b)]
    return 2.5 * 0.5 * ((x + y) / 2) ** 1.5 * 365.25

def load(root, drop_at_limit=False, sites=None, nodes=None, a_au=None):
    """sites, nodes, a_au: another list of places (places40.py); by default the 14 of the analysis"""
    sites = SITES if sites is None else sites; nodes = NODES if nodes is None else nodes
    folder = pathlib.Path(root) / 'data' / 'daily_final'
    edges = {}
    jd0 = None
    for o in sites:
        z = np.load(folder / f'{o}.npz')
        jd0 = float(z['jd0']); tgt = list(z['targets'])
        tof_all, vinf_all = z['tof'], z['vinf']
        for t in sites:
            if t == o:
                continue
            j = tgt.index(t)
            tof = tof_all[j, ::STEP].astype(np.float64)
            vin = vinf_all[j, ::STEP].astype(np.float64)
            lim = cap_days(o, t, a_au)
            bad = np.isnan(tof) | (tof > lim * (0.95 if drop_at_limit else 1.0) + 1e-6)
            for a in [x for x in nodes if helio(x) == o]:
                for b in [x for x in nodes if helio(x) == t]:
                    c = planet_side_arr(a, vin[..., 0])[0] + planet_side_arr(b, vin[..., 1])[0]
                    c = np.where(bad | np.isnan(c), np.inf, c)
                    edges[(a, b)] = (c, np.where(bad, 0, tof), (tof >= 0.99 * lim) & ~bad)
    n = next(iter(edges.values()))[0].shape[0]
    for a in nodes:
        for b in nodes:
            if a != b and helio(a) == helio(b):
                lt = local_transfer(a, b)
                if lt is not None:
                    edges[(a, b)] = (np.full((n, 1), lt[0] + lt[1]), np.full((n, 1), lt[2]), np.zeros((n, 1), bool))
    return edges, jd0, n

def window_min(x, w):
    """min over x[t .. t+w] (inf beyond the end)"""
    p = np.concatenate([x, np.full(w, np.inf)])
    return np.lib.stride_tricks.sliding_window_view(p, w + 1).min(-1)

def leg(edge, h, w, op):
    """value at the leg's start node for every ready date: wait up to w steps, fly one option, then h at the arrival date"""
    c, tof, _ = edge
    n = c.shape[0]
    arr = np.arange(n)[:, None] + np.ceil(tof / STEP).astype(np.int64)
    hv = np.where(arr < n, h[np.minimum(arr, n - 1)], h[-1] if np.isfinite(h[-1]) and h[-1] == 0 else np.inf)
    m = (np.maximum(c, hv) if op == 'max' else c + hv).min(1)
    return window_min(m, w)

def step1(edges, n, w, n_start):
    """total delta-v: cheapest direct vs cheapest with up to 3 stops anywhere (dynamic programme over legs)"""
    res = {'journeys': 0, 'stop_better': 0, 'stop_better_tol': 0, 'saving_when_better': []}
    for j in ENDS:
        f = {v: (np.zeros(n) if v == j else np.full(n, np.inf)) for v in NODES}
        direct = {i: leg(edges[(i, j)], f[j], w, 'sum') for i in ENDS if i != j and (i, j) in edges}
        for _ in range(3):                         # up to 4 legs
            g = {}
            for a in NODES:
                if a == j:
                    g[a] = f[a]; continue
                best = np.full(n, np.inf)
                for b in NODES:
                    if b != a and (a, b) in edges and np.isfinite(f[b]).any():
                        best = np.minimum(best, leg(edges[(a, b)], f[b], w, 'sum'))
                g[a] = best
            f = g
        for i, d in direct.items():
            x, y = d[:n_start], f[i][:n_start]
            res['journeys'] += x.size
            res['stop_better'] += int((y < x - 1e-6).sum()); res['stop_better_tol'] += int((y < x - TOL).sum())
            res['saving_when_better'] += (x - y)[y < x - 1e-6].tolist()
    s = np.array(res.pop('saving_when_better'))
    res['median_saving_when_better'] = float(np.median(s)) if s.size else 0.0
    return res

def sequences(i, j):
    others = [p for p in FUEL if p not in (i, j)]
    return [()] + [s for k in (1, 2, 3) for s in itertools.permutations(others, k)]

def step2(edges, n, w, n_start):
    """measure A per (origin, destination, start date) for every stop sequence"""
    table = {}
    for j in ENDS:
        memo = {}
        def suffix(path):                          # value at path[0] for the path ending at j
            if path in memo:
                return memo[path]
            if len(path) == 1:
                v = np.zeros(n)
            else:
                e = edges.get((path[0], path[1]))
                v = np.full(n, np.inf) if e is None else leg(e, suffix(path[1:]), w, 'max')
            memo[path] = v
            return v
        for i in ENDS:
            if i == j:
                continue
            seqs = sequences(i, j)
            table[(i, j)] = (seqs, np.stack([suffix((i,) + s + (j,))[:n_start] for s in seqs]).astype(np.float32))
    return table

def is_sub(a, b):
    """a is b with some stops removed (order kept)"""
    it = iter(b)
    return len(a) < len(b) and all(x in it for x in a)

def measures(table, stage):
    allowed = set(STAGES[stage])
    out = {}
    per = {v: {'abs': [], 'rel': [], 'none': 0} for v in allowed}
    btw = {v: 0.0 for v in allowed}; nj = {v: 0 for v in allowed}
    best_all, stop_share = [], []
    for (i, j), (seqs, C) in table.items():
        keep = [k for k, s in enumerate(seqs) if set(s) <= allowed]
        S = [seqs[k] for k in keep]; X = C[keep]
        best = X.min(0); best_all.append(best)
        stop_share.append((X[0] > best + 1e-6))
        # betweenness: near-cheapest sequences without a near-cheapest proper subsequence, equal shares
        near = X <= best[None] + TOL                                  # [seq, t]
        minimal = near.copy()
        pos = {sq: k for k, sq in enumerate(S)}
        for a, sa in enumerate(S):
            subs = [pos[c] for r in range(len(sa)) for c in itertools.combinations(sa, r) if c in pos]
            if subs:
                minimal[a] &= ~near[subs].any(0)
        cnt = minimal.sum(0).clip(min=1)
        for v in allowed:
            if v in (i, j):
                continue
            has = np.array([v in s for s in S])
            btw[v] += float((minimal[has].sum(0) / cnt).sum()); nj[v] += best.size
            wo = X[~has].min(0)
            fin = np.isfinite(best) & np.isfinite(wo)
            per[v]['none'] += int((np.isfinite(best) & ~np.isfinite(wo)).sum())
            per[v]['abs'].append((wo - best)[fin]); per[v]['rel'].append(((wo - best) / best)[fin])
    for v in allowed:
        if not nj[v]:
            continue
        a = np.concatenate(per[v]['abs']); r = np.concatenate(per[v]['rel'])
        out[v] = {'betweenness': btw[v] / nj[v], 'detour_mean_kms': float(a.mean()), 'detour_mean_pct': float(100 * r.mean()),
                  'detour_median_pct': float(100 * np.median(r)), 'detour_p90_pct': float(100 * np.percentile(r, 90)),
                  'share_changed': float((a > TOL).mean()), 'no_alternative': per[v]['none'],
                  'detour_median_pct_changed': float(100 * np.median(r[a > TOL])) if (a > TOL).any() else 0.0}
    b = np.concatenate(best_all)
    return {'mean_cost_kms': float(b[np.isfinite(b)].mean()), 'unreachable': int((~np.isfinite(b)).sum()),
            'share_with_stop': float(np.concatenate(stop_share).mean()), 'places': out}

def marginal(table, order_from=('earth',)):
    """Proposition 3: mean cost as fuel places are added one at a time (greedy best next place)"""
    def mean(allowed):
        tot = cnt = 0
        for (i, j), (seqs, C) in table.items():
            keep = [k for k, s in enumerate(seqs) if set(s) <= allowed]
            b = C[keep].min(0); f = np.isfinite(b); tot += b[f].sum(); cnt += f.sum()
        return float(tot / cnt)
    def direct():
        tot = cnt = 0
        for (seqs, C) in table.values():
            b = C[0]; f = np.isfinite(b); tot += b[f].sum(); cnt += f.sum()
        return float(tot / cnt)
    path = [('direct only', direct())]
    cur = set(order_from); path.append(('earth', mean(cur)))
    rest = [p for p in FUEL if p not in cur]
    while rest:
        v = min(rest, key=lambda p: mean(cur | {p}))
        cur |= {v}; rest.remove(v); path.append((v, mean(cur)))
    return path

def paper_check(table):
    """the paper's illustration: Earth refuels, one stop at L1 at most; mean of the largest leg"""
    tot0 = tot1 = cnt = 0
    for (i, j), (seqs, C) in table.items():
        if 'eml1' in (i, j):
            continue
        keep = [k for k, s in enumerate(seqs) if len(s) <= 1 and set(s) <= {'eml1'}]
        b = C[keep].min(0); d = C[0]; f = np.isfinite(b) & np.isfinite(d)
        tot0 += d[f].sum(); tot1 += b[f].sum(); cnt += f.sum()
    return {'direct': float(tot0 / cnt), 'one_stop_at_L1': float(tot1 / cnt)}

def main(root, out, waits):
    res = {'meta': {'grid_days': STEP, 'tolerance_kms': TOL, 'stages': STAGES, 'nodes': NODES, 'ends': ENDS,
                    'cap': '2.5 Hohmann times per pair', 'max_stops': 3}}
    for drop in (False, True):
        edges, jd0, n = load(root, drop)
        res['meta']['jd0'] = jd0
        last = jd_of(2077, 12, 31); n_start = int((last - jd0) // STEP) + 1
        res['meta']['start_dates'] = [jd0, jd0 + (n_start - 1) * STEP, n_start]
        res['meta']['share_options_at_limit'] = float(np.mean([e[2][np.isfinite(e[0])].mean() for k, e in edges.items() if helio(k[0]) != helio(k[1])]))
        for w in (waits if not drop else waits[:1]):
            key = f'W{w}' + ('_no_limit_flights' if drop else '')
            print(key, flush=True)
            r = {'step1': step1(edges, n, w // STEP, n_start)}
            print(' step1', r['step1'], flush=True)
            table = step2(edges, n, w // STEP, n_start)
            r['stages'] = {s: measures(table, s) for s in STAGES}
            r['marginal'] = marginal(table)
            r['paper_check'] = paper_check(table)
            res[key] = r
            json.dump(res, open(out, 'w'), indent=1)
            print(' done', {s: round(r['stages'][s]['mean_cost_kms'], 2) for s in STAGES}, r['paper_check'], flush=True)

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2], [int(x) for x in sys.argv[3:]] or [120, 1100])
