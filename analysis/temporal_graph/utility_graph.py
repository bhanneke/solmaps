"""Utility graph, first calculation in the plain case (Deep Space Strategy, 22 December 2026).

Follows the working note "From the star map graph to the utility graph" (utility-graph-formalization.tex).

Star map graph: the 12 sites, Earth-Moon L1 and the Moon (the Moon only as a stop); flight options from
data/daily_final on every tenth departure day, without slingshots, each flight capped at the search limit of
2.5 Hohmann times (same loader as steps123.py).

Cost of a journey = fuel + lambda * time.
  fuel: rocket equation per stretch between two refuellings, per kilogram of ship and cargo, exhaust speed VE,
        the same fuel price 1 at every place and on every day (plain case). Every ship starts fuelled at its origin.
  time: years from the day the ship is ready to its arrival, waiting included. lambda = value of one year.

Waiting: a ship may wait at its origin and at every stop, either without a limit (the plain case: waiting
already costs lambda) or up to a number of days. A limit lets ships fly loops only to gain waiting time
(first run, 120 days: results_utility_graph_wait120.json), so the plain case has none.

Plain case, equal prices: refuelling at a fuel place never costs more than passing it (note, Prop. 9), so a ship
refuels at every fuel place where it stops. Stops at other places are stops without refuelling.
Restriction of this run: between two refuellings a ship makes at most one stop without refuelling.
The number of stops per journey has no limit.

Method: backward recursion from each destination (note, Prop. 8), one pass from the last day to the first.
A stretch through a stop without refuelling does not add up over its two flights; the pass keeps, for every
such stop and day, the continuations (mass ratio X, later cost A) that can be cheapest for some arriving ship,
and prices the first flight against them: cost = e^(d1/VE) * X - 1 + A. This is exact.

Usage (wait = days or "inf"):
  python3.12 utility_graph.py selftest
  python3.12 utility_graph.py bench  <solmaps root> <wait>
  python3.12 utility_graph.py run    <solmaps root> <work dir> <processes> <wait>
  python3.12 utility_graph.py report <solmaps root> <work dir> <out.json> <wait>
"""
import pathlib, sys, time
import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.dont_write_bytecode = True

VE = 4.4                              # km/s, hydrogen/oxygen
LAMBDAS = [0.1, 0.5, 2.0, 10.0]       # value of one year, in units of fuel cost per kilogram of ship and cargo
LAMBDAS_WAIT_LIMIT = [0.0, 0.5, 2.0, 10.0]   # the first run, with a waiting limit
L_MAX = 96                            # room for the continuations kept per stop and day (checked)
INF = np.inf


class Problem:
    """Flight options on a day grid. DV[k, m, u, o] km/s (inf = no flight), TOF in days, dest = node indices.
    wait_bins = None: no limit on waiting."""

    def __init__(self, DV, TOF, dest, step_days, wait_bins, ve=VE):
        self.N, _, self.n, self.K = DV.shape
        self.W = None if wait_bins is None else int(wait_bins)
        self.dest = np.asarray(dest, dtype=np.int64); self.J = len(self.dest)
        self.stepy = step_days / 365.25
        ok = np.isfinite(DV)
        self.FX = np.where(ok, np.exp(np.where(ok, DV, 0.0) / ve), INF)        # mass ratio of one flight
        self.BIN = np.where(ok, np.ceil(TOF / step_days), 0).astype(np.int64)  # grid days until the next departure
        self.BINY = self.BIN * self.stepy
        self.TOFY = np.where(ok, TOF, 0.0) / 365.25
        if self.W is not None:
            self._lines()

    def _lines(self):
        """limited waiting: for every place q and day b all continuations (wait w, next place m, option o), sorted by mass ratio"""
        N, n, K, W = self.N, self.n, self.K, self.W
        C = (W + 1) * N * K
        wv = np.broadcast_to(np.arange(W + 1)[:, None, None], (W + 1, N, K)).reshape(C)
        mv = np.broadcast_to(np.arange(N)[None, :, None], (W + 1, N, K)).reshape(C)
        day = np.arange(n)[:, None]
        tmp = []
        for q in range(N):
            def win(a, fill):
                p = np.concatenate([a, np.full((N, W, K), fill, a.dtype)], 1)       # (m, n + W, o)
                return np.stack([p[:, w:w + n] for w in range(W + 1)], 0).transpose(2, 0, 1, 3).reshape(n, C)
            X = win(self.FX[q], INF); B = win(self.BIN[q], 0); T = win(self.TOFY[q], 0.0)
            order = np.argsort(X, axis=1, kind='stable')
            take = lambda a: np.take_along_axis(a, order, 1)
            tmp.append((take(X), take(np.broadcast_to(mv, (n, C))).astype(np.int8),
                        take(np.minimum(day + wv[None] + B, n)).astype(np.int32),
                        take((wv[None] + B) * self.stepy), take(wv[None] * self.stepy + T)))
        cc = max(int(np.isfinite(t[0]).sum(1).max()) for t in tmp)
        self.LX = np.stack([t[0][:, :cc] for t in tmp]); self.LM = np.stack([t[1][:, :cc] for t in tmp])
        self.LAR = np.stack([t[2][:, :cc] for t in tmp])
        self.LTA = np.stack([t[3][:, :cc] for t in tmp]); self.LTB = np.stack([t[4][:, :cc] for t in tmp])

    def direct(self, lam, n_start):
        """c1[j, i, t]: cheapest single flight from i to destination j for a ship ready on day t"""
        c = (self.FX - 1.0 + lam * self.TOFY).min(-1)                            # (k, m, u)
        if self.W is None:
            best = c.copy()
            for u in range(self.n - 2, -1, -1):
                best[:, :, u] = np.minimum(c[:, :, u], best[:, :, u + 1] + lam * self.stepy)
            best = best[:, :, :n_start]
        else:
            p = np.concatenate([c, np.full((self.N, self.N, self.W), INF)], 2)
            best = np.full((self.N, self.N, n_start), INF)
            for w in range(self.W + 1):
                best = np.minimum(best, p[:, :, w:w + n_start] + lam * self.stepy * w)
        return best[:, self.dest, :].transpose(1, 0, 2)

    def solve(self, fuel, removed=(), lam=0.0, track=False, nonfuel_stops=True, lmax=L_MAX, prices=None, mask='stops'):
        """C[j, k, a]: lowest cost of reaching destination j for a ship that stands in k on day a and buys fuel there.
        fuel = places where a stopping ship refuels; removed = places no ship may use.
        With track: also the journey time in years and the set of stops (bit mask) of the journey found;
        mask='purchases' records only the places where the ship buys fuel.
        prices = fuel price per place (the price a ship pays that starts there; at places that sell no fuel it
        applies to the fuel on board at the start only). With prices a ship may pass a fuel place without buying."""
        N, n, K, W, J, dest, stepy = self.N, self.n, self.K, self.W, self.J, self.dest, self.stepy
        fuel = sorted(set(fuel) - set(removed)); rem = sorted(set(removed))
        F = np.array(fuel, dtype=np.int64)
        if prices is None:                                               # equal prices: a ship refuels wherever it can
            qk = np.ones(N)
            Q = np.array([q for q in range(N) if q not in fuel and q not in rem] if nonfuel_stops else [], dtype=np.int64)
        else:                                                            # a ship may also pass a fuel place without buying
            qk = np.asarray(prices, dtype=float)
            Q = np.array([q for q in range(N) if q not in rem] if nonfuel_stops else [], dtype=np.int64)
        nq = len(Q); ja = np.arange(J); jj = ja[:, None, None]
        Val = np.full((J, N, n + 1), INF); Val[ja, dest, :] = 0.0        # value on arrival: refuel and go on, or done
        Cst = np.full((J, N, n), INF)
        MI = np.arange(N)[None, :, None]
        bit = (1 << np.arange(N)).astype(np.int64)
        notdest = np.arange(N)[None, :] != dest[:, None]                 # (J, N)
        if W is not None:
            Dep = np.full((J, N, n + W + 1), INF); wpen = lam * stepy * np.arange(W + 1)
        if nq:
            EnvX = np.ones((J, nq, n, lmax)); EnvA = np.full((J, nq, n, lmax), INF)
            QI = np.arange(nq)[None, :, None]; qdest = Q[None, :] == dest[:, None]
            mmin = (qk[:, None, None, None] * self.FX[:, Q]).min(axis=(0, 2, 3))   # smallest price x mass ratio arriving at each stop
            mrep = np.repeat(np.arange(N), K)
        if track:
            ValM = np.zeros((J, N, n + 1), np.int64); ValT = np.zeros((J, N, n + 1))
            CM = np.zeros((J, N, n), np.int64); CT = np.zeros((J, N, n))
            if W is not None:
                DepM = np.zeros((J, N, n + W + 1), np.int64); DepT = np.zeros((J, N, n + W + 1))
            if nq:
                EnvM = np.zeros((J, nq, n, lmax), np.int64); EnvT = np.zeros((J, nq, n, lmax))
            mbit = np.where(notdest, bit[None, :], 0)                    # (J, m): the stop's bit unless m is the destination
        peak = wide = 0
        pick = lambda a, i: np.take_along_axis(a, i[..., None], -1)[..., 0]
        for b in range(n - 1, -1, -1):
            # ---- leave on day b after buying fuel: one flight to a fuel place or to the destination ...
            wc = max(peak, 1)                                            # no stored set is wider than this
            bins = self.BIN[:, :, b, :]                                  # (k, m, o)
            arr = np.minimum(b + bins, n)
            tdir = np.broadcast_to(self.BINY[:, :, b, :], (J, N, N, K)).copy()
            tdir[ja, :, dest, :] = self.TOFY[:, dest, b, :].transpose(1, 0, 2)   # the last flight counts its own time
            cand = (qk[:, None, None] * (self.FX[:, :, b, :] - 1.0))[None] + lam * tdir + Val[:, MI, arr]
            flat = cand.reshape(J, N, N * K)
            if track:
                i1 = flat.argmin(-1); best = pick(flat, i1)
                bm = pick((mbit[:, None, :, None] | ValM[:, MI, arr]).reshape(J, N, N * K), i1)
                bt = pick((tdir + ValT[:, MI, arr]).reshape(J, N, N * K), i1)
            else:
                best = flat.min(-1)
            # ---- ... or two flights with a stop without refuelling in between
            if nq:
                a1 = b + bins[:, Q, :]                                   # (k, q, o): day of arrival at the stop
                ok = a1 < n; a1c = np.minimum(a1, n - 1)
                M = np.where(ok, qk[:, None, None] * self.FX[:, Q, b, :], INF)   # price x mass ratio of the first flight
                cc = M[None, :, :, :, None] * EnvX[:, QI, a1c, :wc] + EnvA[:, QI, a1c, :wc]      # (J, k, q, o, line)
                t1 = self.BINY[:, Q, b, :][None]
                if track:
                    l1 = cc.argmin(-1); comp = pick(cc, l1) - qk[None, :, None, None] + lam * t1
                    em = pick(EnvM[:, QI, a1c, :wc], l1) | (bit[Q][None, None, :, None] if mask == 'stops' else 0)
                    et = pick(EnvT[:, QI, a1c, :wc], l1) + t1
                    fc = comp.reshape(J, N, nq * K); i2 = fc.argmin(-1); bc = pick(fc, i2)
                    use = bc < best
                    bm = np.where(use, pick(em.reshape(J, N, nq * K), i2), bm)
                    bt = np.where(use, pick(et.reshape(J, N, nq * K), i2), bt)
                    best = np.where(use, bc, best)
                else:
                    best = np.minimum(best, (cc.min(-1) - qk[None, :, None, None] + lam * t1).reshape(J, N, nq * K).min(-1))
            if rem:
                best[:, rem] = INF
            # ---- wait before leaving
            if W is None:
                if b == n - 1:
                    cb = best
                    if track:
                        cm, ct = bm, bt
                else:
                    alt = Cst[:, :, b + 1] + lam * stepy
                    if track:
                        wait = alt < best
                        cm = np.where(wait, CM[:, :, b + 1], bm); ct = np.where(wait, CT[:, :, b + 1] + stepy, bt)
                        cb = np.where(wait, alt, best)
                    else:
                        cb = np.minimum(best, alt)
            else:
                Dep[:, :, b] = best
                win = Dep[:, :, b:b + W + 1] + wpen
                if track:
                    DepM[:, :, b] = bm; DepT[:, :, b] = bt
                    iw = win.argmin(-1); cb = pick(win, iw)
                    cm = pick(DepM[:, :, b:b + W + 1], iw); ct = pick(DepT[:, :, b:b + W + 1], iw) + iw * stepy
                else:
                    cb = win.min(-1)
            Cst[:, :, b] = cb
            Val[:, F, b] = cb[:, F]; Val[ja, dest, b] = 0.0
            if track:
                CM[:, :, b] = cm; CT[:, :, b] = ct
                ValM[:, F, b] = cm[:, F]; ValT[:, F, b] = ct[:, F]
                ValM[ja, dest, b] = 0; ValT[ja, dest, b] = 0.0
            # ---- continuations for a ship that arrives on day b at a stop without refuelling
            if nq:
                if W is None:                                            # today's flights, and tomorrow's set one day later
                    X = np.broadcast_to(self.FX[Q, :, b, :].reshape(nq, N * K)[None], (J, nq, N * K))
                    arn = np.minimum(b + self.BIN[Q, :, b, :], n).reshape(nq, N * K)[None]
                    mm = mrep[None, None, :]
                    isd = mm == dest[:, None, None]
                    t = np.where(isd, self.TOFY[Q, :, b, :].reshape(nq, N * K)[None], self.BINY[Q, :, b, :].reshape(nq, N * K)[None])
                    A = np.where(np.isfinite(X), lam * t + Val[jj, mm, arn], INF)
                    A[qdest] = INF                                       # the destination is no stop
                    pay = [X, A]
                    if track:
                        pay += [np.where(isd, 0, bit[mrep][None, None, :]) | ValM[jj, mm, arn], t + ValT[jj, mm, arn]]
                    if b < n - 1:
                        old = [EnvX[:, :, b + 1, :wc], EnvA[:, :, b + 1, :wc] + lam * stepy]
                        if track:
                            old += [EnvM[:, :, b + 1, :wc], EnvT[:, :, b + 1, :wc] + stepy]
                        pay = [np.concatenate([p, o], -1) for p, o in zip(pay, old)]
                    order = np.argsort(np.where(np.isfinite(pay[1]), pay[0], INF), axis=-1, kind='stable')
                    pay = [np.take_along_axis(p, order, -1) for p in pay]
                else:                                                    # every wait up to W, sorted in advance
                    m = self.LM[Q, b, :].astype(np.int64)[None]; ar = self.LAR[Q, b, :][None]
                    X = np.broadcast_to(self.LX[Q, b, :][None], (J, nq, m.shape[2]))
                    isd = m == dest[:, None, None]
                    t = np.where(isd, self.LTB[Q, b, :][None], self.LTA[Q, b, :][None])
                    A = np.where(np.isfinite(X), lam * t + Val[jj, m, ar], INF)
                    A[qdest] = INF
                    pay = [X, A]
                    if track:
                        pay += [np.where(isd, 0, bit[m]) | ValM[jj, m, ar], t + ValT[jj, m, ar]]
                # keep a continuation only if it can be the cheapest for some arriving mass ratio M >= mmin:
                # first those not beaten at M = mmin by a continuation with a smaller X, then the lower envelope
                Xs, As = pay[0], pay[1]
                V = np.where(np.isfinite(As), As + mmin[None, :, None] * np.where(np.isfinite(Xs), Xs, 0.0), INF)
                cmn = np.minimum.accumulate(V, axis=-1)
                surv = np.empty(V.shape, bool); surv[..., 0] = np.isfinite(V[..., 0]); surv[..., 1:] = V[..., 1:] < cmn[..., :-1]
                fills = [INF, INF, 0, 0.0][:len(pay)]
                rows, cnt = _compact(surv.reshape(J * nq, -1), [p.reshape(J * nq, -1) for p in pay], fills)
                wide = max(wide, rows[0].shape[1])
                rows, cnt = _envelope(rows, fills, cnt)
                w = rows[0].shape[1]; peak = max(peak, w)
                if w > lmax:
                    raise RuntimeError(f'{w} continuations exceed room {lmax}')
                if w:
                    EnvX[:, :, b, :w] = np.where(np.isfinite(rows[1]), rows[0], 1.0).reshape(J, nq, w)
                    EnvA[:, :, b, :w] = rows[1].reshape(J, nq, w)
                    if track:
                        EnvM[:, :, b, :w] = rows[2].reshape(J, nq, w); EnvT[:, :, b, :w] = rows[3].reshape(J, nq, w)
        self.peak = peak; self.wide = wide
        return (Cst, CT, CM) if track else Cst


def _compact(mask, arrays, fills):
    """per row, move the entries where mask is true to the front; width = the largest count"""
    r, c = np.nonzero(mask); cnt = mask.sum(1)
    w = int(cnt.max()) if cnt.size else 0
    rank = (np.cumsum(mask, 1) - 1)[r, c]
    out = []
    for a, f in zip(arrays, fills):
        o = np.full((mask.shape[0], w), f, a.dtype); o[r, rank] = a[r, c]; out.append(o)
    return out, cnt


def _envelope(pay, fills, cnt):
    """lines M * X + A, sorted by X with A falling: drop every line that lies on or above its two neighbours'
    lower envelope, until none is left. What remains is the lower envelope."""
    while pay[0].shape[1] >= 3:
        X, A = pay[0], pay[1]; idx = np.arange(X.shape[1])[None]
        with np.errstate(invalid='ignore'):
            bad = (A[:, 1:-1] - A[:, 2:]) * (X[:, 1:-1] - X[:, :-2]) >= (A[:, :-2] - A[:, 1:-1]) * (X[:, 2:] - X[:, 1:-1])
        drop = np.zeros(X.shape, bool); drop[:, 1:-1] = bad
        drop &= (idx >= 1) & (idx < cnt[:, None] - 1)
        if not drop.any():
            break
        pay, cnt = _compact((idx < cnt[:, None]) & ~drop, pay, fills)
    return pay, cnt


# ---------------------------------------------------------------- independent reference implementations (tests)

def reference(P, fuel, removed, lam, nonfuel_stops=True, prices=None):
    """top-down recursion with plain loops: the same model, no sorting, no envelopes"""
    import functools
    N, n, K = P.N, P.n, P.K
    W = n if P.W is None else P.W
    fuel = set(fuel) - set(removed); rem = set(removed)
    qk = np.ones(N) if prices is None else np.asarray(prices, dtype=float)
    out = np.full((P.J, N, n), INF)
    for j, d in enumerate(P.dest):
        @functools.lru_cache(maxsize=None)
        def go(k, a):
            best = INF
            for w in range(W + 1):
                u = a + w
                if u >= n:
                    break
                for m in range(N):
                    if m == k or m in rem:
                        continue
                    for o in range(K):
                        x1 = P.FX[k, m, u, o]
                        if not np.isfinite(x1):
                            continue
                        if m == d:
                            best = min(best, qk[k] * (x1 - 1) + lam * (w * P.stepy + P.TOFY[k, m, u, o])); continue
                        a1 = u + int(P.BIN[k, m, u, o])
                        if a1 >= n:
                            continue
                        t1 = lam * (w + int(P.BIN[k, m, u, o])) * P.stepy
                        if m in fuel:
                            best = min(best, qk[k] * (x1 - 1) + t1 + go(m, a1))
                            if prices is None:
                                continue
                        if not nonfuel_stops:
                            continue
                        for w2 in range(W + 1):                          # stop at m without refuelling
                            u2 = a1 + w2
                            if u2 >= n:
                                break
                            for m2 in range(N):
                                if m2 == m or m2 in rem:
                                    continue
                                for o2 in range(K):
                                    x2 = P.FX[m, m2, u2, o2]
                                    if not np.isfinite(x2):
                                        continue
                                    if m2 == d:
                                        best = min(best, qk[k] * (x1 * x2 - 1) + t1 + lam * (w2 * P.stepy + P.TOFY[m, m2, u2, o2]))
                                    elif m2 in fuel:
                                        a2 = u2 + int(P.BIN[m, m2, u2, o2])
                                        if a2 < n:
                                            best = min(best, qk[k] * (x1 * x2 - 1) + t1 + lam * (w2 + int(P.BIN[m, m2, u2, o2])) * P.stepy + go(m2, a2))
            return best
        for k in range(N):
            if k in rem or k == d:
                continue
            for a in range(n - 1, -1, -1):
                out[j, k, a] = go(k, a)
    return out


def enumerate_all(P, fuel, removed, lam, j, k0, a0, prices=None):
    """every journey, refuelling optional at fuel places, at most one stop without refuelling per stretch"""
    N, n, K = P.N, P.n, P.K
    W = n if P.W is None else P.W
    fuel = set(fuel) - set(removed); rem = set(removed); d = int(P.dest[j]); best = [INF]
    qk = np.ones(N) if prices is None else np.asarray(prices, dtype=float)
    def go(k, a, X, skipped, acc, tt, pr):
        for w in range(W + 1):
            u = a + w
            if u >= n:
                break
            for m in range(N):
                if m == k or m in rem:
                    continue
                for o in range(K):
                    x = P.FX[k, m, u, o]
                    if not np.isfinite(x):
                        continue
                    if m == d:
                        best[0] = min(best[0], acc + pr * (X * x - 1) + lam * (tt + w * P.stepy + P.TOFY[k, m, u, o])); continue
                    a1 = u + int(P.BIN[k, m, u, o])
                    if a1 >= n:
                        continue
                    t1 = tt + (w + int(P.BIN[k, m, u, o])) * P.stepy
                    if m in fuel:
                        go(m, a1, 1.0, 0, acc + pr * (X * x - 1), t1, qk[m])
                    if skipped == 0:
                        go(m, a1, X * x, 1, acc, t1, pr)
    go(k0, a0, 1.0, 0, 0.0, 0.0, qk[k0])
    return best[0]


def random_problem(rng, N, n, K, W, step=10, n_dest=None):
    DV = rng.uniform(0.3, 9.0, (N, N, n, K)); bins = rng.integers(1, 4, (N, N, n, K))
    TOF = bins * step - rng.uniform(0, step - 0.01, (N, N, n, K))
    DV[rng.random((N, N, n, K)) < 0.25] = INF
    DV[np.arange(N), np.arange(N)] = INF
    return Problem(DV, TOF, np.arange(n_dest or N - 1), step, W)


def selftest():
    rng = np.random.default_rng(22)
    out = []; t0 = time.time()
    for W, label in ((3, 'waiting up to 3 days'), (None, 'waiting without limit')):
        worst = 0.0; cases = 0
        for trial in range(3 if W else 2):                              # against the recursion with plain loops
            N = 6 if W else 5; P = random_problem(rng, N, 36 if W else 10, 3 if W else 2, W)
            for fuel, removed in [((0,), ()), ((0, 1, 2), ()), ((0, 1, 2), (1,)), ((), ()), ((0, 1, 2, 3, 4), (3,))]:
                for lam in (0.0, 0.7, 6.0):
                    for nf in (True, False):
                        a = P.solve(fuel, removed, lam, nonfuel_stops=nf)
                        c, ct, cm = P.solve(fuel, removed, lam, track=True, nonfuel_stops=nf)
                        r = reference(P, fuel, removed, lam, nonfuel_stops=nf)
                        for j, d in enumerate(P.dest):
                            r[j, d] = a[j, d]                           # origin = destination is not defined
                            if d in removed:
                                r[j] = a[j]                             # a removed place is no destination
                        assert (np.isfinite(a) == np.isfinite(r)).all()
                        f = np.isfinite(r)
                        worst = max(worst, float(np.abs(a[f] - r[f]).max(initial=0.0)))
                        assert np.array_equal(a, c)
                        f = np.isfinite(c)
                        assert (c[f] - lam * ct[f] >= -1e-9).all()     # the fuel part is not negative
                        cases += int(f.sum())
        out.append(f'{label}: backward pass vs recursion with plain loops, {cases} values, largest difference {worst:.2e}')
        worst2 = 0.0; cases2 = 0
        for trial in range(4):                                          # against the enumeration of every journey
            N = 4; P = random_problem(rng, N, 8 if W else 6, 2, 1 if W else None)
            for fuel, removed in [((0,), ()), ((0, 1), ()), ((1, 2), (0,)), ((), ())]:
                for lam in (0.0, 1.5):
                    a = P.solve(fuel, removed, lam)
                    for j in range(P.J):
                        for k in range(N):
                            if k == P.dest[j] or k in removed or P.dest[j] in removed:
                                continue
                            for a0 in range(P.n):
                                e = enumerate_all(P, fuel, removed, lam, j, k, a0)
                                assert np.isfinite(e) == np.isfinite(a[j, k, a0])
                                if np.isfinite(e):
                                    worst2 = max(worst2, abs(e - a[j, k, a0]))
                                cases2 += 1
        out.append(f'{label}: backward pass vs enumeration of every journey (refuelling optional), {cases2} values, largest difference {worst2:.2e}')
        # the direct flight is one of the journeys; depots never raise the cost and add no essential link (note, Prop. 3)
        P = random_problem(rng, 6, 40, 3, W)
        for lam in (0.0, 2.0):
            d1 = P.direct(lam, 30); c1 = P.solve((0,), (), lam)[:, :, :30]; c3 = P.solve((0, 1, 2), (), lam)[:, :, :30]
            idx = np.arange(P.J)
            d1[idx, P.dest] = INF; c1[idx, P.dest] = INF; c3[idx, P.dest] = INF
            f = np.isfinite(d1)
            assert (c1[f] <= d1[f] + 1e-9).all() and (c3 <= c1 + 1e-9)[np.isfinite(c1)].all()
            g1 = np.isfinite(c1) & f; g3 = np.isfinite(c3) & f
            e1 = np.zeros(f.shape, bool); e3 = np.zeros(f.shape, bool)
            e1[g1] = d1[g1] - c1[g1] <= 1e-9 * (1 + c1[g1]); e3[g3] = d1[g3] - c3[g3] <= 1e-9 * (1 + c3[g3])
            assert not (e3 & ~e1).any()
        out.append(f'{label}: direct flight never cheaper than the best journey; more depots: no higher cost, no new essential link')
        worst3 = worst4 = 0.0; cases3 = cases4 = 0
        for trial in range(3):                                          # prices that differ by place
            N = 5; P = random_problem(rng, N, 14 if W else 9, 2, W)
            for fuel in ((0,), (0, 1, 2), (1, 3)):
                pr = np.ones(N); pr[list(fuel)] = rng.uniform(0.3, 3.0, len(fuel))
                for lam in (0.0, 1.5):
                    a = P.solve(fuel, (), lam, prices=pr); r = reference(P, fuel, (), lam, prices=pr)
                    c, ct, cm = P.solve(fuel, (), lam, prices=pr, track=True, mask='purchases')
                    assert np.array_equal(a, c)
                    for j, d in enumerate(P.dest):
                        r[j, d] = a[j, d]
                    assert (np.isfinite(a) == np.isfinite(r)).all()
                    f = np.isfinite(r); worst3 = max(worst3, float(np.abs(a[f] - r[f]).max(initial=0.0))); cases3 += int(f.sum())
                    assert ((cm[f] & ~sum(1 << x for x in fuel)) == 0).all()   # fuel is bought at fuel places only
            N = 4; P = random_problem(rng, N, 7 if W else 6, 2, 1 if W else None)
            for fuel in ((0,), (0, 1), (1, 2)):
                pr = np.ones(N); pr[list(fuel)] = rng.uniform(0.3, 3.0, len(fuel))
                a = P.solve(fuel, (), 1.5, prices=pr)
                for j in range(P.J):
                    for k in range(N):
                        if k == P.dest[j]:
                            continue
                        for a0 in range(P.n):
                            e = enumerate_all(P, fuel, (), 1.5, j, k, a0, prices=pr)
                            assert np.isfinite(e) == np.isfinite(a[j, k, a0])
                            if np.isfinite(e):
                                worst4 = max(worst4, abs(e - a[j, k, a0]))
                            cases4 += 1
        out.append(f'{label}: prices by place, vs recursion {cases3} values (largest difference {worst3:.2e}), vs enumeration {cases4} values ({worst4:.2e})')
        P = random_problem(rng, 5, 12, 2, W)                            # equal prices: passing a depot never beats buying
        same = np.abs(np.nan_to_num(P.solve((0, 1), (), 0.7, prices=np.ones(5)), posinf=0) - np.nan_to_num(P.solve((0, 1), (), 0.7), posinf=0)).max()
        assert same < 1e-9
        out.append(f'{label}: with equal prices the priced solver gives the plain result (largest difference {same:.2e})')
    out.append(f'=== Summary === self-test passed in {time.time() - t0:.1f} s')
    print('\n'.join(out))


# ---------------------------------------------------------------- solmaps data

def lambdas(wait):
    return LAMBDAS if wait is None else LAMBDAS_WAIT_LIMIT


def parse_wait(x):
    return None if str(x) in ('inf', 'None') else int(x)


def load_problem(root, wait_days, base=None):
    """base: the module that names the places (steps123 = the 14 of the analysis, places40 = all 40 of the engine)"""
    if base is None:
        import steps123 as base
    edges, jd0, n = base.load(root)
    N, K = len(base.NODES), 10
    DV = np.full((N, N, n, K), INF); TOF = np.zeros((N, N, n, K))
    for (a, b), (c, tof, _) in edges.items():
        ia, ib = base.NODES.index(a), base.NODES.index(b); k = c.shape[1]
        DV[ia, ib, :, :k] = c; TOF[ia, ib, :, :k] = tof
    n_start = int((base.jd_of(2077, 12, 31) - jd0) // base.STEP) + 1
    P = Problem(DV, TOF, np.arange(len(base.ENDS)), base.STEP, None if wait_days is None else wait_days // base.STEP)
    return P, base, jd0, n_start


def scenarios(base):
    ix = base.NODES.index
    sc = {}
    for s, places in base.STAGES.items():
        f = [ix(p) for p in places]
        sc[f's{s}'] = (f, [], True)
        for p in places:                                                 # the place removed; the place as a stop without fuel
            g = [x for x in f if x != ix(p)]
            sc[f's{s}_minus_{p}'] = (g, [ix(p)], False)
            sc[f's{s}_stop_{p}'] = (g, [], False)
    return sc


_P = None
def _init(root, wait):
    global _P
    _P = load_problem(root, wait)

def _task(job):
    name, fuel, removed, lam, track, work = job
    P, base, jd0, n_start = _P
    t0 = time.time()
    for room in (192, 384, 768):                                         # more room if a set outgrows it
        try:
            res = P.solve(fuel, removed, lam, track=track, lmax=room); break
        except RuntimeError:
            if room == 768:
                raise
    E = len(base.ENDS)
    f = pathlib.Path(work) / f'{name}_lam{lam}.npz'
    if track:
        np.savez_compressed(f, C=res[0][:, :E, :n_start], T=res[1][:, :E, :n_start], M=res[2][:, :E, :n_start])
    else:
        np.savez_compressed(f, C=res[:, :E, :n_start])
    return f'{name} lam={lam} {time.time() - t0:.0f}s kept={P.peak} before_envelope={P.wide}'


def run(root, work, procs, wait):
    import multiprocessing as mp
    import steps123 as base
    work = pathlib.Path(work); work.mkdir(parents=True, exist_ok=True)
    jobs = [(name, f, r, lam, track, str(work)) for name, (f, r, track) in scenarios(base).items() for lam in lambdas(wait)
            if not (work / f'{name}_lam{lam}.npz').exists()]
    jobs.sort(key=lambda j: -len(j[1]) if j[4] else 0)
    t0 = time.time(); log = open(work / 'run.log', 'a')
    with mp.get_context('spawn').Pool(procs, initializer=_init, initargs=(root, wait)) as pool:
        for k, msg in enumerate(pool.imap_unordered(_task, jobs), 1):
            log.write(f'{k}/{len(jobs)} {msg} t={time.time() - t0:.0f}s\n'); log.flush()
    print(f'=== Summary === {len(jobs)} runs in {time.time() - t0:.0f} s, log {work / "run.log"}')


def bench(root, wait):
    t0 = time.time(); P, base, jd0, n_start = load_problem(root, wait)
    out = [f'load and prepare {time.time() - t0:.1f} s; nodes {P.N}, days {P.n}, start dates {n_start}, waiting limit {wait}']
    ix = base.NODES.index
    for s, lam in ((1, 0.5), (1, 10.0), (3, 2.0)):
        t0 = time.time(); P.solve([ix(p) for p in base.STAGES[s]], [], lam, track=(s == 1 and lam == 0.5), lmax=192)
        out.append(f'stage {s}, lambda {lam}: {time.time() - t0:.1f} s, continuations kept per stop and day: at most {P.peak} (before the envelope step {P.wide})')
    print('\n'.join(out))


if __name__ == '__main__':
    mode = sys.argv[1]
    if mode == 'selftest':
        selftest()
    elif mode == 'bench':
        bench(sys.argv[2], parse_wait(sys.argv[3]))
    elif mode == 'run':
        run(sys.argv[2], sys.argv[3], int(sys.argv[4]), parse_wait(sys.argv[5]))
    elif mode == 'report':
        import utility_report
        utility_report.main(sys.argv[2], sys.argv[3], sys.argv[4], parse_wait(sys.argv[5]))
