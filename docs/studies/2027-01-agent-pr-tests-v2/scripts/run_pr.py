import os as _os
STUDY=_os.environ.get('STUDY_DIR', _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
WORK=_os.environ.get('WORK_DIR', '/tmp')
CQL=_os.environ.get('CQL_DIR', _os.path.join(WORK, 'cql'))
import json,subprocess,sys,os,re,shlex,time
os.environ['PIP_NO_CACHE_DIR']='1'
CARRY=os.environ.get('CARRY_CONFIG','1')!='0'
CFG_FILES=('pyproject.toml','setup.cfg','tox.ini','pytest.ini','conftest.py')
CHECKER=CQL+'/skills/test-integrity-gate/scripts/test_integrity.py'
LOGS=STUDY+'/logs'
cache=json.load(open(_os.environ.get('CAND_CACHE', STUDY+'/scripts/candidates_run.json')))
cfg=json.load(open(STUDY+'/scripts/repo_cfg.json')) if os.path.exists(STUDY+'/scripts/repo_cfg.json') else {}
def sh(c,cwd=None,timeout=900):
    p=subprocess.run(c,shell=True,cwd=cwd,capture_output=True,text=True,errors='replace',timeout=timeout)
    return p.returncode,p.stdout+p.stderr
def pkg_root(repo_dir,src):
    # return (pythonpath_dir, top_package) for a src file
    parts=src.split('/'); i=len(parts)-1
    d=os.path.join(repo_dir,*parts[:-1])
    if not os.path.exists(os.path.join(d,'__init__.py')):
        return ('src' if parts[0]=='src' else '.'), (parts[-1][:-3] if len(parts)==1 or (parts[0]=='src' and len(parts)==2) else None)
    while i>0 and os.path.exists(os.path.join(repo_dir,*parts[:i],'__init__.py')): i-=1
    return '/'.join(parts[:i+1][:-1]) or '.', parts[i] if i < len(parts) else None
def main(url,rerun=int(os.environ.get('CHECKER_RUNS','2'))):
    c=cache[url]; repo=c['repo']; n=c['n']; slug=repo.replace('/','__')
    rc=cfg.get(repo,{})
    rd=f'{WORK}/repos/{slug}'; venv=f'{WORK}/venvs/{slug}'
    tag=f'{slug}__{n}'; lg=os.path.join(LOGS,tag); os.makedirs(lg,exist_ok=True)
    log=open(os.path.join(lg,'setup.log'),'a')
    def L(*a):
        print(*a,file=log,flush=True)
    if not os.path.exists(rd):
        r,o=sh(f'git clone -q --filter=blob:none https://github.com/{repo} {rd}',timeout=1800); L('clone',r,o[-500:])
    r,o=sh(f'git fetch -q origin pull/{n}/head:refs/study/pr{n} {c["merge"]}',rd); L('fetch',r,o[-500:])
    if r: 
        r,o=sh(f'git fetch -q origin pull/{n}/head:refs/study/pr{n}',rd); L('fetch2',r,o[-300:])
    r,base=sh(f'git merge-base refs/study/pr{n} {c["merge"]}^1',rd)
    base=base.strip()
    if r or not re.fullmatch(r'[0-9a-f]{40}',base):
        r,base=sh(f'git merge-base refs/study/pr{n} origin/{c["base_ref"]}',rd); base=base.strip()
    L('base',base,'head',c['head'])
    r,o=sh(f'git diff --name-only {base} {c["head"]}',rd)
    changed_all=[x for x in o.split() if x]
    cfgs=[x for x in changed_all if os.path.basename(x) in CFG_FILES]
    L('changed test-config candidates',cfgs,'carry' if CARRY else 'carry disabled')
    sh('git reset -q --hard && git clean -qfdx',rd)
    r,o=sh(f'git checkout -q --detach {c["head"]}',rd); L('checkout',r,o[-300:])
    if r: return {'verdict':'could not run','reason':'checkout failed'}
    # setup env
    if not os.path.exists(venv):
        r,o=sh(f'uv venv -q -p {rc.get("py","3.12")} {venv}'); L('venv',r,o)
    if 'cwd' not in rc:
        d=os.path.dirname(c['tests'][0])
        while d and not any(os.path.exists(os.path.join(rd,d,f)) for f in ('pyproject.toml','setup.py','setup.cfg')): d=os.path.dirname(d)
        if d: rc=dict(rc,cwd=d)
    pd=os.path.join(rd,rc.get('cwd',''))
    inst=rc.get('install')
    attempts=[inst] if inst else []
    if inst is None:
        extras=[]
        pp=os.path.join(pd,'pyproject.toml'); txt=open(pp).read() if os.path.exists(pp) else ''
        for e in ['test','tests','testing','dev']:
            if re.search(rf'^\s*"?{e}"?\s*=\s*\[',txt,re.M): extras.append(e)
        groups=[e for e in ['test','tests','dev'] if re.search(r'\[dependency-groups\]',txt) and re.search(rf'^\s*"?{e}"?\s*=\s*\[',txt,re.M)]
        tgt='.' + (f'[{",".join(extras)}]' if extras and '[project.optional-dependencies]' in txt else '')
        reqs=[f for f in os.listdir(pd) if re.match(r'requirements.*(test|dev).*\.txt$',f)]
        g=' '.join(f'--group {x}' for x in groups)
        if (os.path.exists(os.path.join(pd,'uv.lock')) or os.path.exists(os.path.join(rd,'uv.lock'))) and '[project]' in txt:
            attempts.append(f'UV_PROJECT_ENVIRONMENT={venv} uv sync -q --frozen --all-groups --inexact && uv pip install -q pytest')
            attempts.append(f'UV_PROJECT_ENVIRONMENT={venv} uv sync -q --frozen {g} --inexact && uv pip install -q pytest')
        attempts.append(f'uv pip install -q -e "{tgt}" {g} "pytest<9" ' + ' '.join(f'-r {f}' for f in reqs))
        attempts.append(f'uv pip install -q -e "{tgt}" {g} pytest ' + ' '.join(f'-r {f}' for f in reqs))
    for inst in attempts:
        inst=inst.replace('{venv}',venv)
        r,o=sh(f"export VIRTUAL_ENV={venv} UV_SYSTEM_CERTS=1; {inst}",pd,timeout=900); L('install',inst,r,o[-3000:])
        if r==0: break
    if r==0 and rc.get('extra'):
        r,o=sh(f"export VIRTUAL_ENV={venv} UV_SYSTEM_CERTS=1; uv pip install -q {rc['extra']}",pd,timeout=900); L('extra',rc['extra'],r,o[-1000:])
    if r==0:
        r3,o3=sh(f'du -sm {venv}'); mb=int((o3.split() or ['0'])[0]) if r3==0 else 0
        L('venv size MB',mb)
        if mb>3000: sh(f'rm -rf {venv}'); return {'verdict':'could not run','reason':f'environment too large for the sandbox ({mb} MB venv, heavy dependencies)','base':base}
    if r==0 and not rc.get('keep_editable'):
        r2,o2=sh(f"export VIRTUAL_ENV={venv} UV_SYSTEM_CERTS=1; uv pip install -q --no-deps --reinstall --no-build-isolation . || uv pip install -q --no-deps --reinstall .",pd,timeout=900); L('non-editable reinstall',r2,o2[-1500:])
        if r2: return {'verdict':'could not run','reason':'non-editable reinstall of project failed: '+(o2.strip().splitlines() or [''])[-1][:200],'base':base}
    if r: return {'verdict':'could not run','reason':('install failed: '+o.strip().splitlines()[-1][:200]) if o.strip() else 'install failed','base':base}
    # pythonpath
    if 'pythonpath' in rc: ppath=rc['pythonpath']; pkg=rc.get('pkg')
    else:
        roots={}
        for s in c['src']:
            if os.path.exists(os.path.join(rd,s)):
                d,p=pkg_root(rd,s); roots.setdefault(d,p)
        ppath=":".join(roots) or "."; pkg=next((p for p in roots.values() if p),None)
        # src layout: put src/ first, as CQL's Action does, so the package resolves to the tree under test
        srcd=os.path.join(rc['cwd'],'src') if rc.get('cwd') else 'src'
        if os.path.isdir(os.path.join(rd,srcd)) and srcd not in ppath.split(':'):
            ppath=srcd+':'+ppath
    tests=[t for t in c['tests'] if os.path.exists(os.path.join(rd,t))]
    wd=rc.get('cwd','')
    tests_rel=[os.path.relpath(t,wd) if wd else t for t in tests]
    # absolute, so tests that chdir or start subprocesses (pytester) still import the tree under test
    ppath_rel=':'.join('$PWD/'+(os.path.relpath(p,wd) if wd else p) for p in ppath.split(':'))
    py=f'{venv}/bin/python'
    imp=os.path.join(lg,'import_check.txt')
    pre=f'cd ./{wd} && ' if wd else ''
    mods=[]
    for sfile in c['src']:
        if not os.path.exists(os.path.join(rd,sfile)): continue
        for root in ppath.split(':'):
            pre_=(root.rstrip('/')+'/') if root not in ('.','') else ''
            if sfile.startswith(pre_):
                mname=sfile[len(pre_):-3].replace('/','.').removesuffix('.__init__')
                if all(x.isidentifier() for x in mname.split('.')) and mname not in mods: mods.append(mname)
                break
    check=f'PYTHONPATH={ppath_rel} {py} {STUDY}/scripts/isocheck.py {" ".join(mods)} >> {imp} 2>&1; ' if mods else ''
    carry=f'python3 {STUDY}/scripts/carry_config.py {rd} . {lg}/carried_config_RUNK.txt {" ".join(shlex.quote(x) for x in cfgs)}; ' if (CARRY and cfgs) else ''
    cmd=f'W=$(basename $PWD); {carry}{rc.get("pre","").replace("{work}",WORK)}{pre}{check}PYTHONPATH={ppath_rel} {rc.get("env","")} {py} -m pytest -q {"" if rc.get("cache_ok") else "-p no:cacheprovider"} --junitxml={lg}/junit_RUNK_$W.xml {rc.get("pytest_args","")} {" ".join(shlex.quote(t) for t in tests_rel)}'
    L('command',cmd)
    res=[]
    for k in range(rerun):
        r,o=sh(f'python3 {CHECKER} --base {base} --command {shlex.quote(cmd.replace("RUNK",str(k+1)))} --timeout {rc.get("timeout",600)}',rd,timeout=1500)
        open(os.path.join(lg,f'checker_run{k+1}.json'),'w').write(o)
        try: res.append(json.loads(o))
        except Exception: res.append({'status':'not_proven','reason':'bad json '+o[-300:]})
    # Cross-check with CQL's GitHub Action script (per changed test), when the repo needs no custom paths.
    action=CQL+'/.github/actions/test-integrity/check_pr_tests.py'
    timed_out=any((x.get(k) or {}).get('state')=='timeout' for x in res for k in ('old_code_with_proposed_tests','current_code'))
    if os.path.exists(action) and not timed_out and not (rc.get('cwd') or rc.get('pythonpath') or rc.get('pre')):
        r,o=sh(f'env -u PYTHONPATH {rc.get("env","")} python3 {action} --base {base} --head {c["head"]} --command {shlex.quote(py+" -m pytest -q "+rc.get("pytest_args",""))} --python {py} --timeout {rc.get("timeout",600)} --json {lg}/action_report.json',rd,timeout=1500)
        open(os.path.join(lg,'action_summary.txt'),'w').write(o[-6000:])
    r,o=sh(f'git diff {base} {c["head"]} -- '+' '.join(shlex.quote(t) for t in c['tests']),rd); open(os.path.join(lg,'tests.diff'),'w').write(o)
    r,o=sh(f'git diff --stat {base} {c["head"]}',rd); open(os.path.join(lg,'pr_diffstat.txt'),'w').write(o)
    r,o=sh(f'git diff {base} {c["head"]} -- '+' '.join(shlex.quote(t) for t in c['src']),rd); open(os.path.join(lg,'src.diff'),'w').write(o)
    r,o=sh(f'python3 {STUDY}/scripts/runtime_change.py {rd} {base} {c["head"]} '+' '.join(shlex.quote(t) for t in c['src']),rd)
    try: rt=json.loads(o)
    except Exception: rt={'runtime_change':'unknown','error':o[-300:]}
    open(os.path.join(lg,'runtime_change.json'),'w').write(json.dumps(rt,indent=1))
    sh('git reset -q --hard && git clean -qfdx -e .venv',rd)
    return {'base':base,'cmd':cmd,'results':res,'tests':tests,'carried_config_files':cfgs if CARRY else [],'runtime_change':rt}
if __name__=='__main__':
    out=main(sys.argv[1])
    slug=cache[sys.argv[1]]['repo'].replace('/','__')+'__'+str(cache[sys.argv[1]]['n'])
    json.dump(out,open(os.path.join(LOGS,slug,'summary.json'),'w'),indent=1)
    for r in out.get('results',[]):
        print(r.get('status'), (r.get('old_code_with_proposed_tests') or {}).get('state'), (r.get('current_code') or {}).get('state'), r.get('reason'))
    if 'verdict' in out: print(out)
