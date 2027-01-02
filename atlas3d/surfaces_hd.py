"""Sharp surfaces for the close-ups of the 3D map: docs/surfaces/hd, loaded only when a visitor comes near a body.

python3 atlas3d/surfaces_hd.py <folder with the sources> [<output folder> [<width>]]

Sources (names as downloaded):
  8k_*.jpg (also the Sun), 4k_venus_atmosphere.jpg, 2k_uranus.jpg, 2k_neptune.jpg   Solar System Scope, CC BY 4.0, https://www.solarsystemscope.com/textures/
  mola.img     heights of Mars, 16 per degree: NASA MGS MOLA MEGDR megt90n000eb.img, PDS Geosciences Node
  ldem16.tif   heights of the Moon, 16 per degree: NASA LRO LOLA, ldem_16_uint.tif of the CGI Moon Kit, NASA Scientific Visualization Studio
The relief pictures hold the slope of the ground (a normal map). Slopes are drawn EXAG times as steep as they are, because real
ones are too gentle to see from a distance; very steep ones are held back so that no cliff turns black."""
import sys
from pathlib import Path
import numpy as np
from PIL import Image
Image.MAX_IMAGE_PIXELS = None
SRC = Path(sys.argv[1]); OUT = Path(sys.argv[2] if len(sys.argv) > 2 else Path(__file__).parent.parent / 'docs/surfaces/hd'); W = int(sys.argv[3]) if len(sys.argv) > 3 else 4096
OUT.mkdir(parents=True, exist_ok=True)
PICS = {'sun': ('8k_sun', 80), 'mercury': ('8k_mercury', 78), 'venus_atmosphere': ('4k_venus_atmosphere', 82), 'earth_daymap': ('8k_earth_daymap', 82), 'earth_clouds': ('8k_earth_clouds', 74), 'earth_night': ('8k_earth_nightmap', 78),
        'moon': ('8k_moon', 78), 'mars': ('8k_mars', 82), 'jupiter': ('8k_jupiter', 86), 'saturn': ('8k_saturn', 88), 'uranus': ('2k_uranus', 90), 'neptune': ('2k_neptune', 90)}
EXAG = {'mars': 6.0, 'moon': 2.6}


def mars_colour(im):
    """the source is far more orange than photographs of Mars: half the colour, a little lighter, toward butterscotch"""
    a = np.asarray(im).astype(float) / 255; g = a @ (.30, .59, .11); a = g[..., None] + (a - g[..., None]) * .56
    a = np.clip(a * (1.07, 1.10, .93), 0, 1) ** .88; return Image.fromarray((a * 255).astype('uint8'))


def relief(h, radius, exag):
    """heights in metres (row 0 = north, column 0 = 180 W) -> normal map, x east, y north"""
    n, m = h.shape; lat = (90 - (np.arange(n) + .5) * 180 / n) * np.pi / 180
    dy = np.pi * radius / n; dx = 2 * np.pi * radius * np.maximum(np.cos(lat), .08) / m
    east = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) / (2 * dx[:, None]); north = -np.gradient(h, dy, axis=0)
    s = np.hypot(east, north) * exag; k = np.where(s > 1e-9, 1.5 * np.tanh(s / 1.5) / np.maximum(s, 1e-9), 1) * exag
    v = np.stack([-east * k, -north * k, np.ones_like(h)], -1); v /= np.linalg.norm(v, axis=-1, keepdims=True)
    return Image.fromarray(np.clip(v * 127.5 + 127.5, 0, 255).astype('uint8'))


if __name__ == '__main__':
    for name, (src, q) in PICS.items():
        im = Image.open(SRC / f'{src}.jpg'); im = im.convert('L' if name == 'earth_clouds' else 'RGB'); w = min(W, im.width)
        if name == 'mars':
            im = mars_colour(im)
            if OUT.name == 'hd': im.resize((1024, 512), Image.LANCZOS).save(OUT.parent / 'mars.jpg', quality=88, optimize=True)      # the small one in the same colours
        im.resize((w, w // 2), Image.LANCZOS).save(OUT / f'{name}.jpg', quality=q, optimize=True, progressive=True)
    mars = np.roll(np.fromfile(SRC / 'mola.img', '>i2').reshape(2880, 5760).astype(float), 2880, 1)          # the file starts at 0 E, the picture at 180 W
    moon = np.asarray(Image.open(SRC / 'ldem16.tif')).astype(float) * .5                                     # half metres, zero longitude in the middle
    for name, h, radius in (('mars', mars, 3.3895e6), ('moon', moon, 1.7374e6)):
        w = min(W, 5760); im = relief(h, radius, EXAG[name]); im.resize((w, w // 2), Image.LANCZOS).save(OUT / f'{name}_relief.jpg', quality=84, subsampling=0, optimize=True, progressive=True)
    for f in sorted(OUT.glob('*.jpg')): print(f'{f.name:24s}{f.stat().st_size / 1e6:6.2f} MB  {Image.open(f).size}')
