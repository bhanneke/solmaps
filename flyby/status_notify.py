"""Daily flyby status as a macOS notification, independent of any chat session. Runs flyby/status_flyby.sh, keeps the
full report in <run folder>/status/ (latest.txt plus one file per day), and shows two or three lines: what finished in
the last 24 hours, what runs on each machine and how far, and any problem. Started every morning by the LaunchAgent
com.solmaps.status. Run by hand: python3 status_notify.py"""
import datetime, pathlib, re, subprocess

HERE = pathlib.Path(__file__).resolve().parent
RUN = pathlib.Path.home() / 'Library' / 'Application Support' / 'solmaps-nights'
OUT = RUN / 'status'
NAMES = {'617': 'Patroclus', '21900': 'Orus', '11351': 'Leucus', '15094': 'Polymele', '3548': 'Eurybates', '4660': 'Nereus',
         '175706': '1996 FG3', '341843': '2008 EV5', '25143': 'Itokawa', '65803': 'Didymos', '99942': 'Apophis', '3': 'Juno',
         '24': 'Themis', '10': 'Hygiea', '2': 'Pallas', '162173': 'Ryugu', '101955': 'Bennu', '433': 'Eros', 'psyche': 'Psyche'}
name = lambda job: NAMES.get(job.replace('other_', ''), job.replace('other_', '').capitalize())

def summary(text):
    mac, mini = text.split('== Mac Mini')[0], text.split('== Mac Mini')[-1]
    done = [name(j) for j in re.findall(r' end (other_\w+) exit 0$', text, re.M)]
    problems = []
    for j, code in re.findall(r' end (other_\w+) exit (\d+)$', text, re.M):
        if code not in ('0', '143'):            # 143: stopped on purpose (tests, updates, low disk)
            problems.append(f'{name(j)} exit {code}')
    if 'COPY FAILED' in text: problems.append('copy to the Mini failed')
    if 'SET ASIDE' in text: problems.append('an origin was set aside after memory kills')
    if re.search(r'Docker does not answer \(3 checks\)', mac) and 'container: running' not in mac: problems.append('Docker on the laptop does not come up')
    m = re.search(r'disk free (\d+)Gi', mini)
    if m and int(m.group(1)) < 40: problems.append(f'Mini disk {m.group(1)} GB free')
    run = []
    m = re.search(r'container: running (other_\w+) cores=\d+; (\d+) routes, destination (\d+) of 29', mac)
    run.append(f'MacBook {name(m.group(1))} {m.group(2)} routes, {m.group(3)}/29' if m else 'MacBook idle')
    c = re.search(r'container: solmaps-(other_\w+)', mini); l = re.search(r': (\d+) routes, destination (\d+) of 29', mini)
    run.append(f'Mini {name(c.group(1))} {l.group(1)} routes, {l.group(2)}/29' if c and l else 'Mini idle')
    if 'container: none' in mini and 'waiting' not in mini.split('\n')[-6:]: problems.append('no job on the Mini')
    return (f"Finished: {', '.join(done) if done else 'none'}", ' · '.join(run), 'Problems: ' + ('; '.join(problems) if problems else 'none'))

def main():
    OUT.mkdir(exist_ok=True)
    r = subprocess.run(['/bin/zsh', str(HERE / 'status_flyby.sh')], capture_output=True, text=True, timeout=600)
    text = r.stdout + (('\n' + r.stderr) if r.stderr.strip() else '')
    (OUT / 'latest.txt').write_text(text); (OUT / f'{datetime.date.today()}.txt').write_text(text)
    done, run, prob = summary(text)
    esc = lambda s: s.replace('\\', '\\\\').replace('"', '\\"')
    subprocess.run(['osascript', '-e', f'display notification "{esc(run)}\n{esc(prob)}" with title "solmaps flyby search" subtitle "{esc(done)}"'])
    print(done, run, prob, sep='\n')

if __name__ == '__main__':
    main()
