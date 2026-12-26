"""First part of the film about solmaps: real footage of the 3D map, cut to its voice-over, with captions.

The footage comes from capture.mjs (frames with their times, one folder per recording). Each scene lasts as long as its
sentence needs; scenes dissolve into each other; a caption stands at the lower left.

  python3.12 mapfilm.py frames <narration_map.json> <timing_map.json> <work dir> <footage dir> [<footage dir> ...]
      writes the frames of the part into <work dir> (a later footage folder replaces a scene of an earlier one)
  python3.12 mapfilm.py encode <narration_map.json> <timing_map.json> <work dir> <voice dir> <out.mp4>
      encodes the frames and lays the voice under them
  python3.12 mapfilm.py stills <narration_map.json> <timing_map.json> <out dir> <footage dir> [...]
      one picture from the middle of every scene, to look at
"""
import json, pathlib, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1920, 1080, 30
LEAD, PAUSE, CROSS, SKIP = 0.6, 1.0, 0.5, 0.25           # silence before and after a sentence; dissolve between scenes; start of a scene left out
INK, SUN, DIM = (226, 231, 240), (242, 184, 75), (141, 153, 176)
FONT_DIN = '/System/Library/Fonts/Supplemental/DIN Condensed Bold.ttf'
font = lambda size: ImageFont.truetype(FONT_DIN, size)
ez = lambda t: t * t * (3 - 2 * t)
seg = lambda t, a, b: min(1.0, max(0.0, (t - a) / (b - a)))
CAPTIONS = {
    'overview': ['solmaps: what it costs to travel', 'between 30 planets and asteroids,', 'on every day until 2100.'],
    'earth-mars': ['One route: Earth to Mars.', '5.7 km/s in its best launch windows.'],
    'slingshot': ['A slingshot past Mars', 'bends the path without fuel.'],
    'whole-network': ['The whole network:', '870 routes, computed for every day.'],
    'network': ['Seen from Earth:', 'close in time, or years away.'],
    'live': ['Real spacecraft in flight,', 'on their actual paths.'],
    'windows': ['For every route:', 'the good days to leave.'],
    'top': ['Every place circles the Sun', 'at its own speed.'],
}
ZOOM = {'whole-network': (1.5, 0.64, 0.47)}              # scenes shown enlarged: factor, and the point of the picture kept in place (x, y as shares)
PUSH = {'top': (1.3, (0.5, 0.5), (0.62, 0.47))}          # a slow push-in over the scene: final factor, a point of the footage, where it ends in the picture


def scenes(narration, timing, folders):
    lines = json.load(open(narration)); dur = json.load(open(timing))['durations']; shots = {}
    for folder in folders:                                 # a later folder replaces the scene of an earlier one
        idx = json.load(open(pathlib.Path(folder) / 'index.json'))
        for f in idx['frames']:
            shots.setdefault((folder, f['scene']), []).append(f)
    out = []; start = 0.0
    for k, l in enumerate(lines):
        folder = [fo for fo in folders if (fo, l['scene']) in shots][-1]; fr = shots[(folder, l['scene'])]
        length = LEAD + dur[k] + PAUSE
        t = np.array([f['t'] for f in fr]) - fr[0]['t']
        assert t[-1] >= SKIP + length - 0.3, (l['scene'], 'footage too short', t[-1], length)
        out.append(dict(name=l['scene'], folder=pathlib.Path(folder), files=[f['file'] for f in fr], t=t, start=start, length=length, voice_at=start + LEAD, k=k))
        start += length - CROSS
    return out, start + CROSS


def picture(sc, tau):
    """the footage of a scene at tau seconds into it"""
    i = int(np.argmin(np.abs(sc['t'] - (SKIP + tau))))
    im = Image.open(sc['folder'] / sc['files'][i]).convert('RGB')
    if im.size != (W, H):
        im = im.resize((W, H), Image.Resampling.LANCZOS)
    if sc['name'] in PUSH:
        z1, (sx, sy), (tx, ty) = PUSH[sc['name']]; e = ez(seg(tau, 0.5, sc['length']))
        z = 1 + (z1 - 1) * e; px, py = sx + (tx - sx) * e, sy + (ty - sy) * e; w, h = W / z, H / z
        x0 = min(max(sx * W - px * w, 0), W - w); y0 = min(max(sy * H - py * h, 0), H - h)
        im = im.crop((x0, y0, x0 + w, y0 + h)).resize((W, H), Image.Resampling.BICUBIC)
    if sc['name'] in ZOOM:
        z, cx, cy = ZOOM[sc['name']]; w, h = W / z, H / z
        x0 = min(max(cx * W - cx * w, 0), W - w); y0 = min(max(cy * H - cy * h, 0), H - h)
        im = im.crop((int(x0), int(y0), int(x0 + w), int(y0 + h))).resize((W, H), Image.Resampling.LANCZOS)
    return im


_shade = None
def shade():
    """a dark corner at the lower left, so the caption reads over any picture"""
    global _shade
    if _shade is None:
        y, x = np.mgrid[0:H, 0:W]
        a = np.clip(1 - x / 1150, 0, 1) ** 1.3 * np.clip((y - 560) / 420, 0, 1) ** 1.1
        _shade = Image.fromarray((np.clip(a, 0, 1) * 225).astype(np.uint8), 'L')
    return _shade


def frame(sc_list, total, tf):
    live = [s for s in sc_list if s['start'] <= tf < s['start'] + s['length']]
    base = picture(live[0], tf - live[0]['start'])
    if len(live) > 1:                                      # dissolve into the next scene
        nxt = live[1]; base = Image.blend(base, picture(nxt, tf - nxt['start']), ez(seg(tf, nxt['start'], nxt['start'] + CROSS)))
    img = base.convert('RGBA'); text = Image.new('RGBA', (W, H), (0, 0, 0, 0)); pen = ImageDraw.Draw(text); veil = 0.0
    for s in live:
        a = ez(seg(tf, s['start'] + 0.3, s['start'] + 0.8)) * (1 - ez(seg(tf, s['start'] + s['length'] - 0.7, s['start'] + s['length'] - 0.2)))
        if s['k'] == 0:
            a *= ez(seg(tf, 3.0, 3.7))                    # the first caption waits for the title to leave
        veil = max(veil, a)
        lines = CAPTIONS[s['name']]
        for k, ln in enumerate(lines):
            pen.text((96, H - 96 - (len(lines) - k) * 62), ln, font=font(54), fill=INK + (int(255 * a),))
    opening = 1 - ez(seg(tf, 2.6, 3.6))                    # the title over the first seconds
    if opening > 0.01:
        img = Image.blend(img, Image.new('RGBA', (W, H), (4, 6, 11, 255)), 0.62 * opening)
        pen.text((W / 2, H / 2 - 54), 'SOLMAPS', font=font(170), fill=INK + (int(255 * opening),), anchor='mm')
        pen.text((W / 2, H / 2 + 60), 'DEEP SPACE STRATEGY', font=font(40), fill=SUN + (int(255 * opening),), anchor='mm')
    if veil > 0.01:
        dark = Image.new('RGBA', (W, H), (4, 6, 11, 255)); dark.putalpha(shade().point([int(v * veil) for v in range(256)]))
        img.alpha_composite(dark)
    img.alpha_composite(text)
    out = img.convert('RGB')
    fade = ez(seg(tf, 0.0, 0.7))
    return out if fade > 0.999 else Image.blend(Image.new('RGB', (W, H), (0, 0, 0)), out, fade)


def main():
    mode, narration, timing = sys.argv[1:4]
    if mode == 'encode':
        work, vdir, out = pathlib.Path(sys.argv[4]), sys.argv[5], sys.argv[6]
        meta = json.load(open(work / 'part.json')); voice = json.load(open(timing))['voice']
        cmd = ['ffmpeg', '-y', '-loglevel', 'error', '-framerate', str(FPS), '-i', str(work / 'm%05d.jpg')]; parts = []
        for n, at in enumerate(meta['voice_at']):
            cmd += ['-i', f'{vdir}/{voice}_{n}.wav']; parts.append(f'[{n + 1}]adelay={int(at * 1000)}:all=1[a{n}]')
        graph = ';'.join(parts) + ';' + ''.join(f'[a{n}]' for n in range(len(parts))) + f'amix=inputs={len(parts)}:normalize=0,loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000,apad[a]'
        subprocess.run(cmd + ['-filter_complex', graph, '-map', '0:v', '-map', '[a]', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '17', '-preset', 'slow',
                              '-c:a', 'aac', '-b:a', '160k', '-ac', '2', '-shortest', '-movflags', '+faststart', out], check=True)
        print(f"=== Summary === {out}: {meta['total']:.1f} s")
        return
    sc, total = scenes(narration, timing, sys.argv[5:])
    out = pathlib.Path(sys.argv[4]); out.mkdir(parents=True, exist_ok=True)
    if mode == 'stills':
        for s in sc:
            frame(sc, total, s['start'] + s['length'] / 2).save(out / f"{s['k']}_{s['name']}.jpg", quality=90)
        frame(sc, total, 1.5).save(out / 'title.jpg', quality=90)
        print('=== Summary ===', len(sc), 'scenes,', f'{total:.1f} s:', ', '.join(f"{s['name']} {s['length']:.1f}" for s in sc))
        return
    n = int(total * FPS)
    for i in range(n):
        frame(sc, total, i / FPS).save(out / f'm{i:05d}.jpg', quality=93, subsampling=0)
    json.dump({'total': total, 'voice_at': [s['voice_at'] for s in sc], 'scenes': [[s['name'], s['start'], s['length']] for s in sc]}, open(out / 'part.json', 'w'))
    print(f'=== Summary === {n} frames, {total:.1f} s')


if __name__ == '__main__':
    main()
