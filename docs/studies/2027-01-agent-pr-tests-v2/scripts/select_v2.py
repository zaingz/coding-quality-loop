"""Build the v2 sample from prs/*.json.
Eligible PR (same file rule as v1): merged, created 2026-01-01..2026-12-15, file and commit
lists complete (<=100 files, <=60 commits), changes at least one non-test .py file, and adds
or modifies at least one test module (test_*.py or *_test.py under a test path).
Only the 200 most recently created merged PRs per repo are considered.
Agent PR: at least one verifiable agent signal (signals.py), exactly one agent named.
Human PR: no agent signal, no ambiguous AI mention, author is a user account (not a bot).
Agent sample: per repo and agent, the PER_AGENT most recent eligible PRs.
Human pool: every eligible human PR from the same repos (matched later by merge date)."""
import json,glob,os,re,sys,collections
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from signals import classify
CQL=os.environ.get('CQL_DIR','/tmp/cqlrepo')
sys.path.insert(0,CQL+'/skills/test-integrity-gate/scripts')
from test_integrity import is_test_path
PER_AGENT=int(os.environ.get('PER_AGENT','3'))
EXCLUDE_REPOS=set(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'exclude_repos.txt')).read().split()) if os.path.exists(os.path.join(os.path.dirname(os.path.abspath(__file__)),'exclude_repos.txt')) else set()
def files_ok(x):
    tests=[p for p,ct in x['files'] if ct!='DELETED' and p.endswith('.py') and is_test_path(p) and re.search(r'(^|/)(test_[^/]*|[^/]*_test)\.py$',p)]
    src=[p for p,ct in x['files'] if p.endswith('.py') and not is_test_path(p)]
    return tests,src
cand={}; sel={}; stats=collections.Counter(); elig_by=collections.Counter()
for f in sorted(glob.glob('prs/*.json')):
    repo=os.path.basename(f)[:-5].replace('__','/',1)
    if repo in EXCLUDE_REPOS: continue
    try: prs=json.load(open(f))[:200]
    except ValueError: print("unreadable",f); continue
    ag_by=collections.defaultdict(list); hum=[]
    for x in prs:
        stats['listed']+=1
        if x.get('nfiles') is None or x['nfiles']>100 or (x.get('ncommits') or 999)>60 or not x.get('merge'): stats['incomplete']+=1; continue
        tests,src=files_ok(x)
        if not (tests and src): continue
        ag,sig,amb=classify(x)
        url=f'https://github.com/{repo}/pull/{x["n"]}'
        rec={'repo':repo,'n':x['n'],'tests':tests,'src':src,'nfiles':x['nfiles'],'head':x['head'],'merge':x['merge'],'base_ref':x['base_ref'],
             'user':(x['author'] or {}).get('login'),'created':x['created'],'merged':x['merged'],'title':x['title'],'signal':sig,'agents':sorted(ag),'ambiguous':amb}
        if len(ag)==1:
            rec['group']='agent'; rec['agent']=next(iter(ag)); ag_by[rec['agent']].append(url); cand[url]=rec; stats['eligible agent']+=1; elig_by[rec['agent']]+=1
        elif len(ag)>1: stats['eligible, several agents named (dropped)']+=1
        elif amb: stats['eligible, ambiguous (dropped)']+=1
        elif (x['author'] or {}).get('__typename')!='User': stats['eligible, bot or missing author (dropped)']+=1
        else: rec['group']='human'; rec['agent']=''; hum.append(url); cand[url]=rec; stats['eligible human']+=1
    picked=[]
    for a,us in ag_by.items():
        us=sorted(us,key=lambda u:cand[u]['merged'],reverse=True)[:PER_AGENT]; picked+=us
    if picked:
        picked=sorted(picked,key=lambda u:cand[u]['merged'],reverse=True)
        sel[repo]={'agent':picked,'human':hum}
used={u for s in sel.values() for u in s['agent']+s['human']}
json.dump({u:cand[u] for u in used},open('candidates_v2.json','w'),indent=0)
json.dump(sel,open('selected_v2.json','w'),indent=1)
print(dict(stats)); print('eligible agent PRs by agent',dict(elig_by))
c=collections.Counter(cand[u]['agent'] for s in sel.values() for u in s['agent'])
print('selected agent PRs',sum(c.values()),dict(c),'repos',len(sel),'repos with >=1 human candidate',sum(1 for s in sel.values() if s['human']))
