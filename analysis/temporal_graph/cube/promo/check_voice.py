"""Check of a voiced film: where speech starts and stops (from the silences), against the shots it belongs to."""
import json, re, subprocess, sys
film, timing = sys.argv[1], json.load(open(sys.argv[2]))
out = subprocess.run(['ffmpeg', '-hide_banner', '-i', film, '-af', 'silencedetect=noise=-38dB:d=0.45', '-f', 'null', '-'], capture_output=True, text=True).stderr
ends = [float(x) for x in re.findall(r'silence_end: ([\d.]+)', out)]; starts = [float(x) for x in re.findall(r'silence_start: ([\d.]+)', out)]
cuts = timing['film_cuts']; rows = []
for s in timing['starts']:
    shot = max(i for i in range(len(cuts) - 1) if cuts[i] <= s['at'])
    heard = min((e for e in ends if e >= s['at'] - 0.3), default=None)          # speech begins where a silence ends
    stop = max((x for x in starts if x <= cuts[shot + 1] + 0.2), default=None)    # and the last silence before the cut begins where speech stopped
    rows.append(f"line {s['line']}: planned start {s['at']:6.1f}, heard from {heard:6.1f}, speech over by {stop:6.1f}, shot ends {cuts[shot + 1]:6.1f}")
vol = subprocess.run(['ffmpeg', '-hide_banner', '-i', film, '-af', 'volumedetect', '-vn', '-f', 'null', '-'], capture_output=True, text=True).stderr
rows += re.findall(r'(mean_volume: [-\d.]+ dB|max_volume: [-\d.]+ dB)', vol)
probe = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'stream=codec_name,codec_type,width,height,sample_rate,channels', '-of', 'csv=p=0', film], capture_output=True, text=True).stdout.split()
print('\n'.join(rows + ['streams: ' + ' | '.join(probe), '=== Summary === checked ' + film]))
