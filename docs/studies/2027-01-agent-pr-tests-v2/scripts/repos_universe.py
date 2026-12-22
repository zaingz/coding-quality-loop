# Build the repo universe: v1's hand list plus popular, recently active Python repos.
import json,subprocess,time,re,sys
v1=open(sys.argv[1]).read() if len(sys.argv)>1 else ''
v1=re.search(r'repos="""(.*?)"""',v1,re.S).group(1).split()
out={r:{'src':'v1 list'} for r in v1}
for q in ['language:python stars:>3000 pushed:>2026-11-01','language:python stars:1000..3000 pushed:>2026-11-01']:
  for page in range(1,11):
    p=subprocess.run(['gh','api','-X','GET','search/repositories','-f',f'q={q}','-f','sort=stars','-f','per_page=100','-f',f'page={page}'],capture_output=True,text=True)
    if p.returncode: print('err',p.stderr[:200],file=sys.stderr); time.sleep(30); continue
    d=json.loads(p.stdout)
    for x in d['items']:
      out.setdefault(x['full_name'],{'src':'search'}).update(stars=x['stargazers_count'],archived=x['archived'],fork=x['fork'],size_kb=x['size'])
    print(q,page,len(d['items']),d['total_count'],file=sys.stderr,flush=True)
    if len(d['items'])<100: break
    time.sleep(3)
json.dump(out,open('repo_universe.json','w'),indent=0)
print(len(out))
