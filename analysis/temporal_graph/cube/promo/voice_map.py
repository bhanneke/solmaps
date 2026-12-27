"""Speaks the narration of the map part (narration_map.json) in one voice, and writes two files next to it:
timing_map.json (how long each sentence is) and scenes_full.json (the scene list for capture.mjs: each scene is
recorded as long as its sentence needs, plus a spare second and a half).

  KOKORO_MODULES=<node_modules with kokoro-js> python3.12 voice_map.py <this folder> <voice dir> <voice>

The film on the start page was spoken with VOICE_SPEED=1.0 (see build_film.sh).
"""
import json, pathlib, subprocess, sys

promo = pathlib.Path(sys.argv[1]); vdir = pathlib.Path(sys.argv[2]); voice = sys.argv[3]
lines = json.load(open(promo / 'narration_map.json'))
tmp = vdir / 'narr.json'; vdir.mkdir(parents=True, exist_ok=True)
json.dump([{'shot': k, 'text': l['text']} for k, l in enumerate(lines)], open(tmp, 'w'))
subprocess.run(['node', str(promo / 'voice.mjs'), str(tmp), str(vdir), voice], check=True, capture_output=True)
dur = lambda p: float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(p)], capture_output=True, text=True, check=True).stdout)

# what the page is told to do for each scene (its own tour steps where one fits), and how long to let it settle before recording
HOME = "$('btnAtlas').click(); tourClean(); openPanel(false); resetView(); "      # back to the plain map: leaves the network and launch-window views
RUN = {'overview': "await tourGo(0);", 'earth-mars': "await tourGo(1);", 'slingshot': "await tourGo(2);",
       'whole-network': HOME + "$('btnNet3').click(); openPanel(false);", 'network': "await tourGo(3);", 'live': "await tourGo(4);",
       'windows': "tourClean(); resetView(); $('btnWindows').click();", 'top': HOME + "controls.autoRotate = false; $('btnTop').click();"}
SETTLE = {'overview': 2.0, 'earth-mars': 3.0, 'slingshot': 1.2, 'whole-network': 4.0, 'network': 3.0, 'live': 4.5, 'windows': 3.5, 'top': 3.5}

scenes = []; out = []
for k, l in enumerate(lines):
    d = dur(vdir / f'{voice}_{k}.wav'); secs = round(0.6 + d + 1.0 + 1.5, 1)          # lead, sentence, pause, spare
    scenes.append({'name': l['scene'], 'run': RUN[l['scene']], 'settle': SETTLE[l['scene']], 'seconds': secs}); out.append(f"{l['scene']:14s} sentence {d:5.1f} s, scene {secs:5.1f} s")
plan = {'url': 'https://solmaps.deepspacestrategy.org/solar-system-3d.html', 'width': 1920, 'height': 1080,
        'ready': "typeof tourGo === 'function' && typeof controls !== 'undefined' && typeof FBR !== 'undefined'", 'style': '#tour{display:none!important}', 'warmup': 4, 'scenes': scenes}
json.dump(plan, open(promo / 'scenes_full.json', 'w'), indent=1)
json.dump({'voice': voice, 'durations': [dur(vdir / f'{voice}_{k}.wav') for k in range(len(lines))]}, open(promo / 'timing_map.json', 'w'), indent=1)
print('\n'.join(out)); print(f"=== Summary === {len(scenes)} scenes, {sum(s['seconds'] + s['settle'] for s in scenes):.0f} s of recording")
