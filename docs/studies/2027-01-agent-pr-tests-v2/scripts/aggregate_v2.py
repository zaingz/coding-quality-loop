"""Read logs/ and write results.csv, per_test.csv and summary.json for v2.
PR verdict comes from CQL's checker (test_integrity.py) run; the second, independent run
is CQL's GitHub Action script (check_pr_tests.py), which also gives the per-test results."""
import os as _os
STUDY=_os.environ.get('STUDY_DIR', _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
import json,os,csv,glob,collections,re
C=json.load(open(os.environ.get('CAND_CACHE',STUDY+'/scripts/candidates_run.json'))); sel=json.load(open(STUDY+'/scripts/run_v2.json'))
LOGS=STUDY+'/logs'
def tag(u): return C[u]['repo'].replace('/','__')+'__'+str(C[u]['n'])
def last(t):
    l=[x.strip('= ') for x in (t or '').strip().splitlines() if x.strip('= ')]; return l[-1][:200] if l else ''
def verdict(s):
    if 'verdict' in s: return 'could not run',s.get('reason',''),None
    r=s['results'][0]; o=r.get('old_code_with_proposed_tests') or {}; n=r.get('current_code') or {}
    oe,ne=o.get('exit_code'),n.get('exit_code')
    if r.get('status')=='not_proven' and not o: return 'could not run',r.get('reason',''),r
    if o.get('state')=='timeout' or n.get('state')=='timeout': return 'could not run','test run timed out',r
    if ne==5 or oe==5: return 'could not run','no tests collected (exit 5)',r
    if n.get('state')=='pass' and ne==0 and o.get('state')=='fail': return 'discriminating','',r
    if n.get('state')=='pass' and o.get('state')=='pass': return 'non-discriminating','',r
    if n.get('state')=='fail':
        t=(n.get('stdout_tail','') or '')+(n.get('stderr_tail','') or '')
        el=[l.strip() for l in t.splitlines() if re.match(r'\s*(E\s|.*Error\b|FAILED|ERROR)',l)]
        return 'fails at head','at head: '+(' | '.join(dict.fromkeys(el))[:250] if el else last(t)),r
    return 'could not run',r.get('reason',''),r
import xml.etree.ElementTree as ET
def changed_all_skipped(lg,row):
    """True if the PR's changed tests produced no pass at the head: every one was skipped.
    Uses the Action's per-test results; where the Action did not run, the checker's head JUnit
    file, limited to the test functions the PR adds or edits (from tests.diff) when it can tell."""
    ap=os.path.join(lg,'action_report.json')
    if os.path.exists(ap):
        t=json.load(open(ap)).get('tests',[])
        return bool(t) and all(x['head']=='skipped' for x in t)
    heads=[f for f in glob.glob(lg+'/junit_1_*.xml') if 'test-integrity' not in f]
    if not heads: return False
    names=set(re.findall(r'(?m)^\+\s*(?:async\s+)?def (test\w*)',open(os.path.join(lg,'tests.diff')).read())) if os.path.exists(os.path.join(lg,'tests.diff')) else set()
    cases=[(tc.get('name','').split('[')[0],tc.find('skipped') is not None) for tc in ET.parse(heads[0]).iter('testcase')]
    sel=[sk for n,sk in cases if n in names] if names and any(n in names for n,_ in cases) else [sk for _,sk in cases]
    return bool(sel) and all(sel)
pairs={}
for f in glob.glob(LOGS+'/*__pairs.json'):
    for p in json.load(open(f)):
        pairs[p['agent']]=p
        if p['human']: pairs[p['human']]={'paired_with':p['agent']}
rows=[]; pertest=[]
# Old names of renamed repos: the same PRs also appear under the new name, so they are counted once.
RENAMED={'567-labs/instructor':'instructor-ai/instructor','jazzband/pip-tools':'pypa/pip-tools'}
sel={r:v for r,v in sel.items() if r not in RENAMED}
order=[u for r in sel for u in sel[r]['agent']]+[u for r in sel for u in sel[r]['human']]
for u in order:
    lg=os.path.join(LOGS,tag(u)); sp=os.path.join(lg,'summary.json')
    if not os.path.exists(sp): continue
    s=json.load(open(sp)); c=C[u]; v,reason,r=verdict(s)
    row={'group':c['group'],'agent':c['agent'],'repo':c['repo'],'pr_url':u,'title':c['title'],'agent_signal':'; '.join(c['signal']),'created_at':c['created'],'merged_at':c['merged'],
         'verdict':v,'reason':reason,'log_dir':'logs/'+tag(u),'source_files':' '.join(c['src']),'test_files':' '.join(c['tests']),'base_sha':s.get('base',''),'head_sha':c['head'],'command':s.get('cmd','')}
    if c['group']=='agent':
        p=pairs.get(u) or {}; row['paired_human']=p.get('human') or ''
    else:
        row['paired_human']=''; row['paired_agent']=(pairs.get(u) or {}).get('paired_with','')
    if r:
        o=r.get('old_code_with_proposed_tests') or {}; n=r.get('current_code') or {}
        row['old_result']=f"{last(o.get('stdout_tail'))} (exit {o.get('exit_code')})"; row['head_result']=f"{last(n.get('stdout_tail'))} (exit {n.get('exit_code')})"
        if v=='discriminating': row['old_failure_kind']='collection/import error' if o.get('exit_code') in (2,4) else 'test failures'
    rt=s.get('runtime_change') or {}
    row['runtime_change']={'code':'yes','annotations only':'annotations only','none':'no'}.get(rt.get('runtime_change'),'') if rt else ''
    codef=[f for f,k in (rt.get('files') or {}).items() if k in ('code change','added','deleted','unparseable')]
    if row['runtime_change']=='yes' and codef and all(re.match(r'(docs?|examples?|scripts|benchmarks?|tools|\.github)/',f) or f in ('setup.py','noxfile.py','conftest.py') for f in codef):
        row['runtime_change']='only outside the package (docs, examples, scripts, build files)'
    row['code_changed_files']=' '.join(codef)
    row['carried_config']=' '.join(s.get('carried_config_files') or [])
    cf=glob.glob(lg+'/carried_config_*.txt'); row['carried_config_actions']=' | '.join(sorted(set(open(cf[0]).read().strip().splitlines()))) if cf else ''
    ic=os.path.join(lg,'import_check.txt')
    if os.path.exists(ic):
        txt=open(ic).read(); bad=[w for w in txt.split() if 'OUTSIDE:' in w]
        row['isolation_check']=('PROBLEM: '+' '.join(bad)[:200]) if bad else f"ok ({txt.count('=INSIDE')} imports inside the tree under test)"
    ap=os.path.join(lg,'action_report.json')
    if os.path.exists(ap):
        try: a=json.load(open(ap))
        except Exception: a={}
        row['action_overall']=a.get('overall','')
        wide={n.split(': no test function changed directly')[0] for n in a.get('notes',[]) if ': no test function changed directly' in n}
        cnt=collections.Counter(t['verdict'] for t in a.get('tests',[]) if t['file'] not in wide)
        row['changed_tests_pass_at_head']=cnt['fails on base']+cnt['did not load on base']+cnt['passes on base']
        row['changed_tests_pass_on_old']=cnt['passes on base']
        if v in ('discriminating','non-discriminating'):
            wide={n.split(': no test function changed directly')[0] for n in a.get('notes',[]) if ': no test function changed directly' in n}
            for t in a.get('tests',[]):
                if t['file'] in wide: continue   # only fixtures/helpers changed in this file; its tests are not "changed tests"
                if t['verdict'] in ('fails on base','did not load on base','passes on base'):
                    pertest.append({'group':c['group'],'agent':c['agent'],'pr_url':u,'test':t['test'],'old':t['base'],'head':t['head'],'verdict':t['verdict']})
        av={'fails on base':'discriminating','passes on base':'non-discriminating'}.get(a.get('overall'),'no verdict')
        row['action_agrees']=('yes' if av==v else 'no') if v in ('discriminating','non-discriminating') else ''
    else: row['action_overall']='not run (repo needs custom paths)' if r else ''
    if v=='non-discriminating' and changed_all_skipped(lg,row):
        row['verdict']='could not run'; row['reason']="passes on both, but every changed test was skipped at the head in this sandbox (checker verdict: non-discriminating)"
        pertest[:]=[t for t in pertest if t['pr_url']!=u]
    rows.append(row)
fields=['group','agent','repo','pr_url','title','agent_signal','created_at','merged_at','verdict','old_failure_kind','old_result','head_result','reason','runtime_change','code_changed_files','carried_config','carried_config_actions',
 'action_overall','action_agrees','changed_tests_pass_at_head','changed_tests_pass_on_old','paired_human','paired_agent','isolation_check','source_files','test_files','base_sha','head_sha','command','log_dir']
with open(STUDY+'/results.csv','w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=fields,extrasaction='ignore'); w.writeheader(); w.writerows(rows)
with open(STUDY+'/per_test.csv','w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=['group','agent','pr_url','test','old','head','verdict']); w.writeheader(); w.writerows(pertest)
# summary
S={}
def tab(rs):
    c=collections.Counter(x['verdict'] for x in rs); clean=c['discriminating']+c['non-discriminating']
    nd=[x for x in rs if x['verdict']=='non-discriminating']
    return {'selected':len(rs),**dict(c),'clean':clean,'nd_rate':round(c['non-discriminating']/clean,3) if clean else None,
            'nd_with_runtime_code_change':sum(1 for x in nd if x['runtime_change']=='yes'),'nd_annotations_only':sum(1 for x in nd if x['runtime_change']=='annotations only'),'nd_no_code_change':sum(1 for x in nd if x['runtime_change']=='no'),'nd_code_outside_package':sum(1 for x in nd if x['runtime_change'].startswith('only outside')),
            'discriminating_by_import_error_only':sum(1 for x in rs if x.get('old_failure_kind')=='collection/import error')}
ag=[x for x in rows if x['group']=='agent']; hu=[x for x in rows if x['group']=='human']
S['agent']=tab(ag); S['human']=tab(hu)
S['by_agent']={a:tab([x for x in ag if x['agent']==a]) for a in sorted({x['agent'] for x in ag})}
# paired: agent clean with a clean human match
P=[(x,next(h for h in hu if h['pr_url']==x['paired_human'])) for x in ag if x['paired_human'] and any(h['pr_url']==x['paired_human'] for h in hu)]
S['pairs']={'n':len(P),'agent_nd':sum(1 for a,h in P if a['verdict']=='non-discriminating'),'human_nd':sum(1 for a,h in P if h['verdict']=='non-discriminating'),
 'both_nd':sum(1 for a,h in P if a['verdict']==h['verdict']=='non-discriminating'),'agent_only_nd':sum(1 for a,h in P if a['verdict']=='non-discriminating'!=h['verdict']),'human_only_nd':sum(1 for a,h in P if h['verdict']=='non-discriminating'!=a['verdict'])}
S['agent_clean_without_human_match']=sum(1 for x in ag if x['verdict'] in ('discriminating','non-discriminating') and not x['paired_human'])
# per test function: strip the parameter id; a function counts as passing on old only if every case passed on old
fn=collections.OrderedDict()
for t in pertest:
    k=(t['pr_url'],t['test'].split('[',1)[0])
    d=fn.setdefault(k,{'group':t['group'],'agent':t['agent'],'pr_url':t['pr_url'],'test_function':k[1],'cases':0,'cases_pass_on_old':0})
    d['cases']+=1; d['cases_pass_on_old']+=t['verdict']=='passes on base'
for d in fn.values(): d['passes_on_old']='yes' if d['cases_pass_on_old']==d['cases'] else 'no'
with open(STUDY+'/per_function.csv','w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=['group','agent','pr_url','test_function','cases','cases_pass_on_old','passes_on_old']); w.writeheader(); w.writerows(fn.values())
def pt(g,a=None):
    l=[t for t in fn.values() if t['group']==g and (a is None or t['agent']==a)]
    return {'functions':len(l),'pass_on_old':sum(1 for t in l if t['passes_on_old']=='yes'),'prs':len({t['pr_url'] for t in l}),'prs_with_any_pass_on_old':len({t['pr_url'] for t in l if t['passes_on_old']=='yes'}),
            'cases':sum(t['cases'] for t in l),'cases_pass_on_old':sum(t['cases_pass_on_old'] for t in l)}
S['per_test']={'agent':pt('agent'),'human':pt('human'),'by_agent':{a:pt('agent',a) for a in S['by_agent']}}
S['action_agreement']={g:collections.Counter(x.get('action_agrees','') for x in rows if x['group']==g) for g in ('agent','human')}
S['repos']={'agent_clean':len({x['repo'] for x in ag if x['verdict'] in ('discriminating','non-discriminating')}),'human_clean':len({x['repo'] for x in hu if x['verdict'] in ('discriminating','non-discriminating')})}
json.dump(S,open(STUDY+'/summary.json','w'),indent=1); print(json.dumps(S,indent=1))
