"""Compare a fresh v1 rerun (fixed harness) with the published v1 results.csv.
Usage: compare_v1.py <published results.csv> <rerun study dir>"""
import csv,json,os,sys,collections,glob
pub={r['pr_url']:r for r in csv.DictReader(open(sys.argv[1]))}
RD=sys.argv[2]; C=json.load(open(RD+'/scripts/candidates_checked.json'))
def v(s):
    if 'verdict' in s: return 'could not run'
    r=s['results'][0]; o=r.get('old_code_with_proposed_tests') or {}; n=r.get('current_code') or {}
    if r.get('status')=='not_proven' and not o: return 'could not run'
    if o.get('state')=='timeout' or n.get('state')=='timeout' or n.get('exit_code')==5 or o.get('exit_code')==5: return 'could not run'
    if n.get('state')=='pass' and n.get('exit_code')==0 and o.get('state')=='fail': return 'discriminating'
    if n.get('state')=='pass' and o.get('state')=='pass': return 'non-discriminating'
    if n.get('state')=='fail': return 'fails on both' if o.get('state')=='fail' else 'passes old, fails new'
    return 'could not run'
rows=[]; ch=collections.Counter()
for u,p in pub.items():
    c=C[u]; tag=c['repo'].replace('/','__')+'__'+str(c['n']); sp=f'{RD}/logs/{tag}/summary.json'
    if not os.path.exists(sp): rows.append((u,p['verdict'],'not rerun','','')); continue
    s=json.load(open(sp)); nv=v(s); runs=[v({'results':[x]}) for x in s.get('results',[])] if 'results' in s else [nv]
    a=f'{RD}/logs/{tag}/action_report.json'; act=json.load(open(a)).get('overall','') if os.path.exists(a) else ''
    rt=(s.get('runtime_change') or {}).get('runtime_change','')
    rows.append((u,p['verdict'],nv,'stable' if len(set(runs))==1 else 'UNSTABLE '+','.join(runs),act,rt,' '.join(s.get('carried_config_files') or [])))
    ch[(p['verdict'],nv)]+=1
w=csv.writer(open(RD+'/v1_rerun_comparison.csv','w',newline=''))
w.writerow(['pr_url','v1_published_verdict','rerun_verdict','rerun_run1_vs_run2','action_overall','runtime_change','carried_config_files']); w.writerows(rows)
for k,n in sorted(ch.items()): print(k,n)
print('rerun verdicts',collections.Counter(r[2] for r in rows))
