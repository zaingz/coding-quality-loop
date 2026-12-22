# For each repo, list merged PRs created in the window (most recent first), with author, body,
# commit messages and changed files, via GraphQL (read-only). Compact form in prs/<owner>__<repo>.json.
# Page 1 (40 PRs) for every repo; up to MAXPAGES (5) pages for repos where page 1 had an agent signal.
import json,subprocess,sys,os,time
from signals import classify
Q='''query($o:String!,$n:String!,$c:String){repository(owner:$o,name:$n){pullRequests(states:MERGED,first:40,after:$c,orderBy:{field:CREATED_AT,direction:DESC}){pageInfo{hasNextPage endCursor}
nodes{number title body createdAt mergedAt headRefName baseRefName headRefOid mergeCommit{oid} author{__typename login}
commits(first:60){totalCount nodes{commit{message author{user{login}}}}}
files(first:100){totalCount nodes{path changeType}}}}}}'''
SINCE,UNTIL='2026-01-01','2026-12-15T23:59:59Z'; MAXPAGES=int(os.environ.get('MAXPAGES','5'))
def compact(x):
    return {'n':x['number'],'title':x['title'],'body':(x['body'] or '')[:6000],'created':x['createdAt'],'merged':x['mergedAt'],
            'head_ref':x['headRefName'],'base_ref':x['baseRefName'],'head':x['headRefOid'],'merge':(x['mergeCommit'] or {}).get('oid'),
            'author':x['author'] or {},'ncommits':(x['commits'] or {}).get('totalCount'),
            'commits':[{'message':c['commit']['message'][:3000],'author_login':((c['commit']['author'] or {}).get('user') or {}).get('login')} for c in (x['commits'] or {}).get('nodes',[])],
            'nfiles':(x['files'] or {}).get('totalCount'),'files':[(f['path'],f['changeType']) for f in (x['files'] or {}).get('nodes',[])]}
def run(repo):
    try: _run(repo)
    except Exception as e: print('fail',repo,repr(e)[:150],flush=True)
def _run(repo):
    o,n=repo.split('/'); out=[]; cur=None; path=f'prs/{o}__{n}.json'
    if os.path.exists(path): return
    for page in range(MAXPAGES):
        args=['gh','api','graphql','-f',f'query={Q}','-F',f'o={o}','-F',f'n={n}']
        if cur: args+=['-F',f'c={cur}']
        for a in range(4):
            p=subprocess.run(args,capture_output=True,text=True)
            if p.returncode==0: break
            if 'Could not resolve' in p.stdout+p.stderr: break
            time.sleep(15*(a+1))
        if p.returncode: print('fail',repo,(p.stdout+p.stderr)[:150],flush=True); break
        try: d=json.loads(p.stdout)['data']['repository']['pullRequests']
        except Exception: print('fail',repo,p.stdout[:150],flush=True); break
        stop=False
        for x in d['nodes']:
            if x['createdAt']<SINCE: stop=True; break
            if x['createdAt']>UNTIL: continue
            out.append(compact(x))
        if page==0 and not any(classify(x)[0] for x in out): stop=True
        if stop or not d['pageInfo']['hasNextPage']: break
        cur=d['pageInfo']['endCursor']
    os.makedirs('prs',exist_ok=True); json.dump(out,open(path,'w'))
    print(repo,len(out),sum(1 for x in out if classify(x)[0]),flush=True)
if __name__=='__main__':
    from concurrent.futures import ThreadPoolExecutor
    repos=[l.strip() for l in open(sys.argv[1]) if l.strip()]
    with ThreadPoolExecutor(10) as ex: list(ex.map(run,repos))
