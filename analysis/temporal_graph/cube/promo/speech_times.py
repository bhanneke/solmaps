"""Where speech starts and stops in a film (from its silences), to compare with the planned starts of the sentences
(timing_map.json for the map part, timing_full.json for the cube part).

  python3.12 speech_times.py <film.mp4>
"""
import re, subprocess, sys

out = subprocess.run(['ffmpeg', '-hide_banner', '-i', sys.argv[1], '-af', 'silencedetect=noise=-38dB:d=0.6', '-f', 'null', '-'], capture_output=True, text=True).stderr
ends = [float(x) for x in re.findall(r'silence_end: ([\d.]+)', out)]; starts = [float(x) for x in re.findall(r'silence_start: ([\d.]+)', out)]
print('speech begins at:', ' '.join(f'{e:.1f}' for e in ends))
print('speech stops at: ', ' '.join(f'{s:.1f}' for s in starts))
print('=== Summary ===', len(ends), 'stretches of speech')
