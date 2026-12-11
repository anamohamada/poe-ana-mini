"""Grid A* router for the non-Ethernet nets of poe-s3-mini, with exact clearance verification.
usage: autoroute.py in.kicad_pcb out.kicad_pcb"""
import sys, math, heapq, uuid
from array import array
sys.path.insert(0, '/tmp/claude-16904/s/694221188800/scratchpad')
from sx import *
from padpos import pads

SRC, DST = sys.argv[1], sys.argv[2]
text = open(SRC).read(); root = parse(text)
nu = lambda: str(uuid.uuid4())
G = 0.1
L, T, R, B = 60.0, 85.0, 186.44, 115.0
NX, NY = int(round((R - L) / G)) + 1, int(round((B - T) / G)) + 1
CLR, ETH_CLR, EDGE_CLR, MARG = 0.2, 0.45, 0.5, 0.025
RV, VDRILL = 0.3, 0.3            # via 0.6 / 0.3
VIA_COST, TURN = 2.5, 0.25
INF = 1e9

WIDTH = {'/M1_IN': .8, '/M3_IN': .8, '/M4_IN': .8, '/M7_IN': .8, '/VIN+1': .8, '/VIN+2': .8, '/M3_OUT': .8, '/M4_OUT': .8,
         '/5V': .6, '/5V_BUCK': .6, '/BUCK_SW': .6, '/VPOE': .4, '/VSW': .4, '/3.3V': .25, '/BUCK_BST': .3, 'GND': .5}
THICK = {n for n, w in WIDTH.items() if w >= .8}

# ------------------------------------------------------------------ geometry helpers
def d_pt_seg(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay; l2 = dx * dx + dy * dy
    u = 0 if l2 == 0 else max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / l2))
    return math.hypot(px - ax - u * dx, py - ay - u * dy)
def d_pt_rect(px, py, cx, cy, w, h):
    dx = max(abs(px - cx) - w / 2, 0); dy = max(abs(py - cy) - h / 2, 0)
    if dx == 0 and dy == 0: return -min(w / 2 - abs(px - cx), h / 2 - abs(py - cy))
    return math.hypot(dx, dy)
def seg_inter(a, b, c, d):
    o = lambda p, q, r_: (q[0] - p[0]) * (r_[1] - p[1]) - (q[1] - p[1]) * (r_[0] - p[0])
    return (o(a, b, c) * o(a, b, d) < 0) and (o(c, d, a) * o(c, d, b) < 0)
def d_seg_seg(a, b, c, d):
    if seg_inter(a, b, c, d): return 0.0
    return min(d_pt_seg(*a, *c, *d), d_pt_seg(*b, *c, *d), d_pt_seg(*c, *a, *b), d_pt_seg(*d, *a, *b))
def d_seg_rect(a, b, cx, cy, w, h):
    if d_pt_rect(*a, cx, cy, w, h) <= 0 or d_pt_rect(*b, cx, cy, w, h) <= 0: return 0.0
    x0, x1, y0, y1 = cx - w / 2, cx + w / 2, cy - h / 2, cy + h / 2
    cs = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    return min(d_seg_seg(a, b, cs[i], cs[(i + 1) % 4]) for i in range(4))
def in_poly(x, y, poly):
    c = False
    for i in range(len(poly)):
        (x1, y1), (x2, y2) = poly[i], poly[(i + 1) % len(poly)]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1: c = not c
    return c

# ------------------------------------------------------------------ nets and items
netid = {}
def nid(n):
    if n not in netid: netid[n] = len(netid) + 1
    return netid[n]
P = pads(root)
items = []   # dict(net=int, lay=(bool,bool), kind, g, ci, smd, name)
padlist = []
nc = -2
for ref, pl in P.items():
    for p in pl:
        lay = set(p['layers'])
        both = p['kind'] in ('thru_hole', 'np_thru_hole') or '*.Cu' in lay
        L2 = (True, True) if both else ('F.Cu' in lay, 'B.Cu' in lay)
        if p['kind'] == 'np_thru_hole':
            items.append(dict(net=-1, lay=(True, True), kind='circle', g=(p['x'], p['y'], (p['drill'] or p['w']) / 2), ci=0.3, smd=False))
            continue
        if p['net']: n = nid(p['net'])
        else: n = nc; nc -= 1
        it = dict(net=n, lay=L2, kind='circle' if p['shape'] == 'circle' else 'rect',
                  g=(p['x'], p['y'], p['w'] / 2) if p['shape'] == 'circle' else (p['x'], p['y'], p['w'], p['h']),
                  ci=CLR, smd=not both, name=f'{ref}.{p["num"]}', netname=p['net'])
        items.append(it); padlist.append(it)
segs, vias = [], []     # existing + new copper: (netname, layer, a, b, w) ; (netname, (x,y))
for s in children(root, 'segment'):
    a, b = child(s, 'start'), child(s, 'end')
    segs.append((val(child(s, 'net')[1]), val(child(s, 'layer')[1]), (float(a[1]), float(a[2])), (float(b[1]), float(b[2])), float(child(s, 'width')[1]), False))
DRILL = {}
for v in children(root, 'via'):
    a = child(v, 'at'); vias.append((val(child(v, 'net')[1]), (float(a[1]), float(a[2])), float(child(v, 'size')[1]) / 2, False))
    DRILL[(float(a[1]), float(a[2]))] = float(child(v, 'drill')[1])
def seg_item(net, layer, a, b, w):
    return dict(net=nid(net), lay=(layer == 'F.Cu', layer == 'B.Cu'), kind='seg', g=(a, b, w / 2),
                ci=ETH_CLR if net.startswith('/ETH_') else CLR, smd=False)
for s in segs: items.append(seg_item(*s[:5]))
for v in vias: items.append(dict(net=nid(v[0]), lay=(True, True), kind='circle', g=(v[1][0], v[1][1], v[2]), ci=CLR, smd=False))
# board outline, holes, keepouts
edges, holes = [], []
for k in ('gr_line', 'gr_arc'):
    for g in children(root, k):
        if val(child(g, 'layer')[1]) == 'Edge.Cuts':
            pts = [(float(child(g, q)[1]), float(child(g, q)[2])) for q in ('start', 'mid', 'end') if child(g, q)]
            edges += list(zip(pts, pts[1:]))
for g in children(root, 'gr_circle'):
    if val(child(g, 'layer')[1]) == 'Edge.Cuts':
        c, e = child(g, 'center'), child(g, 'end'); holes.append((float(c[1]), float(c[2]), abs(float(e[1]) - float(c[1]))))
keepouts = []
for z in children(root, 'zone'):
    ko = child(z, 'keepout')
    if ko is None: continue
    tr = [c for c in ko if isinstance(c, Node) and head(c) == 'tracks']
    if tr and val(tr[0][1]) == 'not_allowed':
        pts = [(float(q[1]), float(q[2])) for q in children(child(child(z, 'polygon'), 'pts'), 'xy')]
        lays = child(z, 'layers'); lay1 = child(z, 'layer')
        ls = [val(x) for x in lays[1:]] if lays else [val(lay1[1])]
        keepouts.append((pts, ('F.Cu' in ls, 'B.Cu' in ls)))
def inside_board(x, y):
    c = False
    for (x1, y1), (x2, y2) in edges:
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1: c = not c
    if not c: return False
    return all(math.hypot(x - hx, y - hy) > hr for hx, hy, hr in holes)

# ------------------------------------------------------------------ clearance field: per layer, best two (value, net) per cell
N = NX * NY
v1 = [array('d', [INF]) * N for _ in range(2)]; n1 = [array('l', [0]) * N for _ in range(2)]
v2 = [array('d', [INF]) * N for _ in range(2)]
vip = bytearray(N)           # 1 = via forbidden (inside/near an SMD pad or keepout)
REACH = 0.4 + 0.45 + MARG + 0.05
def cx_(i): return L + i * G
def cy_(j): return T + j * G
def idx(i, j): return j * NX + i
def item_dist(it, x, y):
    k, g = it['kind'], it['g']
    if k == 'rect': return d_pt_rect(x, y, *g)
    if k == 'circle': return math.hypot(x - g[0], y - g[1]) - g[2]
    a, b, hw = g; return d_pt_seg(x, y, *a, *b) - hw
def item_bbox(it):
    k, g = it['kind'], it['g']
    if k == 'rect': return g[0] - g[2] / 2, g[1] - g[3] / 2, g[0] + g[2] / 2, g[1] + g[3] / 2
    if k == 'circle': return g[0] - g[2], g[1] - g[2], g[0] + g[2], g[1] + g[2]
    a, b, hw = g; return min(a[0], b[0]) - hw, min(a[1], b[1]) - hw, max(a[0], b[0]) + hw, max(a[1], b[1]) + hw
def put(lay, k, val_, net):
    V1, N1, V2 = v1[lay], n1[lay], v2[lay]
    if net == N1[k]:
        if val_ < V1[k]: V1[k] = val_
    elif val_ < V1[k]:
        V2[k] = V1[k]; V1[k] = val_; N1[k] = net
    elif val_ < V2[k]:
        V2[k] = val_
def add_item(it):
    x0, y0, x1, y1 = item_bbox(it); rr = REACH + it['ci']
    i0, i1 = max(0, int((x0 - rr - L) / G)), min(NX - 1, int((x1 + rr - L) / G) + 1)
    j0, j1 = max(0, int((y0 - rr - T) / G)), min(NY - 1, int((y1 + rr - T) / G) + 1)
    for j in range(j0, j1 + 1):
        y = cy_(j)
        for i in range(i0, i1 + 1):
            x = cx_(i); d = item_dist(it, x, y)
            if d > rr: continue
            k = idx(i, j); m = d - it['ci']
            for lay in (0, 1):
                if it['lay'][lay]: put(lay, k, m, it['net'])
            if it.get('smd') and d < RV + 0.02: vip[k] = 1
def m_for(lay, k, net):
    return v1[lay][k] if n1[lay][k] != net else v2[lay][k]
print('building field ...', flush=True)
for it in items: add_item(it)
# board edge / holes / keepouts as foreign (net -1)
for j in range(NY):
    y = cy_(j)
    for i in range(NX):
        x = cx_(i); k = idx(i, j)
        if not inside_board(x, y):
            for lay in (0, 1): put(lay, k, -1, -1)
            vip[k] = 1; continue
        de = min(min(d_pt_seg(x, y, *a, *b) for a, b in edges), min((math.hypot(x - hx, y - hy) - hr for hx, hy, hr in holes), default=INF))
        if de < 1.5:
            for lay in (0, 1): put(lay, k, de - EDGE_CLR, -1)
            if de < RV + 0.5: vip[k] = 1
        for poly, ls in keepouts:
            xs = [p[0] for p in poly]; ys = [p[1] for p in poly]
            if min(xs) - 1.2 <= x <= max(xs) + 1.2 and min(ys) - 1.2 <= y <= max(ys) + 1.2:
                ins = in_poly(x, y, poly)
                dd = min(d_pt_seg(x, y, *poly[q], *poly[(q + 1) % len(poly)]) for q in range(len(poly)))
                m = -dd if ins else dd
                for lay in (0, 1):
                    if ls[lay]: put(lay, k, m, -1)
                if ins or dd < RV + 0.05: vip[k] = 1
print('field done', flush=True)

# ------------------------------------------------------------------ own-net target sets (only copper already joined to the tree)
targets = {}   # net -> [set F, set B]
def mark_target(net, it):
    s = targets.setdefault(net, [set(), set()])
    x0, y0, x1, y1 = item_bbox(it)
    for j in range(max(0, int((y0 - T) / G)), min(NY - 1, int((y1 - T) / G) + 1) + 1):
        for i in range(max(0, int((x0 - L) / G)), min(NX - 1, int((x1 - L) / G) + 1) + 1):
            if item_dist(it, cx_(i), cy_(j)) <= -0.03:
                for lay in (0, 1):
                    if it['lay'][lay]: s[lay].add(idx(i, j))

DIRS = [(1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1)]
def astar(net, starts, w, tset, bbox, plane=False, max_r=None):
    """starts: list of (i, j, lay). Returns list of (i, j, lay) or None."""
    thr = w / 2 + MARG; vthr = RV + MARG
    bi0, bj0, bi1, bj1 = bbox
    if tset:
        ti = [k % NX for s in tset for k in s]; tj = [k // NX for s in tset for k in s]
        tb = (min(ti), min(tj), max(ti), max(tj)) if ti else None
    else: tb = None
    def h(i, j):
        if plane or not tb: return 0
        dx = max(tb[0] - i, 0, i - tb[2]); dy = max(tb[1] - j, 0, j - tb[3])
        return G * (max(dx, dy) + 0.4142 * min(dx, dy))
    def via_ok(k, i, j):
        return not vip[k] and m_for(0, k, net) >= vthr and m_for(1, k, net) >= vthr
    openq = []; best = {}; parent = {}
    for (i, j, lay) in starts:
        st = (i, j, lay, -1); best[st[:3]] = 0; heapq.heappush(openq, (h(i, j), 0, i, j, lay, -1))
    si, sj = starts[0][0], starts[0][1]
    n = 0
    while openq:
        f, gc, i, j, lay, dr = heapq.heappop(openq)
        if best.get((i, j, lay), INF) < gc - 1e-9: continue
        n += 1
        if n > 400000: return None
        k = idx(i, j)
        if (tset and k in tset[lay]) or (plane and (i, j) != (si, sj) and via_ok(k, i, j) and math.hypot(i - si, j - sj) * G >= 0.5):
            path = [(i, j, lay)]; cur = (i, j, lay)
            while cur in parent: cur = parent[cur]; path.append(cur)
            return path[::-1]
        if max_r and math.hypot(i - si, j - sj) * G > max_r: continue
        for d, (di, dj) in enumerate(DIRS):
            ni, nj = i + di, j + dj
            if not (bi0 <= ni <= bi1 and bj0 <= nj <= bj1): continue
            nk = idx(ni, nj)
            if m_for(lay, nk, net) < thr: continue
            if di and dj and (m_for(lay, idx(ni, j), net) < thr - 0.03 or m_for(lay, idx(i, nj), net) < thr - 0.03): continue
            c = gc + G * (1.4142 if di and dj else 1)
            if dr >= 0 and dr != d:
                t = min((d - dr) % 8, (dr - d) % 8)
                if t > 2: continue
                c += TURN * t
            key = (ni, nj, lay)
            if c < best.get(key, INF) - 1e-9:
                best[key] = c; parent[key] = (i, j, lay); heapq.heappush(openq, (c + h(ni, nj), c, ni, nj, lay, d))
        ol = 1 - lay
        if via_ok(k, i, j):
            c = gc + VIA_COST; key = (i, j, ol)
            if c < best.get(key, INF) - 1e-9:
                best[key] = c; parent[key] = (i, j, lay); heapq.heappush(openq, (c + h(i, j), c, i, j, ol, -1))
    return None

LAYN = ('F.Cu', 'B.Cu')
new_segs, new_vias = [], []
def commit(netname, path, w, start_xy, end_fix=None, plane=False):
    net = nid(netname)
    pts = [(cx_(i), cy_(j), lay) for i, j, lay in path]
    # merge collinear same-layer runs
    out = [pts[0]]
    for p in pts[1:]:
        if len(out) >= 2 and out[-1][2] == p[2] == out[-2][2]:
            a, b = out[-2], out[-1]
            if abs((b[0] - a[0]) * (p[1] - b[1]) - (b[1] - a[1]) * (p[0] - b[0])) < 1e-9: out[-1] = p; continue
        out.append(p)
    created = []
    if start_xy and math.hypot(start_xy[0] - out[0][0], start_xy[1] - out[0][1]) > 1e-6:
        created.append(('seg', netname, LAYN[out[0][2]], start_xy, out[0][:2], w))
    for a, b in zip(out, out[1:]):
        if a[2] != b[2]: created.append(('via', netname, a[:2]))
        elif a[:2] != b[:2]: created.append(('seg', netname, LAYN[a[2]], a[:2], b[:2], w))
    if plane: created.append(('via', netname, out[-1][:2]))
    if end_fix: created.append(('seg', netname, LAYN[out[-1][2]], out[-1][:2], end_fix, w))
    for c in created:
        if c[0] == 'seg':
            s = (c[1], c[2], (round(c[3][0], 4), round(c[3][1], 4)), (round(c[4][0], 4), round(c[4][1], 4)), c[5])
            if s[2] == s[3]: continue
            new_segs.append(s); it = seg_item(*s); add_item(it); mark_target(net, it)
        else:
            v = (c[1], (round(c[2][0], 4), round(c[2][1], 4)))
            if v in new_vias: continue
            new_vias.append(v); it = dict(net=net, lay=(True, True), kind='circle', g=(v[1][0], v[1][1], RV), ci=CLR, smd=False)
            add_item(it); mark_target(net, it)
    return created

def nearest_cell(x, y): return min(NX - 1, max(0, int(round((x - L) / G)))), min(NY - 1, max(0, int(round((y - T) / G))))
def pad_layers(it): return [l for l in (0, 1) if it['lay'][l]]
def bbox_of(points, margin):
    xs = [p[0] for p in points]; ys = [p[1] for p in points]
    i0, j0 = nearest_cell(min(xs) - margin, min(ys) - margin); i1, j1 = nearest_cell(max(xs) + margin, max(ys) + margin)
    return i0, j0, i1, j1
def end_projection(netname, xy, lay):
    """If the path ended inside a track of the net, return the foot point on its centreline."""
    best = None
    for s in segs + [(*q, False) for q in new_segs]:
        if s[0] != netname or s[1] != LAYN[lay]: continue
        a, b = s[2], s[3]
        d = d_pt_seg(*xy, *a, *b)
        if d <= s[4] / 2 and (best is None or d < best[0]):
            dx, dy = b[0] - a[0], b[1] - a[1]; l2 = dx * dx + dy * dy
            u = 0 if l2 == 0 else max(0, min(1, ((xy[0] - a[0]) * dx + (xy[1] - a[1]) * dy) / l2))
            best = (d, (a[0] + u * dx, a[1] + u * dy))
    if best and best[0] > 1e-4: return best[1]
    return None

report = []
def width_for(netname, pad):
    w = WIDTH.get(netname, 0.2)
    md = min(pad['g'][2], pad['g'][3]) if pad['kind'] == 'rect' else 2 * pad['g'][2]
    if md < 0.9: w = min(w, max(0.2, round(md - 0.15, 2)))
    return w

def components(netname, only=None):
    """Union-find over the net's pads and its existing copper. Returns list of components (lists of nodes)."""
    nodes = []
    for it in padlist:
        if it.get('netname') == netname and (only is None or it['name'] in only): nodes.append(('pad', it['lay'], it))
    for s in segs + [(*q, True) for q in new_segs]:
        if s[0] == netname: nodes.append(('seg', (s[1] == 'F.Cu', s[1] == 'B.Cu'), s))
    for v in vias + [(n, xy, RV, True) for n, xy in new_vias]:
        if v[0] == netname: nodes.append(('via', (True, True), v))
    def pts(n):
        if n[0] == 'seg': return [n[2][2], n[2][3]]
        if n[0] == 'via': return [n[2][1]]
        return [(n[2]['g'][0], n[2]['g'][1])]
    def contains(n, p):
        if n[0] == 'seg': return d_pt_seg(*p, *n[2][2], *n[2][3]) <= n[2][4] / 2 + 1e-6
        if n[0] == 'via': return math.hypot(p[0] - n[2][1][0], p[1] - n[2][1][1]) <= n[2][2] + 1e-6
        return item_dist(n[2], *p) <= 1e-6
    par = list(range(len(nodes)))
    def f(x):
        while par[x] != x: par[x] = par[par[x]]; x = par[x]
        return x
    for i in range(len(nodes)):
        for j in range(i + 1, len(nodes)):
            a_, b_ = nodes[i], nodes[j]
            if f(i) == f(j) or not any(a_[1][l] and b_[1][l] for l in (0, 1)): continue
            if any(contains(b_, q) for q in pts(a_)) or any(contains(a_, q) for q in pts(b_)): par[f(i)] = f(j)
    groups = {}
    for i, n in enumerate(nodes): groups.setdefault(f(i), []).append(n)
    return [g for g in groups.values() if any(n[0] == 'pad' for n in g)]

def mark_comp(net, comp):
    for kind, lay, q in comp:
        if kind == 'pad': mark_target(net, q)
        elif kind == 'seg': mark_target(net, seg_item(*q[:5]))
        else: mark_target(net, dict(net=net, lay=(True, True), kind='circle', g=(q[1][0], q[1][1], q[2]), ci=CLR, smd=False))

def route_net(netname, order=None, only=None):
    net = nid(netname)
    targets[net] = [set(), set()]
    comps = components(netname, only)
    if len(comps) < 2: return
    def key(c):
        names = [n[2]['name'] for n in c if n[0] == 'pad']
        if order:
            return min((order.index(x) for x in names if x in order), default=99)
        return -max(n[2]['g'][2] * (n[2]['g'][3] if n[2]['kind'] == 'rect' else n[2]['g'][2]) for n in c if n[0] == 'pad')
    comps.sort(key=key)
    tree = comps[0]; mark_comp(net, tree)
    tree_pts = [(n[2]['g'][0], n[2]['g'][1]) for n in tree if n[0] == 'pad']
    rest = comps[1:]
    while rest:
        def cdist(c):
            return min(math.hypot(n[2]['g'][0] - x, n[2]['g'][1] - y) for n in c if n[0] == 'pad' for x, y in tree_pts)
        rest.sort(key=lambda c: (key(c) if order else 0, cdist(c)) if order else cdist(c))
        c = rest.pop(0)
        cpads = [n[2] for n in c if n[0] == 'pad']
        big = any(n[0] != 'pad' for n in c) or any(min(p['g'][2], p['g'][3]) >= 0.9 if p['kind'] == 'rect' else p['g'][2] >= 0.45 for p in cpads)
        w = WIDTH.get(netname, 0.2) if big else min(width_for(netname, p) for p in cpads)
        starts, sxy = [], None
        for kind, lay, q in c:
            if kind == 'pad':
                i, j = nearest_cell(q['g'][0], q['g'][1]); starts += [(i, j, l) for l in (0, 1) if lay[l]]
                sxy = sxy or (q['g'][0], q['g'][1])
            elif kind == 'via':
                i, j = nearest_cell(*q[1]); starts += [(i, j, 0), (i, j, 1)]
            else:
                for e in (q[2], q[3]):
                    i, j = nearest_cell(*e); starts.append((i, j, 0 if q[1] == 'F.Cu' else 1))
        path = None
        allp = [(p['g'][0], p['g'][1]) for p in cpads]
        for margin in (4, 10, 40):
            bb = bbox_of(tree_pts + allp, margin)
            path = astar(net, starts, w, targets[net], bb)
            if path: break
        names = [p['name'] for p in cpads]
        if not path:
            report.append(f'FAIL {netname}: {names}'); continue
        # the path starts at a start cell: snap the first point onto the exact copper it left from
        si, sj, sl = path[0]; sx, sy = cx_(si), cy_(sj)
        anchor = None
        for kind, lay, q in c:
            if not lay[sl]: continue
            if kind == 'pad' and nearest_cell(q['g'][0], q['g'][1]) == (si, sj): anchor = (q['g'][0], q['g'][1])
            elif kind == 'via' and nearest_cell(*q[1]) == (si, sj): anchor = q[1]
            elif kind == 'seg':
                for e in (q[2], q[3]):
                    if nearest_cell(*e) == (si, sj): anchor = e
        endxy = (cx_(path[-1][0]), cy_(path[-1][1]))
        fix = end_projection(netname, endxy, path[-1][2])
        commit(netname, path, w, anchor, fix)
        mark_comp(net, c); tree_pts += allp

_gcomps = None
def gnd_escape(name, nvias=1, w=None):
    """Connect an SMD GND pad to the planes with its own via(s) (no via in pad)."""
    global _gcomps
    p = [q for q in padlist if q['name'] == name][0]
    if _gcomps is None: _gcomps = components('GND')
    for c in _gcomps:
        if any(n[0] == 'pad' and n[2] is p for n in c) and any(n[0] == 'via' or (n[0] == 'pad' and not n[2]['smd']) for n in c):
            return
    net = nid('GND'); w = w or width_for('GND', p)
    for _ in range(nvias):
        i, j = nearest_cell(p['g'][0], p['g'][1])
        bb = bbox_of([(p['g'][0], p['g'][1])], 3.5)
        path = astar(net, [(i, j, l) for l in pad_layers(p)], w, None, bb, plane=True, max_r=3.5)
        if not path: report.append(f'FAIL GND via {name}'); return
        commit('GND', path, w, (p['g'][0], p['g'][1]), plane=True)

# ------------------------------------------------------------------ routing plan (most critical first)
plan = [
    ('/BUCK_SW', ['U9.8', 'L1.1', 'C6.2', 'R20.1']), ('/BUCK_BST', None), ('/BUCK_FB', ['U9.5', 'C8.2', 'R19.1', 'R18.2']),
    ('/BUCK_RON', None), ('/BUCK_EN', ['U9.3', 'R16.1', 'R15.2']), ('/BUCK_RIP', None),
    ('/VSW', ['U9.2', 'C5.1', 'C4.1', 'Q1.2', 'R15.1', 'C3.2', 'R14.1']),
    ('/5V_BUCK', ['L1.2', 'C9.1', 'D6.2', 'C7.2', 'R18.1']), ('/5V', ['D6.1', 'C20.1', 'U8.1']),
]
gnd_first = [('U9.1', 1), ('C5.2', 2), ('C4.2', 2), ('C9.2', 2), ('R17.2', 1), ('R16.2', 1), ('R19.2', 1), ('C20.2', 1)]
plan2 = [('/M1_IN', None), ('/M3_IN', None), ('/M4_IN', None), ('/M7_IN', None), ('/VIN+1', ['R4.1', 'U3.7', 'U3.8', 'U3.6', 'U3.5', 'D1.2', 'TP3.1', 'U6.8']),
         ('/VIN+2', ['R5.1', 'U4.7', 'U4.8', 'U4.6', 'U4.5', 'D2.2', 'TP7.1', 'U7.8']),
         ('/M3_OUT', None), ('/M4_OUT', None),
         ('/KS1+', None), ('/KS1-', None), ('/KS2+', None), ('/KS2-', None),
         ('/VPOE', ['D1.1', 'D2.1', 'D3.1', 'Q1.3', 'D5.1', 'R10.1', 'D4.1']),
         ('/Q1_G', ['Q1.1', 'D5.2', 'R10.2', 'C3.1', 'R11.1']), ('/Q2_C', None), ('/Q2_B', None), ('/Q2_Z', None),
         ('/SCL', ['U7.5', 'R7.2', 'U6.5', 'U8.10', 'TP12.1']), ('/SDA', ['U7.4', 'U6.4', 'R6.2', 'U8.12', 'TP11.1']),
         ('/3.3V', ['U8.8', 'C1.1', 'U6.6', 'C2.1', 'U7.6', 'U7.2', 'R6.1', 'R7.1', 'R8.1', 'R9.1', 'TP9.1']),
         ('/Alert_2', ['U7.3', 'R9.2', 'U8.13', 'TP14.1']), ('/Alert_1', ['U6.3', 'R8.2', 'U8.11', 'TP13.1'])]
for net, order in plan: route_net(net, order); print('routed', net, flush=True)
for name, n in gnd_first: gnd_escape(name, n)
done_gnd = {n for n, _ in gnd_first}
for p in sorted(padlist, key=lambda q: (q['name'].split('.')[0] not in ('U3', 'U4', 'K1'), q['name'])):
    if p.get('netname') == 'GND' and p['smd'] and p['name'] not in done_gnd and not p['name'].startswith('U9.9'):
        gnd_escape(p['name'], 2 if p['name'].split('.')[0] in ('D3', 'C1', 'C2') or p['name'] in ('K1.15', 'K1.24') else 1)
print('GND done', flush=True)
for net, order in plan2:
    if net == '/SCL': route_net('/3.3V', ['U7.2', 'U7.6'], only={'U7.2', 'U7.6'})   # A0 strap before the I2C fan-out
    route_net(net, order); print('routed', net, flush=True)


# ------------------------------------------------------------------ extra vias on thick nets (rule 4)
def exact_ok(kind, net, geom):
    """exact clearance of a candidate via/segment against all copper of other nets."""
    allsegs = segs + [(*s, True) for s in new_segs]
    allvias = vias + [(n, xy, RV, True) for n, xy in new_vias]
    if kind == 'via':
        x, y = geom
        for it in padlist:
            if it.get('netname') == net and not it['smd']: continue
            d = item_dist(it, x, y) - RV
            if it.get('netname') != net and d < CLR: return False
            if it['smd'] and d < 0.0: return False
        for n, xy, r, _ in allvias:
            if (x, y) == xy: continue
            if math.hypot(x - xy[0], y - xy[1]) < r + RV + (CLR if n != net else 0.0): return False
        for s in allsegs:
            if s[0] != net and d_pt_seg(x, y, *s[2], *s[3]) - s[4] / 2 - RV < (ETH_CLR if s[0].startswith('/ETH') else CLR): return False
        return inside_board(x, y) and not vip[idx(*nearest_cell(x, y))]
    return True
def seg_ok(net, layer, a, b, w):
    for it in padlist:
        if it.get('netname') == net or not it['lay'][layer == 'B.Cu']: continue
        d = (d_seg_rect(a, b, *it['g']) if it['kind'] == 'rect' else d_pt_seg(it['g'][0], it['g'][1], *a, *b) - it['g'][2]) - w / 2
        if d < CLR: return False
    for s2 in segs + [(*s, True) for s in new_segs]:
        if s2[0] != net and s2[1] == layer and d_seg_seg(a, b, s2[2], s2[3]) - w / 2 - s2[4] / 2 < (ETH_CLR if s2[0].startswith('/ETH') else CLR): return False
    for n2, xy2, r2, _ in vias + [(q, p_, RV, True) for q, p_ in new_vias]:
        if n2 != net and d_pt_seg(*xy2, *a, *b) - r2 - w / 2 < CLR: return False
    return True
# hand straps: LM5164 input-cap ground tied on the top layer to the GND pin and exposed pad (datasheet 7.4.1 items 1, 4)
STRAPS = [('GND', 'F.Cu', (147.0, 100.8), (150.0, 100.8), 0.5), ('GND', 'F.Cu', (150.0, 100.95), (152.35, 100.95), 0.5),
          ('GND', 'F.Cu', (152.35, 100.9), (154.045, 101.5), 0.4)]
for s in STRAPS:
    if seg_ok(*s): new_segs.append(s); add_item(seg_item(*s))
    else: report.append(f'strap rejected {s}')
added = 0
for n, xy in list(new_vias):
    if n not in THICK: continue
    for dx, dy in ((0.85, 0), (-0.85, 0), (0, 0.85), (0, -0.85)):
        c = (round(xy[0] + dx, 3), round(xy[1] + dy, 3))
        if not exact_ok('via', n, c): continue
        # both layers must reach it: short stubs on F and B
        if not all(seg_ok(n, lay, xy, c, WIDTH[n]) for lay in ('F.Cu', 'B.Cu')): continue
        new_vias.append((n, c))
        for lay in ('F.Cu', 'B.Cu'): new_segs.append((n, lay, xy, c, WIDTH[n]))
        added += 1; break
print('extra thick vias', added)

# ------------------------------------------------------------------ remove dangling stubs (non-Ethernet), repeat until stable
def prune_dangling():
    global segs, new_segs
    removed = 0
    while True:
        alls = [(s, False) for s in segs] + [(s, True) for s in new_segs]
        dead = set()
        for idx_, (s, isnew) in enumerate(alls):
            net, layer = s[0], s[1]
            if net.startswith('/ETH'): continue
            for e in (s[2], s[3]):
                ok = False
                for it in padlist:
                    if it.get('netname') == net and it['lay'][layer == 'B.Cu'] and item_dist(it, *e) <= 1e-6: ok = True; break
                if not ok:
                    for n2, xy, r2, *_ in vias + [(q, p_, RV) for q, p_ in new_vias]:
                        if n2 == net and math.hypot(e[0] - xy[0], e[1] - xy[1]) <= r2 + 1e-6: ok = True; break
                if not ok:
                    for j, (s2, _) in enumerate(alls):
                        if j != idx_ and s2[0] == net and s2[1] == layer and d_pt_seg(*e, *s2[2], *s2[3]) <= s2[4] / 2 + 1e-6: ok = True; break
                if not ok: dead.add(idx_); break
        if not dead: break
        removed += len(dead)
        segs = [s for k, (s, n) in enumerate(alls) if not n and k not in dead]
        new_segs = [s[:5] for k, (s, n) in enumerate(alls) if n and k not in dead]
    return removed
removed_stubs = prune_dangling()
print('dangling stubs removed', removed_stubs)
# ------------------------------------------------------------------ exact DRC of everything new
errs = []
allsegs = segs + [(*s, True) for s in new_segs]
allvias = vias + [(n, xy, RV, True) for n, xy in new_vias]
def clr_between(n1, n2):
    return ETH_CLR if (n1.startswith('/ETH') or n2.startswith('/ETH')) and n1 != n2 else CLR
for s in allsegs:
    if not s[5]: continue
    net, layer, a, b, w = s[:5]
    for it in padlist:
        if it.get('netname') == net or not it['lay'][layer == 'B.Cu']: continue
        d = (d_seg_rect(a, b, *it['g']) if it['kind'] == 'rect' else d_pt_seg(it['g'][0], it['g'][1], *a, *b) - it['g'][2]) - w / 2
        if d < CLR - 1e-4: errs.append(f'{net} {layer} {a}-{b} to pad {it["name"]} ({it.get("netname")}) {d:.3f}')
    for it in items:
        if it['net'] == -1 and it['kind'] == 'circle':
            d = d_pt_seg(it['g'][0], it['g'][1], *a, *b) - it['g'][2] - w / 2
            if d < 0.3: errs.append(f'{net} {a}-{b} to NPTH {d:.3f}')
    for s2 in allsegs:
        if s2[0] == net or s2[1] != layer or s2 is s: continue
        d = d_seg_seg(a, b, s2[2], s2[3]) - w / 2 - s2[4] / 2
        if d < clr_between(net, s2[0]) - 1e-4: errs.append(f'{net} vs {s2[0]} {layer} {a}-{b} / {s2[2]}-{s2[3]} {d:.3f}')
    for n2, xy, r, _ in allvias:
        if n2 != net and d_pt_seg(*xy, *a, *b) - r - w / 2 < CLR - 1e-4: errs.append(f'{net} {a}-{b} to via {n2} {xy}')
    de = min(d_seg_seg(a, b, *e) for e in edges) - w / 2
    for hx, hy, hr in holes: de = min(de, d_pt_seg(hx, hy, *a, *b) - hr - w / 2)
    if de < EDGE_CLR - 1e-4: errs.append(f'{net} {a}-{b} {de:.2f} from edge')
    for poly, ls in keepouts:
        if not ls[layer == 'B.Cu']: continue
        for q in range(13):
            x, y = a[0] + (b[0] - a[0]) * q / 12, a[1] + (b[1] - a[1]) * q / 12
            if in_poly(x, y, poly) or min(d_pt_seg(x, y, *poly[t], *poly[(t + 1) % len(poly)]) for t in range(len(poly))) < w / 2:
                errs.append(f'{net} {a}-{b} in keepout'); break
for n, xy, r, new in allvias:
    if not new: continue
    if not exact_ok('via', n, xy): errs.append(f'via {n} {xy} clearance/in-pad')
    for poly, ls in keepouts:
        if in_poly(*xy, poly): errs.append(f'via {n} {xy} in keepout')

# connectivity: every pad of every routed net reachable through copper
def connected_report():
    bad = []
    nets = {}
    for it in padlist:
        if it.get('netname'): nets.setdefault(it['netname'], []).append(it)
    for net, pl in nets.items():
        if net.startswith('/ETH') or len(pl) < 2 and net != 'GND': continue
        nodes = []   # (kind, layers, geom)
        for it in pl: nodes.append(('pad', it['lay'], it))
        for s in allsegs:
            if s[0] == net: nodes.append(('seg', (s[1] == 'F.Cu', s[1] == 'B.Cu'), s))
        for v in allvias:
            if v[0] == net: nodes.append(('via', (True, True), v))
        def touch(a, b):
            if not any(a[1][l] and b[1][l] for l in (0, 1)): return False
            def pts(n):
                if n[0] == 'seg': return [n[2][2], n[2][3]]
                if n[0] == 'via': return [n[2][1]]
                return [(n[2]['g'][0], n[2]['g'][1])]
            def contains(n, p):
                if n[0] == 'seg': return d_pt_seg(*p, *n[2][2], *n[2][3]) <= n[2][4] / 2 + 1e-6
                if n[0] == 'via': return math.hypot(p[0] - n[2][1][0], p[1] - n[2][1][1]) <= n[2][2] + 1e-6
                return item_dist(n[2], *p) <= 1e-6
            return any(contains(b, p) for p in pts(a)) or any(contains(a, p) for p in pts(b))
        comp = list(range(len(nodes)))
        def find(x):
            while comp[x] != x: comp[x] = comp[comp[x]]; x = comp[x]
            return x
        for i in range(len(nodes)):
            for j in range(i + 1, len(nodes)):
                if find(i) != find(j) and touch(nodes[i], nodes[j]): comp[find(i)] = find(j)
        if net == 'GND':   # through-hole pads and vias all land on the In1/In2 planes
            plane = [i for i, n in enumerate(nodes) if n[0] == 'via' or (n[0] == 'pad' and not n[2]['smd'])]
            for i in plane[1:]: comp[find(i)] = find(plane[0])
        groups = {}
        for i, n in enumerate(nodes):
            if n[0] == 'pad': groups.setdefault(find(i), []).append(n[2]['name'])
        if len(groups) > 1: bad.append((net, sorted(groups.values(), key=len)[:-1]))
    return bad
unconn = connected_report()

print('\n'.join(report) or 'all connections routed')
print('new segments', len(new_segs), 'new vias', len(new_vias))
print('exact DRC errors:', len(errs))
for e in errs[:60]: print('  ', e)
print('unconnected:', len(unconn))
for u in unconn: print('  ', u)

out = []
for s in [q[:5] for q in segs] + new_segs:
    net, layer, a, b, w = s
    out.append(f'\t(segment\n\t\t(start {a[0]} {a[1]})\n\t\t(end {b[0]} {b[1]})\n\t\t(width {w})\n\t\t(layer "{layer}")\n\t\t(net "{net}")\n\t\t(uuid "{nu()}")\n\t)\n')
for net, xy, r_, _ in vias:
    out.append(f'\t(via\n\t\t(at {xy[0]} {xy[1]})\n\t\t(size {round(2 * r_, 3)})\n\t\t(drill {DRILL[xy]})\n\t\t(layers "F.Cu" "B.Cu")\n\t\t(net "{net}")\n\t\t(uuid "{nu()}")\n\t)\n')
for net, xy in new_vias:
    out.append(f'\t(via\n\t\t(at {xy[0]} {xy[1]})\n\t\t(size {2 * RV})\n\t\t(drill {VDRILL})\n\t\t(layers "F.Cu" "B.Cu")\n\t\t(net "{net}")\n\t\t(uuid "{nu()}")\n\t)\n')
kill = sorted((n.start, n.end) for k in ('segment', 'via') for n in children(root, k))
body, pos = [], 0
for s0, e0 in kill:
    while text[s0 - 1] in ' \t': s0 -= 1
    if text[e0:e0 + 1] == '\n': e0 += 1
    body.append(text[pos:s0]); pos = e0
body.append(text[pos:]); base = ''.join(body)
end = base.rstrip().rfind(')')
open(DST, 'w').write(base[:end] + ''.join(out) + base[end:])
