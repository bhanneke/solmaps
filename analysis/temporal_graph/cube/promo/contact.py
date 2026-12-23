"""Contact sheet of stills, to review the film at a glance. Usage: python3.12 contact.py <stills dir> <out.png> [columns]"""
import pathlib, sys
from PIL import Image, ImageDraw

src, out = pathlib.Path(sys.argv[1]), sys.argv[2]
cols = int(sys.argv[3]) if len(sys.argv) > 3 else 3
files = sorted(src.glob('still_*.png'))
w, h = 640, 360
rows = (len(files) + cols - 1) // cols
sheet = Image.new('RGB', (cols * w, rows * h), (0, 0, 0))
for k, f in enumerate(files):
    im = Image.open(f).resize((w, h), Image.Resampling.LANCZOS)
    ImageDraw.Draw(im).text((8, 6), f.stem.replace('still_', '') + ' s', fill=(255, 255, 255))
    sheet.paste(im, ((k % cols) * w, (k // cols) * h))
sheet.save(out)
print(f'=== Summary === {len(files)} stills on {out}')
