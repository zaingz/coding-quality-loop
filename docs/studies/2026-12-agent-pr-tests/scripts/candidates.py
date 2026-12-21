import os as _os
STUDY=_os.environ.get('STUDY_DIR', _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
WORK=_os.environ.get('WORK_DIR', '/tmp')
CQL=_os.environ.get('CQL_DIR', _os.path.join(WORK, 'cql'))
import json,subprocess,sys,re,os
sys.path.insert(0,CQL+'/skills/test-integrity-gate/scripts')
from test_integrity import is_test_path
def api(path):
    p=subprocess.run(['gh','api','--paginate',path],capture_output=True,text=True)
    if p.returncode: return None
    t=p.stdout.replace('][',',')
    return json.loads(t)
def signal(pr):
    b=(pr.get('body') or ''); u=pr['user']['login']; sig=[]
    if u in ('Copilot',) or 'copilot-swe-agent' in u: sig.append('author:Copilot coding agent')
    if 'devin-ai-integration' in u: sig.append('author:devin-ai-integration[bot]')
    if re.search(r'Generated with \[?Claude Code',b): sig.append('body:Generated with Claude Code')
    if re.search(r'Co-Authored-By: Claude',b,re.I): sig.append('body:Co-Authored-By: Claude')
    if re.search(r'chatgpt\.com/codex',b): sig.append('body:chatgpt.com/codex task link')
    if 'devin.ai' in b and not any('devin' in x for x in sig): sig.append('body:devin.ai link')
    return sig
cache=json.load(open('cand_cache.json')) if os.path.exists('cand_cache.json') else {}
def check(url):
    if url in cache: return cache[url]
    m=re.match(r'https://github.com/([^/]+/[^/]+)/pull/(\d+)',url); repo,n=m.group(1),m.group(2)
    pr=api(f'repos/{repo}/pulls/{n}')
    if not pr: cache[url]={'ok':False,'why':'api'}; return cache[url]
    files=api(f'repos/{repo}/pulls/{n}/files') or []
    names=[(f['filename'],f['status']) for f in files]
    tests=[f for f,s in names if s!='removed' and f.endswith('.py') and is_test_path(f) and re.search(r'(^|/)(test_[^/]*|[^/]*_test)\.py$',f)]
    src=[f for f,s in names if f.endswith('.py') and not is_test_path(f)]
    r={'ok':bool(tests and src),'repo':repo,'n':int(n),'tests':tests,'src':src,'nfiles':len(names),
       'head':pr['head']['sha'],'merge':pr['merge_commit_sha'],'base_ref':pr['base']['ref'],'user':pr['user']['login'],
       'created':pr['created_at'],'merged':pr['merged_at'],'title':pr['title'],'body':(pr.get('body') or '')[:4000],'signal':signal(pr)}
    cache[url]=r; return r
if __name__=='__main__':
    urls=[l.strip() for l in open(sys.argv[1]) if l.strip()]
    for i,u in enumerate(urls):
        r=check(u)
        if i%20==0: json.dump(cache,open('cand_cache.json','w'))
        print(u,r.get('ok'),len(r.get('tests',[])),len(r.get('src',[])),flush=True)
    json.dump(cache,open('cand_cache.json','w'))
