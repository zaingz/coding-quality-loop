"""Did a PR change runtime code? Compare each changed non-test .py file at base and head
after removing docstrings and normalising through ast.dump.
Comments and formatting never reach the AST. Annotation-only changes are reported
separately, because annotations can matter at runtime (dataclasses, pydantic, FastAPI).
Usage: runtime_change.py <repo_dir> <base> <head> <file>...  -> JSON on stdout."""
import ast,json,subprocess,sys
def src(rd,rev,f):
    p=subprocess.run(['git','show',f'{rev}:{f}'],cwd=rd,capture_output=True,text=True,errors='replace')
    return p.stdout if p.returncode==0 else None
class Strip(ast.NodeTransformer):
    def __init__(self,ann): self.ann=ann
    def _doc(self,node):
        self.generic_visit(node)
        b=getattr(node,'body',None)
        if b and isinstance(b[0],ast.Expr) and isinstance(getattr(b[0],'value',None),ast.Constant) and isinstance(b[0].value.value,str):
            node.body=b[1:] or [ast.Pass()]
        return node
    visit_Module=visit_FunctionDef=visit_AsyncFunctionDef=visit_ClassDef=_doc
    def visit_arg(self,node):
        if self.ann: node.annotation=None
        return node
    def visit_AnnAssign(self,node):
        self.generic_visit(node)
        if self.ann: node.annotation=ast.Constant(None)
        return node
def norm(code,ann=False):
    t=ast.parse(code); t=Strip(ann).visit(t)
    for n in ast.walk(t):
        if ann and isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)): n.returns=None
    return ast.dump(t,include_attributes=False)
def main():
    rd,base,head=sys.argv[1:4]; files=sys.argv[4:]; out={}
    for f in files:
        a,b=src(rd,base,f),src(rd,head,f)
        try:
            na=norm(a) if a is not None else None; nb=norm(b) if b is not None else None
        except SyntaxError as e: out[f]='unparseable'; continue
        empty=norm('')
        if na is None and nb is None: out[f]='absent'
        elif na is None: out[f]='added' if nb!=empty else 'added (no code)'
        elif nb is None: out[f]='deleted' if na!=empty else 'deleted (no code)'
        elif na==nb: out[f]='no code change (docstrings, comments or formatting only)'
        elif norm(a,True)==norm(b,True): out[f]='annotation-only change'
        else: out[f]='code change'
    kinds=set(out.values())
    any_rt='code' if kinds&{'code change','added','deleted','unparseable'} else 'annotations only' if 'annotation-only change' in kinds else 'none'
    print(json.dumps({'runtime_change':any_rt,'files':out}))
if __name__=='__main__': main()
