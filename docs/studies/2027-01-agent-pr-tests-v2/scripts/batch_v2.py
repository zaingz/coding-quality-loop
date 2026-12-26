"""Run the v2 sample one repo at a time (JOBS repos in parallel).
Per repo: run the selected agent PRs first. Then, for each agent PR that ran cleanly
(verdict discriminating or non-discriminating), run the nearest-in-merge-date human PR
from the same repo; if that one does not run cleanly, try the next nearest, up to
HUMAN_TRIES times. Each human PR is used at most once. The pairing is written to
logs/<repo>__pairs.json. Clones and venvs are deleted when a repo is done."""
import os as _os
STUDY=_os.environ.get('STUDY_DIR', _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
WORK=_os.environ.get('WORK_DIR', '/tmp')
import subprocess,sys,json,os,shutil,time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from v2_repos import selected_repos
C=json.load(open(os.environ.get('CAND_CACHE',STUDY+'/scripts/candidates_run.json')))
sel=selected_repos(STUDY)
TRIES=int(os.environ.get('HUMAN_TRIES','3'))
def verdict(tag):
    p=f'{STUDY}/logs/{tag}/summary.json'
    if not os.path.exists(p): return None
    s=json.load(open(p))
    if 'verdict' in s: return 'could not run:'+s.get('reason','')[:60]
    r=s['results'][0]; o=(r.get('old_code_with_proposed_tests') or {}); n=(r.get('current_code') or {})
    if o.get('state')=='timeout' or n.get('state')=='timeout': return 'could not run:test run timed out'
    if r.get('status')=='not_proven' or o.get('state') is None: return 'could not run'
    if n.get('exit_code')==5 or o.get('exit_code')==5: return 'could not run'
    if n.get('state')=='pass' and n.get('exit_code')==0 and o.get('state') in ('pass','fail'): return 'clean'
    return 'fails at head'
def tag(u): return C[u]['repo'].replace('/','__')+'__'+str(C[u]['n'])

def write_if_changed(path, value, indent=None):
    data = json.dumps(value, indent=indent).encode()
    if not path.exists() or path.read_bytes() != data:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

def disk_guard():
    for _ in range(120):
        free=shutil.disk_usage(WORK).free/2**30
        if free>4.0: return
        # the uv cache grows by several GB per hour here; clearing it is the only big lever
        subprocess.run('uv cache clean -q',shell=True,timeout=900)
        time.sleep(30)

def work(repo):
    ran = False

    def runone(u):
        nonlocal ran
        if '--force' in sys.argv or not Path(STUDY, 'logs', tag(u), 'summary.json').exists():
            disk_guard()
            ran = True
            try:
                p = subprocess.run(['python3', STUDY+'/scripts/run_pr.py', u],
                                   capture_output=True, text=True, timeout=3600)
                out = p.stdout + p.stderr[-300:]
            except Exception as e:
                out = 'EXC ' + str(e)
            print(C[u]['group'], u, '|', out.strip().replace('\n', ' || ')[:240], flush=True)
        return verdict(tag(u))

    s=sel[repo]; pairs=[]; used=set(); install_broken=False
    for u in s['agent']:
        if install_broken:
            write_if_changed(Path(STUDY, 'logs', tag(u), 'summary.json'), {
                'verdict': 'could not run',
                'reason': 'skipped: install failed or tests timed out on an earlier PR in this repo',
            })
            continue
        v=runone(u)
        if v and v.startswith('could not run:') and ('install failed' in v or 'reinstall' in v or 'timed out' in v or 'too large' in v): install_broken=True
        if v!='clean': continue
        am=C[u]['merged']; tried=[]
        cands=sorted([h for h in s['human'] if h not in used],key=lambda h:abs(time.mktime(time.strptime(C[h]['merged'][:19],'%Y-%m-%dT%H:%M:%S'))-time.mktime(time.strptime(am[:19],'%Y-%m-%dT%H:%M:%S'))))
        match=None
        for h in cands[:TRIES]:
            used.add(h); hv=runone(h); tried.append([h,hv])
            if hv=='clean': match=h; break
        pairs.append({'agent':u,'human':match,'tried':tried})
    slug = repo.replace('/', '__')
    write_if_changed(Path(STUDY, 'logs', f'{slug}__pairs.json'), pairs, indent=1)
    if ran:
        subprocess.run(['rm', '-rf', '--', f'{WORK}/venvs/{slug}', f'{WORK}/repos/{slug}'])
    print('repo done',repo,len(pairs),sum(1 for p in pairs if p['human']),flush=True)

_todo = sel.keys()
_only = os.environ.get('ONLY_REPOS')
if _only:
    with open(_only) as f:
        allowed = set(json.load(f))
    _todo = [r for r in sel if r in allowed]
with ThreadPoolExecutor(int(os.environ.get('JOBS','3'))) as ex: list(ex.map(work,_todo))
