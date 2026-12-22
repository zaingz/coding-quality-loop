import os as _os
STUDY=_os.environ.get('STUDY_DIR', _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
WORK=_os.environ.get('WORK_DIR', '/tmp')
CQL=_os.environ.get('CQL_DIR', _os.path.join(WORK, 'cql'))
import subprocess,sys,json,os
from concurrent.futures import ThreadPoolExecutor
from collections import defaultdict
urls=[l.strip() for l in open(sys.argv[1]) if l.strip()]
c=json.load(open(_os.environ.get('CAND_CACHE', STUDY+'/scripts/candidates_checked.json')))
by=defaultdict(list)
for u in urls: by[c[u]['repo']].append(u)
import shutil,time
def disk_guard():
    # wait for free space; clean the uv cache if the disk is nearly full
    for _ in range(120):
        free=shutil.disk_usage(WORK).free/2**30
        if free>3.0: return
        if free<2.0: subprocess.run('uv cache prune -q',shell=True,timeout=600)
        time.sleep(30)
def work(repo):
    disk_guard()
    for u in by[repo]:
        tag=repo.replace('/','__')+'__'+str(c[u]['n'])
        if os.path.exists(f'{STUDY}/logs/{tag}/summary.json') and '--force' not in sys.argv: continue
        try: p=subprocess.run(['python3',STUDY+'/scripts/run_pr.py',u],capture_output=True,text=True,timeout=3600); out=p.stdout+p.stderr[-500:]
        except Exception as e: out='EXC '+str(e)
        print(u,'|',out.strip().replace('\n',' || ')[:300],flush=True)
    if '--keep' not in sys.argv:
        slug=repo.replace('/','__'); subprocess.run(f'rm -rf {WORK}/venvs/{slug} {WORK}/repos/{slug}',shell=True)
with ThreadPoolExecutor(int(os.environ.get('JOBS','2'))) as ex: list(ex.map(work,list(by)))
