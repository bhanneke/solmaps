"""Voice-over for the promo film: timing from the spoken clips, then one film per voice.

  python3.12 voiceover.py timing <narration.json> <voice dir> <timing.json> <voice> [<voice> ...]
      every shot lasts as long as its sentence needs in the slowest voice (plus a pause), never shorter than in the silent film
  python3.12 voiceover.py mux <film.mp4> <narration.json> <voice dir> <timing.json> <out prefix> <voice> [<voice> ...]
      lays each voice under the film: <out prefix>-<voice>.mp4
"""
import json, subprocess, sys

STORY_CUTS = [0.0, 5.0, 8.5, 11.5, 19.5, 26.0, 32.6, 37.5, 48.0, 52.0]     # the shots of the silent film, in its own seconds
import os
LEAD, PAUSE = 0.6, float(os.environ.get('VOICE_PAUSE', 1.3))                # silence before a sentence and after it
MINBASE = float(os.environ.get('VOICE_MINBASE', 1.0))                       # below 1: a spoken shot may run faster than in the silent film


def duration(path):
    return float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', path], capture_output=True, text=True, check=True).stdout)


def timing(narration, vdir, out, voices):
    lines = json.load(open(narration)); cuts = [0.0]; starts = []
    for shot in range(len(STORY_CUTS) - 1):
        base = STORY_CUTS[shot + 1] - STORY_CUTS[shot]
        spoken = [k for k, l in enumerate(lines) if l['shot'] == shot]
        need = max((max(duration(f'{vdir}/{v}_{k}.wav') for v in voices) for k in spoken), default=0.0)
        length = max(base * MINBASE, LEAD + need + PAUSE) if spoken else base
        for k in spoken:
            starts.append({'line': k, 'at': round(cuts[-1] + LEAD, 3)})
        cuts.append(round(cuts[-1] + length, 3))
    json.dump({'story_cuts': STORY_CUTS, 'film_cuts': cuts, 'starts': starts, 'voices': voices}, open(out, 'w'), indent=1)
    print(f"=== Summary === film {cuts[-1]:.1f} s; shots {[round(b - a, 1) for a, b in zip(cuts, cuts[1:])]}")


def mux(film, narration, vdir, timing_path, prefix, voices):
    t = json.load(open(timing_path))
    for v in voices:
        cmd = ['ffmpeg', '-y', '-loglevel', 'error', '-i', film]; parts = []
        for n, s in enumerate(t['starts']):
            cmd += ['-i', f"{vdir}/{v}_{s['line']}.wav"]
            parts.append(f"[{n + 1}]adelay={int(s['at'] * 1000)}:all=1[a{n}]")
        mix = ''.join(f'[a{n}]' for n in range(len(t['starts'])))
        graph = ';'.join(parts) + f";{mix}amix=inputs={len(t['starts'])}:normalize=0,loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000,apad[a]"
        out = f'{prefix}-{v}.mp4'
        subprocess.run(cmd + ['-filter_complex', graph, '-map', '0:v', '-map', '[a]', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '160k', '-ac', '2', '-shortest',
                              '-movflags', '+faststart', out], check=True)
        print(f'{out}: {duration(out):.1f} s')
    print('=== Summary === voices laid under the film')


if __name__ == '__main__':
    if sys.argv[1] == 'timing':
        timing(sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5:])
    else:
        mux(sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5], sys.argv[6], sys.argv[7:])
