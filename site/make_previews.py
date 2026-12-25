"""Preview pictures for the start page, cut out of screenshots of the pages.

  python3 site/make_previews.py <film.mp4>
Reads site/previews/raw/*.png (1600 x 1000 screenshots taken with headless Chrome; not kept in the repository) and
writes site/previews/*.jpg: one card (800 x 500) per page, the wide first picture, and the poster of the film.
"""
import pathlib, subprocess, sys
from PIL import Image

OUT = pathlib.Path(__file__).resolve().parent / 'previews'; RAW = OUT / 'raw'
# the part of each screenshot that shows what the page is about (left, top, right, bottom in a 1600 x 1000 picture; 8:5)
CROPS = {'atlas': (60, 250, 1140, 925), 'solar-system-3d': (240, 90, 1360, 790), 'growth-map': (60, 250, 1150, 931), 'station-siting': (60, 375, 1060, 1000),
         'check-cube': (470, 190, 1570, 878)}
WIDE = ('solar-system-3d', (100, 102, 1500, 802), (1400, 700))


def cut(name, box, size, out):
    raw = RAW / f'{name}.png'
    if not raw.exists():
        return False
    im = Image.open(raw); k = im.size[0] / 1600
    im.crop(tuple(int(round(v * k)) for v in box)).resize(size, Image.Resampling.LANCZOS).convert('RGB').save(OUT / out, quality=86)
    return True


def main(film):
    missing = [n for n, box in CROPS.items() if not cut(n, box, (800, 500), ('cube' if n == 'check-cube' else n) + '.jpg')]
    if not cut(WIDE[0], WIDE[1], WIDE[2], 'solar-system-3d-wide.jpg'):
        missing.append('solar-system-3d (wide)')
    tmp = OUT / '_frame.png'
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-ss', '62', '-i', film, '-frames:v', '1', str(tmp)], check=True)
    Image.open(tmp).convert('RGB').resize((1280, 720), Image.Resampling.LANCZOS).save(OUT / 'film.jpg', quality=86); tmp.unlink()
    print('=== Summary === pictures:', sorted(x.name for x in OUT.glob('*.jpg')), '| missing screenshots:', missing or 'none')


if __name__ == '__main__':
    main(sys.argv[1])
