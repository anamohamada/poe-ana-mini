"""Route the eight Ethernet pairs as 100-ohm coupled microstrip, plus pair-side GND stitching, and DRC-check them."""
import sys, uuid, math
sys.path.insert(0, '/tmp/claude-16904/s/694221188800/scratchpad')
from sx import *
from padpos import pads

SRC, DST = sys.argv[1], sys.argv[2]
t = open(SRC).read(); r = parse(t)
P = pads(r)
nu = lambda: str(uuid.uuid4())
W, GAP = 0.22, 0.20            # 100 ohm differential on JLC 7628 outer layers (verify in fab calculator)
PITCH = W + GAP
CLR = 0.20                      # copper clearance to other nets
VIA_D, VIA_DR = 0.6, 0.3
EDGE_MIN = 1.0                  # rule 8: high-speed >= 1 mm from board edge

def pad(ref, num):
    return [p for p in P[ref] if p['num'] == num][0]
def pxy(ref, num):
    p = pad(ref, num); return (p['x'], p['y'])

segs, vias = [], []   # (net, layer, (x1,y1), (x2,y2), width) ; (net, (x,y), d, drill)
def path(net, layer, pts):
    for a, b in zip(pts, pts[1:]):
        if a != b: segs.append((net, layer, (round(a[0], 4), round(a[1], 4)), (round(b[0], 4), round(b[1], 4)), W))
def via(net, x, y, d=VIA_D, drill=VIA_DR):
    vias.append((net, (round(x, 4), round(y, 4)), d, drill))

N = lambda s: '/ETH_' + s
# ------------------------------------------------------------- PSE side: J1 -> K1 top row (entered from below)
x_join = 80.53   # first point clear of J1's pin field
# A on F.Cu
a_p, a_n = pxy('J1', '1'), pxy('J1', '2'); k_ap, k_an = pxy('K1', '12'), pxy('K1', '11')
path(N('PSE_A_P'), 'F.Cu', [a_p, (k_ap[0], a_p[1]), k_ap])
yA = a_p[1] + PITCH
path(N('PSE_A_N'), 'F.Cu', [a_n, (x_join, yA), (k_an[0], yA), k_an])
# C on F.Cu (P above N at the jack)
c_p, c_n = pxy('J1', '4'), pxy('J1', '5'); k_cp, k_cn = pxy('K1', '6'), pxy('K1', '5')
yC = c_n[1] - PITCH
path(N('PSE_C_P'), 'F.Cu', [c_p, (x_join, yC), (k_cp[0], yC), k_cp])
path(N('PSE_C_N'), 'F.Cu', [c_n, (k_cn[0], c_n[1]), k_cn])
# D on F.Cu
d_p, d_n = pxy('J1', '7'), pxy('J1', '8'); k_dp, k_dn = pxy('K1', '3'), pxy('K1', '2')
yD = d_p[1] + PITCH
path(N('PSE_D_P'), 'F.Cu', [d_p, (k_dp[0], d_p[1]), k_dp])
path(N('PSE_D_N'), 'F.Cu', [d_n, (x_join, yD), (k_dn[0], yD), k_dn])
# B: 3-6 split pair, both wires on B.Cu, up to F.Cu through two vias just under K1's pads
b_p, b_n = pxy('J1', '3'), pxy('J1', '6'); k_bp, k_bn = pxy('K1', '9'), pxy('K1', '8')
vy = 95.0
yB = b_p[1] + PITCH
path(N('PSE_B_P'), 'B.Cu', [b_p, (k_bp[0] - (yB - PITCH - vy), b_p[1]), (k_bp[0], vy)])
path(N('PSE_B_N'), 'B.Cu', [b_n, (b_n[0] + (b_n[1] - yB), yB), (k_bn[0] - (yB - vy), yB), (k_bn[0], vy)])
for (x, y), net in (((k_bp[0], vy), N('PSE_B_P')), ((k_bn[0], vy), N('PSE_B_N'))):
    via(net, x, y)
path(N('PSE_B_P'), 'F.Cu', [(k_bp[0], vy), k_bp])
path(N('PSE_B_N'), 'F.Cu', [(k_bn[0], vy), k_bn])
via('GND', 87.6, 95.0); via('GND', 92.2, 96.0)      # return-path vias either side of the B layer change

# ------------------------------------------------------------- CAM side: K1 bottom row -> J7, lanes along the bottom strip
LANE = {  # net: (layer, lane y, corridor x at J7)
    'CAM_D_N': ('F.Cu', 111.88, 164.10), 'CAM_D_P': ('F.Cu', 112.30, 164.52),
    'CAM_C_N': ('F.Cu', 113.18, 165.18), 'CAM_C_P': ('F.Cu', 113.60, 165.60),
    'CAM_B_N': ('B.Cu', 111.88, 164.10), 'CAM_B_P': ('B.Cu', 112.30, 164.52),
    'CAM_A_N': ('B.Cu', 113.18, 165.18), 'CAM_A_P': ('B.Cu', 113.60, 165.60)}
K1PIN = {'CAM_A_P': '13', 'CAM_A_N': '14', 'CAM_B_P': '16', 'CAM_B_N': '17', 'CAM_C_P': '19', 'CAM_C_N': '20', 'CAM_D_P': '22', 'CAM_D_N': '23'}
J7PIN = {'CAM_A_P': '1', 'CAM_A_N': '2', 'CAM_B_P': '3', 'CAM_B_N': '6', 'CAM_C_P': '4', 'CAM_C_N': '5', 'CAM_D_P': '7', 'CAM_D_N': '8'}
VIA_Y = 109.15
for nm, (layer, ly, cx) in LANE.items():
    kp, jp = pxy('K1', K1PIN[nm]), pxy('J7', J7PIN[nm])
    if layer == 'B.Cu':
        path(N(nm), 'F.Cu', [kp, (kp[0], VIA_Y)]); via(N(nm), kp[0], VIA_Y)
        start = (kp[0], VIA_Y)
    else:
        start = kp
    path(N(nm), layer, [start, (kp[0], ly), (cx, ly), (cx, jp[1]), jp])
# GND vias next to the A/B layer change (K1.15 is GND and sits between the pairs) and stitching along the lanes (rule 7)
via('GND', pxy('K1', '15')[0], VIA_Y)
via('GND', 84.25, VIA_Y)
for x in [111.5, 116.5] + [127.27 + 2.54 * k for k in range(0, 10, 2)] + [156.0, 160.0]:
    via('GND', x, 110.95)

# ------------------------------------------------------------- DRC
def d_pt_seg(p, a, b):
    ax, ay = a; bx, by = b; px, py = p
    dx, dy = bx - ax, by - ay; L2 = dx * dx + dy * dy
    u = 0 if L2 == 0 else max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / L2))
    return math.hypot(px - ax - u * dx, py - ay - u * dy)
def seg_inter(a, b, c, d):
    def o(p, q, r_): return (q[0] - p[0]) * (r_[1] - p[1]) - (q[1] - p[1]) * (r_[0] - p[0])
    return (o(a, b, c) * o(a, b, d) < 0) and (o(c, d, a) * o(c, d, b) < 0)
def d_seg_seg(a, b, c, d):
    if seg_inter(a, b, c, d): return 0.0
    return min(d_pt_seg(a, c, d), d_pt_seg(b, c, d), d_pt_seg(c, a, b), d_pt_seg(d, a, b))
def d_seg_rect(a, b, cx, cy, w, h):
    x0, x1, y0, y1 = cx - w / 2, cx + w / 2, cy - h / 2, cy + h / 2
    if x0 <= a[0] <= x1 and y0 <= a[1] <= y1: return 0.0
    cs = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    return min(d_seg_seg(a, b, cs[i], cs[(i + 1) % 4]) for i in range(4))

copper = []   # (net, layers set, kind, geom)
for ref, plist in P.items():
    for p in plist:
        lay = set(p['layers'])
        if '*.Cu' in lay or p['kind'] in ('thru_hole', 'np_thru_hole'): lay = {'F.Cu', 'B.Cu'}
        lay = {l for l in lay if l in ('F.Cu', 'B.Cu')}
        if p['kind'] == 'np_thru_hole':
            copper.append((f'NPTH:{ref}', lay, 'circle', (p['x'], p['y'], p['drill'] / 2 if p['drill'] else p['w'] / 2)))
        elif p['shape'] == 'circle':
            copper.append((p['net'] or f'NC:{ref}.{p["num"]}', lay, 'circle', (p['x'], p['y'], p['w'] / 2)))
        else:
            copper.append((p['net'] or f'NC:{ref}.{p["num"]}', lay, 'rect', (p['x'], p['y'], p['w'], p['h'])))
for net, (x, y), d, dr in vias:
    copper.append((net, {'F.Cu', 'B.Cu'}, 'circle', (x, y, d / 2)))

# board geometry
edges = []
for k in ('gr_line', 'gr_arc'):
    for g in children(r, k):
        if val(child(g, 'layer')[1]) == 'Edge.Cuts':
            s, e = child(g, 'start'), child(g, 'end'); m = child(g, 'mid')
            pts = [(float(s[1]), float(s[2]))] + ([(float(m[1]), float(m[2]))] if m else []) + [(float(e[1]), float(e[2]))]
            edges += list(zip(pts, pts[1:]))
holes = [(float(child(g, 'center')[1]), float(child(g, 'center')[2]), abs(float(child(g, 'end')[1]) - float(child(g, 'center')[1])))
         for g in children(r, 'gr_circle') if val(child(g, 'layer')[1]) == 'Edge.Cuts']
keepouts = []
for z in children(r, 'zone'):
    ko = child(z, 'keepout')
    if ko is None: continue
    tr = [c for c in ko if isinstance(c, Node) and head(c) == 'tracks']
    if tr and val(tr[0][1]) == 'not_allowed':
        pts = [(float(q[1]), float(q[2])) for q in children(child(child(z, 'polygon'), 'pts'), 'xy')]
        keepouts.append((val(child(z, 'name')[1]), pts))
def in_poly(p, poly):
    x, y = p; c = False
    for i in range(len(poly)):
        (x1, y1), (x2, y2) = poly[i], poly[(i + 1) % len(poly)]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1: c = not c
    return c

def seg_errs(i, S, V):
    net, layer, a, b, w = S[i]; out = []
    for cnet, lay, kind, g in copper:
        if layer not in lay or cnet == net: continue
        d = d_pt_seg(g[:2], a, b) - g[2] if kind == 'circle' else d_seg_rect(a, b, *g)
        if d - w / 2 < CLR - 1e-6: out.append(f'{net} {layer} {a}-{b} too close to {cnet} ({d - w / 2:.3f})')
    for vn, (x, y), d, dr in V:
        if vn != net and d_pt_seg((x, y), a, b) - d / 2 - w / 2 < CLR - 1e-6: out.append(f'{net} {a}-{b} too close to via {vn} {(x, y)}')
    for j, (n2, l2, c, d_, w2) in enumerate(S):
        if j == i or l2 != layer or n2 == net: continue
        dd = d_seg_seg(a, b, c, d_) - w / 2 - w2 / 2
        if dd < CLR - 1e-6: out.append(f'{net} vs {n2} {layer} {a}-{b} / {c}-{d_} ({dd:.3f})')
    de = min(d_seg_seg(a, b, e0, e1) for e0, e1 in edges) - w / 2
    for hx, hy, hr in holes: de = min(de, d_pt_seg((hx, hy), a, b) - hr - w / 2)
    if de < EDGE_MIN - 1e-6: out.append(f'{net} {a}-{b} {de:.2f} mm from board edge')
    for name, poly in keepouts:
        for s_ in range(13):
            q = (a[0] + (b[0] - a[0]) * s_ / 12, a[1] + (b[1] - a[1]) * s_ / 12)
            if in_poly(q, poly): out.append(f'{net} enters keepout {name}'); break
    return out
def via_errs(v):
    net, (x, y), d, dr = v; out = []
    for cnet, lay, kind, g in copper:
        if cnet == net: continue
        dd = (math.hypot(x - g[0], y - g[1]) - g[2] if kind == 'circle' else d_seg_rect((x, y), (x, y), *g)) - d / 2
        if dd < CLR - 1e-6: out.append(f'via {net} {(x, y)} too close to {cnet} ({dd:.3f})')
    for n2, (x2, y2), d2, _ in vias:
        if n2 != net and (x2, y2) != (x, y) and math.hypot(x - x2, y - y2) - d / 2 - d2 / 2 < CLR: out.append(f'via {net} {(x, y)} too close to via {n2}')
    for n2, layer, a, b, w in segs:
        if n2 != net and d_pt_seg((x, y), a, b) - d / 2 - w / 2 < CLR - 1e-6: out.append(f'via {net} {(x, y)} too close to track {n2}')
    for name, poly in keepouts:
        if in_poly((x, y), poly): out.append(f'via {net} {(x, y)} inside keepout {name}')
    if min(d_pt_seg((x, y), e0, e1) for e0, e1 in edges) - d / 2 < 0.5: out.append(f'via {net} {(x, y)} near edge')
    return out
def length(net): return sum(math.dist(a, b) for n, l, a, b, w in segs if n == net) + 1.6 * sum(1 for v in vias if v[0] == net)

# ------------------------------------------------------------- intra-pair length tuning (bumps on the short wire, away from its partner)
def bumps(x0, y, n, h, s, c=0.15, f=0.66, g=0.66):
    pts, x = [], x0
    for _ in range(n):
        pts += [(x, y), (x + c, y + s * c), (x + c, y + s * (h - c)), (x + 2 * c, y + s * h), (x + 2 * c + f, y + s * h),
                (x + 3 * c + f, y + s * (h - c)), (x + 3 * c + f, y + s * c), (x + 4 * c + f, y)]
        x += 4 * c + f + g
    return pts, x - g
def tune(pair, hmax, start=None, c=0.15):
    pn, nn = N(pair + '_P'), N(pair + '_N')
    lp, ln = length(pn), length(nn)
    net, partner, need = (pn, nn, ln - lp) if lp < ln else (nn, pn, lp - ln)
    if need < 0.3: return f'{pair}: skew {need:.2f} mm, no tuning'
    # longest horizontal run of the short wire; bump away from the partner's parallel run
    idx = max((i for i, s_ in enumerate(segs) if s_[0] == net and s_[2][1] == s_[3][1]), key=lambda i: abs(segs[i][3][0] - segs[i][2][0]))
    _, layer, a, b, w = segs[idx]; y = a[1]
    py = [s_[2][1] for s_ in segs if s_[0] == partner and s_[1] == layer and s_[2][1] == s_[3][1] and abs(s_[2][1] - y) < 0.5]
    side = -1 if py and py[0] > y else 1
    xa, xb = sorted((a[0], b[0]))
    for hcap in [h_ / 100 for h_ in range(int(hmax * 100), int(300 * c) - 1, -5)]:
        for n in range(1, 30):
            h = (need / n + 2.343 * c) / 2
            if h <= hcap: break
        if h < 3 * c: h = 3 * c
        span = n * (4 * c + 0.66) + (n - 1) * 0.66
        x0s = [xa + 1.0 + 0.25 * k for k in range(int((xb - xa - 2.0 - span) / 0.25) + 1)]
        if start is not None: x0s.sort(key=lambda q: abs(q - start))
        for x0 in x0s:
            pts, x1 = bumps(x0, y, n, h, side, c)
            new = [(net, layer, (round(p[0], 4), round(p[1], 4)), (round(q[0], 4), round(q[1], 4)), W) for p, q in zip(pts, pts[1:])]
            if a[0] > b[0]: new = [(net, layer, q, p, W) for net_, layer_, p, q, w_ in reversed(new)]
            trial = segs[:idx] + [(net, layer, a, (x0, y) if a[0] < b[0] else (x1, y), W)] + new + [(net, layer, (x1, y) if a[0] < b[0] else (x0, y), b, W)] + segs[idx + 1:]
            if a[0] > b[0]: trial[idx] = (net, layer, a, (round(x1, 4), y), W); trial[idx + len(new) + 1] = (net, layer, (round(x0, 4), y), b, W)
            ok = all(not seg_errs(i, trial, vias) for i in range(idx, idx + len(new) + 2))
            if ok:
                segs[:] = trial
                return f'{pair}: {n} bumps x {h:.2f} mm on {net.split("_", 1)[1]} at x {x0:.1f}'
    return f'{pair}: NO tuning spot found (need {need:.2f})'
for args in [('PSE_C', 1.2, None), ('CAM_A', 0.45, 110), ('CAM_B', 0.45, 110), ('CAM_C', 0.28, 110, 0.08), ('CAM_D', 0.45, 110)]:
    print(tune(*args))

errs = [e for i in range(len(segs)) for e in seg_errs(i, segs, vias)] + [e for v in vias for e in via_errs(v)]
# ------------------------------------------------------------- lengths / skew
print('pair        P len   N len   skew (mm)')
for side in ('PSE', 'CAM'):
    for pr in 'ABCD':
        lp, ln = length(N(f'{side}_{pr}_P')), length(N(f'{side}_{pr}_N'))
        print(f'{side}_{pr}     {lp:6.2f}  {ln:6.2f}  {lp - ln:+6.2f}')
print('segments', len(segs), 'vias', len(vias))
print('DRC errors:', len(errs))
for e in errs[:40]: print('  ', e)

# ------------------------------------------------------------- write
out = []
for net, layer, a, b, w in segs:
    out.append(f'\t(segment\n\t\t(start {a[0]} {a[1]})\n\t\t(end {b[0]} {b[1]})\n\t\t(width {w})\n\t\t(layer "{layer}")\n\t\t(net "{net}")\n\t\t(uuid "{nu()}")\n\t)\n')
for net, (x, y), d, dr in vias:
    out.append(f'\t(via\n\t\t(at {x} {y})\n\t\t(size {d})\n\t\t(drill {dr})\n\t\t(layers "F.Cu" "B.Cu")\n\t\t(net "{net}")\n\t\t(uuid "{nu()}")\n\t)\n')
end = t.rstrip().rfind(')')
open(DST, 'w').write(t[:end] + ''.join(out) + t[end:])
