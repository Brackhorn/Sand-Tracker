"""Made-up silo screens for testing the reader (no real app, pad or company): python3 test/screens/make.py"""
import pathlib
from playwright.sync_api import sync_playwright
import glob
H=pathlib.Path(__file__).parent; css='<style>body{margin:0;font:15px sans-serif;width:390px;height:844px}.c{border-radius:10px;padding:12px;margin:10px}b{font-size:20px}</style>'
A=css+'<body style="background:#fff;color:#223"><h2 style="margin:14px">Well site inventory</h2><p style="margin:14px">Updated 12:41 AM &nbsp; Total 1,094,512 lb</p>'+''.join(f'<div class="c" style="border:1px solid #bbc">Silo {n} &nbsp; <small>{s}</small><br><b>{w} lb</b> &nbsp; <small>{p}% of 430,000 lb &nbsp; Rate {r} lb/min</small></div>' for n,s,w,p,r in[('A1','100 MESH','371,208',86,0),('A2','40/70','298,455',69,'2,150'),('B1','100 MESH','18,940',4,'4,820'),('B2','40/70','405,909',94,0)])+'<p style="margin:14px">Trucks inbound: 7. Next ETA 12:58 AM, 49,820 lb</p>'
B=css+'<body style="background:#14181f;color:#e8edf5"><h2 style="margin:14px">Fleet 0, six pack</h2><div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:8px;padding:10px">'+''.join(f'<div style="background:#232a35;border-radius:8px;text-align:center;padding:8px"><div style="height:210px;background:linear-gradient(#39424f {100-p}%,{c} {100-p}%);border-radius:6px;display:grid;place-items:center;font-size:22px">{p}%</div><p style="margin:8px 0 2px">{n}</p><b style="font-size:17px">{t} T</b><br><small>{s}</small></div>' for n,p,t,s,c in[('7',82,'176.4','100 mesh','#c79a4b'),('8',35,'75.2','100 mesh','#c79a4b'),('9',61,'131.0','40/70','#7da3c9'),('10',12,'25.8','40/70','#7da3c9'),('11',97,'208.6','100 mesh','#c79a4b'),('12',0,'0.0','40/70','#7da3c9')])+'</div><p style="margin:14px">On site 617.0 T &nbsp; Belt 3 on</p>'
C=css+'<body style="background:#fff"><h2 style="margin:14px">Weather</h2><p style="margin:14px;font-size:60px">41&deg;</p><p style="margin:14px">Wind 14 mph. Low 33. Sunday 48, Monday 52.</p>'
D=css+'<body style="background:#f3f5f8;color:#223"><h2 style="margin:14px">Loads, North 4H</h2><p style="margin:14px">8 loads &nbsp; 392,310 lb total</p>'+''.join(f'<div style="background:#fff;margin:8px 12px;padding:8px 12px;border-radius:8px;font-size:14px"><b style="font-size:16px">#{o}</b> &nbsp; <span style="background:#dde6f5;border-radius:9px;padding:1px 8px">{st}</span><br>Truck {t} &nbsp; {d}<br>{s} &nbsp; PO 88213 &nbsp; {w} lb &nbsp; Silo {k}</div>' for o,st,t,d,s,w,k in[('418802','En route','2207','R. Alvarez','100 MESH','48,960','B1'),('418803','En route','2219','Dale Pruitt','100 MESH','49,120','B1'),('418807','Loading','1184','K. Osei','40/70','','A2'),('418811','Dispatched','3051','Tom Beck','100 MESH','','B1'),('418790','Delivered','2207','R. Alvarez','100 MESH','49,020','A1'),('418791','Canceled','940','J. Hale','40/70','','A2')])
E=css+'<body style="background:#14181f;color:#e8edf5"><h2 style="margin:14px">Orders</h2><table style="font-size:13px;width:100%;border-spacing:6px 12px;text-align:left"><tr><th>BOL</th><th>Unit</th><th>Product</th><th>Net T</th><th>ETA</th></tr>'+''.join(f'<tr><td>{b}</td><td>{u}</td><td>{p}</td><td>{n}</td><td>{e}</td></tr>' for b,u,p,n,e in[('90011872','TX-14','40/70','24.61','1:05 AM'),('90011875','TX-22','100 mesh','23.98','1:12 AM'),('90011876','TX-09','100 mesh','24.40','1:20 AM'),('90011880','TX-31','40/70','24.05','1:44 AM')])+'</table><p style="margin:14px">Total 97.04 T on the way</p>'
with sync_playwright() as p:
    ex=glob.glob('/opt/pw-browsers/chromium-*/chrome-linux*/chrome'); g=p.chromium.launch(executable_path=ex[0] if ex else None).new_context(viewport={'width':390,'height':844},device_scale_factor=2).new_page()
    for n,h in(('a',A),('b',B),('c',C),('d',D),('e',E)): g.set_content(h); g.screenshot(path=str(H/f'screen-{n}.jpg'),type='jpeg',quality=80)

# Made-up silo signs: a small lit sign in a big dark photo, like one taken from the ground
import random
from PIL import Image, ImageDraw, ImageFont, ImageFilter
font=lambda pat,z: ImageFont.truetype(sorted(glob.glob(f'/usr/share/fonts/**/{pat}',recursive=True))[0],z)
def sign(name,a,b,lines,seed):
    random.seed(seed); W_,H_=1450,2576; im=Image.new('RGB',(W_,H_),(22,22,28)); d=ImageDraw.Draw(im)
    for _ in range(9): x=random.randint(-300,W_); y=random.randint(1300,H_); d.line([(x,y),(x+random.randint(400,1300),y+random.randint(-60,900))],fill=random.choice([(60,120,50),(120,110,100),(90,160,60),(40,60,90)]),width=random.randint(40,110))
    p=Image.new('RGB',(680,370),(60,140,70)); q=ImageDraw.Draw(p); f=font('*Sans-Bold.ttf',46)
    for xy,t in(((240,40),'FILLING'),((20,150),a),((590,150),b)): q.text(xy,t,font=f,fill=(28,38,30))
    for x,y in((115,115),(115,245),(565,115),(565,245)): q.ellipse([x-28,y-28,x+28,y+28],fill=(225,255,230))
    q.rectangle([200,200,480,312],fill=(215,10,8)); t=Image.new('L',(132,40),0); k=ImageDraw.Draw(t); k.fontmode='1'; g=font('*Mono-Bold.ttf',17)
    for i,l in enumerate(lines): k.text((2,-1+i*20),l,font=g,fill=255)
    t=t.resize((264,96),Image.NEAREST); p.paste((255,225,215),(208,208),t); im.paste(p,(270,880)); im.filter(ImageFilter.GaussianBlur(1.3)).save(H/f'{name}.jpg',quality=82)
sign('sign-a','A1','A2',['1 71% 177T','2 56% 155T'],3); sign('sign-b','B1','B2',['1 14%  38T','2 83% 199T'],8)
