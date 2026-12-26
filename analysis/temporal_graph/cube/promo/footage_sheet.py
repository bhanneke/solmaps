"""Contact sheet of recorded footage: for every scene its first, middle and last frame; and how even the frame times are.
Usage: python3.12 footage_sheet.py <footage dir> <out.png>"""
import json, pathlib, sys
import numpy as np
from PIL import Image, ImageDraw
d = pathlib.Path(sys.argv[1]); idx = json.load(open(d / 'index.json')); frames = idx['frames']
scenes = []
for f in frames:
    if not scenes or scenes[-1][0] != f['scene']:
        scenes.append((f['scene'], []))
    scenes[-1][1].append(f)
w, h = 640, 360; sheet = Image.new('RGB', (3 * w, len(scenes) * h), (0, 0, 0)); lines = []
for r, (name, fs) in enumerate(scenes):
    t = np.array([f['t'] for f in fs]); gaps = np.diff(t) * 1000
    lines.append(f"{name}: {len(fs)} frames, {t[-1] - t[0]:.1f} s, gaps median {np.median(gaps):.0f} ms, longest {gaps.max():.0f} ms, over 80 ms: {(gaps > 80).sum()}")
    for c, k in enumerate((0, len(fs) // 2, len(fs) - 1)):
        im = Image.open(d / fs[k]['file']).convert('RGB').resize((w, h), Image.Resampling.LANCZOS); sheet.paste(im, (c * w, r * h))
    ImageDraw.Draw(sheet).text((8, r * h + 6), name, fill=(255, 90, 90))
sheet.save(sys.argv[2]); print('\n'.join(lines)); print('=== Summary === frame size', Image.open(d / frames[0]['file']).size)
