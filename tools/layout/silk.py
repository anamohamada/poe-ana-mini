"""Silkscreen cleanup: values -> Fab, TP refs -> Fab, then place every silk label at the nearest clear spot (or hide it).
usage: silk.py in.kicad_pcb out.kicad_pcb"""
import sys, math, re
sys.path.insert(0, '/tmp/claude-16904/s/694221188800/scratchpad')
from sx import *
from padpos import pads, rot_xy

SRC, DST = sys.argv[1], sys.argv[2]
t = open(SRC).read(); r = parse(t)
P = pads(r)
GAP = 0.2          # silk-to-silk / silk-to-pad clearance (pads grown by mask expansion)
EDGE = 0.35

def d_pt_seg(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay; l2 = dx * dx + dy * dy
    u = 0 if l2 == 0 else max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / l2))
    return math.hypot(px - ax - u * dx, py - ay - u * dy)
def rect_seg_dist(rc, a, b):
    x0, y0, x1, y1 = rc
    if x0 <= a[0] <= x1 and y0 <= a[1] <= y1: return 0
    if x0 <= b[0] <= x1 and y0 <= b[1] <= y1: return 0
    cs = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    def inter(p, q, c, d):
        o = lambda p1, q1, r1: (q1[0] - p1[0]) * (r1[1] - p1[1]) - (q1[1] - p1[1]) * (r1[0] - p1[0])
        return o(p, q, c) * o(p, q, d) < 0 and o(c, d, p) * o(c, d, q) < 0
    if any(inter(a, b, cs[i], cs[(i + 1) % 4]) for i in range(4)): return 0
    return min([d_pt_seg(*c, *a, *b) for c in cs] + [max(0, max(x0 - p[0], p[0] - x1)) if y0 <= p[1] <= y1 else
                math.hypot(max(0, x0 - p[0], p[0] - x1), max(0, y0 - p[1], p[1] - y1)) for p in (a, b)])
def rect_rect_gap(a, b):
    dx = max(0, max(a[0] - b[2], b[0] - a[2])); dy = max(0, max(a[1] - b[3], b[1] - a[3]))
    return math.hypot(dx, dy)

# board edge segments + holes
edges = []
for k in ('gr_line', 'gr_arc'):
    for g in children(r, k):
        if val(child(g, 'layer')[1]) == 'Edge.Cuts':
            pts = [(float(child(g, q)[1]), float(child(g, q)[2])) for q in ('start', 'mid', 'end') if child(g, q)]
            edges += list(zip(pts, pts[1:]))
holes = [(float(child(g, 'center')[1]), float(child(g, 'center')[2]), abs(float(child(g, 'end')[1]) - float(child(g, 'center')[1])))
         for g in children(r, 'gr_circle') if val(child(g, 'layer')[1]) == 'Edge.Cuts']
def inside(x, y):
    c = False
    for (x1, y1), (x2, y2) in edges:
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1: c = not c
    return c and all(math.hypot(x - hx, y - hy) > hr for hx, hy, hr in holes)

fps = {prop(f, 'Reference'): f for f in children(r, 'footprint')}
side_of = {ref: ('B' if val(child(f, 'layer')[1]) == 'B.Cu' else 'F') for ref, f in fps.items()}
def fxy(f):
    at = child(f, 'at'); return float(at[1]), float(at[2]), (float(at[3]) if len(at) > 3 else 0.0)
def to_board(f, lx, ly):
    x, y, a = fxy(f); dx, dy = rot_xy(lx, ly, a); return x + dx, y + dy
def to_local(f, bx, by):
    x, y, a = fxy(f); return rot_xy(bx - x, by - y, -a)

# obstacles per side: pad rects (grown), silk graphic segments
obst = {'F': [], 'B': []}
for ref, pl in P.items():
    for p in pl:
        sides = ['F', 'B'] if p['kind'] in ('thru_hole', 'np_thru_hole') else [s for s in 'FB' if f'{s}.Cu' in p['layers']]
        g = 0.05 + GAP
        for s in sides: obst[s].append(('rect', (p['x'] - p['w'] / 2 - g, p['y'] - p['h'] / 2 - g, p['x'] + p['w'] / 2 + g, p['y'] + p['h'] / 2 + g)))
for ref, f in fps.items():
    for g in f:
        if not isinstance(g, Node) or head(g) not in ('fp_line', 'fp_rect', 'fp_circle', 'fp_arc', 'fp_poly'): continue
        lay = val(child(g, 'layer')[1])
        if not lay.endswith('SilkS'): continue
        s = lay[0]
        if head(g) == 'fp_rect':
            (x0, y0), (x1, y1) = [(float(child(g, k)[1]), float(child(g, k)[2])) for k in ('start', 'end')]
            loc = [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]
        elif head(g) == 'fp_circle':
            cx, cy = float(child(g, 'center')[1]), float(child(g, 'center')[2]); ex, ey = float(child(g, 'end')[1]), float(child(g, 'end')[2])
            rr = math.hypot(ex - cx, ey - cy); loc = [(cx + rr * math.cos(k * math.pi / 8), cy + rr * math.sin(k * math.pi / 8)) for k in range(17)]
        elif head(g) == 'fp_poly':
            loc = [(float(q[1]), float(q[2])) for q in children(child(g, 'pts'), 'xy')]; loc.append(loc[0])
        else:
            loc = [(float(child(g, k)[1]), float(child(g, k)[2])) for k in ('start', 'mid', 'end') if child(g, k)]
        pts = [to_board(f, *q) for q in loc]
        for a, b in zip(pts, pts[1:]): obst[s].append(('seg', (a, b, ref)))

def text_box(cx, cy, txt, size, ang):
    w = len(txt) * size * 0.82 + 0.15; h = size + 0.15
    if round(ang) % 180 == 90: w, h = h, w
    return (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)
placed = {'F': [], 'B': []}
def clear(box, side, own=None):
    x0, y0, x1, y1 = box
    for c in ((x0, y0), (x1, y0), (x1, y1), (x0, y1), ((x0 + x1) / 2, (y0 + y1) / 2)):
        if not inside(*c): return False
    rc = (x0 - EDGE, y0 - EDGE, x1 + EDGE, y1 + EDGE)
    if any(rect_seg_dist(rc, a, b) == 0 for a, b in edges): return False
    if any(rect_rect_gap(box, (hx - hr, hy - hr, hx + hr, hy + hr)) < EDGE for hx, hy, hr in holes): return False
    for kind, g in obst[side]:
        if kind == 'rect':
            if rect_rect_gap(box, g) <= 0: return False
        elif rect_seg_dist(box, g[0], g[1]) < GAP: return False
    return all(rect_rect_gap(box, o) >= GAP for o in placed[side])

# collect labels to place
edits = []          # (start, end, new_text)
labels = []         # (priority, ref, node, kind)
for ref, f in fps.items():
    for pnode in children(f, 'property'):
        name = val(pnode[1])
        if name not in ('Reference', 'Value'): continue
        lay = child(pnode, 'layer');
        if lay is None: continue
        ln = val(lay[1])
        is_tp = ref.startswith('TP')
        hidden = 'hide yes' in t[pnode.start:pnode.end]
        if name == 'Value' and not is_tp:
            if ln.endswith('SilkS'): edits.append(('layer', pnode, ln.replace('SilkS', 'Fab')))
            continue
        if name == 'Reference' and is_tp:
            if ln.endswith('SilkS'): edits.append(('layer', pnode, ln.replace('SilkS', 'Fab')))
            continue
        if ln.endswith('SilkS') and not hidden: labels.append((ref, pnode, val(pnode[2])))
    for g in children(f, 'fp_text'):
        if val(child(g, 'layer')[1]).endswith('SilkS') and val(g[1]) == 'user': labels.append((ref, g, val(g[2])))

def fp_box(f, ref):
    xs, ys = [], []
    for p in P.get(ref, []): xs += [p['x'] - p['w'] / 2, p['x'] + p['w'] / 2]; ys += [p['y'] - p['h'] / 2, p['y'] + p['h'] / 2]
    for kind, g in obst[side_of[ref]] + obst['F' if side_of[ref] == 'B' else 'B']:
        if kind == 'seg' and g[2] == ref: xs += [g[0][0], g[1][0]]; ys += [g[0][1], g[1][1]]
    return min(xs), min(ys), max(xs), max(ys)

# big parts first (they have fewer options near them), module last
order = sorted(labels, key=lambda l: (l[0] == 'U8', -(lambda b: (b[2] - b[0]) * (b[3] - b[1]))(fp_box(fps[l[0]], l[0]))))
results = {'moved': 0, 'hidden': 0}
for ref, node, txt in order:
    f = fps[ref]; side = val(child(node, 'layer')[1])[0]
    bx0, by0, bx1, by1 = fp_box(f, ref); cx, cy = (bx0 + bx1) / 2, (by0 + by1) / 2
    if ref == 'U8':   # the module's own labels: keep them near its USB end, outside the socket rows
        cx, cy = 155.0, 100.0
    best = None
    for size in (1.0, 0.8):
        for ang in (0, 90):
            w0 = text_box(0, 0, txt, size, ang)
            hw, hh = (w0[2] - w0[0]) / 2, (w0[3] - w0[1]) / 2
            cands = []
            for dist in [0.0] + [0.25 * k for k in range(1, 25)]:
                for px, py in ((cx, by0 - hh - dist), (cx, by1 + hh + dist), (bx0 - hw - dist, cy), (bx1 + hw + dist, cy),
                               (bx0 - hw - dist, by0 - hh - dist), (bx1 + hw + dist, by0 - hh - dist), (bx0 - hw - dist, by1 + hh + dist), (bx1 + hw + dist, by1 + hh + dist)):
                    cands.append((math.hypot(px - cx, py - cy) + (0.6 if size < 1 else 0) + (0.4 if ang else 0), px, py))
            for sc, px, py in sorted(cands):
                b = text_box(px, py, txt, size, ang)
                if clear(b, side):
                    if best is None or sc < best[0]: best = (sc, px, py, size, ang, b)
                    break
        if best and best[3] == 1.0: break
    if best is None:
        edits.append(('hide', node, None)); results['hidden'] += 1; continue
    sc, px, py, size, ang, b = best
    placed[side].append(b)
    edits.append(('place', node, (f, px, py, size, ang))); results['moved'] += 1

# apply edits (back to front)
def thick(size): return round(size * 0.15, 3)
spans = []
for kind, node, data in edits:
    s = t[node.start:node.end]
    if kind == 'layer':
        s = re.sub(r'\(layer "[^"]+"\)', f'(layer "{data}")', s, count=1)
    elif kind == 'hide':
        s = re.sub(r'\(layer "[^"]+"\)', lambda m: m.group(0).replace('SilkS', 'Fab'), s, count=1)
    else:
        f, px, py, size, ang = data
        lx, ly = to_local(f, px, py)
        s = re.sub(r'\(at [-\d.]+ [-\d.]+(?: [-\d.]+)?\)', f'(at {lx:.3f} {ly:.3f} {ang})', s, count=1)
        s = re.sub(r'\(size [\d.]+ [\d.]+\)', f'(size {size} {size})', s, count=1)
        s = re.sub(r'\(thickness [\d.]+\)', f'(thickness {thick(size)})', s, count=1)
        s = s.replace('(justify left)', '').replace('(justify right)', '')
    spans.append((node.start, node.end, s))
for a, b, s in sorted(spans, reverse=True): t = t[:a] + s + t[b:]
open(DST, 'w').write(t)
print(results, 'value/TP-ref fields moved to Fab:', sum(1 for e in edits if e[0] == 'layer'))
