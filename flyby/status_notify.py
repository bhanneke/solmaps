"""Daily flyby status in a small window that stays until clicked, independent of any chat session. Runs flyby/status_flyby.sh,
keeps the full report in <run folder>/status/ (latest.txt plus one file per day), and writes a progress page (latest.html):
a bar per phase (first run of all origins, verification runs, the next data releases), every origin as done, running or
open, and finish dates projected from the pace of the last 14 days. The window shows what finished, what runs and any
problem, and opens the page. Started every morning by the LaunchAgent com.solmaps.status. By hand: python3 status_notify.py"""
import datetime, html, pathlib, re, subprocess

HERE = pathlib.Path(__file__).resolve().parent
RUN = pathlib.Path.home() / 'Library' / 'Application Support' / 'solmaps-nights'
OUT = RUN / 'status'
MINI = 'bjoernmacmini'
NAMES = {'617': 'Patroclus', '21900': 'Orus', '11351': 'Leucus', '15094': 'Polymele', '3548': 'Eurybates', '4660': 'Nereus',
         '175706': '1996 FG3', '341843': '2008 EV5', '25143': 'Itokawa', '65803': 'Didymos', '99942': 'Apophis', '3': 'Juno',
         '24': 'Themis', '10': 'Hygiea', '2': 'Pallas', '162173': 'Ryugu', '101955': 'Bennu', '433': 'Eros'}
def name(job):
    """display name of a job: other_433 -> Eros, other_earth_r1 -> Earth (run 2), returns_ceres_r2 -> Returns Ceres (run 3)"""
    m = re.match(r'(?:other_)?(.+?)(?:_r([12]))?$', job); base, r = m.group(1), m.group(2)
    n = NAMES.get(base, base.replace('_', ' ').capitalize())
    return n + (f' (run {int(r) + 1})' if r else '')
LINKS = {'roadmap': 'https://github.com/bhanneke/solmaps/blob/main/docs/ROADMAP.md',
         'zenodo': 'https://doi.org/10.5281/zenodo.24030356',
         'hf': 'https://huggingface.co/datasets/Deep-Space-Strategy/solmaps-transfers',
         'status': 'https://solmaps.deepspacestrategy.org/status.html'}

def summary(text):
    mac, mini = text.split('== Mac Mini')[0], text.split('== Mac Mini')[-1]
    done = [name(j) for j in re.findall(r' end (\w+) exit 0$', text, re.M)]
    problems = []
    for j, code in re.findall(r' end (\w+) exit (\d+)$', text, re.M):
        if code not in ('0', '143'):            # 143: stopped on purpose (tests, updates, low disk)
            problems.append(f'{name(j)} exit {code}')
    if 'COPY FAILED' in text: problems.append('copy to the Mini failed')
    if 'SET ASIDE' in text: problems.append('an origin was set aside after memory kills')
    if re.search(r'Docker does not answer \(3 checks\)', mac) and 'container: running' not in mac: problems.append('Docker on the laptop does not come up')
    m = re.search(r'disk free (\d+)Gi', mini)
    if m and int(m.group(1)) < 40: problems.append(f'Mini disk {m.group(1)} GB free')
    if 'container: none' in mini and 'waiting' not in mini: problems.append('no job on the Mini')
    return done, problems

def running(text):
    """{job: fraction done} for the job on each machine, from the status report"""
    mac, mini = text.split('== Mac Mini')[0], text.split('== Mac Mini')[-1]
    out = {}
    m = re.search(r'container: running (\w+) cores=\d+; \d+ routes, destination (\d+) of 29', mac)
    if m: out[m.group(1)] = ('MacBook', int(m.group(2)) / 29)
    c = re.search(r'container: solmaps-(\w+)', mini); l = re.search(r'routes, destination (\d+) of 29', mini)
    if c: out[c.group(1)] = ('Mini', int(l.group(1)) / 29 if l else 0)
    return out

def ssh(cmd):
    return subprocess.run(['ssh', '-o', 'ConnectTimeout=15', '-o', 'BatchMode=yes', '-o', f'UserKnownHostsFile={pathlib.Path.home()}/.ssh/known_hosts',
                           MINI, cmd], capture_output=True, text=True, timeout=120).stdout

def jobs(script):
    p = HERE / script
    return [l.split()[1] for l in p.read_text().splitlines() if l.startswith('run ')] if p.exists() else []

def runs():
    """every finished run on both machines: (job, machine, start, end); exit 0 only"""
    out, start = [], {}
    q = ssh("grep -E ' (start|end) [a-z0-9_]+' ~/solmaps-flyby/queue.log")
    nl = RUN / 'nights.log'
    for who, lines in (('Mini', q.splitlines()), ('MacBook', nl.read_text().splitlines() if nl.exists() else [])):
        for line in lines:
            m = re.match(r'(\S+ \S+) (start|end) (\w+)(?: exit (\d+))?(.*)$', line)
            if not m: continue
            t = datetime.datetime.fromisoformat(m.group(1))
            if m.group(2) == 'start': start[(who, m.group(3))] = t
            elif m.group(4) == '0' and 'VOID' not in m.group(5):
                out.append((m.group(3), who, start.get((who, m.group(3))), t))
    return out

def base(job):
    return re.sub(r'_(r\d+|vinf[\d.]+)$', '', job)

def progress(text):
    """phases with per-job states and projected finish dates. A job's size is the hours its origin took in a real run
    (at least 30 minutes; shorter ends are a machine finding the result already there); the pace is the size of the jobs
    really computed in the last 14 days, per day. Counting jobs instead overstated the pace: the reruns list starts with
    one-to-five-hour jobs, and on 2026-12-12 the Mini closed ten finished origins in five minutes each."""
    rs = runs(); run, now = running(text), datetime.datetime.now()
    ends = {}
    for j, who, t0, t in rs: ends.setdefault(j, (t, who))
    real = [(j, who, t0, t, (t - t0).total_seconds() / 3600) for j, who, t0, t in rs if t0 and (t - t0).total_seconds() >= 1800]
    size = {}
    for j, who, t0, t, h in sorted(real, key=lambda r: r[1] != 'Mini'):     # the Mini's hours first: it runs on all its cores
        size.setdefault(base(j), h)
    typical = sorted(size.values())[len(size) // 2] if size else 5.0
    hours = lambda j: size.get(base(j), typical)
    first = [j for j in jobs('run_more_mini.sh') if j.startswith('other_')]
    reruns = jobs('run_reruns_mini.sh')
    def states(js):
        return [(j, 'done' if j in ends else 'running' if j in run else 'open', 1.0 if j in ends else run[j][1] if j in run else 0.0,
                 ends[j][1] if j in ends else run[j][0] if j in run else '') for j in js]
    s1, s2 = states(first), states(reruns)
    counted = set(first) | set(reruns)
    w0, once = now - datetime.timedelta(days=14), {}
    for r in sorted(real, key=lambda r: r[3]): once.setdefault(r[0], r)     # a job both machines computed counts once
    def recent(who=None):                        # the share of each run that falls in the last 14 days
        return sum(hours(j) * max(0, (t - max(t0, w0)).total_seconds()) / (t - t0).total_seconds()
                   for j, w, t0, t, h in once.values() if t > w0 and j in counted and (who is None or w == who))
    pace_all = recent() / 14                     # hours of work a day, both machines
    pace_mini = recent('Mini') / 14
    left1 = sum(hours(j) * (1 - f) for j, _, f, _ in s1); left2 = sum(hours(j) * (1 - f) for j, _, f, _ in s2)
    eta1 = now + datetime.timedelta(days=left1 / pace_all) if pace_all else None
    if s1 and not left1: eta1 = max(ends[j][0] for j in first)     # phase 1 complete: the day it finished
    eta2 = (eta1 or now) + datetime.timedelta(days=left2 / pace_all) if pace_all else None   # both machines take verification runs (2026-12-07)
    progress.left = (left1, left2)
    return s1, s2, eta1, eta2, pace_all, pace_mini

def page(done, problems, text, prog):
    s1, s2, eta1, eta2, pace_all, pace_mini = prog
    h = html.escape
    day = lambda d: d.strftime('%a %d %b %Y') if d else 'not enough data yet'
    def bar(st):
        n = len(st) or 1; d = sum(1 for x in st if x[1] == 'done')
        k = sum(1 for x in st if x[1] == 'running'); r = sum(x[2] for x in st if x[1] == 'running')
        running_txt = f', {k} running' if k else ''
        return (f'<div class="bar"><span class="d" style="width:{100 * d / n:.1f}%"></span><span class="r" style="width:{100 * r / n:.1f}%"></span></div>'
                f'<p class="num">{d} of {len(st)} done{running_txt}, {100 * (d + r) / n:.0f}% of the work</p>')
    def tiles(st):
        return '<div class="tiles">' + ''.join(
            f'<span class="t {s}" title="{h(m)}">{h(name(j))}{f" <i>{100 * f:.0f}%</i>" if s == "running" else ""}</span>' for j, s, f, m in st) + '</div>'
    rel1 = eta1 + datetime.timedelta(days=5) if eta1 else None
    rel2 = eta2 + datetime.timedelta(days=5) if eta2 else None
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>solmaps progress</title><style>
:root{{--bg:#0b0f17;--card:#141a26;--rule:#263047;--ink:#e6e9ef;--dim:#8d99b0;--done:#3fb27f;--run:#f2b84b;--open:#3a4459}}
body{{font:15px/1.5 -apple-system,system-ui,sans-serif;margin:0;padding:24px 16px;background:var(--bg);color:var(--ink)}}
main{{max-width:920px;margin:0 auto}}h1{{font-size:22px;margin:0}}h2{{font-size:17px;margin:0 0 6px}}.when{{color:var(--dim);margin:2px 0 18px}}
section{{background:var(--card);border:1px solid var(--rule);border-radius:10px;padding:14px 16px;margin-bottom:14px}}
.bar{{display:flex;height:14px;background:var(--open);border-radius:7px;overflow:hidden}}.bar .d{{background:var(--done)}}.bar .r{{background:var(--run)}}
.num{{margin:6px 0 2px;color:var(--dim);font-size:13.5px}}.eta{{margin:4px 0 0}}.eta b{{color:var(--run)}}
.tiles{{display:flex;flex-wrap:wrap;gap:6px;margin-top:10px}}.t{{font-size:12.5px;padding:3px 8px;border-radius:12px;background:var(--open);color:var(--ink)}}
.t.done{{background:#1f4d3a}}.t.running{{background:#5a4416;outline:1px solid var(--run)}}.t i{{font-style:normal;color:var(--run)}}
.legend{{font-size:12.5px;color:var(--dim)}}.legend span{{display:inline-block;width:10px;height:10px;border-radius:2px;margin:0 4px 0 10px}}
ul{{margin:6px 0 0;padding-left:18px}}a{{color:#7fb6ff}}details pre{{background:#0b0f17;border:1px solid var(--rule);border-radius:8px;padding:10px;overflow:auto;font:12px/1.45 ui-monospace,Menlo,monospace;white-space:pre-wrap}}
</style></head><body><main>
<h1>solmaps flyby search</h1><p class="when">{h(datetime.datetime.now().strftime('%A %d %B %Y, %H:%M'))}</p>
<section><h2>Last 24 hours</h2><p>Finished: {h(', '.join(done) or 'none')}<br>Problems: {h('; '.join(problems) or 'none')}</p></section>
<section><h2>Phase 1 · first run of every origin</h2>{bar(s1)}<p class="eta">{"Finished" if all(x[1] == "done" for x in s1) else "Expected to finish"}: <b>{day(eta1)}</b></p>{tiles(s1)}
<p class="legend"><span style="background:var(--done)"></span>done<span style="background:var(--run)"></span>running<span style="background:var(--open)"></span>open · hover a tile for the machine</p></section>
<section><h2>Phase 2 · verification runs (second and third run of every window)</h2>{bar(s2)}<p class="eta">Expected to finish: <b>{day(eta2)}</b></p>{tiles(s2)}</section>
<section><h2>Next data releases (Zenodo and Hugging Face)</h2><ul>
<li><b>v0.3</b>, verified flyby routes (best of three runs, with the spread as a quality figure) and the search with a higher cap on the departure speed for 13 routes: after phase 2, around <b>{day(rel2)}</b>.</li></ul>
<p class="num">Current release: <a href="{LINKS['zenodo']}">v0.2 on Zenodo</a> (published 12 Dec 2026) · <a href="{LINKS['hf']}">Hugging Face</a> · <a href="{LINKS['roadmap']}">roadmap to v1.0</a> · <a href="{LINKS['status']}">public status page</a></p></section>
<p class="num">Dates follow the pace of the last 14 days: {pace_all:.1f} hours of computing a day on both machines ({pace_mini:.1f} on the Mini), with each job sized by the hours its origin took in its first run; {progress.left[1]:.0f} hours of verification runs are open; both take verification runs, the laptop from the end of the list. Release dates add about five days for audits and review.</p>
<details><summary class="num">Full report</summary><pre>{h(text)}</pre></details>
</main></body></html>"""

def main():
    OUT.mkdir(exist_ok=True)
    r = subprocess.run(['/bin/zsh', str(HERE / 'status_flyby.sh')], capture_output=True, text=True, timeout=600)
    text = r.stdout + (('\n' + r.stderr) if r.stderr.strip() else '')
    (OUT / 'latest.txt').write_text(text); (OUT / f'{datetime.date.today()}.txt').write_text(text)
    done, problems = summary(text)
    prog = progress(text)
    pg = OUT / 'latest.html'; pg.write_text(page(done, problems, text, prog))
    s1, _, eta1 = prog[0], prog[1], prog[2]
    d1 = sum(1 for x in s1 if x[1] == 'done')
    lines = [f"Finished: {', '.join(done) or 'none'}",
             ' · '.join(f'{m} {name(j)} {100 * f:.0f}%' for j, (m, f) in running(text).items()) or 'nothing running',
             f"First run: {d1} of {len(s1)} origins done" + (f", finished around {eta1:%d %b}" if eta1 else ''),
             'Problems: ' + ('; '.join(problems) or 'none')]
    print(*lines, sep='\n')
    # a window that stays until clicked (a banner vanished too fast to open, 2026-12-07); closes itself after 12 hours
    esc = lambda s: s.replace('\\', '\\\\').replace('"', '\\"')
    w = subprocess.run(['osascript', '-e', 'activate', '-e',
                        f'display dialog "{esc(chr(10).join(lines))}" with title "solmaps flyby search" '
                        f'buttons {{"Close", "Open progress"}} default button "Open progress" giving up after 43200'],
                       capture_output=True, text=True)
    if 'Open progress' in w.stdout:
        subprocess.run(['open', str(pg)])

if __name__ == '__main__':
    import sys
    if '--no-window' in sys.argv:                 # build the page only (tests)
        OUT.mkdir(exist_ok=True); r = subprocess.run(['/bin/zsh', str(HERE / 'status_flyby.sh')], capture_output=True, text=True, timeout=600)
        t = r.stdout; d, p = summary(t); pr = progress(t); (OUT / 'latest.html').write_text(page(d, p, t, pr))
        print(f'phase 1: {sum(1 for x in pr[0] if x[1] == "done")}/{len(pr[0])} done, eta {pr[2]}; phase 2: {sum(1 for x in pr[1] if x[1] == "done")}/{len(pr[1])}, eta {pr[3]}; pace {pr[4]:.2f}/{pr[5]:.2f}')
    else:
        main()
