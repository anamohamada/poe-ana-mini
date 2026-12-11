"""Write a simple coloured STEP model of the Waveshare ESP32-S3-Touch-LCD-1.47 sitting on 8.5 mm female sockets.

Coordinates are in the footprint frame of PoeS3Mini:Waveshare_ESP32-S3-Touch-LCD-1.47 (pin 1 at (8.89, -9.65),
USB-C at the -Y end), with STEP Y = -footprint Y (KiCad's model convention) and Z = 0 on the carrier board's top.
The model is the module and its male headers only; the sockets come from KiCad's PinSocket_1x11 model.

usage: python3 tools/module3d.py Libraries/3D/Waveshare_ESP32-S3-Touch-LCD-1.47.step
"""
import sys

SOCKET_H = 8.5           # female socket body height (KiCad PinSocket_1x11_P2.54mm_Vertical)
HDR_H = 2.54             # male header plastic
PCB_T = 1.0              # module PCB
Z0 = SOCKET_H + HDR_H    # module PCB bottom
Z1 = Z0 + PCB_T          # module PCB top

COL = {
    'pcb': (0.06, 0.06, 0.07), 'plastic': (0.08, 0.08, 0.08), 'gold': (0.86, 0.70, 0.30),
    'glass': (0.10, 0.10, 0.12), 'lcd': (0.12, 0.22, 0.42), 'frame': (0.02, 0.02, 0.02),
    'metal': (0.78, 0.78, 0.80), 'chip': (0.20, 0.20, 0.22), 'ant': (0.92, 0.92, 0.88),
}

boxes = []  # (x0, y0, z0, x1, y1, z1, colour) in footprint coords (y down)
def box(x0, y0, z0, x1, y1, z1, c): boxes.append((min(x0, x1), min(y0, y1), min(z0, z1), max(x0, x1), max(y0, y1), max(z0, z1), c))

# module PCB (holes are not cut; the M2 holes are only marked by the gold rings below)
box(-12.275, -22.25, Z0, 12.275, 22.25, Z1, 'pcb')
for hx in (-8.5, 8.5):
    for hy in (-19.5, 19.5):
        box(hx - 1.3, hy - 1.3, Z1, hx + 1.3, hy + 1.3, Z1 + 0.03, 'gold')
# display: black frame/cover glass, then the 17.39 x 32.35 mm active area
box(-9.9, -16.9, Z1, 9.9, 18.1, Z1 + 1.6, 'frame')
box(-9.6, -16.6, Z1 + 1.6, 9.6, 17.8, Z1 + 2.2, 'glass')
box(-8.695, -15.3, Z1 + 2.2, 8.695, 17.05, Z1 + 2.21, 'lcd')
# USB-C at the -Y end, on the top side, flush with the edge
box(-4.47, -22.6, Z1, 4.47, -15.3, Z1 + 3.2, 'metal')
# underside parts: ESP32-S3R8, flash, ceramic antenna at the far (+Y) end
box(-3.5, 3.0, Z0 - 0.9, 3.5, 10.0, Z0, 'chip')
box(-3.0, -8.0, Z0 - 1.2, 3.0, -3.0, Z0, 'chip')
box(-3.0, 19.6, Z0 - 1.2, 3.0, 21.2, Z0, 'ant')
# male headers: plastic between socket top and module, pins down into the socket
for x in (-8.89, 8.89):
    box(x - 1.27, -9.65 - 1.27, SOCKET_H, x + 1.27, 15.75 + 1.27, Z0, 'plastic')
    for k in range(11):
        y = -9.65 + 2.54 * k
        box(x - 0.32, y - 0.32, SOCKET_H - 6.0, x + 0.32, y + 0.32, SOCKET_H, 'gold')
        box(x - 0.32, y - 0.32, Z1, x + 0.32, y + 0.32, Z1 + 0.6, 'gold')   # solder tip on top

# ---------------- STEP writer: axis-aligned boxes as manifold B-reps ----------------
ents = []
def E(s):
    ents.append(s); return len(ents)
def num(v):
    s = f'{v:.6f}'.rstrip('0')
    return s if not s.endswith('.') else s
def pt(p): return E(f"CARTESIAN_POINT('',({num(p[0])},{num(p[1])},{num(p[2])}))")
def dr(d): return E(f"DIRECTION('',({num(d[0])},{num(d[1])},{num(d[2])}))")

E("APPLICATION_CONTEXT('core data for automotive mechanical design processes')")            # 1
E("APPLICATION_PROTOCOL_DEFINITION('international standard','automotive_design',2000,#1)")   # 2
E("PRODUCT_CONTEXT('',#1,'mechanical')")                                                     # 3
E("PRODUCT('ESP32-S3-Touch-LCD-1.47','ESP32-S3-Touch-LCD-1.47','',(#3))")                    # 4
E("PRODUCT_RELATED_PRODUCT_CATEGORY('part','',(#4))")                                         # 5
E("PRODUCT_DEFINITION_FORMATION('','',#4)")                                                   # 6
E("PRODUCT_DEFINITION_CONTEXT('part definition',#1,'design')")                                # 7
E("PRODUCT_DEFINITION('design','',#6,#7)")                                                    # 8
E("PRODUCT_DEFINITION_SHAPE('','',#8)")                                                       # 9
LEN = E("(LENGTH_UNIT()NAMED_UNIT(*)SI_UNIT(.MILLI.,.METRE.))")
ANG = E("(NAMED_UNIT(*)PLANE_ANGLE_UNIT()SI_UNIT($,.RADIAN.))")
SOL = E("(NAMED_UNIT(*)SI_UNIT($,.STERADIAN.)SOLID_ANGLE_UNIT())")
UNC = E(f"UNCERTAINTY_MEASURE_WITH_UNIT(LENGTH_MEASURE(1.E-07),#{LEN},'distance_accuracy_value','confusion accuracy')")
CTX = E(f"(GEOMETRIC_REPRESENTATION_CONTEXT(3)GLOBAL_UNCERTAINTY_ASSIGNED_CONTEXT((#{UNC}))GLOBAL_UNIT_ASSIGNED_CONTEXT((#{LEN},#{ANG},#{SOL}))REPRESENTATION_CONTEXT('Context #1','3D Context with UNIT and UNCERTAINTY'))")
AX0 = E(f"AXIS2_PLACEMENT_3D('',#{pt((0, 0, 0))},#{dr((0, 0, 1))},#{dr((1, 0, 0))})")

FACES = [((0, 2, 3, 1), (0, 0, -1)), ((4, 5, 7, 6), (0, 0, 1)), ((0, 1, 5, 4), (0, -1, 0)),
         ((2, 6, 7, 3), (0, 1, 0)), ((0, 4, 6, 2), (-1, 0, 0)), ((1, 3, 7, 5), (1, 0, 0))]
solids, styled = [], []
colour_ent = {}
for x0, y0, z0, x1, y1, z1, c in boxes:
    Y0, Y1 = -y1, -y0                                   # footprint Y (down) -> model Y (up)
    P = [(x1 if i & 1 else x0, Y1 if i & 2 else Y0, z1 if i & 4 else z0) for i in range(8)]
    V = [E(f"VERTEX_POINT('',#{pt(p)})") for p in P]
    edges = {}
    def edge(a, b):
        key = (min(a, b), max(a, b))
        if key not in edges:
            s, e = P[key[0]], P[key[1]]
            d = tuple(e[i] - s[i] for i in range(3)); L = sum(q * q for q in d) ** 0.5
            vec = E("VECTOR('',#%d,%s)" % (dr(tuple(q / L for q in d)), num(L)))
            ln = E("LINE('',#%d,#%d)" % (pt(s), vec))
            edges[key] = E(f"EDGE_CURVE('',#{V[key[0]]},#{V[key[1]]},#{ln},.T.)")
        return E(f"ORIENTED_EDGE('',*,*,#{edges[key]},{'.T.' if a < b else '.F.'})")
    faces = []
    for loop, n in FACES:
        oes = [edge(loop[i], loop[(i + 1) % 4]) for i in range(4)]
        el = E(f"EDGE_LOOP('',({','.join('#%d' % o for o in oes)}))")
        fb = E(f"FACE_OUTER_BOUND('',#{el},.T.)")
        ref = (1, 0, 0) if n[0] == 0 else (0, 1, 0)
        ax = E("AXIS2_PLACEMENT_3D('',#%d,#%d,#%d)" % (pt(P[loop[0]]), dr(n), dr(ref)))
        pl = E("PLANE('',#%d)" % ax)
        faces.append(E(f"ADVANCED_FACE('',(#{fb}),#{pl},.T.)"))
    sh = E(f"CLOSED_SHELL('',({','.join('#%d' % f for f in faces)}))")
    so = E(f"MANIFOLD_SOLID_BREP('{c}',#{sh})"); solids.append(so)
    if c not in colour_ent:
        r, g, b = COL[c]
        col = E(f"COLOUR_RGB('{c}',{num(r)},{num(g)},{num(b)})")
        fasc = E(f"FILL_AREA_STYLE_COLOUR('',#{col})"); fas = E(f"FILL_AREA_STYLE('',(#{fasc}))")
        ssfa = E(f"SURFACE_STYLE_FILL_AREA(#{fas})"); sss = E(f"SURFACE_SIDE_STYLE('',(#{ssfa}))")
        ssu = E(f"SURFACE_STYLE_USAGE(.BOTH.,#{sss})"); colour_ent[c] = ssu
    psa = E(f"PRESENTATION_STYLE_ASSIGNMENT((#{colour_ent[c]}))")
    styled.append(E(f"STYLED_ITEM('color',(#{psa}),#{so})"))
SR = E(f"ADVANCED_BREP_SHAPE_REPRESENTATION('',(#{AX0},{','.join('#%d' % s for s in solids)}),#{CTX})")
E(f"SHAPE_DEFINITION_REPRESENTATION(#9,#{SR})")
E(f"MECHANICAL_DESIGN_GEOMETRIC_PRESENTATION_REPRESENTATION('',({','.join('#%d' % s for s in styled)}),#{CTX})")

out = ["ISO-10303-21;", "HEADER;", "FILE_DESCRIPTION(('Waveshare ESP32-S3-Touch-LCD-1.47 on 8.5 mm sockets (simplified)'),'2;1');",
       "FILE_NAME('Waveshare_ESP32-S3-Touch-LCD-1.47.step','2026-12-07T00:00:00',(''),(''),'module3d.py','module3d.py','');",
       "FILE_SCHEMA(('AUTOMOTIVE_DESIGN { 1 0 10303 214 1 1 1 1 }'));", "ENDSEC;", "DATA;"]
out += [f"#{i + 1}={s};" for i, s in enumerate(ents)]
out += ["ENDSEC;", "END-ISO-10303-21;"]
open(sys.argv[1], 'w').write('\n'.join(out) + '\n')
print(len(boxes), 'solids,', len(ents), 'entities ->', sys.argv[1])
