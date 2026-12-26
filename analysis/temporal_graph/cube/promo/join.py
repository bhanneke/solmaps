"""The film about solmaps as one file: the map part (real footage, mapfilm.py) dissolves into the cube part (render.py, variant solmaps).

  python3.12 join.py <map part.mp4> <cube part.mp4> <out.mp4> [<web out.mp4>]
"""
import subprocess, sys

CROSS = 0.8


def duration(path):
    return float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', path], capture_output=True, text=True, check=True).stdout)


def main(a, b, out, web=None):
    d = duration(a)
    graph = (f'[0:v]fps=30,settb=AVTB,format=yuv420p[v0];[1:v]fps=30,settb=AVTB,format=yuv420p[v1];'
             f'[v0][v1]xfade=transition=fade:duration={CROSS}:offset={d - CROSS:.3f}[v];[0:a][1:a]acrossfade=d={CROSS}[au]')
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', a, '-i', b, '-filter_complex', graph, '-map', '[v]', '-map', '[au]',
                    '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '17', '-preset', 'slow', '-c:a', 'aac', '-b:a', '160k', '-movflags', '+faststart', out], check=True)
    if web:
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', out, '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '27', '-preset', 'slow',
                        '-c:a', 'aac', '-b:a', '128k', '-movflags', '+faststart', web], check=True)
    print(f'=== Summary === {out}: {duration(out):.1f} s (map part {d:.1f} s, cube part {duration(b):.1f} s)')


if __name__ == '__main__':
    main(*sys.argv[1:])
