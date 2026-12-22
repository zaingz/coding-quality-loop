import sys,os,importlib
cwd=os.getcwd(); out=[]
for m in sys.argv[1:]:
    try:
        mod=importlib.import_module(m); f=getattr(mod,'__file__',None) or ''
        out.append(f'{m}={"INSIDE" if os.path.realpath(f).startswith(os.path.realpath(cwd)+"/") else "OUTSIDE:"+f}')
    except Exception as e:
        out.append(f'{m}=IMPORT_FAILED:{type(e).__name__}')
print(cwd,' '.join(out))
