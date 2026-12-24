"""Data for the promo film of the launch window cube: the window heatmap and the stored best moves, as one file.

  python3.12 prep.py <solmaps root> <out.npz>            the 14 places of the analysis (as on the page)
  python3.12 prep.py <solmaps root> <out.npz> 40         all 40 places of the engine: 30 bodies, nine moons, Earth-Moon L1
  python3.12 prep.py <solmaps root> <out.npz> 40 check   also solves the 14-place problem and compares every journey both hold

Same model in both: flights without slingshots, fuel at the seven places of stage 3, a ship stops only where it refuels.
"""
import pathlib, re, sys, time
import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent)); sys.path.insert(0, str(HERE.parent.parent)); sys.path.insert(0, str(HERE.parents[3])); sys.dont_write_bytecode = True
import utility_graph as ug
import build_data as bd
from engine.conventions import MOONS, NAMES, helio

PLANETS = ['mercury', 'venus', 'earth', 'mars', 'jupiter', 'saturn', 'uranus', 'neptune']
MAJOR = PLANETS + ['pluto', 'ceres', 'moon']                 # named wherever there is no room for all names
# Jupiter Trojans travel 60 degrees ahead of Jupiter (L4: Eurybates, Polymele, Leucus, Orus) or behind it (L5: Patroclus)
TROJAN = {'3548': 1, '15094': 1, '11351': 1, '21900': 1, '617': -1}


def short(p):
    """the name without its catalogue number: '16 Psyche' -> 'Psyche', '341843 (2008 EV5)' -> '2008 EV5'"""
    if p in bd.LABELS:
        return bd.LABELS[p]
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


def main(root, out, which='14', check=False):
    t0 = time.time(); base = None
    if which == '40':
        import places40 as base
    P, base, jd0, n_start = ug.load_problem(root, None, base)
    ix = base.NODES.index
    fuel = [ix(p) for p in base.STAGES[3]]
    fx = P.FX.min(-1)
    dv = np.where(np.isfinite(fx), ug.VE * np.log(np.where(np.isfinite(fx), fx, 1.0)), np.nan).astype(np.float32)
    kind = ['l1' if p == 'eml1' else 'moon' if p in MOONS else 'planet' if p in PLANETS else 'dwarf' if p in ('pluto', 'ceres') else 'small' for p in base.NODES]
    save = {'dv': dv, 'order': np.array([ix(p) for p in layer_order(base)]), 'ends': np.array([ix(p) for p in base.ENDS]), 'fuel': np.array(fuel),
            'labels': np.array([short(p) for p in base.NODES]), 'nodes': np.array(base.NODES), 'jd0': jd0, 'step': base.STEP, 'starts': n_start, 've': ug.VE,
            'a_au': np.array([base.A_AU[helio(p)] for p in base.NODES]), 'parent': np.array([ix(helio(p)) if helio(p) != p else -1 for p in base.NODES]),
            'kind': np.array(kind), 'major': np.array([p in MAJOR for p in base.NODES]), 'trojan': np.array([TROJAN.get(p, 0) for p in base.NODES])}
    costs = {}
    for name, lam in bd.TRAVELLERS.items():
        C, NXT, DEP, OPT = bd.policy(P, fuel, lam)
        ARR, TOF, DV = bd.legs(P, NXT, DEP, OPT)
        costs[name] = C
        save.update({f'{name}_next': NXT, f'{name}_dep': DEP.astype(np.uint16), f'{name}_arr': ARR.astype(np.uint16),
                     f'{name}_tof': TOF.astype(np.float32), f'{name}_dv': DV.astype(np.float32)})
    np.savez_compressed(out, **save)
    lines = [f'wrote {out}: {P.N} places, {int((~np.eye(P.N, dtype=bool)).sum())} routes, heatmap {dv.shape}, moves for {list(bd.TRAVELLERS)}, {time.time() - t0:.0f} s',
             'layers from the bottom: ' + ', '.join(short(p) for p in layer_order(base))]
    e, c = ix('earth'), base.ENDS.index('ceres')
    for name, lam in bd.TRAVELLERS.items():
        ARR = save[f'{name}_arr'].astype(np.int64); cost, years, stops = bd.replay(P, lam, int(P.dest[c]), e, 0, save[f'{name}_next'], save[f'{name}_dep'].astype(np.int64),
                                                                                 ARR, save[f'{name}_tof'].astype(np.float64), save[f'{name}_dv'].astype(np.float64), c)
        lines.append(f'Earth to Ceres, ready on day 0, {name}: cost {cost:.2f}, {years:.2f} years, stops {[base.NODES[s] for s in stops]}')
    if check:                                                            # the journeys both problems hold must cost the same to the last digit
        P14, b14, _, _ = ug.load_problem(root, None)
        f14 = [b14.NODES.index(p) for p in b14.STAGES[3]]
        for name, lam in bd.TRAVELLERS.items():
            C14 = bd.policy(P14, f14, lam)[0]
            jj = np.array([base.ENDS.index(p) for p in b14.ENDS]); kk = np.array([ix(p) for p in b14.NODES])
            sub = costs[name][jj][:, kk]
            both = np.isfinite(C14) & np.isfinite(sub)
            assert (np.isfinite(C14) == np.isfinite(sub)).all()
            lines.append(f'{name}: {int(both.sum())} journeys held by both problems, largest difference in cost {float(np.abs(C14[both] - sub[both]).max()):.2e}')
    pathlib.Path(str(out) + '.txt').write_text('\n'.join(lines) + '\n')
    print('\n'.join(['=== Summary ==='] + lines))


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else '14', len(sys.argv) > 4)
