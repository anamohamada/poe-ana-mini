import sys, math; sys.path.insert(0,'/tmp/claude-16904/s/694221188800/scratchpad')
from sx import *
def F(x): return float(x)
def key(x,y): return (round(F(x),2), round(F(y),2))
def libpins(libsym):
    pins=[]
    def walk(n):
        for c in n:
            if isinstance(c,Node):
                if head(c)=='pin':
                    at=child(c,'at'); pins.append((val(child(c,'number')[1]), val(child(c,'name')[1]), F(at[1]), F(at[2])))
                else: walk(c)
    walk(libsym); return pins
def pinpos(sym, lp):
    at=child(sym,'at'); x,y,rot=F(at[1]),F(at[2]),F(at[3]) if len(at)>3 else 0
    m=child(sym,'mirror')
    out=[]
    for num,name,px,py in lp:
        py=-py
        if m is not None:
            if m[1]=='x': py=-py
            if m[1]=='y': px=-px
        r=math.radians(-rot)  # KiCad rotation counterclockwise on screen (y down)
        c,s=round(math.cos(r)),round(math.sin(r))
        qx=px*c - py*s; qy=px*s + py*c
        out.append((num,name,key(x+qx,y+qy)))
    return out
def build(f):
    t=open(f).read(); r=parse(t)
    libs={val(s[1]):s for s in children(child(r,'lib_symbols'),'symbol')}
    par={}
    def find(a):
        par.setdefault(a,a)
        while par[a]!=a: par[a]=par[par[a]]; a=par[a]
        return a
    def uni(a,b): par[find(a)]=find(b)
    wires=[]
    for w in children(r,'wire'):
        pts=children(child(w,'pts'),'xy'); a=key(pts[0][1],pts[0][2]); b=key(pts[1][1],pts[1][2]); uni(a,b); wires.append((a,b,w))
    # T-junctions: point on wire middle
    pts_all=set()
    for a,b,w in wires: pts_all|={a,b}
    labels=[]
    for k in ['label','global_label','hierarchical_label']:
        for n in children(r,k):
            at=child(n,'at'); p=key(at[1],at[2]); labels.append((val(n[1]),p,n,k)); pts_all.add(p)
    pins=[]
    for s in children(r,'symbol'):
        lp=libpins(libs[val(child(s,'lib_id')[1])])
        unit=child(s,'unit')
        for num,name,p in pinpos(s,lp):
            pins.append((prop(s,'Reference'),num,name,p,s)); pts_all.add(p)
    for p in pts_all:
        for a,b,w in wires:
            if p in (a,b): continue
            if (a[0]==b[0]==p[0] and min(a[1],b[1])<=p[1]<=max(a[1],b[1])) or (a[1]==b[1]==p[1] and min(a[0],b[0])<=p[0]<=max(a[0],b[0])):
                uni(p,a)
    byname={}
    for name,p,n,k in labels:
        if name in byname: uni(p,byname[name])
        else: byname[name]=p
    return t,r,find,wires,labels,pins
if __name__=='__main__':
    t,r,find,wires,labels,pins=build(sys.argv[1])
    from collections import defaultdict
    nets=defaultdict(list); nn=defaultdict(set)
    for ref,num,name,p,s in pins: nets[find(p)].append(f"{ref}.{num}({name})")
    for name,p,n,k in labels: nn[find(p)].add(name)
    for k,v in nets.items():
        print(sorted(nn[k]) or '-', ' '.join(sorted(v)))
