"""Up-front repo exclusions for v2, decided from the default branch before any PR is run.
Excluded: native builds (Cargo.toml, CMakeLists.txt, meson.build at the root, or ext_modules in
setup.py), heavy ML stacks in declared dependencies (torch, tensorflow, jax, vllm, cuda),
no pyproject.toml/setup.py/setup.cfg at the root, and repos that could not be built or timed
out in v1. Writes repo_precheck.json {repo: reason or ''}."""
import json,subprocess,base64,re,sys,os
from concurrent.futures import ThreadPoolExecutor
V1_FAILED={'BerriAI/litellm':'v1: install failed (build)','mandiant/speakeasy':'v1: install failed (build)','opensanctions/opensanctions':'v1: install failed (build)',
 'ibis-project/ibis':'v1: focused test run timed out','langchain-ai/langgraph':'v1: install or import failed',
 'pyca/cryptography':'v1 exclusion: native build','python-pillow/Pillow':'v1 exclusion: native build','borgbackup/borg':'v1 exclusion: native build',
 'django/django':'v1 exclusion: non-pytest harness','saltstack/salt':'v1 exclusion: heavy harness','wagtail/wagtail':'v1 exclusion: non-pytest harness','celery/celery':'v1 exclusion: heavy harness',
 'microsoft/semantic-link-labs':'v1 exclusion: heavy notebook library','goruck/home-generative-agent':'v1 exclusion: Home Assistant integration'}
HEAVY=re.compile(r'''["'\s,\[(](torch|tensorflow|tensorflow-cpu|jax|jaxlib|vllm|flash-attn|cupy|nvidia-[a-z0-9-]+|triton|deepspeed)\s*([<>=~!;\[,"']|$)''',re.M)
def get(repo,path):
    import time
    for a in range(4):
        p=subprocess.run(['gh','api',f'repos/{repo}/contents/{path}'],capture_output=True,text=True)
        if p.returncode==0 or '404' in p.stdout+p.stderr: break
        time.sleep(20*(a+1))
    if p.returncode: return None
    d=json.loads(p.stdout)
    return d
def check(repo):
    if repo in V1_FAILED: return V1_FAILED[repo]
    root=get(repo,'')
    if not isinstance(root,list): return 'could not read repo root'
    names={x['name'] for x in root}
    for n in ('Cargo.toml','CMakeLists.txt','meson.build'):
        if n in names: return f'native build ({n} at root)'
    if not names&{'pyproject.toml','setup.py','setup.cfg'}: return 'no pyproject.toml/setup.py/setup.cfg at root (monorepo or app)'
    txt=''
    for n in ('pyproject.toml','setup.py','setup.cfg','requirements.txt'):
        if n in names:
            d=get(repo,n)
            if isinstance(d,dict) and d.get('content'): txt+=base64.b64decode(d['content']).decode('utf-8','replace')+'\n'
    if re.search(r'ext_modules\s*=|Extension\(|cythonize|pybind11|setuptools-rust|maturin|scikit-build',txt): return 'native build (extension modules)'
    m=HEAVY.search(txt)
    if m: return f'heavy ML dependency ({m.group(1)})'
    return ''
if __name__=='__main__':
    repos=json.load(open('selected_v2.json')).keys()
    out=json.load(open('repo_precheck.json')) if os.path.exists('repo_precheck.json') else {}
    todo=[r for r in repos if r not in out or out[r]=='could not read repo root']
    with ThreadPoolExecutor(3) as ex:
        for r,v in zip(todo,ex.map(check,todo)): out[r]=v
    json.dump(out,open('repo_precheck.json','w'),indent=0)
    from collections import Counter
    print(Counter(v.split('(')[0].strip() if v else 'ok' for v in out.values()))
