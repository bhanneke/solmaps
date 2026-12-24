"""Does the cube repeat itself? A test of how much of it can be read off instead of computed (24 December 2026).

Idea: the cost of a flight from A to B depends on where A and B stand on their orbits, not on the date as such.
So a row of the cube (one route, 2026 to 2100) is a walk over a surface with two angles: the place of A on its
orbit and the place of B on its orbit. If the walk comes back near places it has visited, the cube already
holds the answer for that day.

Test: take the first half of the calendar (2026 to 2063) as known. Predict each cell of the second half
(2063 to 2100) from the known cells whose two angles are nearest, without solving any flight equation.
Compare with the computed value. Routes: the six planets Mercury to Saturn (their orbital periods are
standard values; sidereal, in days).

Also in bits: how much one cell tells that is new (0.1 km/s steps), on its own and once the first half is known.

Usage: python3.12 phase_test.py <cache40.npz from promo/prep.py> <out.txt>
"""
import sys
import numpy as np

PERIOD = {'mercury': 87.9691, 'venus': 224.701, 'earth': 365.256, 'mars': 686.980, 'jupiter': 4332.59, 'saturn': 10759.2}
INNER = ['mercury', 'venus', 'earth', 'mars']
K, STEP_KMS = 4, 0.1


def bits(q):
    """Shannon entropy of a list of whole numbers, in bits per entry"""
    _, c = np.unique(q, return_counts=True); p = c / c.sum()
    return float(-(p * np.log2(p)).sum())


def predict(th_known, y_known, th_new):
    """value at each new point: weighted mean of the K known cells nearest in the two angles (angles wrap around)"""
    d = np.abs(th_new[:, None, :] - th_known[None, :, :]); d = np.minimum(d, 1 - d)
    dist = np.sqrt((d ** 2).sum(-1))
    idx = np.argpartition(dist, K, axis=1)[:, :K]
    dd = np.take_along_axis(dist, idx, 1); w = 1 / (dd + 1e-4)
    return (y_known[idx] * w).sum(1) / w.sum(1), dd.min(1)


def main(cache, out):
    d = np.load(cache); dv = d['dv'].astype(float); nodes = [str(x) for x in d['nodes']]; step = int(d['step'])
    n = dv.shape[2]; t = np.arange(n) * step; half = n // 2
    rows = []
    for a in PERIOD:
        for b in PERIOD:
            if a == b:
                continue
            y = dv[nodes.index(a), nodes.index(b)]
            th = np.stack([(t / PERIOD[a]) % 1, (t / PERIOD[b]) % 1], -1)
            res = {}
            for label, first in (('37 years known', 0), ('18 years known', half // 2)):
                ok = np.isfinite(y[first:half])
                pred, near = predict(th[first:half][ok], y[first:half][ok], th[half:])
                good = np.isfinite(y[half:])
                res[label] = np.abs(pred - y[half:])[good]
                if first == 0:
                    resid = (pred - y[half:])[good]; nearest = near
            spread = np.abs(y[half:][np.isfinite(y[half:])] - np.nanmedian(y[:half]))            # error of the best single guess for the whole row
            alone = bits(np.round(y[half:][np.isfinite(y[half:])] / STEP_KMS))
            given = bits(np.round(resid / STEP_KMS))
            group = 'inner planets' if a in INNER and b in INNER else 'with Jupiter or Saturn'
            rows.append(dict(route=f'{a} to {b}', group=group, med=float(np.median(res['37 years known'])), p90=float(np.percentile(res['37 years known'], 90)),
                             med18=float(np.median(res['18 years known'])), guess=float(np.median(spread)), alone=alone, given=given,
                             within=float((res['37 years known'] <= 0.3).mean()), near=float(np.median(nearest)),
                             turns=(n * step / PERIOD[a], n * step / PERIOD[b])))
    lines = [f'cells per route {n} (every {step} days); known: the first {half}; predicted: the last {n - half}; {K} nearest known cells; no flight equation solved',
             '', f"{'route':20s} {'median error':>12s} {'9 of 10 within':>15s} {'18 y known':>11s} {'one guess per row':>18s} {'within 0.3':>11s} {'bits alone':>11s} {'bits given':>11s}  turns of the two bodies in 74 years"]
    for r in rows:
        lines.append(f"{r['route']:20s} {r['med']:12.2f} {r['p90']:15.2f} {r['med18']:11.2f} {r['guess']:18.2f} {100 * r['within']:10.0f}% {r['alone']:11.2f} {r['given']:11.2f}  {r['turns'][0]:.1f} and {r['turns'][1]:.1f}")
    lines.append('')
    for g in ('inner planets', 'with Jupiter or Saturn'):
        s = [r for r in rows if r['group'] == g]; m = lambda k: float(np.mean([r[k] for r in s]))
        lines.append(f"{g} ({len(s)} routes): median error {m('med'):.2f} km/s (with 18 years known {m('med18'):.2f}); one guess per row {m('guess'):.2f} km/s; "
                     f"cells within 0.3 km/s {100 * m('within'):.0f}%; bits per cell alone {m('alone'):.2f}, once the first half is known {m('given'):.2f}")
    open(out, 'w').write('\n'.join(lines) + '\n')
    print('=== Summary ===\n' + '\n'.join(lines[-2:]))


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
