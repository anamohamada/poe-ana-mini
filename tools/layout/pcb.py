"""Rebuild poe-s3-mini.kicad_pcb as a pen-shaped board: strip old layout, sync footprints/nets to the schematic,
place parts, draw outline and planes."""
import sys, uuid, re, math, os
sys.path.insert(0, '/tmp/claude-16904/s/694221188800/scratchpad')
from sx import *
from net import libpins, pinpos, key

PRJ = '/home/ahmada/poe-s3-mini'
SCH = f'{PRJ}/poe-s3-mini.kicad_sch'
PCB_IN, PCB_OUT = sys.argv[1], sys.argv[2]
nu = lambda: str(uuid.uuid4())
F = float

# ------------------------------------------------------------------ netlist from schematic
st = open(SCH).read(); sr = parse(st)
libs = {val(s[1]): s for s in children(child(sr, 'lib_symbols'), 'symbol')}
par = {}
def find(a):
    par.setdefault(a, a)
    while par[a] != a:
        par[a] = par[par[a]]; a = par[a]
    return a
def uni(a, b): par[find(a)] = find(b)
wires = []
for w in children(sr, 'wire'):
    p = children(child(w, 'pts'), 'xy'); a, b = key(p[0][1], p[0][2]), key(p[1][1], p[1][2]); uni(a, b); wires.append((a, b))
pts = set()
for a, b in wires: pts |= {a, b}
labels = []
for k in ('label', 'global_label'):
    for n in children(sr, k):
        at = child(n, 'at'); p = key(at[1], at[2]); labels.append((val(n[1]), p, k)); pts.add(p)
syms = {}
pins = []
for s in children(sr, 'symbol'):
    ref = prop(s, 'Reference')
    for num, name, p in pinpos(s, libpins(libs[val(child(s, 'lib_id')[1])])):
        pins.append((ref, num, name, p)); pts.add(p)
    if not ref.startswith('#'):
        syms[ref] = s
for p in pts:
    for a, b in wires:
        if (a[0] == b[0] == p[0] and min(a[1], b[1]) <= p[1] <= max(a[1], b[1])) or (a[1] == b[1] == p[1] and min(a[0], b[0]) <= p[0] <= max(a[0], b[0])):
            uni(p, a)
first = {}
for name, p, k in labels:
    if name in first: uni(p, first[name])
    else: first[name] = ('L', name); uni(p, first[name])
for ref, num, name, p in pins:
    if ref.startswith('#PWR'):
        v = prop([s for s in children(sr, 'symbol') if prop(s, 'Reference') == ref][0], 'Value')
        uni(p, ('P', v))
gname = {}
for name, p, k in labels:
    g = find(p)
    nm = name if k == 'global_label' else '/' + name
    if k == 'global_label' or g not in gname: gname[g] = nm
for ref, num, name, p in pins:
    if ref.startswith('#PWR'):
        v = prop([s for s in children(sr, 'symbol') if prop(s, 'Reference') == ref][0], 'Value')
        gname[find(p)] = v
members = {}
for ref, num, name, p in pins:
    if not ref.startswith('#'):
        members.setdefault(find(p), []).append((ref, num, name))
pinnet = {}
for g, mem in members.items():
    if g in gname: nm = gname[g]
    elif len(mem) >= 2:
        ref, num, name = sorted(mem)[0]
        nm = f'Net-({ref}-{name if name not in ("~", "") else "Pad" + num})'
    else: nm = None
    for ref, num, name in mem:
        pinnet[(ref, num)] = nm

# ------------------------------------------------------------------ load pcb
pt = open(PCB_IN).read(); pr = parse(pt)
sym_by_uuid = {val(child(s, 'uuid')[1]): ref for ref, s in syms.items()}
dead = set()
kept = {}
for f in children(pr, 'footprint'):
    path = child(f, 'path')
    ref = sym_by_uuid.get(val(path[1]).strip('/')) if path else None
    if ref and prop(f, 'Reference') == ref and val(f[1]) == prop(syms[ref], 'Footprint'):
        kept[ref] = f
    else:
        dead.add(f.start)
for k in ('segment', 'via', 'arc', 'zone', 'gr_line', 'gr_arc', 'gr_text', 'gr_rect', 'gr_poly', 'gr_circle', 'dimension', 'group', 'generated'):
    for n in children(pr, k):
        dead.add(n.start)
missing = [r for r in syms if r not in kept]

# ------------------------------------------------------------------ footprint text builders
def lib_fp_path(libid):
    lib, name = libid.split(':')
    if lib == 'PoeS3Mini': return f'{PRJ}/Libraries/PoeS3Mini.pretty/{name}.kicad_mod'
    return f'/usr/share/kicad/footprints/{lib}.pretty/{name}.kicad_mod'

def rot_xy(x, y, deg):
    a = math.radians(deg); c, s = round(math.cos(a), 9), round(math.sin(a), 9)
    return x * c + y * s, -x * s + y * c

def set_at(txt, node, base, newtxt):
    return txt[:node.start - base] + newtxt + txt[node.end - base:]

def retarget(fp_txt, at_xy, new_rot, old_rot, net_of=None, keep_nets=True):
    """Rewrite one footprint block: position, absolute angles of pads/texts, pad nets."""
    n = parse(fp_txt)
    edits = []
    a = child(n, 'at')
    edits.append((a.start, a.end, f'(at {at_xy[0]:.4f} {at_xy[1]:.4f} {new_rot:g})' if new_rot else f'(at {at_xy[0]:.4f} {at_xy[1]:.4f})'))
    d = new_rot - old_rot
    for c in n:
        if not isinstance(c, Node): continue
        if head(c) in ('property', 'fp_text', 'pad'):
            ca = child(c, 'at')
            if ca is not None and d:
                ang = (F(ca[3]) if len(ca) > 3 else 0) + d
                ang = (ang + 180) % 360 - 180
                edits.append((ca.start, ca.end, f'(at {ca[1]} {ca[2]} {ang:g})' if ang else f'(at {ca[1]} {ca[2]})'))
        if head(c) == 'pad' and net_of is not None:
            num = val(c[1])
            old = child(c, 'net')
            nm = net_of(num)
            if old is not None:
                edits.append((old.start, old.end, f'(net "{nm}")' if nm else ''))
            elif nm:
                edits.append((c.end - 1, c.end - 1, f'\n\t\t\t(net "{nm}")\n\t\t'))
    out = fp_txt
    for s, e, new in sorted(edits, reverse=True):
        out = out[:s] + new + out[e:]
    return out

def flip_bottom(fp_txt):
    s = re.sub(r'"F\.', '"\x00.', fp_txt)
    s = re.sub(r'"B\.', '"F.', s).replace('"\x00.', '"B.')
    s = s.replace('(effects', '(effects (justify mirror)')
    return s

def new_fp(ref):
    s = syms[ref]
    libid = prop(s, 'Footprint')
    ft = open(lib_fp_path(libid)).read()
    fr = parse(ft)
    body = []
    for c in fr[2:]:
        if isinstance(c, Node) and head(c) in ('version', 'generator', 'generator_version', 'layer'):
            continue
        if isinstance(c, Node) and head(c) == 'property' and val(c[1]) in ('Reference', 'Value'):
            txt = ft[c.start:c.end]
            txt = re.sub(r'^\(property "(Reference|Value)" "[^"]*"', lambda m: f'(property "{m.group(1)}" "{ref if m.group(1) == "Reference" else prop(s, "Value")}"', txt)
            body.append(txt); continue
        body.append(ft[c.start:c.end] if isinstance(c, Node) else '')
    body = [b for b in body if b]
    # insert path/sheet info after the last property
    lastprop = max(i for i, b in enumerate(body) if b.startswith('(property'))
    body.insert(lastprop + 1, f'(path "/{val(child(s, "uuid")[1])}")\n\t\t(sheetname "/")\n\t\t(sheetfile "poe-s3-mini.kicad_sch")')
    txt = f'(footprint "{libid}"\n\t\t(layer "F.Cu")\n\t\t(uuid "{nu()}")\n\t\t(at 0 0)\n\t\t' + '\n\t\t'.join(body) + '\n\t)'
    txt = txt.replace('${KICAD8_3DMODEL_DIR}', '${KICAD10_3DMODEL_DIR}')
    return txt

# ------------------------------------------------------------------ geometry helpers
def courtyard(fp_txt):
    n = parse(fp_txt); xs = []; ys = []
    for g in n:
        if isinstance(g, Node) and head(g) in ('fp_line', 'fp_rect', 'fp_poly', 'fp_circle', 'fp_arc'):
            if val(child(g, 'layer')[1]) in ('F.CrtYd', 'B.CrtYd'):
                for k in ('start', 'end', 'mid'):
                    c = child(g, k)
                    if c: xs.append(F(c[1])); ys.append(F(c[2]))
                if head(g) == 'fp_circle':
                    c, e = child(g, 'center'), child(g, 'end')
                    rr = math.hypot(F(e[1]) - F(c[1]), F(e[2]) - F(c[2]))
                    xs += [F(c[1]) - rr, F(c[1]) + rr]; ys += [F(c[2]) - rr, F(c[2]) + rr]
                p = child(g, 'pts')
                if p:
                    for xy in children(p, 'xy'): xs.append(F(xy[1])); ys.append(F(xy[2]))
    if not xs:  # fall back to pads
        for p in children(n, 'pad'):
            a = child(p, 'at'); sz = child(p, 'size')
            xs += [F(a[1]) - F(sz[1]) / 2, F(a[1]) + F(sz[1]) / 2]; ys += [F(a[2]) - F(sz[2]) / 2, F(a[2]) + F(sz[2]) / 2]
    return min(xs), min(ys), max(xs), max(ys)

def gbox(lb, x, y, rot):
    cs = [rot_xy(px, py, rot) for px in (lb[0], lb[2]) for py in (lb[1], lb[3])]
    return (x + min(c[0] for c in cs), y + min(c[1] for c in cs), x + max(c[0] for c in cs), y + max(c[1] for c in cs))

def pads_global(fp_txt, x, y, rot):
    n = parse(fp_txt); out = []
    for p in children(n, 'pad'):
        a = child(p, 'at'); sz = child(p, 'size'); dx, dy = rot_xy(F(a[1]), F(a[2]), rot)
        out.append((val(p[1]), x + dx, y + dy, max(F(sz[1]), F(sz[2])) / 2, val(p[2])))
    return out

# ------------------------------------------------------------------ board geometry
L, R, T, B = 60.0, 186.44, 85.0, 115.0
# M3 corner holes (3.2 mm) and U-slots (3.2 mm wide, open to the long edges), all 2.6 mm in from the edge
HOLE_D, EDGE_IN, KEEP_R = 3.2, 2.6, 3.2          # KEEP_R: copper keepout radius (M3 head ~5.5 mm)
HOLES = [(L + 3.5, T + EDGE_IN), (L + 3.5, B - EDGE_IN), (R - 3.5, T + EDGE_IN), (R - 3.5, B - EDGE_IN)]
SLOTS_X = [L + 9.5, R - 9.5]
CY = 100.0
FIXED = {  # ref: (x, y, rot)
    # K1 at 180 deg: PSE row (pins 1-12) on top, CAM row (13-24) on the bottom, so both sides break out without crossings
    'J1': (70.79, CY, -90), 'K1': (92.52, CY, 180), 'U8': (141.75, CY, -90), 'J7': (175.65, CY, 90),
    'U3': (106.0, 93.8, 90), 'U4': (106.0, 105.3, 90),
    # D1/D2 stand vertically between the rectifiers: anodes next to their VIN+ pins, cathodes (VPOE) meet in the middle
    'D1': (109.0, 99.7, 90), 'D2': (111.45, 100.3, -90),
    'R4': (114.0, 94.6, 0), 'R5': (114.0, 105.4, 0),
    'U6': (129.5, 95.6, 0), 'U7': (129.5, 104.4, 180),
    'Q1': (140.8, 96.2, 0),
    # LM5164 per datasheet 7.4.1: CIN on VIN/GND pins, L1 over SW, BST/ripple/FB parts beside their pins
    'U9': (155.0, 102.8, 0), 'C5': (150.0, 102.0, 90), 'C4': (147.0, 102.0, 90), 'L1': (156.0, 95.6, 0),
    'C6': (159.65, 101.6, 90), 'R20': (161.35, 101.6, -90), 'C7': (163.05, 101.6, 90),
    'C8': (160.4, 104.1, 180), 'R19': (160.4, 106.0, 0), 'R18': (162.95, 105.9, -90),
    'R15': (146.4, 106.45, 0), 'R16': (149.6, 106.45, 0), 'R17': (152.8, 106.45, 0),
    'C9': (161.2, 96.0, 90), 'D6': (157.5, 88.2, 180), 'C20': (151.9, 88.2, 180),
}
PARK = {}
# S3 module ceramic antenna sits at the module end away from USB-C (x ~119.5-122): rule 3, no copper on any layer
ANT = (119.0, 94.0, 125.0, 106.0)
# reserved for the camera-side Ethernet pairs: F.Cu (C, D) and B.Cu (A, B) lanes along the bottom strip, plus breakouts
RES_TOP = [(83.5, 108.45, 171.5, 115.0)]
RES_BOT = [(83.5, 108.45, 171.5, 115.0), (78.5, 93.6, 93.6, 103.2), (163.0, 94.0, 171.5, 115.0), (99.9, 88.1, 109.6, 111.0)]  # + rectifier B.Cu patterns
# auto-placed: ref -> anchor
AUTO = [('C1', (134.0, 95.6)), ('C2', (128.0, 101.4)), ('R6', (126.9, 98.7)), ('R8', (133.3, 98.9)), ('R9', (133.3, 101.2)), ('R7', (130.2, 98.9)),
        ('D3', (131.5, 87.9)),
        ('Q2', (138.4, 104.4)), ('D5', (138.9, 101.4)), ('R10', (142.0, 101.0)), ('C3', (144.2, 101.0)), ('R11', (142.0, 102.8)),
        ('D4', (142.6, 104.8)), ('R12', (137.3, 106.9)), ('R13', (140.4, 106.9)), ('R14', (143.5, 106.9))]
TPS = [('TP1', (91.0, 87.7)), ('TP2', (94.4, 87.7)), ('TP5', (97.8, 87.7)), ('TP6', (111.4, 87.7)), ('TP3', (114.8, 87.7)), ('TP7', (115.5, 100.0)),
       ('TP4', (118.2, 87.7)), ('TP8', (118.4, 102.5)), ('TP9', (127.5, 100)), ('TP10', (131.5, 100)), ('TP11', (135.5, 96)), ('TP12', (135.5, 104)),
       ('TP13', (139.5, 96)), ('TP14', (139.5, 104))]

# gather footprint texts
fps = {}   # ref -> [txt, old_rot]
for ref, f in kept.items():
    a = child(f, 'at'); fps[ref] = [pt[f.start:f.end], F(a[3]) if len(a) > 3 else 0.0]
for ref in missing:
    fps[ref] = [new_fp(ref), 0.0]
lbox = {}
for ref, (txt, orot) in fps.items():
    b = courtyard(txt)
    if orot:  # stored local coords are unrotated already
        pass
    lbox[ref] = b

import json as _j; open('/tmp/claude-16904/s/694221188800/scratchpad/lbox.json','w').write(_j.dumps(lbox))  # LBOX_DUMP
place = {}
top_obst, bot_obst, circ_top, circ_bot = [], [], [], []
for hx, hy in HOLES + [(sx, T + EDGE_IN) for sx in SLOTS_X] + [(sx, B - EDGE_IN) for sx in SLOTS_X]:
    circ_top.append((hx, hy, KEEP_R)); circ_bot.append((hx, hy, KEEP_R))
top_obst.append(('ANT',) + ANT); bot_obst.append(('ANT',) + ANT)
top_obst += [('RES',) + b for b in RES_TOP]; bot_obst += [('RES',) + b for b in RES_BOT]
def add_obst(ref, x, y, rot, side='top'):
    if ref != 'U8':
        (top_obst if side == 'top' else bot_obst).append((ref,) + gbox(lbox[ref], x, y, rot))
    for num, px, py, rad, kind in pads_global(fps[ref][0], x, y, rot):
        if kind in ('thru_hole', 'np_thru_hole'):
            circ_top.append((px, py, rad)); circ_bot.append((px, py, rad))
        elif ref == 'U8':
            pass
BIG = {'J1', 'K1', 'U8', 'J7'}
for ref, (x, y, rot) in FIXED.items():
    if ref in BIG:
        place[ref] = (x, y, rot, 'top'); add_obst(ref, x, y, rot)

def free(box, side, gap=0.3):
    x0, y0, x1, y1 = box
    if x0 < L + 0.4 or x1 > R - 0.4 or y0 < T + 0.4 or y1 > B - 0.4: return False
    for o in (top_obst if side == 'top' else bot_obst):
        if x0 < o[3] + gap and o[1] - gap < x1 and y0 < o[4] + gap and o[2] - gap < y1: return False
    for cx, cy, rr in (circ_top if side == 'top' else circ_bot):
        nx, ny = min(max(cx, x0), x1), min(max(cy, y0), y1)
        if math.hypot(nx - cx, ny - cy) < rr + gap: return False
    return True

def autoplace(ref, anchor, side='top'):
    best = None
    for rot in (0, 90):
        for i in range(-80, 81):
            for j in range(-50, 51):
                x, y = anchor[0] + i * 0.25, anchor[1] + j * 0.25
                d = math.hypot(i * 0.25, j * 0.25)
                if best and d >= best[0]: continue
                bx = gbox(lbox[ref], x, y, rot)
                if free(bx, side):
                    best = (d, x, y, rot, bx)
    if not best:
        UNFIT.append(ref)
        return 0
    d, x, y, rot, bx = best
    place[ref] = (round(x, 3), round(y, 3), rot, side)
    (top_obst if side == 'top' else bot_obst).append((ref,) + bx)
    for num, px, py, rad, kind in pads_global(fps[ref][0], x, y, rot):
        if kind == 'thru_hole':
            circ_top.append((px, py, rad)); circ_bot.append((px, py, rad))
    return d

for ref, (x, y, rot) in FIXED.items():
    if ref not in BIG:
        bx = gbox(lbox[ref], x, y, rot)
        if not free(bx, 'top', 0.2):
            hit = [o for o in top_obst if bx[0] < o[3] + .2 and o[1] - .2 < bx[2] and bx[1] < o[4] + .2 and o[2] - .2 < bx[3]]
            near = [c for c in circ_top if abs(c[0] - (bx[0] + bx[2]) / 2) < 8 and abs(c[1] - (bx[1] + bx[3]) / 2) < 6]
            raise SystemExit(f'fixed part collides: {ref} {bx} boxes={hit} pads={near}')
        place[ref] = (x, y, rot, 'top'); add_obst(ref, x, y, rot)
far = []
UNFIT = []
for ref, anc in AUTO:
    d = autoplace(ref, anc)
    if d > 4: far.append((ref, round(d, 1)))
for ref, anc in TPS:
    d = autoplace(ref, anc, 'bottom')
    if d > 4: far.append((ref, round(d, 1)))
for ref, (x, y, rot) in PARK.items():
    place[ref] = (x, y, rot, 'top')
print('UNFIT', UNFIT)
for r_ in UNFIT: place[r_] = (100 + 6 * UNFIT.index(r_), 125, 0, 'top')
unplaced = [r for r in fps if r not in place]
assert not unplaced, unplaced

# ------------------------------------------------------------------ emit footprints
out_fp = []
for ref, (x, y, rot, side) in place.items():
    txt, orot = fps[ref]
    nf = (lambda r: (lambda num: pinnet.get((r, num)) if num else None))(ref)
    txt = retarget(txt, (x, y), rot, orot, nf)
    cur = val(child(parse(txt), 'layer')[1])
    if (side == 'bottom') != (cur == 'B.Cu'):
        assert side == 'bottom', ('flip back to top not supported', ref)
        txt = flip_bottom(txt)
    out_fp.append('\t' + txt + '\n')

# ------------------------------------------------------------------ outline, planes, silk
rad = 2.0
def gl(a, b): return (f'\t(gr_line\n\t\t(start {a[0]} {a[1]})\n\t\t(end {b[0]} {b[1]})\n\t\t(stroke\n\t\t\t(width 0.05)\n\t\t\t(type default)\n\t\t)\n'
                      f'\t\t(layer "Edge.Cuts")\n\t\t(uuid "{nu()}")\n\t)\n')
def ga(s, m, e): return (f'\t(gr_arc\n\t\t(start {s[0]:.4f} {s[1]:.4f})\n\t\t(mid {m[0]:.4f} {m[1]:.4f})\n\t\t(end {e[0]:.4f} {e[1]:.4f})\n'
                         f'\t\t(stroke\n\t\t\t(width 0.05)\n\t\t\t(type default)\n\t\t)\n\t\t(layer "Edge.Cuts")\n\t\t(uuid "{nu()}")\n\t)\n')
k = rad * (1 - math.sqrt(0.5))
hw = HOLE_D / 2
def edge_with_slots(y_edge, inward, x_from, x_to):
    """Straight edge from x_from to x_to at y_edge with U-slots cut inward (+1 down, -1 up)."""
    segs, x = [], x_from
    step = 1 if x_to > x_from else -1
    for sx in sorted(SLOTS_X, reverse=step < 0):
        a, b = sx - step * hw, sx + step * hw
        yc = y_edge + inward * EDGE_IN
        segs.append(gl((x, y_edge), (a, y_edge)))
        segs.append(gl((a, y_edge), (a, yc)))
        segs.append(ga((a, yc), (sx, yc + inward * hw), (b, yc)))
        segs.append(gl((b, yc), (b, y_edge)))
        x = b
    segs.append(gl((x, y_edge), (x_to, y_edge)))
    return segs
g = edge_with_slots(T, +1, L + rad, R - rad)
g += [ga((R - rad, T), (R - k, T + k), (R, T + rad)), gl((R, T + rad), (R, B - rad)), ga((R, B - rad), (R - k, B - k), (R - rad, B))]
g += edge_with_slots(B, -1, R - rad, L + rad)
g += [ga((L + rad, B), (L + k, B - k), (L, B - rad)), gl((L, B - rad), (L, T + rad)), ga((L, T + rad), (L + k, T + k), (L + rad, T))]
for hx, hy in HOLES:
    g.append(f'\t(gr_circle\n\t\t(center {hx:.3f} {hy:.3f})\n\t\t(end {hx + hw:.3f} {hy:.3f})\n\t\t(stroke\n\t\t\t(width 0.05)\n'
             f'\t\t\t(type default)\n\t\t)\n\t\t(fill no)\n\t\t(layer "Edge.Cuts")\n\t\t(uuid "{nu()}")\n\t)\n')
def circle_pts(cx, cy, rr, n=24):
    return [(cx + rr * math.cos(2 * math.pi * i / n), cy + rr * math.sin(2 * math.pi * i / n)) for i in range(n)]
for i, (hx, hy) in enumerate(HOLES + [(sx, T + EDGE_IN) for sx in SLOTS_X] + [(sx, B - EDGE_IN) for sx in SLOTS_X]):
    g.append(f'\t(zone\n\t\t(layers "F.Cu" "In1.Cu" "In2.Cu" "B.Cu")\n\t\t(uuid "{nu()}")\n\t\t(name "M3 screw head keepout {i + 1}")\n'
             f'\t\t(hatch edge 0.5)\n\t\t(connect_pads\n\t\t\t(clearance 0)\n\t\t)\n\t\t(min_thickness 0.25)\n'
             f'\t\t(keepout\n\t\t\t(tracks not_allowed)\n\t\t\t(vias not_allowed)\n\t\t\t(pads allowed)\n\t\t\t(copperpour not_allowed)\n\t\t\t(footprints allowed)\n\t\t)\n'
             f'\t\t(placement\n\t\t\t(enabled no)\n\t\t\t(sheetname "")\n\t\t)\n'
             f'\t\t(fill\n\t\t\t(thermal_gap 0.5)\n\t\t\t(thermal_bridge_width 0.5)\n\t\t\t(island_removal_mode 0)\n\t\t)\n'
             f'\t\t(polygon\n\t\t\t(pts\n' + '\n'.join(f'\t\t\t\t(xy {x:.3f} {y:.3f})' for x, y in circle_pts(hx, hy, KEEP_R)) + '\n\t\t\t)\n\t\t)\n\t)\n')
def poly(pts): return '\n'.join(f'\t\t\t\t(xy {x:.3f} {y:.3f})' for x, y in pts)
inset = 0.5
board_poly = [(L + inset, T + inset), (R - inset, T + inset), (R - inset, B - inset), (L + inset, B - inset)]
for layer in ('In1.Cu', 'In2.Cu'):   # solid GND reference planes, no splits (rule 1)
    g.append(f'\t(zone\n\t\t(net "GND")\n\t\t(layer "{layer}")\n\t\t(uuid "{nu()}")\n\t\t(name "GND reference")\n\t\t(hatch edge 0.5)\n'
             f'\t\t(connect_pads thru_hole_only\n\t\t\t(clearance 0.35)\n\t\t)\n\t\t(min_thickness 0.25)\n\t\t(filled_areas_thickness no)\n'
             f'\t\t(fill yes\n\t\t\t(thermal_gap 0.35)\n\t\t\t(thermal_bridge_width 0.4)\n\t\t\t(island_removal_mode 0)\n\t\t)\n'
             f'\t\t(polygon\n\t\t\t(pts\n{poly(board_poly)}\n\t\t\t)\n\t\t)\n\t)\n')
ax0, ay0, ax1, ay1 = ANT
g.append(f'\t(zone\n\t\t(layers "F.Cu" "In1.Cu" "In2.Cu" "B.Cu")\n\t\t(uuid "{nu()}")\n\t\t(name "S3 antenna keepout")\n\t\t(hatch edge 0.5)\n'
         f'\t\t(connect_pads\n\t\t\t(clearance 0)\n\t\t)\n\t\t(min_thickness 0.25)\n'
         f'\t\t(keepout\n\t\t\t(tracks not_allowed)\n\t\t\t(vias not_allowed)\n\t\t\t(pads not_allowed)\n\t\t\t(copperpour not_allowed)\n\t\t\t(footprints not_allowed)\n\t\t)\n'
         f'\t\t(placement\n\t\t\t(enabled no)\n\t\t\t(sheetname "")\n\t\t)\n'
         f'\t\t(fill\n\t\t\t(thermal_gap 0.5)\n\t\t\t(thermal_bridge_width 0.5)\n\t\t\t(island_removal_mode 0)\n\t\t)\n'
         f'\t\t(polygon\n\t\t\t(pts\n{poly([(ax0, ay0), (ax1, ay0), (ax1, ay1), (ax0, ay1)])}\n\t\t\t)\n\t\t)\n\t)\n')
g.append(f'\t(gr_text "ANT"\n\t\t(at {(ax0 + ax1) / 2} {(ay0 + ay1) / 2} 0)\n\t\t(layer "F.SilkS")\n\t\t(uuid "{nu()}")\n\t\t(effects\n\t\t\t(font\n'
         f'\t\t\t\t(size 1 1)\n\t\t\t\t(thickness 0.15)\n\t\t\t)\n\t\t)\n\t)\n')
def gt(text, x, y, layer, mirror=False):
    j = '\n\t\t\t(justify mirror)' if mirror else ''
    return (f'\t(gr_text "{text}"\n\t\t(at {x} {y} 0)\n\t\t(layer "{layer}")\n\t\t(uuid "{nu()}")\n\t\t(effects\n\t\t\t(font\n'
            f'\t\t\t\t(size 1.2 1.2)\n\t\t\t\t(thickness 0.2)\n\t\t\t){j}\n\t\t)\n\t)\n')
g.append(gt('PSE IN', 77.0, B - 2.2, 'B.SilkS', True))
g.append(gt('CAM OUT', 167.5, B - 2.2, 'B.SilkS', True))
g.append(gt('poe-s3-mini rev 1', 140.25, B - 2.2, 'B.SilkS', True))

# ------------------------------------------------------------------ splice
spans = sorted((n.start, n.end) for n in pr if isinstance(n, Node) and n.start in dead)
buf, pos = [], 0
for a, b in spans:
    a2 = a
    while a2 > 0 and pt[a2 - 1] in ' \t': a2 -= 1
    b2 = b + 1 if pt[b:b + 1] == '\n' else b
    buf.append(pt[pos:a2]); pos = b2
buf.append(pt[pos:])
res = ''.join(buf)
# replace kept footprints in place: drop them and append rebuilt versions
for ref, f in kept.items():
    s = pt[f.start:f.end]
    i = res.find(s); assert i >= 0, ref
    j = i
    while j > 0 and res[j - 1] in ' \t': j -= 1
    e = i + len(s) + (1 if res[i + len(s):i + len(s) + 1] == '\n' else 0)
    res = res[:j] + res[e:]
end = res.rstrip().rfind(')')
res = res[:end] + ''.join(out_fp) + ''.join(g) + res[end:]
res = res.replace('(title "Poe Analyser")', '(title "PoE S3 Mini")').replace('(rev "V4")', '(rev "1")')
# KiCad 10 ships STEP models only
res = re.sub(r'(\$\{KICAD10_3DMODEL_DIR\}/[^"]*)\.wrl"', r'\1.step"', res)
open(PCB_OUT, 'w').write(res)

print('kept', len(kept), 'added', len(missing), 'removed', len([1 for f in children(pr, 'footprint') if f.start in dead]))
print('added refs:', sorted(missing))
print('far from anchor:', far)
print('board', round(R - L, 2), 'x', round(B - T, 2), 'mm')
