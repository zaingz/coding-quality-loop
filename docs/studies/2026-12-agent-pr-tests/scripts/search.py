import json,subprocess,time,sys,urllib.parse
queries={
 'copilot':'author:app/copilot-swe-agent is:pr is:merged language:python created:>=2026-01-01',
 'claude_gen':'"Generated with Claude Code" is:pr is:merged language:python created:>=2026-01-01',
 'claude_coauthor':'"Co-Authored-By: Claude" is:pr is:merged language:python created:>=2026-01-01',
 'devin':'author:app/devin-ai-integration is:pr is:merged language:python created:>=2026-01-01',
 'codex':'label:codex is:pr is:merged language:python created:>=2026-01-01',
}
out={}
for k,q in queries.items():
    items=[]
    for page in range(1,11):
        for attempt in range(4):
            p=subprocess.run(['gh','api','-X','GET','search/issues','-f',f'q={q}','-f','per_page=100','-f',f'page={page}'],capture_output=True,text=True)
            if p.returncode==0: break
            print(k,page,'err',p.stderr[:150],file=sys.stderr); time.sleep(60)
        else: break
        d=json.loads(p.stdout); items+=d['items']
        print(k,page,len(d['items']),d['total_count'],file=sys.stderr)
        if len(d['items'])<100: break
        time.sleep(7)
    out[k]=[{'url':i['html_url'],'repo':i['repository_url'].split('repos/')[1],'title':i['title'],'user':i['user']['login'],'created':i['created_at'],'body':(i.get('body') or '')[:3000]} for i in items]
    json.dump(out,open('search_raw.json','w'))
    time.sleep(10)
