import sys
sys.path.insert(0, '/tmp/claude-16904/s/694221188800/scratchpad')
from sx import *
from padpos import pads
from PIL import Image, ImageDraw
r = parse(open(sys.argv[1]).read()); S = 12; ox, oy = 58, 83
im = Image.new('RGB', (int(131 * S), int(34 * S)), 'white'); d = ImageDraw.Draw(im)
P = lambda x, y: ((x - ox) * S, (y - oy) * S)
for g in children(r, 'gr_line') + children(r, 'gr_arc'):
    pts = [child(g, k) for k in ('start', 'mid', 'end') if child(g, k)]
    d.line([P(float(q[1]), float(q[2])) for q in pts], fill='black', width=2)
for g in children(r, 'gr_circle'):
    c, e = child(g, 'center'), child(g, 'end'); cx, cy = float(c[1]), float(c[2]); rr = abs(float(e[1]) - cx)
    d.ellipse([P(cx - rr, cy - rr), P(cx + rr, cy + rr)], outline='black', width=2)
d.rectangle([P(119, 94), P(125, 106)], outline='magenta', width=2)
for ref, pl in pads(r).items():
    for p in pl:
        col = (150, 150, 150) if p['kind'] != 'smd' else ((200, 160, 60) if 'F.Cu' in p['layers'] else (120, 160, 220))
        d.rectangle([P(p['x'] - p['w'] / 2, p['y'] - p['h'] / 2), P(p['x'] + p['w'] / 2, p['y'] + p['h'] / 2)], outline=col)
for lay, col in (('B.Cu', (40, 90, 230)), ('F.Cu', (220, 40, 40))):
    for s in children(r, 'segment'):
        if val(child(s, 'layer')[1]) != lay: continue
        a, b = child(s, 'start'), child(s, 'end')
        d.line([P(float(a[1]), float(a[2])), P(float(b[1]), float(b[2]))], fill=col, width=max(1, int(float(child(s, 'width')[1]) * S)))
for v in children(r, 'via'):
    a = child(v, 'at'); x, y = float(a[1]), float(a[2]); rr = float(child(v, 'size')[1]) / 2
    gnd = val(child(v, 'net')[1]) == 'GND'
    d.ellipse([P(x - rr, y - rr), P(x + rr, y + rr)], fill='darkgreen' if gnd else 'orange', outline='black')
im.save(sys.argv[2]); print('ok')
