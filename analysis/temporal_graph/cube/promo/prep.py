"""Data for the promo film of the launch window cube: the window heatmap and the stored best moves, as one file.

Same numbers as the page (cube/build_data.py). Usage: python3.12 prep.py <solmaps root> <out.npz>
"""
import pathlib, sys
import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent)); sys.path.insert(0, str(HERE.parent.parent)); sys.dont_write_bytecode = True
import utility_graph as ug
import build_data as bd


def main(root, out):
    P, base, jd0, n_start = ug.load_problem(root, None)
    ix = base.NODES.index
    fuel = [ix(p) for p in base.STAGES[3]]
    fx = P.FX.min(-1)
    dv = np.where(np.isfinite(fx), ug.VE * np.log(np.where(np.isfinite(fx), fx, 1.0)), np.nan).astype(np.float32)
    save = {'dv': dv, 'order': np.array([ix(p) for p in bd.ORDER]), 'ends': np.array([ix(p) for p in base.ENDS]), 'fuel': np.array(fuel),
            'labels': np.array([bd.LABELS[p] for p in base.NODES]), 'nodes': np.array(base.NODES), 'jd0': jd0, 'step': base.STEP, 'starts': n_start, 've': ug.VE}
    for name, lam in bd.TRAVELLERS.items():
        C, NXT, DEP, OPT = bd.policy(P, fuel, lam)
        ARR, TOF, DV = bd.legs(P, NXT, DEP, OPT)
        save.update({f'{name}_next': NXT, f'{name}_dep': DEP.astype(np.uint16), f'{name}_arr': ARR.astype(np.uint16),
                     f'{name}_tof': TOF.astype(np.float32), f'{name}_dv': DV.astype(np.float32)})
    np.savez_compressed(out, **save)
    print(f'=== Summary === wrote {out}: heatmap {dv.shape}, moves for {list(bd.TRAVELLERS)}')


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
