"""Moon base test (Deep Space Strategy, 22 December 2026): does the Earth-Moon L1 hub pay only with lunar fuel?

Same star map graph and cost as utility_graph.py (fuel + lambda * time, no waiting limit, no slingshots).
Fuel is sold in low Earth orbit, at Earth-Moon L1 and in low Moon orbit. Prices, in units of the price of
one kilogram of fuel in low Earth orbit:
  low Earth orbit            1
  L1, low Moon orbit         the cheaper of two sources:
     from Earth              e^(dv / VE) with dv from low Earth orbit (one-way tanker, same engine, no tank mass)
     from the lunar surface  p * e^(lift / VE), p = price of fuel on the lunar surface (the parameter),
                             lift = 2.60 km/s to L1 (solmaps technical page) and 2.60 - 0.68 km/s to low Moon orbit
A ship that starts at a place without fuel sales carries fuel priced at 1 (as in the plain case).
The cost of building and running a base is not in the model.

Scenarios: fuel in low Earth orbit only; depots supplied from Earth; a Moon base for several p;
equal prices (must reproduce the plain run, stage 2).

Usage:
  python3.12 moon_base.py run    <solmaps root> <work dir> <processes>
  python3.12 moon_base.py report <solmaps root> <work dir> <plain work dir> <out.json>
"""
import json, pathlib, sys, time
import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.dont_write_bytecode = True
import utility_graph as ug

P_SURFACE = [0.25, 0.5, 0.75, 1.0, 1.3, 2.0]
LIFT_L1 = 2.60


def scenarios(P, base):
    ix = base.NODES.index; N = P.N
    dv = lambda a, b: float(np.log(P.FX[ix(a), ix(b), 0, 0]) * ug.VE)
    f = lambda d: float(np.exp(d / ug.VE))
    lift_llo = LIFT_L1 - dv('moon', 'eml1')
    from_earth = {'eml1': f(dv('earth', 'eml1')), 'moon': f(dv('earth', 'moon'))}
    per_p = {'eml1': f(LIFT_L1), 'moon': f(lift_llo)}
    three = [ix('earth'), ix('eml1'), ix('moon')]
    def table(l1, llo):
        pr = np.ones(N); pr[ix('eml1')] = l1; pr[ix('moon')] = llo
        return pr
    sc = {'earth_only': ([ix('earth')], np.ones(N)), 'equal_prices': (three, np.ones(N)),
          'earth_supplied': (three, table(from_earth['eml1'], from_earth['moon']))}
    for p in P_SURFACE:
        sc[f'moon_{p}'] = (three, table(min(from_earth['eml1'], p * per_p['eml1']), min(from_earth['moon'], p * per_p['moon'])))
    info = {'dv_leo_to_l1': dv('earth', 'eml1'), 'dv_leo_to_low_moon_orbit': dv('earth', 'moon'), 'dv_low_moon_orbit_to_l1': dv('moon', 'eml1'),
            'lift_surface_to_l1': LIFT_L1, 'lift_surface_to_low_moon_orbit': lift_llo,
            'price_from_earth': from_earth, 'kg_at_surface_per_kg_delivered': per_p,
            'surface_price_where_sources_tie': {k: from_earth[k] / per_p[k] for k in per_p},
            'prices': {name: {'eml1': float(pr[ix('eml1')]), 'moon': float(pr[ix('moon')])} for name, (_, pr) in sc.items()}}
    return sc, info


_P = None
def _init(root):
    global _P
    _P = ug.load_problem(root, None)

def _task(job):
    name, lam, work = job
    P, base, jd0, n_start = _P
    fuel, pr = scenarios(P, base)[0][name]
    t0 = time.time()
    for room in (192, 384, 768):
        try:
            C, T, M = P.solve(fuel, [], lam, track=True, prices=pr, mask='purchases', lmax=room); break
        except RuntimeError:
            if room == 768:
                raise
    E = len(base.ENDS)
    np.savez_compressed(pathlib.Path(work) / f'{name}_lam{lam}.npz', C=C[:, :E, :n_start], T=T[:, :E, :n_start], M=M[:, :E, :n_start])
    return f'{name} lam={lam} {time.time() - t0:.0f}s kept={P.peak}'


def run(root, work, procs):
    import multiprocessing as mp
    import steps123 as base
    work = pathlib.Path(work); work.mkdir(parents=True, exist_ok=True)
    names = ['earth_only', 'equal_prices', 'earth_supplied'] + [f'moon_{p}' for p in P_SURFACE]
    jobs = [(name, lam, str(work)) for name in names for lam in ug.LAMBDAS if not (work / f'{name}_lam{lam}.npz').exists()]
    t0 = time.time(); log = open(work / 'run.log', 'a')
    with mp.get_context('spawn').Pool(procs, initializer=_init, initargs=(root,)) as pool:
        for k, msg in enumerate(pool.imap_unordered(_task, jobs), 1):
            log.write(f'{k}/{len(jobs)} {msg} t={time.time() - t0:.0f}s\n'); log.flush()
    print(f'=== Summary === {len(jobs)} runs in {time.time() - t0:.0f} s')


def report(root, work, plain, out):
    P, base, jd0, n_start = ug.load_problem(root, None)
    sc, info = scenarios(P, base)
    work = pathlib.Path(work); plain = pathlib.Path(plain)
    ix = base.NODES.index; E = len(base.ENDS)
    load = lambda name, lam: np.load(work / f'{name}_lam{lam}.npz')
    pair = np.broadcast_to((np.arange(E)[None, :] != np.arange(E)[:, None])[:, :, None], (E, E, n_start))
    dests = [j for j in range(E) if base.ENDS[j] not in ('earth', 'eml1')]            # the 11 other sites
    res = {'meta': {'exhaust_speed_kms': ug.VE, 'lambdas_per_year': ug.LAMBDAS, 'wait_days': 'no limit', 'slingshots': False,
                    'price_unit': 'one kg of fuel in low Earth orbit', 'surface_prices': P_SURFACE, **info,
                    'restriction': 'at most one stop without buying fuel between two purchases',
                    'not_in_the_model': 'cost of building and running a base; tank mass; return of tankers'},
           'regression': {}, 'results': {}}
    L = ['prices at L1 / low Moon orbit: ' + '; '.join(f"{k}: {v['eml1']:.2f} / {v['moon']:.2f}" for k, v in info['prices'].items()),
         f"surface price where lunar and Earth fuel tie: L1 {info['surface_price_where_sources_tie']['eml1']:.3f}, low Moon orbit {info['surface_price_where_sources_tie']['moon']:.3f}"]
    for lam in ug.LAMBDAS:                                                             # the priced solver against the plain run
        d = []
        for mine, theirs in (('equal_prices', 's2'), ('earth_only', 's1')):
            a = load(mine, lam)['C']; b = np.load(plain / f'{theirs}_lam{lam}.npz')['C']
            f = np.isfinite(a) & np.isfinite(b)
            assert (np.isfinite(a) == np.isfinite(b)).all()
            d.append(float(np.abs(a - np.where(f, b, 0))[f].max()))
        res['regression'][str(lam)] = max(d)
    L.append(f"regression against the plain run (largest difference): {max(res['regression'].values()):.2e}")
    for lam in ug.LAMBDAS:
        C0 = load('earth_only', lam)['C']
        rl = {}
        L.append(f'--- a year is worth {lam}')
        L.append('scenario | from Earth to the 11 sites: cost, saving %, buy at L1 %, buy in Moon orbit %, years | all 156 pairs: cost, saving %')
        for name in sc:
            if name == 'equal_prices':
                continue
            z = load(name, lam); C, T, M = z['C'], z['T'], z['M']
            e = ix('earth')
            ce = C[dests, e, :]; c0e = C0[dests, e, :]; me = M[dests, e, :]
            fin = np.isfinite(C) & pair
            r = {'earth_cost': float(ce.mean()), 'earth_saving_pct': float(100 * (1 - ce.mean() / c0e.mean())),
                 'earth_buy_l1_pct': float(100 * ((me >> ix('eml1')) & 1).mean()), 'earth_buy_moon_pct': float(100 * ((me >> ix('moon')) & 1).mean()),
                 'earth_years': float(T[dests, e, :].mean()),
                 'earth_saving_by_destination_pct': {base.ENDS[j]: float(100 * (1 - C[j, e].mean() / C0[j, e].mean())) for j in dests},
                 'all_cost': float(C[fin].mean()), 'all_saving_pct': float(100 * (1 - C[fin].mean() / C0[fin].mean())),
                 'all_buy_l1_pct': float(100 * ((M[fin] >> ix('eml1')) & 1).mean()), 'all_buy_moon_pct': float(100 * ((M[fin] >> ix('moon')) & 1).mean())}
            rl[name] = r
            L.append(f"  {name:15} | {r['earth_cost']:.2f} {r['earth_saving_pct']:5.1f} {r['earth_buy_l1_pct']:4.0f} {r['earth_buy_moon_pct']:4.0f} {r['earth_years']:.2f} | "
                     f"{r['all_cost']:.2f} {r['all_saving_pct']:5.1f} (buy at L1 {r['all_buy_l1_pct']:.0f}%, Moon orbit {r['all_buy_moon_pct']:.0f}%)")
        res['results'][str(lam)] = rl
    json.dump(res, open(out, 'w'), indent=1)
    pathlib.Path(out).with_suffix('.txt').write_text('\n'.join(L) + '\n')
    print(f'=== Summary === wrote {out} and the text table ({len(L)} lines)')


if __name__ == '__main__':
    if sys.argv[1] == 'run':
        run(sys.argv[2], sys.argv[3], int(sys.argv[4]))
    else:
        report(*sys.argv[2:6])
