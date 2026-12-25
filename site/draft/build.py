"""Draft of a new start page with a preview picture per page (not published; the live start page is site/index.html).

  python3.12 site/draft/build.py <film.mp4>
Makes the preview pictures (800 x 500) from the page screenshots in site/previews/raw (taken with headless Chrome),
a poster and the cube picture from the film, and writes site/draft/index.html: start.html inside a document skeleton.
Reports which pictures are missing.
"""
import pathlib, subprocess, sys
from PIL import Image

HERE = pathlib.Path(__file__).resolve().parent; RAW = HERE.parent / 'previews' / 'raw'; OUT = HERE / 'previews'
PAGES = ['atlas', 'solar-system-3d', 'growth-map', 'station-siting', 'cube']


def frame(film, second, path):
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-ss', str(second), '-i', film, '-frames:v', '1', str(path)], check=True)


def card(img, path):
    """centre crop to 8:5, then 800 x 500"""
    w, h = img.size; tw = min(w, int(h * 8 / 5)); th = int(tw * 5 / 8)
    img = img.crop(((w - tw) // 2, (h - th) // 2, (w - tw) // 2 + tw, (h - th) // 2 + th)).resize((800, 500), Image.Resampling.LANCZOS)
    img.convert('RGB').save(path, quality=86)


def main(film):
    OUT.mkdir(exist_ok=True); missing = []
    tmp = OUT / '_frame.png'
    frame(film, 62, tmp); Image.open(tmp).convert('RGB').resize((1280, 720), Image.Resampling.LANCZOS).save(OUT / 'film.jpg', quality=86)
    for p in PAGES:
        raw = RAW / f'{p}.png'
        if raw.exists():
            card(Image.open(raw), OUT / f'{p}.jpg')
        elif p == 'cube':
            frame(film, 106, tmp); card(Image.open(tmp).crop((640, 150, 1920, 950)), OUT / 'cube.jpg')
        else:
            missing.append(p)
    tmp.unlink(missing_ok=True)
    body = (HERE / 'start.html').read_text()
    (HERE / 'index.html').write_text('<!doctype html><html lang="en"><head><meta charset="utf-8">'
                                     '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover"></head><body>\n' + body + '\n</body></html>\n')
    print('=== Summary === pictures made:', sorted(x.name for x in OUT.glob('*.jpg')), '| missing screenshots:', missing or 'none')


if __name__ == '__main__':
    main(sys.argv[1])
