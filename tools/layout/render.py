import sys, math
sys.path.insert(0, '/tmp/claude-16904/s/694221188800/scratchpad')
from sx import *
from PIL import Image, ImageDraw, ImageFont

src = sys.argv[1]
t = open(src).read(); r = parse(t)
S = 10; ox, oy = 55, 82
W, H = int(135 * S), int(36 * S)
def P(x, y): return ((x - ox) * S, (y - oy) * S)
def rot(x, y, d):
    a = math.radians(d); return x * math.cos(a) + y * math.sin(a), -x * math.sin(a) + y * math.cos(a)
font = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 11)
for side in ('F', 'B'):
    im = Image.new('RGB', (W, H), 'white'); d = ImageDraw.Draw(im)
    for g in children(r, 'gr_line') + children(r, 'gr_arc'):
        s, e = child(g, 'start'), child(g, 'end'); m = child(g, 'mid')
        pts = [s] + ([m] if m else []) + [e]
        d.line([P(float(q[1]), float(q[2])) for q in pts], fill='black', width=2)
    for g in children(r, 'gr_circle'):
        c, e = child(g, 'center'), child(g, 'end'); cx, cy = float(c[1]), float(c[2]); rr = abs(float(e[1]) - cx)
        d.ellipse([P(cx - rr, cy - rr), P(cx + rr, cy + rr)], outline='black', width=2)
    for z in children(r, 'zone'):
        nm = child(z, 'name')
        if nm and 'M3' in val(nm[1]):
            xs = [float(q[1]) for q in children(child(child(z, 'polygon'), 'pts'), 'xy')]
            ys = [float(q[2]) for q in children(child(child(z, 'polygon'), 'pts'), 'xy')]
            d.ellipse([P(min(xs), min(ys)), P(max(xs), max(ys))], outline='purple')
    for f in children(r, 'footprint'):
        lay = val(child(f, 'layer')[1]); at = child(f, 'at'); x, y = float(at[1]), float(at[2]); a = float(at[3]) if len(at) > 3 else 0
        ref = prop(f, 'Reference'); mine = lay.startswith(side)
        cy = []
        for gg in f:
            if isinstance(gg, Node) and head(gg) in ('fp_line', 'fp_rect') and val(child(gg, 'layer')[1]).endswith('CrtYd'):
                for k in ('start', 'end'):
                    c = child(gg, k); cy.append((float(c[1]), float(c[2])))
        if cy and (mine or ref == 'U8'):
            xs = [p[0] for p in cy]; ys = [p[1] for p in cy]
            cs = [rot(px, py, a) for px in (min(xs), max(xs)) for py in (min(ys), max(ys))]
            bx = [P(x + min(c[0] for c in cs), y + min(c[1] for c in cs)), P(x + max(c[0] for c in cs), y + max(c[1] for c in cs))]
            d.rectangle(bx, outline='gray' if ref == 'U8' else 'blue', width=1 if ref == 'U8' else 2)
            tx = bx[0] if ref == 'U8' else ((bx[0][0] + bx[1][0]) / 2 - 8, (bx[0][1] + bx[1][1]) / 2 - 6)
            d.text(tx, ref, fill='gray' if ref == 'U8' else 'red', font=font)
        for p in children(f, 'pad'):
            pa = child(p, 'at'); sz = child(p, 'size'); dx, dy = rot(float(pa[1]), float(pa[2]), a)
            th = val(p[2]) in ('thru_hole', 'np_thru_hole')
            if th or mine:
                rr = max(float(sz[1]), float(sz[2])) / 2
                cx, cyy = P(x + dx, y + dy)
                d.ellipse([cx - rr * S / 2, cyy - rr * S / 2, cx + rr * S / 2, cyy + rr * S / 2], outline='green' if th else 'orange')
    im.save(f'/tmp/claude-16904/s/694221188800/scratchpad/place_{side}.png')
print('ok')
