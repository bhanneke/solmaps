"""Turn the raw maps into surfaces: areas no spacecraft has seen are filled with terrain of the same body, grey maps get the body's tint."""
import sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter
R, OUT = Path(sys.argv[1]), Path(sys.argv[2])
TINT = {"europa": (222, 208, 184), "ganymede": (176, 164, 148), "callisto": (140, 126, 110), "titan": (226, 170, 84), "enceladus": (236, 242, 248), "triton": (226, 208, 200), "pluto": (222, 196, 166), "charon": (176, 168, 164),
        "ceres": (150, 146, 140), "vesta": (178, 170, 156), "phobos": (150, 134, 120), "deimos": (168, 152, 134), "io": None}
SPAN = {"europa": .16, "ganymede": .24, "callisto": .26, "titan": .2, "enceladus": .12, "triton": .14, "pluto": .24, "charon": .16, "ceres": .14, "vesta": .16, "phobos": .16, "deimos": .12}
for n, tint in TINT.items():
    raw = np.asarray(Image.open(R / f"{n}.png").convert("RGB").resize((1024, 512), Image.LANCZOS)).astype(float)
    if tint is None:
        a = raw
    else:
        g = raw.mean(2); h = 512
        gap = np.zeros_like(g, bool)
        for bad in ((g > 250), (g < 9)):  # only blank areas that reach in from a pole
            for rows in (range(h), range(h - 1, -1, -1)):
                alive = np.ones(1024, bool)
                for y in rows:
                    alive &= bad[y]
                    if not alive.any(): break
                    gap[y] |= alive
        gap = np.asarray(Image.fromarray((gap * 255).astype("uint8")).filter(ImageFilter.MaxFilter(9))) > 0
        if n == "titan":  # small blank patches between the pictures: the mean of their surroundings
            hole = np.asarray(Image.fromarray(((g > 246) * 255).astype("uint8")).filter(ImageFilter.MaxFilter(7))) > 0; blur = lambda x: np.asarray(Image.fromarray(x.astype("float32"), "F").resize((64, 32), Image.BOX).resize((1024, 512), Image.BICUBIC))
            g = np.where(hole & ~gap, np.clip(blur(np.where(hole | gap, 0, g)) / np.maximum(blur((~(hole | gap)).astype(float)), .05), *np.percentile(g[~(hole | gap)], (30, 90))), g)
        ok = ~gap; low, high = np.percentile(g[ok], (2, 98)); v = np.clip((g - low) / (high - low), 0, 1)
        out = v.copy()
        for x in range(1024):  # mirror the seen terrain into the blank part, column by column
            ys = np.flatnonzero(ok[:, x])
            if not len(ys): continue
            t, b = ys[0], ys[-1]; seen = b - t + 1
            for y in list(range(0, t)) + list(range(b + 1, h)):
                k = (t - y) if y < t else (y - b); k = (k - 1) % (2 * seen); k = k if k < seen else 2 * seen - 1 - k
                out[y, x] = v[t + k if y < t else b - k, x]
        far = np.asarray(Image.fromarray((gap * 255).astype("uint8")).filter(ImageFilter.GaussianBlur(14))) / 255
        soft = np.asarray(Image.fromarray((out * 255).astype("uint8")).filter(ImageFilter.GaussianBlur(2.2))) / 255
        out = out * (1 - far) + (0.5 * v[ok].mean() + 0.5 * soft) * far
        lat = np.abs(np.linspace(-1, 1, h))[:, None]; pole = np.clip((lat - .9) / .1, 0, 1); out = out * (1 - pole) + out.mean(1, keepdims=True) * pole  # calm caps, no star of stripes
        s = SPAN[n]; m = out[64:448].mean(); a = np.clip(1 - s + (out - m) * s * 3.4, .12, 1.12)[..., None] * np.array(tint)
        if n == "triton": c = raw - g[..., None]; a += np.where(gap[..., None], 0, c) * .25
        print(n, "blank", round(gap.mean() * 100), "%")
    e = 24; w = np.linspace(0, 1, e)[None, :, None]; mid = (a[:, :1] + a[:, -1:]) / 2  # join left and right edge
    a[:, :e] = mid * (1 - w) + a[:, :e] * w; a[:, -e:] = a[:, -e:] * w[:, ::-1] + mid * (1 - w[:, ::-1])
    Image.fromarray(np.clip(a, 0, 255).astype("uint8")).resize((512, 256), Image.LANCZOS).save(OUT / f"{n}.jpg", quality=88)
