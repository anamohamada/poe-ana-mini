"""Copy the original board's proven FDMQ8205A escape routing onto U3/U4 (same rotation), keeping only pieces that pass clearance.
usage: seed.py in.kicad_pcb out.kicad_pcb"""
import sys, math, uuid
sys.path.insert(0, '/tmp/claude-16904/s/694221188800/scratchpad')
from sx import *
from padpos import pads
from local_copy import local
SRC, DST = sys.argv[1], sys.argv[2]
t = open(SRC).read(); r = parse(t); P = pads(r)
CLR = 0.2
def d_pt_seg(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay; l2 = dx * dx + dy * dy
    u = 0 if l2 == 0 else max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / l2))
    return math.hypot(px - ax - u * dx, py - ay - u * dy)
def seg_inter(a, b, c, d):
    o = lambda p, q, r_: (q[0] - p[0]) * (r_[1] - p[1]) - (q[1] - p[1]) * (r_[0] - p[0])
    return (o(a, b, c) * o(a, b, d) < 0) and (o(c, d, a) * o(c, d, b) < 0)
def d_seg_seg(a, b, c, d):
    if seg_inter(a, b, c, d): return 0.0
    return min(d_pt_seg(*a, *c, *d), d_pt_seg(*b, *c, *d), d_pt_seg(*c, *a, *b), d_pt_seg(*d, *a, *b))
def d_seg_rect(a, b, cx, cy, w, h):
    x0, x1, y0, y1 = cx - w / 2, cx + w / 2, cy - h / 2, cy + h / 2
    if x0 <= a[0] <= x1 and y0 <= a[1] <= y1: return 0.0
    cs = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    return min(d_seg_seg(a, b, cs[i], cs[(i + 1) % 4]) for i in range(4))
padl = []
for ref, pl in P.items():
    for p in pl:
        both = p['kind'] in ('thru_hole', 'np_thru_hole')
        lay = {'F.Cu', 'B.Cu'} if both else {l for l in p['layers'] if l in ('F.Cu', 'B.Cu')}
        padl.append((p['net'] or f'NC{ref}{p["num"]}', lay, p, ref))
segs = []
for s in children(r, 'segment'):
    a, b = child(s, 'start'), child(s, 'end')
    segs.append((val(child(s, 'net')[1]), val(child(s, 'layer')[1]), (float(a[1]), float(a[2])), (float(b[1]), float(b[2])), float(child(s, 'width')[1])))
vias = []
for v in children(r, 'via'):
    a = child(v, 'at'); vias.append((val(child(v, 'net')[1]), (float(a[1]), float(a[2])), float(child(v, 'size')[1]), float(child(v, 'drill')[1])))
fpat = {prop(f, 'Reference'): f for f in children(r, 'footprint')}

def seg_clear(net, layer, a, b, w):
    for n, lay, p, ref in padl:
        if n == net or layer not in lay: continue
        d = d_seg_rect(a, b, p['x'], p['y'], p['w'], p['h']) if p['shape'] != 'circle' else d_pt_seg(p['x'], p['y'], *a, *b) - p['w'] / 2
        need = 0.3 if p['kind'] == 'np_thru_hole' else CLR
        if d - w / 2 < need: return f'pad {ref}.{p["num"]}'
    for s in segs:
        if s[0] != net and s[1] == layer and d_seg_seg(a, b, s[2], s[3]) - w / 2 - s[4] / 2 < (0.45 if s[0].startswith('/ETH') else CLR): return f'track {s[0]}'
    for v in vias:
        if v[0] != net and d_pt_seg(*v[1], *a, *b) - v[2] / 2 - w / 2 < CLR: return f'via {v[0]}'
    return None
def via_clear(net, xy, size):
    for n, lay, p, ref in padl:
        d = (d_seg_rect(xy, xy, p['x'], p['y'], p['w'], p['h']) if p['shape'] != 'circle' else math.hypot(xy[0] - p['x'], xy[1] - p['y']) - p['w'] / 2) - size / 2
        if p['kind'] == 'smd' and d < 0.0: return f'in pad {ref}.{p["num"]}'
        if n != net and d < (0.3 if p['kind'] == 'np_thru_hole' else CLR): return f'pad {ref}.{p["num"]}'
    for s in segs:
        if s[0] != net and d_pt_seg(*xy, *s[2], *s[3]) - s[4] / 2 - size / 2 < (0.45 if s[0].startswith('/ETH') else CLR): return f'track {s[0]}'
    for v in vias:
        if v[0] != net and math.hypot(xy[0] - v[1][0], xy[1] - v[1][1]) - v[2] / 2 - size / 2 < CLR: return f'via {v[0]}'
    return None

NETS = {'U3': {'GND', '/M1_IN', '/M3_IN', '/VIN+1'}, 'U4': {'GND', '/M4_IN', '/M7_IN', '/VIN+2'}}
add_s, add_v, dropped = [], [], []
for ref, nets in NETS.items():
    at = child(fpat[ref], 'at'); ox, oy = float(at[1]), float(at[2])
    ls, lv = local(ref, (-5.6, -5.8, 3.6, 5.8))
    for n, (x, y), size, drill in lv:
        if n not in nets: continue
        xy = (round(ox + x, 4), round(oy + y, 4)); why = via_clear(n, xy, size)
        if why: dropped.append((ref, 'via', n, xy, why)); continue
        v = (n, xy, size, drill); vias.append(v); add_v.append(v)
    for n, layer, a, b, w in ls:
        if n not in nets or layer not in ('F.Cu', 'B.Cu'): continue
        A, B_ = (round(ox + a[0], 4), round(oy + a[1], 4)), (round(ox + b[0], 4), round(oy + b[1], 4))
        why = seg_clear(n, layer, A, B_, w)
        if why: dropped.append((ref, 'seg', n, layer, A, B_, why)); continue
        s = (n, layer, A, B_, w); segs.append(s); add_s.append(s)
# keep only seed pieces electrically joined to a pad of the footprint they were copied for; drop duplicates
add_s = list(dict.fromkeys(add_s)); add_v = list(dict.fromkeys(add_v))
def touches(x, y):
    (k1, a), (k2, b) = x, y
    if a[0] != b[0]: return False
    def lays(k, q): return {q[1]} if k == 's' else {'F.Cu', 'B.Cu'} if k == 'v' else q[2]
    if not (lays(k1, a) & lays(k2, b)): return False
    def pts(k, q): return [q[2], q[3]] if k == 's' else [q[1]] if k == 'v' else [(q[3]['x'], q[3]['y'])]
    def has(k, q, pt):
        if k == 's': return d_pt_seg(*pt, *q[2], *q[3]) <= q[4] / 2 + 1e-6
        if k == 'v': return math.hypot(pt[0] - q[1][0], pt[1] - q[1][1]) <= q[2] / 2 + 1e-6
        pp = q[3]; return abs(pt[0] - pp['x']) <= pp['w'] / 2 + 1e-6 and abs(pt[1] - pp['y']) <= pp['h'] / 2 + 1e-6
    return any(has(k2, b, pt) for pt in pts(k1, a)) or any(has(k1, a, pt) for pt in pts(k2, b))
nodes = [('s', s) for s in add_s] + [('v', v) for v in add_v]
for ref in NETS:
    for p in P[ref]:
        if p['net'] in NETS[ref]:
            nodes.append(('p', (p['net'], ref, {l for l in p['layers'] if l in ('F.Cu', 'B.Cu')}, p)))
par = list(range(len(nodes)))
def f_(i):
    while par[i] != i: par[i] = par[par[i]]; i = par[i]
    return i
for i in range(len(nodes)):
    for j in range(i + 1, len(nodes)):
        if f_(i) != f_(j) and touches(nodes[i], nodes[j]): par[f_(i)] = f_(j)
good = {f_(i) for i, n in enumerate(nodes) if n[0] == 'p'}
pruned = [n for i, n in enumerate(nodes) if n[0] != 'p' and f_(i) not in good]
add_s = [n[1] for i, n in enumerate(nodes) if n[0] == 's' and f_(i) in good]
add_v = [n[1] for i, n in enumerate(nodes) if n[0] == 'v' and f_(i) in good]
print('pruned', len(pruned), 'unattached pieces')
print('seeded', len(add_s), 'segments', len(add_v), 'vias; dropped', len(dropped))
for d in dropped: print('  drop', d)
nu = lambda: str(uuid.uuid4())
out = []
for n, layer, a, b, w in add_s:
    out.append(f'\t(segment\n\t\t(start {a[0]} {a[1]})\n\t\t(end {b[0]} {b[1]})\n\t\t(width {w})\n\t\t(layer "{layer}")\n\t\t(net "{n}")\n\t\t(uuid "{nu()}")\n\t)\n')
for n, xy, size, drill in add_v:
    out.append(f'\t(via\n\t\t(at {xy[0]} {xy[1]})\n\t\t(size {size})\n\t\t(drill {drill})\n\t\t(layers "F.Cu" "B.Cu")\n\t\t(net "{n}")\n\t\t(uuid "{nu()}")\n\t)\n')
end = t.rstrip().rfind(')')
open(DST, 'w').write(t[:end] + ''.join(out) + t[end:])
