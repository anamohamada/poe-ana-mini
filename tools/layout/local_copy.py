"""Extract the original board's copper around a footprint, in footprint-relative coordinates (same rotation)."""
import sys; sys.path.insert(0, '/tmp/claude-16904/s/694221188800/scratchpad')
from sx import *
ORIG = '/home/ahmada/poe_ana_new_v4/Poe_p4.kicad_pcb'
r = parse(open(ORIG).read())
def local(ref, box):
    fp = [f for f in children(r, 'footprint') if prop(f, 'Reference') == ref][0]
    at = child(fp, 'at'); ox, oy = float(at[1]), float(at[2])
    x0, y0, x1, y1 = box
    inb = lambda x, y: x0 <= x - ox <= x1 and y0 <= y - oy <= y1
    segs, vias = [], []
    for s in children(r, 'segment'):
        a, b = child(s, 'start'), child(s, 'end'); ax, ay, bx, by = float(a[1]), float(a[2]), float(b[1]), float(b[2])
        if inb(ax, ay) and inb(bx, by):
            segs.append((val(child(s, 'net')[1]), val(child(s, 'layer')[1]), (round(ax - ox, 4), round(ay - oy, 4)), (round(bx - ox, 4), round(by - oy, 4)), float(child(s, 'width')[1])))
    for v in children(r, 'via'):
        a = child(v, 'at'); x, y = float(a[1]), float(a[2])
        if inb(x, y): vias.append((val(child(v, 'net')[1]), (round(x - ox, 4), round(y - oy, 4)), float(child(v, 'size')[1]), float(child(v, 'drill')[1])))
    return segs, vias
if __name__ == '__main__':
    for ref in ('U3', 'U4'):
        s, v = local(ref, (-3.6, -2.8, 3.6, 2.8))
        print(ref, len(s), 'segs', len(v), 'vias')
        for q in v: print('  via', q)
        nets = {}
        for q in s: nets.setdefault(q[0], []).append(q)
        for n, l in nets.items(): print('  ', n, len(l), 'segs', sorted({q[1] for q in l}))
