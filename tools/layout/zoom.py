
import sys; sys.path.insert(0,'/tmp/claude-16904/s/694221188800/scratchpad')
from sx import *
from padpos import pads
from PIL import Image, ImageDraw, ImageFont
cx,cy,W,H,S=float(sys.argv[1]),float(sys.argv[2]),int(sys.argv[3]),int(sys.argv[4]),int(sys.argv[5])
r=parse(open(sys.argv[7]).read()); P=pads(r)
im=Image.new('RGB',(W*S,H*S),'white'); d=ImageDraw.Draw(im)
Pp=lambda x,y:((x-cx+W/2)*S,(y-cy+H/2)*S)
f=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',11)
for g in children(r,'gr_line')+children(r,'gr_arc'):
    pts=[child(g,k) for k in ('start','mid','end') if child(g,k)]
    d.line([Pp(float(q[1]),float(q[2])) for q in pts],fill='black',width=2)
for z in children(r,'zone'):
    nm=child(z,'name')
    if nm and 'antenna' in val(nm[1]):
        pts=[(float(q[1]),float(q[2])) for q in children(child(child(z,'polygon'),'pts'),'xy')]
        d.polygon([Pp(*p) for p in pts],outline='magenta')
for lay,col in (('B.Cu',(40,90,230)),('F.Cu',(220,40,40))):
    for s in children(r,'segment'):
        if val(child(s,'layer')[1])!=lay: continue
        a,b=child(s,'start'),child(s,'end')
        d.line([Pp(float(a[1]),float(a[2])),Pp(float(b[1]),float(b[2]))],fill=col,width=max(1,int(float(child(s,'width')[1])*S)))
for ref,pl in P.items():
    for p in pl:
        if abs(p['x']-cx)<W/2+2 and abs(p['y']-cy)<H/2+2:
            col=(60,120,200) if p['kind']=='smd' and 'B.Cu' in p['layers'] else (120,80,0)
            d.rectangle([Pp(p['x']-p['w']/2,p['y']-p['h']/2),Pp(p['x']+p['w']/2,p['y']+p['h']/2)],outline=col,width=2)
            d.text(Pp(p['x']-0.3,p['y']-0.15),f"{ref}.{p['num']} {(p['net'] or '').strip('/')[:7]}",fill='black',font=f)
for v in children(r,'via'):
    a=child(v,'at'); x,y=float(a[1]),float(a[2]); rr=float(child(v,'size')[1])/2
    g=val(child(v,'net')[1])=='GND'
    d.ellipse([Pp(x-rr,y-rr),Pp(x+rr,y+rr)],fill='darkgreen' if g else 'orange',outline='black')
im.save(sys.argv[6])
