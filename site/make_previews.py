"""Pictures for the start page.

  python3 site/make_previews.py [<frame of the film's footage, for the poster>]
Reads site/previews/raw/*.png (1600 x 1000 screenshots of the pages, taken with headless Chrome; not kept in the
repository) and writes one card (800 x 500) per page into site/previews. With a frame of the footage it also writes
the poster of the film on the start page (solmaps-film.jpg, 1280 x 720).
"""
import pathlib, sys
from PIL import Image

OUT = pathlib.Path(__file__).resolve().parent / 'previews'; RAW = OUT / 'raw'
# the part of each screenshot that shows what the page is about (left, top, right, bottom in a 1600 x 1000 picture; 8:5)
CROPS = {'atlas': (60, 250, 1140, 925), 'growth-map': (60, 250, 1150, 931), 'station-siting': (60, 375, 1060, 1000), 'check-cube': (470, 190, 1570, 878)}


def main(poster=None):
    missing = []
    for name, box in CROPS.items():
        raw = RAW / f'{name}.png'
        if not raw.exists():
            missing.append(name); continue
        im = Image.open(raw); k = im.size[0] / 1600
        im.crop(tuple(int(round(v * k)) for v in box)).resize((800, 500), Image.Resampling.LANCZOS).convert('RGB').save(OUT / (('cube' if name == 'check-cube' else name) + '.jpg'), quality=86)
    if poster:
        Image.open(poster).convert('RGB').resize((1280, 720), Image.Resampling.LANCZOS).save(OUT / 'solmaps-film.jpg', quality=88)
    print('=== Summary === pictures:', sorted(x.name for x in OUT.glob('*.jpg')), '| missing screenshots:', missing or 'none')


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else None)
