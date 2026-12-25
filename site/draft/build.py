"""Draft of a new start page with a preview picture per page (not published; the live start page is site/index.html).

  python3.12 site/draft/build.py <film.mp4> [preview]
Makes the card pictures (800 x 500) from the page screenshots in site/previews/raw (1600 x 1000, taken with headless
Chrome), a poster and the cube card from the film, and writes site/draft/index.html: start.html inside a document
skeleton. With "preview" the links of the cards point to the live site, so the draft can be looked at on its own.
Reports which pictures are missing.
"""
import pathlib, subprocess, sys
from PIL import Image

HERE = pathlib.Path(__file__).resolve().parent; RAW = HERE.parent / 'previews' / 'raw'; OUT = HERE / 'previews'
LIVE = 'https://solmaps.deepspacestrategy.org/'
# the part of each screenshot that shows what the page is about (left, top, right, bottom in a 1600 x 1000 picture; 8:5)
CROPS = {'atlas': (60, 250, 1140, 925), 'solar-system-3d': (240, 90, 1360, 790), 'growth-map': (60, 250, 1150, 931), 'station-siting': (60, 375, 1060, 1000)}


def frame(film, second, path):
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-ss', str(second), '-i', film, '-frames:v', '1', str(path)], check=True)


def card(img, box, path):
    k = img.size[0] / 1600                                                  # a screenshot at another scale
    img = img.crop(tuple(int(round(v * k)) for v in box)).resize((800, 500), Image.Resampling.LANCZOS)
    img.convert('RGB').save(path, quality=86)


def main(film, preview=False):
    OUT.mkdir(exist_ok=True); missing = []
    tmp = OUT / '_frame.png'
    frame(film, 62, tmp); Image.open(tmp).convert('RGB').resize((1280, 720), Image.Resampling.LANCZOS).save(OUT / 'film.jpg', quality=86)
    shot = RAW / 'check-cube.png'                                           # the cube page as the browser draws it; without that picture, a frame of the film
    if shot.exists():
        card(Image.open(shot), (470, 190, 1570, 878), OUT / 'cube.jpg')
    else:
        frame(film, 106, tmp); card(Image.open(tmp).resize((1600, 900)), (450, 110, 1530, 785), OUT / 'cube.jpg')
    tmp.unlink(missing_ok=True)
    lead = RAW / 'solar-system-3d.png'                                      # the large first picture: the 3D map, wide
    if lead.exists():
        im = Image.open(lead); k = im.size[0] / 1600
        im.crop(tuple(int(round(v * k)) for v in (100, 102, 1500, 802))).resize((1400, 700), Image.Resampling.LANCZOS).convert('RGB').save(OUT / 'solar-system-3d-wide.jpg', quality=88)
    else:
        missing.append('solar-system-3d (wide)')
    for p, box in CROPS.items():
        raw = RAW / f'{p}.png'
        if raw.exists():
            card(Image.open(raw), box, OUT / f'{p}.jpg')
        else:
            missing.append(p)
    body = (HERE / 'start.html').read_text()
    if preview:
        for p in list(CROPS) + ['data', 'how-it-works', 'technical', 'status']:
            body = body.replace(f'href="{p}.html"', f'href="{LIVE}{p}.html"')
    (HERE / 'index.html').write_text('<!doctype html><html lang="en"><head><meta charset="utf-8">'
                                     '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover"></head><body>\n' + body + '\n</body></html>\n')
    print('=== Summary === pictures made:', sorted(x.name for x in OUT.glob('*.jpg')), '| missing screenshots:', missing or 'none')


if __name__ == '__main__':
    main(sys.argv[1], len(sys.argv) > 2)
