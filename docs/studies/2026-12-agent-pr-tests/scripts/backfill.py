import os as _os
STUDY=_os.environ.get('STUDY_DIR', _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
WORK=_os.environ.get('WORK_DIR', '/tmp')
CQL=_os.environ.get('CQL_DIR', _os.path.join(WORK, 'cql'))
import json,os,subprocess,shlex,glob
c=json.load(open(_os.environ.get('CAND_CACHE', STUDY+'/scripts/candidates_checked.json')))
sel=[l.strip() for l in open(STUDY+'/scripts/selected.txt') if l.strip()]
L=STUDY+'/logs'
running=subprocess.run("ps aux | grep run_pr.py | grep -v grep",shell=True,capture_output=True,text=True).stdout
done_repos={}
for u in sel:
    cc=c[u]; slug=cc['repo'].replace('/','__'); lg=f'{L}/{slug}__{cc["n"]}'; rd=f'{WORK}/repos/{slug}'
    s=f'{lg}/summary.json'
    done_repos.setdefault(cc['repo'],True)
    if not os.path.exists(s): done_repos[cc['repo']]=False; continue
    sm=json.load(open(s))
    if not os.path.exists(f'{lg}/tests.diff') and os.path.exists(rd) and sm.get('base'):
        o=subprocess.run(f'git diff {sm["base"]} {cc["head"]} -- '+' '.join(shlex.quote(t) for t in cc['tests']),shell=True,cwd=rd,capture_output=True,text=True).stdout
        open(f'{lg}/tests.diff','w').write(o)
        o=subprocess.run(f'git diff --stat {sm["base"]} {cc["head"]}',shell=True,cwd=rd,capture_output=True,text=True).stdout
        open(f'{lg}/pr_diffstat.txt','w').write(o)
for r,d in done_repos.items():
    slug=r.replace('/','__')
    if d and r not in running and os.path.exists(f'{WORK}/repos/{slug}'):
        print('cleanup',r); subprocess.run(f'rm -rf {WORK}/venvs/{slug} {WORK}/repos/{slug}',shell=True)
