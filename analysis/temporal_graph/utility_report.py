"""Summary of the utility graph runs (utility_graph.py run): one JSON file and one short text table.

Three questions of the first calculation:
  1. Does the map change?  Essential links (no journey with stops beats the direct flight) per start date.
  2. Do travellers differ?  The same per value of time lambda; link sets and stop sets compared.
  3. Position or fuel?  Dependence on each fuel place = cost without the place - cost with it, split into
     position (the place removed vs kept as a stop without fuel) and fuel (stop without fuel vs depot).
"""
import json, pathlib, sys
import numpy as np

TOL = 1e-9


def main(root, work, out, wait=None):
    import utility_graph as ug
    P, base, jd0, n_start = ug.load_problem(root, wait)
    LAMS = ug.lambdas(wait)
    work = pathlib.Path(work); E = len(base.ENDS); N = len(base.NODES); ix = base.NODES.index
    load = lambda name, lam: np.load(work / f'{name}_lam{lam}.npz')
    pair = (np.arange(E)[None, :] != np.arange(E)[:, None])[:, :, None]            # [destination, origin, date]
    pair = np.broadcast_to(pair, (E, E, n_start))
    res = {'meta': {'exhaust_speed_kms': ug.VE, 'wait_days': 'no limit' if wait is None else wait, 'lambdas_per_year': LAMS,
                    'fuel_price': 'equal at every place and on every day', 'slingshots': False, 'grid_days': base.STEP,
                    'start_dates': [jd0, jd0 + (n_start - 1) * base.STEP, n_start], 'nodes': base.NODES, 'ends': base.ENDS,
                    'stages': base.STAGES, 'restriction': 'at most one stop without refuelling between two refuellings',
                    'pairs': E * (E - 1), 'cost_unit': 'fuel cost per kg of ship and cargo; lambda = cost of one year'},
           'checks': {}, 'stages': {}}
    checks = {'best_above_direct': 0, 'stop_only_below_depot': 0, 'removed_below_stop_only': 0,
              'more_depots_higher_cost': 0, 'more_depots_new_link': 0}
    keep = {}
    for s, places in base.STAGES.items():
        qbits = sum(1 << k for k in range(N) if base.NODES[k] not in places)
        rs = {}
        for lam in LAMS:
            z = load(f's{s}', lam); C, T, M = z['C'], z['T'], z['M']
            D1 = P.direct(lam, n_start)[:, :E]
            fin = np.isfinite(C) & pair
            checks['best_above_direct'] += int((C > D1 + TOL * (1 + np.abs(D1)))[np.isfinite(D1) & pair].sum())
            ess = fin & np.isfinite(D1) & (D1 - np.where(fin, C, 0) <= TOL * (1 + np.where(fin, C, 0)))
            keep[(s, lam)] = (C, ess, M, fin)
            per_date = ess.sum((0, 1)); flips = (ess[:, :, 1:] != ess[:, :, :-1]).sum((0, 1))
            share = ess.mean(2)[pair[:, :, 0]]                                      # per pair: share of dates with a link
            dfin = fin & np.isfinite(D1)
            r = {'mean_direct_only': float(D1[dfin].mean()), 'no_direct_flight': int((fin & ~np.isfinite(D1)).sum()),
                 'mean_cost_where_direct_exists': float(C[dfin].mean()),
                 'mean_cost': float(C[fin].mean()), 'mean_fuel': float((C - lam * T)[fin].mean()),
                 'mean_years': float(T[fin].mean()), 'unreachable': int((pair & ~np.isfinite(C)).sum()),
                 'share_with_stop': float((M[fin] != 0).mean()),
                 'share_returning_to_origin': float((((M >> np.arange(E)[None, :, None]) & 1) != 0)[fin].mean()),
                 'share_with_stop_without_refuelling': float(((M[fin] & qbits) != 0).mean()),
                 'links_per_date': {'mean': float(per_date.mean()), 'min': int(per_date.min()), 'max': int(per_date.max())},
                 'link_share_of_pair_dates': float(ess[pair].mean()),
                 'dates_with_a_change': int((flips > 0).sum()), 'share_dates_with_a_change': float((flips > 0).mean()),
                 'changes_per_date': float(flips.mean()), 'changes_total': int(flips.sum()),
                 'pairs_always_linked': int((share == 1).sum()), 'pairs_never_linked': int((share == 0).sum()),
                 'pairs_switching': int(((share > 0) & (share < 1)).sum()),
                 'link_share_by_pair': {f'{base.ENDS[i]}>{base.ENDS[j]}': round(float(ess[j, i].mean()), 4)
                                        for j in range(E) for i in range(E) if i != j},
                 'places': {}}
            for k in range(N):
                name = base.NODES[k]
                sel = fin.copy()
                if k < E:
                    sel[k, :, :] = False; sel[:, k, :] = False
                use = float(((M[sel] >> k) & 1).mean())
                pl = {'use': use, 'sells_fuel': name in places}
                if name in places:
                    Cm = load(f's{s}_minus_{name}', lam)['C']; Cs = load(f's{s}_stop_{name}', lam)['C']
                    c = C[sel]; cm = Cm[sel]; cs = Cs[sel]
                    checks['stop_only_below_depot'] += int((cs < c - TOL * (1 + c)).sum())
                    alt = np.isfinite(cm)
                    checks['removed_below_stop_only'] += int((cm[alt] < cs[alt] - TOL * (1 + cs[alt])).sum())
                    dep = (cm - c)[alt]; rel = dep / c[alt]
                    pos = (cm - cs)[alt]; fu = (cs - c)[alt]
                    changed = dep > 1e-6 * (1 + c[alt])
                    pl.update({'journeys': int(sel.sum()), 'no_alternative': int((~alt).sum()),
                               'share_changed': float(changed.mean()),
                               'dependence_mean_pct': float(100 * rel.mean()), 'dependence_median_pct': float(100 * np.median(rel)),
                               'dependence_p90_pct': float(100 * np.percentile(rel, 90)),
                               'position_mean_pct': float(100 * (pos / c[alt]).mean()),
                               'fuel_mean_pct': float(100 * (fu / c[alt]).mean()),
                               'position_share_of_dependence': float(pos.sum() / dep.sum()) if dep.sum() > 0 else None})
                rs[lam] = r; r['places'][name] = pl
        res['stages'][s] = {str(lam): rs[lam] for lam in LAMS}
        # travellers compared
        cmp = {}
        for a in LAMS:
            for b in LAMS:
                if a < b:
                    Ca, ea, Ma, fa = keep[(s, a)]; Cb, eb, Mb, fb = keep[(s, b)]
                    both = fa & fb
                    cmp[f'{a} vs {b}'] = {'share_links_differ': float((ea != eb)[pair].mean()),
                                          'share_stop_sets_differ': float((Ma != Mb)[both].mean()),
                                          'links_only_low': int((ea & ~eb).sum()), 'links_only_high': int((eb & ~ea).sum())}
        res['stages'][s]['travellers'] = cmp
    for lam in LAMS:                                                          # note, Prop. 3 on the data
        for lo, hi in ((1, 2), (2, 3)):
            Cl, el, _, fl = keep[(lo, lam)]; Ch, eh, _, fh = keep[(hi, lam)]
            checks['more_depots_higher_cost'] += int((Ch[fl] > Cl[fl] + TOL * (1 + Cl[fl])).sum())
            checks['more_depots_new_link'] += int((eh & ~el).sum())
    res['checks'] = checks
    # worked examples: stage 3, first start date
    names = lambda m: [base.NODES[k] for k in range(N) if (int(m) >> k) & 1]
    ex = []
    for o, d in (('earth', 'mars'), ('earth', 'ceres'), ('mars', 'vesta'), ('earth', 'jupiter'), ('venus', 'mars')):
        for lam in LAMS:
            z = load('s3', lam); j, i = ix(d), ix(o)
            c, t, m = float(z['C'][j, i, 0]), float(z['T'][j, i, 0]), int(z['M'][j, i, 0])
            ex.append({'from': o, 'to': d, 'lambda': lam, 'cost': c, 'fuel': c - lam * t, 'years': t, 'stops': names(m),
                       'direct_cost': float(P.direct(lam, 1)[j, i, 0])})
    res['examples_stage3_first_date'] = ex
    json.dump(res, open(out, 'w'), indent=1)

    L = [f"checks (all should be 0): {checks}"]
    for s in base.STAGES:
        L.append(f"--- stage {s}: fuel at {', '.join(base.STAGES[s])}")
        L.append('direct flights only, mean cost by lambda: ' + ', '.join(f"{lam}: {res['stages'][s][str(lam)]['mean_direct_only']:.2f} (no direct flight: {res['stages'][s][str(lam)]['no_direct_flight']})" for lam in LAMS))
        L.append("lambda | cost fuel years | stop% nofuelstop% | links/date mean[min-max] of 156 | dates with change % | always/never/switching pairs")
        for lam in LAMS:
            r = res['stages'][s][str(lam)]; ld = r['links_per_date']
            L.append(f"{lam:5} | {r['mean_cost']:.2f} {r['mean_fuel']:.2f} {r['mean_years']:.2f} | {100 * r['share_with_stop']:.0f} {100 * r['share_with_stop_without_refuelling']:.0f} | "
                     f"{ld['mean']:.1f} [{ld['min']}-{ld['max']}] | {100 * r['share_dates_with_a_change']:.0f} ({r['changes_per_date']:.2f}/date) | "
                     f"{r['pairs_always_linked']}/{r['pairs_never_linked']}/{r['pairs_switching']} | unreachable {r['unreachable']} | back at origin {100 * r['share_returning_to_origin']:.1f}%")
        for k, v in res['stages'][s]['travellers'].items():
            L.append(f"  travellers {k}: links differ {100 * v['share_links_differ']:.1f}% of pair-dates, stop sets differ {100 * v['share_stop_sets_differ']:.1f}%")
        L.append("place | lambda: use% | dependence mean/median/p90 % | position % + fuel % | position share | no alternative")
        for name in base.NODES:
            for lam in LAMS:
                pl = res['stages'][s][str(lam)]['places'][name]
                if pl['sells_fuel']:
                    L.append(f"  {name:7} {lam:5}: {100 * pl['use']:.0f} | {pl['dependence_mean_pct']:.1f}/{pl['dependence_median_pct']:.1f}/{pl['dependence_p90_pct']:.1f} | "
                             f"{pl['position_mean_pct']:.1f} + {pl['fuel_mean_pct']:.1f} | {pl['position_share_of_dependence']} | {pl['no_alternative']}")
                elif pl['use'] > 0.005:
                    L.append(f"  {name:7} {lam:5}: {100 * pl['use']:.1f} (stop without fuel)")
    L.append('--- examples, stage 3, first start date')
    for e in ex:
        L.append(f"  {e['from']}>{e['to']} lam {e['lambda']}: cost {e['cost']:.2f} = fuel {e['fuel']:.2f} + time {e['years']:.2f} y; stops {e['stops'] or 'none'}; direct {e['direct_cost']:.2f}")
    pathlib.Path(out).with_suffix('.txt').write_text('\n'.join(L) + '\n')
    print(f'=== Summary === wrote {out} and the text table ({len(L)} lines)')


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2], sys.argv[3], None if sys.argv[4] == 'inf' else int(sys.argv[4]))
