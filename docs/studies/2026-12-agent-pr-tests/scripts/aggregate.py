import os as _os
STUDY=_os.environ.get('STUDY_DIR', _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
WORK=_os.environ.get('WORK_DIR', '/tmp')
CQL=_os.environ.get('CQL_DIR', _os.path.join(WORK, 'cql'))
import json,os,re,csv,glob,subprocess
import xml.etree.ElementTree as ET
LOGS=STUDY+'/logs'; OUT=STUDY
c=json.load(open(_os.environ.get('CAND_CACHE', STUDY+'/scripts/candidates_checked.json')))
urls=[l.strip() for l in open(STUDY+'/scripts/selected.txt') if l.strip()]
extra=[l.strip() for l in open(STUDY+'/scripts/selected_extra.txt')] if os.path.exists(STUDY+'/scripts/selected_extra.txt') else []
def state(r,side):
    x=r.get(side) or {}; return x.get('state'), x.get('exit_code')
def junit(path):
    res={}
    if not os.path.exists(path): return None
    try: root=ET.parse(path).getroot()
    except Exception: return None
    for tc in root.iter('testcase'):
        name=tc.get('name',''); cls=tc.get('classname','')
        o='pass'
        for ch in tc:
            if ch.tag in('failure','error'): o='fail'
            elif ch.tag=='skipped': o='skip'
        res[(cls,name)]=o
    return res
def added_tests(lg):
    """Return set of (file_stem, class_or_None, test_name) for test functions whose def line is added in the PR diff."""
    p=os.path.join(lg,'tests.diff')
    out=set()
    if not os.path.exists(p): return out
    stem=None; cur=None
    for line in open(p,errors='replace'):
        line=line.rstrip('\n')
        if line.startswith('+++ '):
            path=line[4:].removeprefix('b/'); stem=os.path.basename(path)[:-3] if path.endswith('.py') else None; cur=None; continue
        if line.startswith('--- ') or line.startswith('diff ') or line.startswith('index '): continue
        if line.startswith('@@'):
            ctx=line.split('@@',2)[-1].strip(); m=re.match(r'class\s+(\w+)',ctx); cur=m.group(1) if m else None; continue
        if not line or line[0] not in ' +': continue
        body=line[1:]
        m=re.match(r'class\s+(\w+)',body)
        if m: cur=m.group(1); continue
        if re.match(r'(async\s+)?def\s',body) or (body and not body[0].isspace() and not body.startswith('@') and not body.startswith('#')): cur=None
        m=re.match(r'(\s*)(?:async\s+)?def\s+(test\w*)\s*\(',body)
        if m and line[0]=='+' and stem:
            out.add((stem, cur if m.group(1) else None, m.group(2)))
    return out
def is_added(key,add):
    cls,name=key; base=re.sub(r'\[.*$','',name); parts=cls.split('.')
    for stem,c,n in add:
        if n!=base: continue
        if c is None and parts[-1]==stem: return True
        if c is not None and len(parts)>=2 and parts[-1]==c and parts[-2]==stem: return True
    return False
rows=[]; pertest=[]
for u in urls+extra:
    cc=c[u]; tag=cc['repo'].replace('/','__')+'__'+str(cc['n']); lg=os.path.join(LOGS,tag)
    sp=os.path.join(lg,'summary.json')
    if not os.path.exists(sp): continue
    s=json.load(open(sp))
    row={'repo':cc['repo'],'pr_url':u,'title':cc['title'],'agent_signal':'; '.join(cc['signal']),'merged_at':cc['merged'],
         'source_files':' '.join(cc['src']),'test_files':' '.join(cc['tests']),'base_sha':s.get('base',''),'head_sha':cc['head'],'command':s.get('cmd',''),'log_dir':'logs/'+tag}
    note=json.load(open(os.path.join(lg,'note.json'))) if os.path.exists(os.path.join(lg,'note.json')) else {}
    if 'verdict' in s:
        row.update(verdict='could not run',reason=s.get('reason',''))
    else:
        verd=[];
        for r in s['results']:
            o,oe=state(r,'old_code_with_proposed_tests'); n,ne=state(r,'current_code')
            if r.get('status')=='not_proven' or o is None: v='could not run'
            elif o=='timeout' or n=='timeout': v='could not run'
            elif n=='pass' and ne==0 and o=='fail': v='discriminating'
            elif n=='pass' and o=='pass': v='non-discriminating'
            elif n=='fail' and o=='fail': v='fails on both'
            elif n=='fail' and o=='pass': v='passes old, fails new'
            else: v='could not run'
            if ne==5 or oe==5 and n=='fail': v='could not run'
            verd.append((v,o,oe,n,ne))
        v0=verd[0]
        row.update(verdict=v0[0],old_state=f'{v0[1]}(exit {v0[2]})',new_state=f'{v0[3]}(exit {v0[4]})',
                   run2_verdict=verd[1][0] if len(verd)>1 else '', stable='yes' if len(set(x[0] for x in verd))==1 else 'NO',
                   old_failure_kind=('collection/import error' if v0[2] in (2,4) else 'test failures' if v0[2]==1 else '') if v0[1]=='fail' else '')
        r=s['results'][0]
        if v0[0] in ('fails on both','passes old, fails new'):
            t=((r.get('current_code') or {}).get('stdout_tail','') or '')+((r.get('current_code') or {}).get('stderr_tail','') or '')
            el=[l.strip() for l in t.splitlines() if re.match(r'\s*(E\s|.*Error\b|FAILED|ERROR)',l)]
            row['reason']='at head: '+(' | '.join(dict.fromkeys(el))[:300] if el else t.strip().splitlines()[-1][:200] if t.strip() else '')
        if v0[0]=='could not run':
            row['reason']=(r.get('reason') or '')+' '+((r.get('current_code') or {}).get('stdout_tail','') or '')[-200:].replace('\n',' ')
        oldt=(r.get('old_code_with_proposed_tests') or {}).get('stdout_tail','').strip().splitlines()
        newt=(r.get('current_code') or {}).get('stdout_tail','').strip().splitlines()
        row['old_summary']=oldt[-1][:200] if oldt else ''; row['new_summary']=newt[-1][:200] if newt else ''
        # per test
        jo=[f for f in glob.glob(os.path.join(lg,'junit_1_test-integrity-*.xml'))]
        jn=os.path.join(lg,f'junit_1_{cc["repo"].replace("/","__")}.xml')
        old=junit(jo[0]) if jo else None; new=junit(jn)
        rd=WORK+'/repos/'+cc['repo'].replace('/','__')
        add=added_tests(lg)
        if new is not None and v0[0] in ('discriminating','non-discriminating'):
            a=[k for k in new if is_added(k,add) and new[k]=='pass']
            po=sum(1 for k in a if old and old.get(k)=='pass')
            fo=len(a)-po
            row['new_tests_passing_at_head']=len(a); row['new_tests_also_pass_on_old']=po; row['new_tests_fail_or_missing_on_old']=fo
            for k in a: pertest.append({'pr_url':u,'test':k[0]+'::'+k[1],'head':'pass','old':(old or {}).get(k,'not collected (collection error)')})
    ic=os.path.join(lg,'import_check.txt')
    if os.path.exists(ic):
        txt=open(ic).read()
        bad=[w for w in txt.split() if 'OUTSIDE:' in w]
        ins=txt.count('=INSIDE')
        row['isolation_check']=('PROBLEM: '+' '.join(bad)[:300]) if bad else f'ok: {ins} changed-module imports, all resolved inside the tree under test (missing-at-base modules raise ImportError)'
    else: row['isolation_check']='not checked (no importable changed module)'
    row.update(note)
    rows.append(row)
fields=['repo','pr_url','title','agent_signal','merged_at','verdict','old_state','new_state','old_failure_kind','run2_verdict','stable','new_tests_passing_at_head','new_tests_also_pass_on_old','new_tests_fail_or_missing_on_old','old_summary','new_summary','reason','source_files','test_files','base_sha','head_sha','command','log_dir','isolation_check','manual_note']
with open(os.path.join(OUT,'results.csv'),'w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=fields,extrasaction='ignore'); w.writeheader(); w.writerows(rows)
with open(os.path.join(OUT,'per_test.csv'),'w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=['pr_url','test','old','head']); w.writeheader(); w.writerows(pertest)
from collections import Counter
print(Counter(r['verdict'] for r in rows)); print('repos runnable',len({r['repo'] for r in rows if r['verdict']!='could not run'}))
print('unstable',[r['pr_url'] for r in rows if r.get('stable')=='NO'])
for r in rows: print(r['verdict'][:14].ljust(14),r.get('old_failure_kind','')[:10].ljust(10),r.get('new_tests_passing_at_head',''),r.get('new_tests_also_pass_on_old',''),r['pr_url'],(r.get('reason') or '')[:120])
