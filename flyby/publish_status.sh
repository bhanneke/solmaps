#!/bin/zsh
# Rebuild the public status page (site/status.py) and push it to main, every morning (com.solmaps.publish.plist).
# Works in its own small clone outside iCloud; commits only the status files and never forces. Publishes nothing when the
# compute host gave no fresh state, so the page never shows old numbers under a new date.
RUN="$HOME/Library/Application Support/solmaps-nights"; REPO="$RUN/publish/solmaps"; PY=/usr/bin/python3
FILES=(site/status.json site/progress.json site/status.html docs/status.html docs/progress.json)
say() { print -r -- "$(date '+%Y-%m-%d %H:%M:%S') $*"; }
export GIT_TERMINAL_PROMPT=0
if [ ! -d "$REPO/.git" ]; then
  mkdir -p "$RUN/publish" && git clone -q --depth 1 --filter=blob:none --no-checkout https://github.com/bhanneke/solmaps.git "$REPO" || { say "clone failed"; exit 1; }
  git -C "$REPO" sparse-checkout set --no-cone /site/ /contrib/ /docs/status.html /docs/progress.json
fi
cd "$REPO" || exit 1
for try in 1 2 3 4 5; do                        # after waking up the network can take a few minutes
  [ $try -gt 1 ] && sleep 120
  git fetch -q --depth 1 origin main && git checkout -q -B main FETCH_HEAD && git reset -q --hard FETCH_HEAD || { say "try $try: no connection to GitHub"; continue; }
  $PY site/status.py > "$RUN/publish/last_run.txt" 2>&1 || { say "try $try: status.py failed"; tail -3 "$RUN/publish/last_run.txt"; continue; }
  $PY - <<'PY' || { say "try $try: compute host not reached, page left as it is"; continue; }
import json, sys, time
q = json.load(open('site/status.json')).get('queues', {})
sys.exit(0 if q.get('checked', '')[:10] == time.strftime('%Y-%m-%d') and len(q.get('done', {}).get('flyby', [])) > 30000 else 1)
PY
  $PY - <<'PY' || { say "page build failed"; exit 1; }
import pathlib, shutil
head = ('<!doctype html><html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover"></head><body>\n')     # as site/build_site.py
pathlib.Path('docs/status.html').write_text(head + pathlib.Path('site/status.html').read_text() + '\n</body></html>\n')
shutil.copy('site/progress.json', 'docs/progress.json')
PY
  git add -- $FILES
  git -c user.name="solmaps status" -c user.email="actions@users.noreply.github.com" commit -q -m "Status page: daily refresh $(date +%F)" || { say "nothing to commit"; exit 0; }
  if git push -q origin HEAD:main; then say "published $(git rev-parse --short HEAD)"; exit 0; fi
  say "try $try: push refused, starting over from the new main"
done
say "gave up after 5 tries; the page keeps its last version"; exit 1
