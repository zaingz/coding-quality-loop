"""Carry the PR's test configuration into the old-code tree before the old-code run.

CQL's checker copies changed test-path files (test modules, conftest/fixtures under test
paths) from the head into a worktree at the base. Test configuration can also live outside
test paths. This script runs as the first step of the test command. In the head checkout it
does nothing. In the old-code worktree it applies, from the head:
  - pytest sections of pyproject.toml ([tool.pytest.ini_options], [tool.pytest]),
    setup.cfg ([tool:pytest]) and tox.ini ([pytest]): the section text is replaced
    (or added, or removed) so that it matches the head; the rest of the file is kept.
  - pytest.ini and every conftest.py the PR changed: copied whole (deleted if the PR deleted it).
Usage: carry_config.py <head_dir> <subdir-or-.> <log_file> <changed path>...
Paths are relative to the repo root. Every action is appended to the log file.
"""
import os,re,sys,shutil
SECTIONS={'pyproject.toml':[r'tool\.pytest\.ini_options',r'tool\.pytest'],'setup.cfg':[r'tool:pytest'],'tox.ini':[r'pytest']}
def split_section(txt,name):
    # returns (start,end) of the section [name] (header included) or None
    m=re.search(r'(?m)^\['+name+r'\]\s*$',txt)
    if not m: return None
    n=re.search(r'(?m)^\[(?!\[)',txt[m.end():])
    end=m.end()+n.start() if n else len(txt)
    return m.start(),end
def main():
    head,sub,log=sys.argv[1],sys.argv[2],sys.argv[3]; changed=sys.argv[4:]
    here=os.getcwd()
    root=os.path.normpath(os.path.join(here,os.path.relpath('.',sub))) if sub not in ('.','') else here
    if os.path.realpath(root)==os.path.realpath(head): return
    L=open(log,'a')
    for p in changed:
        b=os.path.basename(p); hp=os.path.join(head,p); op=os.path.join(root,p)
        if b=='conftest.py' or b=='pytest.ini':
            if os.path.exists(hp):
                os.makedirs(os.path.dirname(op) or '.',exist_ok=True); shutil.copyfile(hp,op); print('copied',p,file=L)
            elif os.path.exists(op): os.remove(op); print('removed',p,file=L)
        elif b in SECTIONS and os.path.exists(hp) and os.path.exists(op):
            ht=open(hp).read(); ot=open(op).read(); new=ot
            for name in SECTIONS[b]:
                hs=split_section(ht,name); os_=split_section(new,name)
                htxt=ht[hs[0]:hs[1]] if hs else ''
                if os_:
                    if new[os_[0]:os_[1]]!=htxt:
                        new=new[:os_[0]]+htxt+new[os_[1]:]; print('replaced section',name,'in',p,file=L)
                elif htxt:
                    new=new.rstrip('\n')+'\n\n'+htxt; print('added section',name,'to',p,file=L)
            if new!=ot: open(op,'w').write(new)
            else: print('no pytest-section change in',p,file=L)
if __name__=='__main__': main()
