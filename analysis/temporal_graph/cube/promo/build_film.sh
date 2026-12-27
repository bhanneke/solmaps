#!/bin/sh
# Builds the film about solmaps (the one on the start page) from this folder and the recorded footage.
#
#   KOKORO_MODULES=<node_modules with kokoro-js> VOICE=<voice> sh build_film.sh <solmaps root with data/daily_final> <work dir>
#
# Needs python3.12 (numpy, scipy, Pillow), node, ffmpeg, the speech package, and the footage in footage/full and
# footage/retake. The footage is not in the repository: capture.mjs records it from the live 3D map
# (node capture.mjs scenes_full.json footage/full; a single scene again: node capture.mjs scenes_retake.json footage/retake).
# Written files: solmaps-film.mp4 and solmaps-film-web.mp4 in this folder. site/extras.py copies the web file into docs/film/.
set -e
P="$(cd "$(dirname "$0")" && pwd)"; ROOT="$1"; WORK="$2"; VOICE="${VOICE:-af_heart}"
export VOICE_SPEED=1.0 VOICE_PAUSE=0.9 VOICE_MINBASE=0.72      # the voice at its own pace, short pauses, spoken shots may run faster
mkdir -p "$WORK"
FOOTAGE="$P/footage/full"; [ -d "$P/footage/retake" ] && FOOTAGE="$FOOTAGE $P/footage/retake"
python3.12 "$P/prep.py" "$ROOT" "$WORK/cache40.npz" 40                                   # the cube: heatmap and best journeys for 40 places
python3.12 "$P/voice_map.py" "$P" "$WORK/voice_map" "$VOICE"                             # part 1, the map: voice and scene lengths
python3.12 "$P/mapfilm.py" frames "$P/narration_map.json" "$P/timing_map.json" "$WORK/map_frames" $FOOTAGE
python3.12 "$P/mapfilm.py" encode "$P/narration_map.json" "$P/timing_map.json" "$WORK/map_frames" "$WORK/voice_map" "$WORK/map_part.mp4"
node "$P/voice.mjs" "$P/narration_cube_full.json" "$WORK/voice_cube" "$VOICE"            # part 2, the cube: voice, timing, picture
python3.12 "$P/voiceover.py" timing "$P/narration_cube_full.json" "$WORK/voice_cube" "$P/timing_full.json" "$VOICE"
CUBE_TIMING="$P/timing_full.json" CUBE_VARIANT=solmaps python3.12 "$P/render.py" film "$WORK/cache40.npz" "$WORK/frames" "$WORK/cube_part.mp4" 10
python3.12 "$P/voiceover.py" mux "$WORK/cube_part.mp4" "$P/narration_cube_full.json" "$WORK/voice_cube" "$P/timing_full.json" "$WORK/cube_voiced" "$VOICE"
python3.12 "$P/join.py" "$WORK/map_part.mp4" "$WORK/cube_voiced-$VOICE.mp4" "$P/solmaps-film.mp4" "$P/solmaps-film-web.mp4"
python3.12 "$P/speech_times.py" "$P/solmaps-film.mp4"                                    # check: where speech starts, against the two timing files
