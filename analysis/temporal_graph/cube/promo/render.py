"""Promo film "Cubing the circles": the orbits of the solar system become a cube of launch windows (Deep Space Strategy, December 2026).

A small renderer of its own (numpy + Pillow, no browser): the same cube as on the page, drawn frame by frame.
Story: the places circle the Sun; they move into one line (where a ship starts) and a second line (where it flies to);
Earth's layer sweeps out along the calendar from 2026 to 2100; one layer per place stacks up to the cube;
a journey climbs through it, for cargo and for a crew; the departure day runs forward and the journeys change.

Usage:
  python3.12 render.py stills <cache.npz> <out dir> <seconds> [<seconds> ...]
  python3.12 render.py range  <cache.npz> <out dir> <first frame> <last frame>
  python3.12 render.py film   <cache.npz> <work dir> <out.mp4> <processes>
"""
import json, math, os, pathlib, subprocess, sys, time
import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

W, H, SS, FPS, LENGTH = 1920, 1080, 2, 30, 52.0
FOV = math.radians(36)
FOCAL = (H * SS / 2) / math.tan(FOV / 2)
CX, CY = 0.62, 0.47                   # where the camera's target lands in the picture
VOID, INK, DIM, SUN, RULE = (4, 6, 11), (226, 231, 240), (141, 153, 176), (242, 184, 75), (58, 74, 107)
COLOR = {'cargo': (57, 135, 229), 'crew': (25, 179, 166)}
SIDE = 126.0                          # the cube's edge: rows, calendar and stack are each this long, for any number of places
PXS, SPAN = 4, 3.0                    # texture: pixels per 10-day step; windows shown up to SPAN km/s above the best
TITLE = ['CUBING', 'THE CIRCLES']      # the film's title, as the lines of the opening; the end card joins them
# routes drawn in the opening, while the places circle: some open and close during the shot, some stay closed
OPENING_ROUTES = [('earth', 'venus'), ('earth', 'mars'), ('earth', 'jupiter'), ('mars', 'venus'), ('mercury', 'earth'), ('ceres', 'mars')]
GOOD, BAD = (245, 192, 74), (201, 48, 28)
FONT_DIN = '/System/Library/Fonts/Supplemental/DIN Condensed Bold.ttf'
FONT_MONO = '/System/Library/Fonts/Menlo.ttc'
_fonts = {}
def font(path, size):
    if (path, size) not in _fonts:
        _fonts[(path, size)] = ImageFont.truetype(path, size)
    return _fonts[(path, size)]

# With a voice-over the shots last as long as their sentences: CUBE_TIMING names the file that voiceover.py wrote.
VARIANT = os.environ.get('CUBE_VARIANT', '')            # 'solmaps': this is the second part of the film about solmaps as a whole
TIMING = json.load(open(os.environ['CUBE_TIMING'])) if os.environ.get('CUBE_TIMING') else None
FILM_LENGTH = TIMING['film_cuts'][-1] if TIMING else LENGTH
def story_time(tf):
    """film seconds -> the story's own seconds (smooth, so the camera never jumps in speed)"""
    if TIMING is None:
        return tf
    from scipy.interpolate import PchipInterpolator
    if not hasattr(story_time, 'f'):
        story_time.f = PchipInterpolator(TIMING['film_cuts'], TIMING['story_cuts'])
    return float(story_time.f(min(max(tf, 0.0), FILM_LENGTH)))

ez = lambda t: t * t * (3 - 2 * t)
seg = lambda t, a, b: min(1.0, max(0.0, (t - a) / (b - a)))
mix = lambda a, b, t: a + (b - a) * t
norm = lambda v: np.asarray(v, float) / np.linalg.norm(v)


class Cube:
    def __init__(self, cache):
        d = np.load(cache)
        self.dv = d['dv']; self.order = [int(x) for x in d['order']]; self.N = len(self.order); self.DAYS = self.dv.shape[2]
        self.layer = {p: i for i, p in enumerate(self.order)}
        self.labels = [str(x) for x in d['labels']]; self.nodes = [str(x) for x in d['nodes']]
        self.ends = [int(x) for x in d['ends']]; self.dest = {p: j for j, p in enumerate(self.ends)}; self.fuel = set(int(x) for x in d['fuel'])
        self.jd0 = float(d['jd0']); self.step = int(d['step']); self.starts = int(d['starts']); self.ve = float(d['ve'])
        self.moves = {tr: {k: d[f'{tr}_{k}'] for k in ('next', 'dep', 'arr', 'tof', 'dv')} for tr in COLOR}
        self.a_au = d['a_au'].astype(float); self.parent = [int(x) for x in d['parent']]; self.kind = [str(x) for x in d['kind']]
        self.major = [bool(x) for x in d['major']]; self.trojan = [int(x) for x in d['trojan']]
        self.rz = SIDE / self.N; self.gap = (SIDE + 0.1) / (self.N - 1)       # depth of one destination row, height between two layers (14 places: 9.0 and 9.7)
        self.rowpx = 24 if self.N <= 16 else 12                              # texture pixels per row
        self.sheet = 1 - 0.72 ** (13 / (self.N - 1))                         # opacity of one sheet: the whole stack hides as much as 14 sheets did
        self.gain = min(1.0, 14 / self.N)                                    # light of one layer once all are stacked
        self.solo = 1.0 if self.N <= 16 else 1.35                            # thin rows: a layer on its own shines a little more
        self.DEPTH = SIDE; self.CAL = SIDE                                   # square layers: the whole calendar is as long as the rows are deep
        self.earth = self.layer[self.nodes.index('earth')]
        self.C = np.array([self.CAL / 2, (self.N - 1) * self.gap / 2, self.DEPTH / 2])
        self.tex = [self._texture(i) for i in range(self.N)]

    # ---- geometry
    def X(self, day, stretch=1.0): return day / self.DAYS * self.CAL * stretch
    def Y(self, layer): return layer * self.gap
    def Z(self, row): return (row + 0.5) * self.rz
    def year_day(self, year): return (julian(year) - self.jd0) / self.step
    def year_of(self, day): return 2026 + (self.jd0 + day * self.step - julian(2026)) / 365.25

    # ---- one layer as a picture of light: rows = destinations, columns = days; mip levels keep the best window of each block
    def _texture(self, i):
        k = self.order[i]; n = self.DAYS; w = n * PXS; ROWPX = self.rowpx
        img = np.zeros((self.N * ROWPX, w, 3), np.float32)
        fr = (np.arange(ROWPX) + 0.5) / ROWPX
        sm = lambda a, b, x: np.clip((x - a) / (b - a), 0, 1) ** 2 * (3 - 2 * np.clip((x - a) / (b - a), 0, 1))
        band = sm(0.10, 0.16, fr) * (1 - sm(0.84, 0.90, fr)); band = band + 0.16 * (1 - band)
        thin = 0.5 * (1 - sm(0.04, 0.09, np.abs(fr - 0.5)))
        xs = (np.arange(w) + 0.5) / PXS - 0.5
        gold, amber, red = np.array([245, 192, 74.0]), np.array([238, 122, 34.0]), np.array([201, 48, 28.0])
        for r, m in enumerate(self.order):
            v = self.dv[k, m]
            if m == k or not np.isfinite(v).any():
                continue
            best = np.nanmin(v[:self.starts]); t = (v - best) / SPAN
            glow = np.where(np.isfinite(t) & (t < 1), np.clip(1 - np.nan_to_num(t, nan=1.0), 0, 1) ** 1.35, 0.0)
            always = np.nanmax(v[:self.starts]) - best < 1e-6
            g = np.interp(xs, np.arange(n), glow); tt = np.clip(np.interp(xs, np.arange(n), np.nan_to_num(t, nan=1.0)), 0, 1)
            col = np.where(tt[:, None] < 0.5, gold + (amber - gold) * (tt[:, None] * 2), amber + (red - amber) * (tt[:, None] * 2 - 1))
            prof = thin if always else band
            img[r * ROWPX:(r + 1) * ROWPX] = col[None] * g[None, :, None] * prof[:, None, None]
        img *= 0.8
        levels = [Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), 'RGB')]
        a = img
        while a.shape[1] > 400:
            if a.shape[1] % 2:
                a = np.concatenate([a, a[:, -1:]], 1)
            a = np.maximum(a[:, 0::2], a[:, 1::2])
            levels.append(Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), 'RGB'))
        return levels

    # ---- journeys from the stored best moves
    def journey(self, tr, origin, to, day):
        mv = self.moves[tr]; j = self.dest[to]; k, a, legs = origin, day, []
        for _ in range(30):
            m = int(mv['next'][j, k, a])
            if m == 255:
                return None
            legs.append(dict(origin=k, to=m, ready=a, dep=int(mv['dep'][j, k, a]), tof=float(mv['tof'][j, k, a]), dv=float(mv['dv'][j, k, a])))
            if m == to:
                return legs
            k, a = m, int(mv['arr'][j, k, a])
            if a >= self.DAYS:
                return None
        return None


def julian(year):
    a = 13 // 12 if False else 1                                             # 1 January of the year
    y = year + 4800 - 1; m = 1 + 12 - 3
    return 1 + (153 * m + 2) // 5 + 365 * y + y // 4 - y // 100 + y // 400 - 32045 - 0.5


# ---------------------------------------------------------------- camera
class Camera:
    def __init__(self, pos, target):
        self.pos = np.asarray(pos, float); f = norm(np.asarray(target, float) - self.pos)
        self.r = norm(np.cross(f, [0, 1, 0])); self.u = np.cross(self.r, f); self.f = f
    def project(self, p):
        d = np.asarray(p, float) - self.pos
        x, y, z = d @ self.r, d @ self.u, d @ self.f
        zz = np.maximum(z, 1e-3)
        return np.stack([W * SS * CX + x / zz * FOCAL, H * SS * CY - y / zz * FOCAL], -1), z


def hermite(keys, t):
    """smooth path through keyframes (time, value): no stop at a key unless the keys ask for it"""
    ts = [k[0] for k in keys]
    if t <= ts[0]: return np.asarray(keys[0][1], float)
    if t >= ts[-1]: return np.asarray(keys[-1][1], float)
    i = max(j for j in range(len(ts) - 1) if ts[j] <= t)
    p0, p1 = np.asarray(keys[i][1], float), np.asarray(keys[i + 1][1], float); h = ts[i + 1] - ts[i]
    def tangent(j):
        if j == 0 or j == len(keys) - 1: return np.zeros_like(p0)
        return (np.asarray(keys[j + 1][1], float) - np.asarray(keys[j - 1][1], float)) / (ts[j + 1] - ts[j - 1])
    m0, m1 = tangent(i) * h, tangent(i + 1) * h; s = (t - ts[i]) / h
    return (2 * s**3 - 3 * s**2 + 1) * p0 + (s**3 - 2 * s**2 + s) * m0 + (-2 * s**3 + 3 * s**2) * p1 + (s**3 - s**2) * m1


def homography(dst, src):
    """coefficients for Image.transform: output pixel -> source pixel, from four point pairs"""
    A = []; b = []
    for (x, y), (u, v) in zip(dst, src):
        A.append([x, y, 1, 0, 0, 0, -x * u, -y * u]); b.append(u)
        A.append([0, 0, 0, x, y, 1, -x * v, -y * v]); b.append(v)
    return np.linalg.solve(np.array(A, float), np.array(b, float))


def journey_frame(cube):
    """where the close shot of the journeys looks and from how far: the middle of the two journeys, twice their extent away"""
    if not hasattr(cube, '_frame'):
        e, c = cube.nodes.index('earth'), cube.nodes.index('ceres'); pts = []
        for tr in COLOR:
            for _, a, b in journey_points(cube, cube.journey(tr, e, c, 0), 6.0, 0.0, 0.0):
                pts += [a, b]
        pts = np.array(pts); lo, hi = pts.min(0), pts.max(0)
        cube._frame = ((lo + hi) / 2 - np.array([1.5, 0, 0]), 2.0 * float(np.linalg.norm(hi - lo)))
    return cube._frame


def census(cube):
    """the places by kind, in words"""
    n = lambda k: sum(1 for x in cube.kind if x == k)
    named = [cube.labels[q] for q in cube.order if cube.kind[q] in ('dwarf', 'l1')]
    return ' \u00b7 '.join([f"{n('planet')} planets", f"{n('moon')} moon" + ('' if n('moon') == 1 else 's'), f"{n('small')} asteroids"] + named)


# ---------------------------------------------------------------- the story
def story(cube, t):
    """everything that depends on the time in the film"""
    C = cube.C; E = cube.Y(cube.earth)
    Te = np.array([cube.CAL / 2, E + 30, cube.DEPTH / 2]); Tj, away = journey_frame(cube)
    main = norm([-0.60, 0.46, 0.65])
    cam_keys = [
        (0.0, C + [-2, 268, 40]), (5.0, C + [-12, 250, 60]), (8.4, C + main * 376), (10.7, Te + norm([-0.58, 0.48, 0.66]) * 300),
        (13.5, Te + norm([-0.56, 0.50, 0.66]) * 312), (19.5, Te + norm([-0.50, 0.50, 0.71]) * 326), (22.5, C + norm([-0.62, 0.46, 0.63]) * 378),
        (26.0, C + main * 372), (28.8, Tj + norm([-0.55, 0.40, 0.73]) * away), (37.5, Tj + norm([-0.50, 0.42, 0.76]) * away * 1.026),
        (40.3, C + main * 374), (48.0, C + norm([-0.50, 0.47, 0.73]) * 372), (52.0, C + norm([-0.46, 0.47, 0.75]) * 384)]
    tgt_keys = [(0.0, C), (8.4, C), (10.7, Te), (13.5, Te), (19.5, Te), (22.5, C), (26.0, C), (28.8, Tj), (37.5, Tj), (40.3, C), (52.0, C)]
    s = dict(t=t, cam=Camera(hermite(cam_keys, t), hermite(tgt_keys, t)))
    s['stretch'] = mix(1, 6, ez(seg(t, 26.0, 28.6))) if t < 37.5 else mix(6, 1, ez(seg(t, 37.5, 40.2)))
    s['orbits'] = 1 - ez(seg(t, 5.2, 7.6)); s['line'] = t - 5.0; s['second'] = ez(seg(t, 8.6, 10.6))
    alpha, reveal = [], []
    rank = 0
    for i in range(cube.N):
        if i == cube.earth:
            alpha.append(ez(seg(t, 11.5, 12.3))); reveal.append(cube.DAYS * seg(t, 11.9, 18.4) ** 0.92)
        else:
            t0 = 19.6 + rank * 3.24 / (cube.N - 2); rank += 1
            alpha.append(ez(seg(t, t0, t0 + 0.7))); reveal.append(cube.DAYS * ez(seg(t, t0, t0 + 2.3)))
    s['alpha'], s['reveal'] = alpha, reveal
    s['gain'] = mix(cube.solo, cube.gain, ez(seg(t, 19.6, 23.4)))                    # a full stack: every layer a little dimmer
    s['ready'] = None if t < 26.0 else int(round((cube.starts - 1) * seg(t, 38.6, 47.3) ** 1.05))
    s['grow'] = dict(cargo=ez(seg(t, 28.9, 32.4)), crew=ez(seg(t, 32.9, 35.4))) if t < 37.5 else dict(cargo=1.0, crew=1.0)
    s['focus'] = ez(seg(t, 26.2, 28.2)) * (1 - ez(seg(t, 37.5, 39.5)))          # journey shot: layers off the journey step back
    s['end'] = ez(seg(t, 48.0, 49.2))
    s['fade'] = (1.0 if VARIANT == 'solmaps' else ez(seg(t, 0.0, 0.8))) * (1 - ez(seg(t, LENGTH - 0.7, LENGTH)))
    return s


def captions(cube):
    n = cube.N; routes = len(cube.ends) * (len(cube.ends) - 1); own = sum(1 for q in cube.parent if q < 0)
    # in the film about solmaps the cube stands on the map's routes: bodies with an orbit of their own, and the routes between them
    count = f'{n} places on the same {own * (own - 1):,} routes.' if VARIANT == 'solmaps' else f'every launch window between {n} places.'
    first = (['Every route has good days', 'and bad days to leave.', 'So we take the circles', 'and put them into a cube.'] if VARIANT == 'solmaps'
             else ['Every place circles the Sun', 'at its own speed.', 'So every route has good', 'days and bad days to leave.'])
    if VARIANT == 'solmaps':                               # the film about solmaps: every point once, short lines
        return [
            (0.7, 4.7, ['So we take the circles', 'and put them into a cube.']),
            (5.3, 8.2, ['Same flights, ten more places:', 'nine moons and a point at Earth.', f'All {n} in a line: where a ship starts.']),
            (8.8, 11.2, ['A second line:', 'where it flies to.']),
            (11.9, 19.2, ["Earth's layer.", 'Every bright mark:', 'a good day to leave Earth.']),
            (19.9, 25.7, ['One layer for every place.', 'Together they form the cube:', count]),
            (26.5, 32.5, ['Cargo from Earth to Ceres:', 'via L1 and Mars, 4.6 years.']),
            (32.9, 37.2, ['A crew takes the fast way.', 'It needs one year', 'and three times the fuel.']),
            (37.9, 47.6, ['Leave on another day', 'and the best journey changes.']),
        ]
    return [
        (0.7, 4.7, first),
        (5.3, 8.2, [f'Put all {n} places in a line:', 'where a ship starts.']),
        (8.8, 11.2, ['And in a second line:', 'where it flies to.']),
        (11.9, 19.2, ["Earth's layer.", 'Every bright mark is a good', 'day to leave Earth,', 'from 2026 to 2100.']),
        (19.9, 25.7, ['One layer for every', 'starting place.', 'Together they form the cube:', count]),
        (26.5, 32.5, ['A journey climbs', 'through the cube.', 'Cargo from Earth to Ceres:', 'via L1 and Mars, 4.6 years.']),
        (32.9, 37.2, ['A crew takes the fast way', 'via L1. It needs one year', 'and three times the fuel.']),
        (37.9, 47.6, ['Leave on another day and', 'the best journey changes.', 'The cube holds', 'every one of them.']),
    ]


# ---------------------------------------------------------------- drawing one frame
def draw_layer(frame, draw, cube, cam, i, alpha, reveal, stretch, ticks_alpha, light_gain=1.0):
    if alpha <= 0.003:
        return
    y = cube.Y(i); far = cube.X(cube.DAYS, stretch)
    corners = np.array([[0, y, 0], [far, y, 0], [far, y, cube.DEPTH], [0, y, cube.DEPTH]])
    pts, z = cam.project(corners)
    if z.min() < 4:
        return
    quad = [tuple(p) for p in pts]
    draw.polygon(quad, fill=(10, 16, 28, int(255 * cube.sheet * min(1, alpha * 1.6))))                 # the sheet itself: a faint dark plane
    if reveal > 1:                                                                        # the light on it, up to the day the sweep has reached
        d1 = min(cube.DAYS, reveal); xr = cube.X(d1, stretch)
        qc = np.array([[0, y, 0], [xr, y, 0], [xr, y, cube.DEPTH], [0, y, cube.DEPTH]]); qp, qz = cam.project(qc)
        x0, y0 = np.floor(qp.min(0)).astype(int); x1, y1 = np.ceil(qp.max(0)).astype(int)
        x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, W * SS), min(y1, H * SS)
        if x1 - x0 > 1 and y1 - y0 > 1:
            near = np.linalg.norm(qp[2] - qp[3]) / max(d1, 1)                             # screen pixels per 10-day step at the front edge
            lvl = int(np.clip(math.floor(math.log2(max(PXS / max(near * 1.5, 1e-6), 1))), 0, len(cube.tex[i]) - 1))
            src = cube.tex[i][lvl]; u1 = d1 * PXS / 2 ** lvl; hsrc = src.size[1]
            src = src.crop((0, 0, max(2, int(math.ceil(u1))), hsrc))
            coef = homography([(p[0] - x0, p[1] - y0) for p in qp], [(0, 0), (u1, 0), (u1, hsrc), (0, hsrc)])
            light = src.transform((x1 - x0, y1 - y0), Image.Transform.PERSPECTIVE, tuple(coef), Image.Resampling.BILINEAR)
            dist = float(qz.mean()); fog = 1.0                                             # what lies far along a stretched calendar fades
            if stretch > 1.2:
                fogmask = Image.new('L', (x1 - x0, y1 - y0), 0); fd = ImageDraw.Draw(fogmask)
                steps = 24
                for sidx in range(steps):
                    xa, xb = xr * sidx / steps, xr * (sidx + 1) / steps
                    sp, sz = cam.project(np.array([[xa, y, 0], [xb, y, 0], [xb, y, cube.DEPTH], [xa, y, cube.DEPTH]]))
                    f = 1 - seg(float(sz.mean()), 300, 700)
                    fd.polygon([(p[0] - x0, p[1] - y0) for p in sp], fill=int(255 * f))
                light = ImageChops.multiply(light, Image.merge('RGB', [fogmask] * 3))
            if abs(alpha * light_gain - 1) > 0.005:
                lut = [min(255, int(v * alpha * light_gain)) for v in range(256)] * 3
                light = light.point(lut)
            box = (x0, y0, x1, y1)
            frame.paste(ImageChops.add(frame.crop(box), light), box)
    a = min(1, alpha * 1.4)
    if 1 < reveal < cube.DAYS - 1:
        sp, sz = cam.project(np.array([[cube.X(reveal, stretch), y, 0], [cube.X(reveal, stretch), y, cube.DEPTH]]))
        if sz.min() > 4:
            draw.line([tuple(sp[0]), tuple(sp[1])], fill=(255, 236, 190, int(235 * a)), width=4)
    draw.line(quad + [quad[0]], fill=RULE + (int((230 if cube.N <= 16 else 150) * a),), width=2)
    rail, _ = cam.project(np.array([[0, y, cube.Z(i)], [far, y, cube.Z(i)]]))             # the row of the place itself: a ship waits here
    draw.line([tuple(rail[0]), tuple(rail[1])], fill=DIM + (int(70 * a),), width=1)
    if ticks_alpha > 0:
        for year in range(2027, 2101):
            dec = year % 10 == 0
            if not dec and stretch < 2.5:
                continue
            xd = cube.X(cube.year_day(year), stretch)
            if xd > cube.X(min(max(reveal, 0), cube.DAYS), stretch) + 1e-6:
                break
            tp, tz = cam.project(np.array([[xd, y, 0], [xd, y, cube.DEPTH]]))
            if tz.min() > 4:
                draw.line([tuple(tp[0]), tuple(tp[1])], fill=DIM + (int((95 if dec else 34) * a * ticks_alpha),), width=2 if dec else 1)


def journey_points(cube, legs, stretch, side, lift):
    """the journey as a list of (kind, from point, to point): wait along the calendar, across to the window, fly to the next layer"""
    P = lambda day, layer, row: np.array([cube.X(day, stretch), cube.Y(layer) + lift, cube.Z(row) + side])
    out = []; landed = None
    for leg in legs:
        lk, lm = cube.layer[leg['origin']], cube.layer[leg['to']]
        w0 = landed if landed is not None else P(leg['ready'], lk, lk); w1 = P(leg['dep'], lk, lk)
        cell = P(leg['dep'], lk, lm); land = P(leg['dep'] + leg['tof'] / cube.step, lm, lm)
        if w1[0] - w0[0] > 1e-6: out.append(('wait', w0, w1))
        out.append(('across', w1, cell)); out.append(('fly', cell, land)); landed = land
    return out


def draw_journey(draw, cube, cam, tr, legs, grow, stretch, scale):
    segs = journey_points(cube, legs, stretch, (0.5 if tr == 'crew' else -0.5) * 1.6, 0.4)
    total = sum(np.linalg.norm(b - a) for _, a, b in segs) or 1.0; done = 0.0; col = COLOR[tr]
    stops = []
    for kind, a, b in segs:
        length = np.linalg.norm(b - a); p = min(1.0, max(0.0, (grow * total - done) / max(length, 1e-9))); done += length
        if p <= 0:
            break
        e = a + (b - a) * p; pp, zz = cam.project(np.array([a, e]))
        if zz.min() < 4:
            continue
        width = {'wait': 3, 'across': 3, 'fly': 7}[kind] * scale
        draw.line([tuple(pp[0]), tuple(pp[1])], fill=col + ((150,) if kind == 'wait' else (255,)), width=max(1, int(round(width))))
        if kind == 'fly':
            draw.line([tuple(pp[0]), tuple(pp[1])], fill=(255, 255, 255, 150), width=max(1, int(round(2 * scale))))
        r = (9 if kind == 'fly' else 5) * scale
        for q, show in ((pp[0], kind != 'wait'), (pp[1], p >= 1 and kind == 'fly')):
            if show:
                if tr == 'crew': draw.polygon([(q[0], q[1] - r * 1.25), (q[0] + r * 1.25, q[1]), (q[0], q[1] + r * 1.25), (q[0] - r * 1.25, q[1])], fill=col + (255,))
                else: draw.ellipse([q[0] - r, q[1] - r, q[0] + r, q[1] + r], fill=col + (255,))
        if kind == 'fly' and p >= 1:
            stops.append(b)
        if 0 < p < 1:
            hr = 8 * scale; draw.ellipse([pp[1][0] - hr, pp[1][1] - hr, pp[1][0] + hr, pp[1][1] + hr], fill=(255, 255, 255, 255))
    return stops


def render(cube, tf):
    t = story_time(tf)
    s = story(cube, t); cam = s['cam']; stretch = s['stretch']
    frame = Image.new('RGB', (W * SS, H * SS), VOID); draw = ImageDraw.Draw(frame, 'RGBA')
    labels = []                                                                           # (x, y, text, kind, alpha) in final pixels
    lab = lambda p, string, kind, a=1.0, size=25: labels.append((p[0] / SS, p[1] / SS, string, kind, a, size))

    # ---- the places: circling, then in one line, then a second line
    out, edge_out = 18.0, 3.0; own_y = cube.Y(cube.earth); N = cube.N
    la, lb = math.log(cube.a_au.min()), math.log(cube.a_au.max()); jup = cube.nodes.index('jupiter')
    def sun_orbit(p):
        """a body on its ring: radius on a log scale of the real orbit size, speed by Kepler's third law, counterclockwise from above"""
        a = cube.a_au[p]; rad = 9 + 54 * (math.log(a) - la) / (lb - la)
        if cube.trojan[p]:                                                                 # Jupiter's Trojans stay 60 degrees ahead of Jupiter or behind it
            ang = sun_orbit(jup)[2] + cube.trojan[p] * math.pi / 3 + 0.05 * (cube.layer[p] % 5 - 2)
        else:
            ang = 0.9 + cube.layer[p] * 2.4 + t * 0.265 / a ** 1.5
        return cube.C + np.array([math.cos(ang) * rad, 0, -math.sin(ang) * rad]), rad, ang
    sats = {}
    for p in cube.order:
        if cube.parent[p] >= 0:
            sats.setdefault(cube.parent[p], []).append(p)
    def place_orbit(p):
        if cube.parent[p] < 0:
            return sun_orbit(p)[0]
        k = sats[cube.parent[p]].index(p); r0 = 1.7 + 1.0 * k; ph = 0.4 + 1.8 * k         # moons (and L1) circle their planet; Triton runs backwards
        w = (6.0 - 1.4 * k) * (-1 if cube.nodes[p] == 'triton' else 1)
        return sun_orbit(cube.parent[p])[0] + np.array([math.cos(t * w + ph) * r0, 0, -math.sin(t * w + ph) * r0])
    R_ORBIT = {'planet': 1.5, 'dwarf': 1.0, 'small': 0.62, 'moon': 0.5, 'l1': 0.4}
    r_line = min(1.9, 0.36 * cube.gap) * (1 - 0.42 * ez(seg(t, 19.5, 22)))
    cols = 1 if N <= 16 else 2                                                            # the names: one column, or two that alternate
    q0, _ = cam.project(np.array([[-out, cube.Y(0), -out], [-out, cube.Y(1), -out]]))
    pitch = float(np.linalg.norm(q0[1] - q0[0])) / SS                                     # picture pixels between two names
    size = int(np.clip(round(pitch * cols * 0.80), 16, 25)); room = seg(pitch * cols, 13, 19)
    colw = (max(font(FONT_DIN, size).getlength(x.upper()) for x in cube.labels) + 16) * SS
    roww = (font(FONT_MONO, 15).getlength('to Mercury') + 14) * SS; last_row = None
    st = 0.65 / (N - 1)
    # routes between the circling places. Model: orbits as circles in one plane; a flight is half an ellipse that touches both
    # orbits (the classic cheapest flight). It meets its target only if the target reaches the far end of the ellipse when the
    # ship does. The small ring marks where the target will be by then: on a good day the flight ends in the ring.
    routes_a = ez(seg(t, 0.9, 1.5)) * (1 - ez(seg(t, 4.5, 5.1)))
    if routes_a > 0.01:
        for name_a, name_b in OPENING_ROUTES:
            ia, ib = cube.nodes.index(name_a), cube.nodes.index(name_b); a1, a2 = cube.a_au[ia], cube.a_au[ib]
            at = (a1 + a2) / 2; ecc = abs(a2 - a1) / (a2 + a1); flight = math.pi * at ** 1.5      # flight time, with Earth's year = 2 pi
            start = sun_orbit(ia)[2]; meet = sun_orbit(ib)[2] + flight / a2 ** 1.5                # the target's place when the ship arrives
            off = (meet - (start + math.pi) + math.pi) % (2 * math.pi) - math.pi
            q = math.exp(-(off / 0.45) ** 2)                                                      # 1 on a good day, 0 on a bad one
            nu = np.linspace(0, math.pi, 49)
            r_au = at * (1 - ecc * ecc) / (1 + (ecc if a2 > a1 else -ecc) * np.cos(nu))
            rad = 9 + 54 * (np.log(r_au) - la) / (lb - la)
            arc, az = cam.project(cube.C + np.stack([np.cos(start + nu) * rad, np.zeros(49), -np.sin(start + nu) * rad], -1))
            col = tuple(int(mix(b, g, q)) for b, g in zip(BAD, GOOD)); al = int((85 + 170 * q) * routes_a)
            if az.min() > 4:
                draw.line([tuple(x) for x in arc], fill=col + (al,), width=int(round(3 + 4 * q)), joint='curve')
                rj = 9 + 54 * (math.log(a2) - la) / (lb - la)
                gp, gz = cam.project(cube.C + np.array([math.cos(meet) * rj, 0, -math.sin(meet) * rj])); rr = 1.25 * FOCAL / gz
                draw.ellipse([gp[0] - rr, gp[1] - rr, gp[0] + rr, gp[1] + rr], outline=col + (al,), width=3)
    for i, p in enumerate(cube.order):
        go = ez(seg(s['line'], st * i, 2.3 + st * i))
        orbit = place_orbit(p)
        if cube.parent[p] < 0 and s['orbits'] > 0.01:
            rad = sun_orbit(p)[1]; planet = cube.kind[p] == 'planet'
            ring = cube.C + np.stack([np.cos(np.linspace(0, 2 * math.pi, 97)) * rad, np.zeros(97), np.sin(np.linspace(0, 2 * math.pi, 97)) * rad], -1)
            rp, rz = cam.project(ring)
            if rz.min() > 4:
                draw.line([tuple(q) for q in rp], fill=RULE + (int((210 if planet else 80) * s['orbits']),), width=2 if planet else 1)
        inline = np.array([-out, cube.Y(i), -out])
        pos = orbit + (inline - orbit) * go
        pp, pz = cam.project(pos)
        r = float(np.clip(mix(R_ORBIT[cube.kind[p]], r_line, go) * FOCAL / pz, 4, 22))
        col = SUN if p in cube.fuel else INK
        draw.ellipse([pp[0] - r, pp[1] - r, pp[0] + r, pp[1] + r], fill=col + (255,))
        if go > 0.5:
            far = cols == 2 and i % 2 == 1; xo = -(r + 12) - (colw if far else 0); a = (seg(go, 0.5, 0.8) if cols == 1 else seg(go, 0.9, 1.0)) * room
            lab(pp + [xo, 0], cube.labels[p].upper(), 'layerL', a, size)
            if far and a > 0.01:
                draw.line([(pp[0] - r - 6, pp[1]), (pp[0] + xo + 8, pp[1])], fill=DIM + (int(110 * a),), width=2)
        elif cube.parent[p] < 0 and (N <= 16 or cube.major[p]):
            lab(pp + [r + 10, 0], cube.labels[p].upper(), 'layerR', 1 - seg(go, 0.2, 0.5))
        if s['alpha'][i] > 0.01:                                                           # a short leader from the name to its layer
            lp, lz = cam.project(np.array([inline, [0, cube.Y(i), 0]]))
            draw.line([tuple(lp[0]), tuple(lp[1])], fill=DIM + (int(120 * s['alpha'][i]),), width=2)
        if s['second'] > 0.01 and i != cube.earth:                                        # the second line: the same places as destinations
            row = inline + (np.array([-edge_out, own_y + 0.2, cube.Z(i)]) - inline) * s['second']
            qp, qz = cam.project(row); r2 = float(np.clip(min(1.1, 0.27 * cube.rz) * FOCAL / qz, 4, 12))
            fade = 1 - 0.8 * ez(seg(t, 19.5, 21.5))
            draw.ellipse([qp[0] - r2, qp[1] - r2, qp[0] + r2, qp[1] + r2], fill=INK + (int(255 * s['second'] * fade),))
            close = N > 16 and last_row is not None and i - last_row[0] <= 2 and not last_row[1]
            if N <= 16 or (cube.major[p] and not (close and i < 6)):                       # with many rows only the best-known ones carry a name
                far = close
                xo = -(r2 + 10) - (roww if far else 0)
                lab(qp + [xo, 6], 'to ' + cube.labels[p], 'row', s['second'] * fade)
                if far:
                    draw.line([(qp[0] - r2 - 5, qp[1] + 6), (qp[0] + xo + 8, qp[1] + 6)], fill=DIM + (int(110 * s['second'] * fade),), width=2)
                last_row = (i, far)
    if s['orbits'] > 0.01:                                                                # the Sun
        sp, sz = cam.project(cube.C); r = 3.2 * FOCAL / sz
        for k in range(6, 0, -1):
            draw.ellipse([sp[0] - r * k * 0.6, sp[1] - r * k * 0.6, sp[0] + r * k * 0.6, sp[1] + r * k * 0.6], fill=SUN + (int(s['orbits'] * (255 if k == 1 else 26)),))

    # ---- the layers, from the bottom up
    touched = set()
    legs = {}
    if s['ready'] is not None:
        e, c = cube.nodes.index('earth'), cube.nodes.index('ceres')
        for tr in COLOR:
            legs[tr] = cube.journey(tr, e, c, s['ready'])
            for leg in legs[tr] or []:
                touched.add(cube.layer[leg['origin']]); touched.add(cube.layer[leg['to']])
    for i in range(cube.N):
        a = s['alpha'][i] * (mix(1, 0.72 if i in touched else 0.10, s['focus']))
        gain = mix(s['gain'], 1.0, s['focus']) if i in touched else s['gain']                # the layers of the journey get their full light back
        draw_layer(frame, draw, cube, cam, i, a, s['reveal'][i], stretch, 1.0, gain)
    # ---- the timeline: decades along the front edge, and the year the sweep has reached
    edge = cube.earth if t < 21 else 0
    for year in range(2030, 2101, 10):
        d = cube.year_day(year)
        if d <= s['reveal'][edge] + 1e-6 and s['alpha'][edge] > 0.5:
            yp, yz = cam.project(np.array([cube.X(d, stretch), cube.Y(edge), cube.DEPTH + 3.5]))
            if yz > 4:
                mk, mz = cam.project(np.array([[cube.X(d, stretch), cube.Y(edge), cube.DEPTH], [cube.X(d, stretch), cube.Y(edge), cube.DEPTH + 2.0]]))
                draw.line([tuple(mk[0]), tuple(mk[1])], fill=INK + (200,), width=3)
                lab(yp + [0, 14], str(year), 'year', (1 - seg(float(yz), 420, 700)) * (1 if t < 19.5 or t > 21.5 else abs(t - 20.5)))
    if 11.9 < t < 18.9:
        d = s['reveal'][cube.earth]; fp, fz = cam.project(np.array([cube.X(d), own_y, 0.0]))
        lab(fp + [0, -30], str(int(min(2100, cube.year_of(d)))), 'counter', ez(seg(t, 11.9, 12.5)) * (1 - ez(seg(t, 18.3, 18.9))))

    # ---- the journeys
    if s['ready'] is not None:
        x = cube.X(s['ready'], stretch); top = cube.Y(cube.N - 1)
        fp, fz = cam.project(np.array([[x, 0, 0], [x, top, 0], [x, top, cube.DEPTH], [x, 0, cube.DEPTH]]))
        if fz.min() > 4:
            draw.line([tuple(q) for q in fp] + [tuple(fp[0])], fill=INK + (int(105 * ez(seg(t, 26.2, 27.2))),), width=2)
        scale = 1.5
        for tr in COLOR:
            if legs.get(tr) and s['grow'][tr] > 0:
                stops = draw_journey(draw, cube, cam, tr, legs[tr], s['grow'][tr], stretch, scale)
                if t < 37.5:
                    for k, b in enumerate(stops):
                        to = legs[tr][k]['to']; bp, bz = cam.project(b + np.array([0, 2.2, 0]))
                        lab(bp + [14, 0], cube.labels[to], 'stop_' + tr)

    # ---- to the final size, glow, then everything that is text
    img = frame.resize((W, H), Image.Resampling.LANCZOS)
    glow = img.resize((W // 4, H // 4), Image.Resampling.BILINEAR).filter(ImageFilter.GaussianBlur(7)).resize((W, H), Image.Resampling.BILINEAR)
    img = ImageChops.add(img, glow.point([int(v * 0.45) for v in range(256)] * 3))
    if s['end'] > 0:
        img = Image.blend(img, Image.new('RGB', (W, H), VOID), 0.72 * s['end'])
    img = img.convert('RGBA')
    sheet = Image.new('RGBA', (W, H), (0, 0, 0, 0)); pen = ImageDraw.Draw(sheet)          # all text on one clear sheet, laid over the picture once
    def text(xy, string, fnt, fill, alpha=1.0, anchor='la'):
        if alpha > 0.01:
            pen.text(xy, string, font=fnt, fill=fill + (int(255 * alpha),), anchor=anchor)
    seen = []
    for x, y, string, kind, a, size in labels:
        if not (-50 < x < W + 50 and -50 < y < H + 50) or a <= 0.01:
            continue
        a *= 1 - 0.85 * s['end']
        if kind == 'layerL': text((x, y), string, font(FONT_DIN, size), INK, a, 'rm')
        elif kind == 'layerR': text((x, y), string, font(FONT_DIN, 23), INK, a, 'lm')
        elif kind == 'row': text((x, y), string, font(FONT_MONO, 15), INK, 0.85 * a, 'rm')
        elif kind == 'year': text((x, y), string, font(FONT_MONO, 20), INK, 0.8 * a, 'ma')
        elif kind == 'counter': text((x, y), string, font(FONT_DIN, 66), SUN, a, 'mb')
        elif kind.startswith('stop_'):
            if any(abs(x - sx) < 90 and abs(y - sy) < 22 for sx, sy in seen):
                continue
            seen.append((x, y)); text((x, y), string.upper(), font(FONT_DIN, 24), COLOR[kind[5:]], a, 'lm')
    for t0, t1, lines in captions(cube):
        a = ez(seg(t, t0, t0 + 0.5)) * (1 - ez(seg(t, t1 - 0.5, t1)))
        for k, ln in enumerate(lines):
            text((96, H - 96 - (len(lines) - k) * 62), ln, font(FONT_DIN, 54), INK, a)
    a = ez(seg(t, 0.3, 1.0)) * (1 - ez(seg(t, 3.2, 4.0)))                                 # opening title
    text((96, 92), 'DEEP SPACE STRATEGY', font(FONT_DIN, 30), SUN, a)
    for k, ln in enumerate(TITLE):
        text((96, 132 + 90 * k), ln, font(FONT_DIN, 96), INK, a)
    if routes_a > 0.01:                                                                   # what the colours of the routes mean
        y0 = H - 74; x = 96
        for col, words in ((GOOD, 'good day: the flight meets its target'), (BAD, 'bad day: the target is elsewhere')):
            pen.line([(x, y0), (x + 44, y0)], fill=col + (int(255 * routes_a),), width=4)
            text((x + 58, y0), words, font(FONT_MONO, 19), DIM, routes_a, 'lm'); x += 58 + font(FONT_MONO, 19).getlength(words) + 46
    if 5.3 < t < 8.5:                                                                     # how many places have reached the line, and what they are
        a3 = ez(seg(t, 5.3, 5.8)) * (1 - ez(seg(t, 7.9, 8.4)))
        arrived = sum(1 for i in range(cube.N) if ez(seg(s['line'], st * i, 2.3 + st * i)) > 0.9)
        text((96, 92), 'PLACES', font(FONT_DIN, 30), SUN, a3); text((96, 128), str(arrived), font(FONT_DIN, 132), INK, a3)
        text((96, H - 84), census(cube), font(FONT_MONO, 19), DIM, a3)
    if 37.9 < t < 47.6 and s['ready'] is not None:                                        # the day the ships are ready, while the calendar runs
        a2 = ez(seg(t, 38.4, 38.9)) * (1 - ez(seg(t, 47.1, 47.6)))
        text((96, 92), 'READY TO LEAVE IN', font(FONT_DIN, 30), SUN, a2); text((96, 128), str(int(cube.year_of(s['ready']))), font(FONT_DIN, 132), INK, a2)
    if s['end'] > 0:
        routes = len(cube.ends) * (len(cube.ends) - 1)
        text((W / 2, H / 2 - 40), 'SOLMAPS' if VARIANT == 'solmaps' else ' '.join(TITLE), font(FONT_DIN, 150 if VARIANT == 'solmaps' else 120), INK, s['end'], 'mm')
        text((W / 2, H / 2 + 52), 'DEEP SPACE STRATEGY  \u00b7  solmaps.deepspacestrategy.org' if VARIANT == 'solmaps' else 'SOLMAPS  \u00b7  DEEP SPACE STRATEGY', font(FONT_DIN, 40), SUN, s['end'], 'mm')
        own = sum(1 for q in cube.parent if q < 0)
        small = (f'The launch windows between {cube.N} places, built on the {own * (own - 1):,} routes of the map, 2026 to 2100. Preview: flights without slingshots.' if VARIANT == 'solmaps'
                 else f'The launch windows between {cube.N} places, 2026 to 2100. Preview: flights without slingshots.')
        text((W / 2, H / 2 + 110), small, font(FONT_MONO, 20), DIM, s['end'], 'mm')
    img.alpha_composite(sheet)
    out = img.convert('RGB')
    if s['fade'] < 0.999:
        out = Image.blend(Image.new('RGB', (W, H), (0, 0, 0)), out, s['fade'])
    return out


# ---------------------------------------------------------------- command line
def main():
    mode, cache = sys.argv[1], sys.argv[2]
    if mode == 'film':
        work, out, procs = pathlib.Path(sys.argv[3]), sys.argv[4], int(sys.argv[5])
        work.mkdir(parents=True, exist_ok=True); total = int(FILM_LENGTH * FPS); t0 = time.time()
        chunk = math.ceil(total / procs)
        jobs = [subprocess.Popen([sys.executable, __file__, 'range', cache, str(work), str(a), str(min(total, a + chunk) - 1)]) for a in range(0, total, chunk)]
        codes = [j.wait() for j in jobs]
        if any(codes):
            sys.exit(f'frame rendering failed: {codes}')
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-framerate', str(FPS), '-i', str(work / 'f%05d.jpg'), '-c:v', 'libx264', '-pix_fmt', 'yuv420p',
                        '-crf', '17', '-preset', 'slow', '-movflags', '+faststart', out], check=True)
        print(f'=== Summary === {total} frames in {time.time() - t0:.0f} s, film {out}')
        return
    cube = Cube(cache); outdir = pathlib.Path(sys.argv[3]); outdir.mkdir(parents=True, exist_ok=True)
    if mode == 'stills':
        t0 = time.time()
        for sec in sys.argv[4:]:
            render(cube, float(sec)).save(outdir / f'still_{float(sec):05.1f}.png')
        print(f'=== Summary === {len(sys.argv) - 4} stills, {(time.time() - t0) / (len(sys.argv) - 4):.2f} s each')
    elif mode == 'range':
        for f in range(int(sys.argv[4]), int(sys.argv[5]) + 1):
            render(cube, f / FPS).save(outdir / f'f{f:05d}.jpg', quality=95, subsampling=0)


if __name__ == '__main__':
    main()
