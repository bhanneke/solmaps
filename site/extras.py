"""Parts of the public site that the four tool builders do not make. build_site.py calls publish(); it also runs alone:

  python3 site/extras.py

- docs/previews/: the pictures of the start page (site/previews/*.jpg, made by site/make_previews.py)
- docs/film/solmaps.mp4: the film on the start page (analysis/temporal_graph/cube/promo/solmaps-film-web.mp4, made by
  capture.mjs, mapfilm.py, render.py and join.py in that folder)
- docs/cubing-the-circles/: the page "Cubing the circles" with its data and its film. Sources in
  analysis/temporal_graph/cube/: index.html; data.js and journeys/ (written by build_data.py);
  flights.js (written by build_flights.py); the film (promo/).
  Data and film are large and are not kept in the source folder of the repository: where a source is missing,
  the copy already in docs/ stays as it is.
Run alone it also writes docs/index.html from site/index.html, as build_site.py does.
"""
import pathlib, shutil


def wrap(html):
    """the pages in site/ are written without a document skeleton (as in build_site.py)"""
    head = ('<!doctype html><html lang="en"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover"></head><body>\n')
    return head + html + '\n</body></html>\n'


def copy(src, dst):
    """copy only when the content differs"""
    src, dst = pathlib.Path(src), pathlib.Path(dst)
    if dst.exists() and dst.stat().st_size == src.stat().st_size and dst.read_bytes() == src.read_bytes():
        return
    shutil.copy(src, dst)


def publish(root, docs):
    out = docs / 'previews'; out.mkdir(exist_ok=True)
    for f in sorted((root / 'site' / 'previews').glob('*.jpg')):
        copy(f, out / f.name)
    cube = root / 'analysis' / 'temporal_graph' / 'cube'; page = docs / 'cubing-the-circles'; page.mkdir(exist_ok=True)
    copy(cube / 'index.html', page / 'index.html')
    if (cube / 'data.js').exists() and (cube / 'journeys').is_dir():
        copy(cube / 'data.js', page / 'data.js'); (page / 'journeys').mkdir(exist_ok=True)
        for f in sorted((cube / 'journeys').glob('*.js')):
            copy(f, page / 'journeys' / f.name)
    if (cube / 'flights.js').exists():
        copy(cube / 'flights.js', page / 'flights.js')                       # the cheapest flight per route and year, for the cuts (build_flights.py)
    film = cube / 'promo' / 'cubing-the-circles-web-solmaps.mp4'
    if film.exists():
        copy(film, page / 'film.mp4')
    start = cube / 'promo' / 'solmaps-film-web.mp4'                     # the film on the start page
    if start.exists():
        (docs / 'film').mkdir(exist_ok=True); copy(start, docs / 'film' / 'solmaps.mp4')


if __name__ == '__main__':
    root = pathlib.Path(__file__).resolve().parent.parent
    (root / 'docs' / 'index.html').write_text(wrap((root / 'site' / 'index.html').read_text()))
    publish(root, root / 'docs')
    n = sum(1 for _ in (root / 'docs' / 'cubing-the-circles').rglob('*') if _.is_file())
    print(f"=== Summary === docs/index.html, {len(list((root / 'docs' / 'previews').glob('*.jpg')))} pictures, {n} files in docs/cubing-the-circles")
