import sys, math
sys.path.insert(0, '/tmp/claude-16904/s/694221188800/scratchpad')
from sx import *
def rot_xy(x, y, deg):
    a = math.radians(deg); c, s = round(math.cos(a), 9), round(math.sin(a), 9)
    return x * c + y * s, -x * s + y * c
def pads(r):
    out = {}
    for f in children(r, 'footprint'):
        ref = prop(f, 'Reference'); at = child(f, 'at'); x, y = float(at[1]), float(at[2]); a = float(at[3]) if len(at) > 3 else 0
        bottom = val(child(f, 'layer')[1]) == 'B.Cu'
        for p in children(f, 'pad'):
            pa = child(p, 'at'); lx, ly = float(pa[1]), float(pa[2])
            pang = float(pa[3]) if len(pa) > 3 else 0
            dx, dy = rot_xy(lx, ly, a)
            sz = child(p, 'size'); w, h = float(sz[1]), float(sz[2])
            # absolute pad orientation is stored; use it to get the axis-aligned size
            if round(pang) % 180 == 90: w, h = h, w
            n = child(p, 'net'); dr = child(p, 'drill')
            layers = [val(v) for v in child(p, 'layers')[1:]]
            out.setdefault(ref, []).append(dict(num=val(p[1]), x=round(x + dx, 4), y=round(y + dy, 4), w=w, h=h,
                shape=val(p[3]) if len(p) > 3 else '', kind=val(p[2]), net=val(n[1]) if n else None,
                drill=float(dr[1]) if dr and len(dr) > 1 and not isinstance(dr[1], Node) and dr[1] != 'oval' else (float(dr[2]) if dr else 0),
                layers=layers))
    return out
if __name__ == '__main__':
    r = parse(open(sys.argv[1]).read()); P = pads(r)
    for ref in sys.argv[2:]:
        for p in sorted(P[ref], key=lambda q: (q['y'], q['x'])):
            print(ref, p['num'], p['x'], p['y'], p['w'], p['h'], p['kind'], p['net'])
