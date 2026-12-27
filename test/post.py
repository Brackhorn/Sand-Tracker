"""The stage post, trucks at location, and stage numbers that count the whole pad: python3 test/post.py"""
import pathlib, os, tempfile
PAGE=(pathlib.Path(__file__).resolve().parents[1]/"public"/"index.html").as_uri(); os.chdir(tempfile.mkdtemp())
import glob, os, re, json, time
from playwright.sync_api import sync_playwright
F=''
for f in sorted(glob.glob('/opt/frame-emulator/run/**/*.woff2',recursive=True)):
    b=os.path.basename(f).lower(); n=next((n for n in('Sora','Figtree') if re.match(n.lower()+'-latin-',b)),None)
    if n and 'italic' not in b and '-ext-' not in b: w=re.search(r'-(\d00)-',b); F+=f"@font-face{{font-family:{n};src:url(file://{f});font-weight:{w[1] if w else '100 900'}}}"
now=int(time.time()*1000); H=3600000
def site(kind,wells,stages=(),silos=None):
    P='sites/s/items/'; D={'sites/s':{'name':'Battalion','type':kind,'truckLb':50000,'meshes':['100 mesh','40/70'],'created':1}}
    silos=silos or [('A1','100 mesh',385633),('A2','40/70',310625),('B1','100 mesh',59200),('B2','40/70',398093)]
    for i,(n,m,l) in enumerate(silos,1): D[P+f'silo-{i}']={'kind':'silo','name':n,'mesh':m,'order':i,'baseLb':l,'baseAt':now-60000}
    for i,(n,num,tot) in enumerate(wells,1): D[P+f'well-{i}']={'kind':'well','name':n,'order':i,'total':tot,'now':num,'plan':[{'mesh':'100 mesh','lb':150000},{'mesh':'40/70','lb':200000}] if tot else []}
    for i in range(8): D[P+f'l{i}']={'kind':'load','silo':'silo-3','mesh':'100 mesh','at':now-51*60000,'inAt':0,'po':'','lb':0,'driver':''}
    D.update({P+k:v for k,v in dict(stages).items()}); return D
M='''const D=%s,L=[];const snap=p=>({docs:Object.keys(D).filter(k=>k.startsWith(p+'/')&&!k.slice(p.length+1).includes('/')).map(k=>({id:k.split('/').pop(),data:()=>D[k]})),metadata:{fromCache:false}});const fire=()=>L.forEach(l=>l[1](snap(l[0])));
window.sandDb={readTicket:async()=>({isTicket:true,ticket:'00718264',po:'44719-B',truck:'T-318',driver:'Miguel Ortega',mesh:'100 mesh',lb:48440}),shrink:async f=>f,savePhoto:async()=>{},photoUrl:async()=>'',waiting:async()=>0,signOut(){},account(){},me:()=>({name:'t'}),profile:()=>({}),doc:p=>({set:async b=>{D[p]=b;fire()},delete:async()=>{delete D[p];fire()}}),collection:p=>({onSnapshot:f=>{const l=[p,f];L.push(l);window.D=D;setTimeout(()=>f(snap(p)),30);return()=>L.splice(L.indexOf(l),1)}})}'''
with sync_playwright() as p:
    b=p.chromium.launch(executable_path=glob.glob('/opt/pw-browsers/chromium-*/chrome-linux*/chrome')[0])
    def go(D,w=390,h=844):
        g=b.new_context(viewport={'width':w,'height':h},device_scale_factor=3).new_page(); g.on('pageerror',lambda e:print('ERR',e)); g.add_init_script(M%json.dumps(D)); g.route('**/web.js',lambda r:r.abort()); g.route('**/fonts*/**',lambda r:r.abort())
        g.goto(PAGE); g.add_style_tag(content=F); g.wait_for_timeout(400); return g
    import datetime as dt
    t=lambda h,m,d=0:int((dt.datetime.now().replace(hour=h,minute=m,second=0,microsecond=0)+dt.timedelta(days=d)).timestamp()*1000)
    base=int(time.time()*1000); end_=base-60000; st_=end_-140*60000
    P='sites/s/items/'
    def pad():
        d={'sites/s':{'name':'Battalion','type':'Sandmax','truckLb':50000,'meshes':['100 mesh','40/70'],'created':1,'padTotal':184,'padDone':73,'padAt':st_+60000}}
        for i,(n,m,l) in enumerate([('A1','100 mesh',385540),('A2','40/70',310635),('B1','100 mesh',0),('B2','40/70',398093)],1): d[P+f'silo-{i}']={'kind':'silo','name':n,'mesh':m,'order':i,'baseLb':l,'baseAt':base-9e5,'cone':False}
        for i,(n,now_) in enumerate([('Black',None),('White',None),('Blue',74),('Red',None)],1): d[P+f'well-{i}']={'kind':'well','name':n,'order':i,'total':0,'now':now_,'plan':[]}
        for i in range(7): d[P+f'l{i}']={'kind':'load','silo':'silo-3','mesh':'100 mesh','at':st_,'inAt':base-(600000-i) if i<3 else 0,'lb':[48800,54900,49540][i] if i<3 else 0,'po':'','driver':''}
        d[P+'st']={'kind':'stage','well':'well-3','n':74,'start':st_,'end':0,'plan':[{'mesh':'100 mesh','lb':500000}]}
        return d
    # a silo taken off by mistake: it takes two taps, and one added back goes to its own place
    g=go(pad()); N=lambda:g.locator('#view .silos b').all_inner_texts(); g.click('#view .silos [data-id=silo-1]'); g.click('#sheet [data-a=siloEdit]'); g.click('#sheet [data-a=drop]'); g.wait_for_timeout(80); assert 'Tap again to remove A1' in g.inner_text('#toast') and len(N())==4; g.click('#sheet [data-a=drop]'); g.wait_for_timeout(80); assert N()==['A2','B1','B2']
    g.click('nav [data-id=site]'); g.click('[data-a=addSilo]'); assert g.input_value('#f-name')=='A1'; g.select_option('#f-mesh','100 mesh'); g.fill('#f-lv','417000'); g.click('#sheet form>.go'); g.click('nav [data-id=silos]'); assert N()==['A1','A2','B1','B2'],N()
    g.click('#view .silos [data-id=silo-3]'); g.click('#sheet [data-a=siloEdit]'); g.click('#sheet [data-a=drop]'); g.wait_for_timeout(80); assert '4 trucks coming to it' in g.inner_text('#toast'); g.click('#sheet [data-a=close]')
    for w in (320,390):
        g=go(pad(),w); T=lambda s='#view':g.inner_text(s); V=lambda:g.input_value('#f-post')
        g.click('nav [data-id=wells]'); print(T('#right')); g.screenshot(path=f'pw-{w}.png'); v=T(); assert '74\nof 184' in v and '110 stages left on the pad' in v, v; print(v.replace(chr(10),' | ')[:900])
        g.click('[data-a=post]'); print(V()); assert V().startswith('Stage START 74 of 184') and 'END' not in V(); g.click('[data-a=close]')
        g.click('nav [data-id=silos]'); g.click('#view .silos [data-id=silo-3]'); g.locator('#sheet [data-a=here]').first.click(); g.wait_for_timeout(80); assert 'At location 0 min' in T('#sheet'); g.click('#sheet [data-a=allHere]'); g.wait_for_timeout(80); assert g.locator('#sheet [data-a=here]').count()==0; g.screenshot(path=f'phere-{w}.png'); g.click('#sheet [data-a=close]'); assert '4 at location' in T()
        # nine more ordered, then the stage ends
        g.click('#view [data-a=order]'); g.select_option('#f-silo','silo-1'); [g.click('[data-a=plus]') for _ in range(8)]; g.click('#sheet form>.go'); g.wait_for_timeout(100)
        g.click('nav [data-id=wells]'); g.click('[data-a=finish]'); g.click('#sheet form>.go'); g.wait_for_selector('#f-post'); g.wait_for_timeout(150); lines=V().split(chr(10)); print(V())
        c=lambda x:dt.datetime.fromtimestamp(x/1000).strftime('%I:%M%p').lstrip('0').lower()
        assert lines[0]=='Stage END 74 of 184' and lines[1]=='START '+c(st_) and lines[2].startswith('END ') and lines[3:]==['Silo','A1 8/8','A2 6/8','B1 3/8','B2 8/8','AT LOCATION: 4','100M- 9','40/70M- 0'], lines
        g.fill('#f-ph','5'); assert 'AT LOCATION: 5' in V(); g.fill('#f-ph','4'); g.evaluate("document.querySelector('#toast').hidden=true"); g.screenshot(path=f'ppost-{w}.png'); print('w',g.evaluate("[document.querySelector('#sheet').scrollWidth,innerWidth]")); g.click('[data-a=close]')
        print(T('#right')); assert '74 of 184' in T('#right'); v=T(); assert v.count('Next on the pad, 110 left')==4, v
        # the next stage on another well keeps the pad's count
        g.click('[data-a=start][data-id=well-4]'); assert g.input_value('#f-n')=='75'; g.click('#sheet form>.go'); g.wait_for_timeout(80); g.click('[data-a=finish]'); g.click('#sheet form>.go'); g.wait_for_selector('#f-post'); assert V().startswith('Stage END 75 of 184'); g.click('[data-a=close]')
        for i in (1,2): g.click(f'[data-a=start][data-id=well-{i}]'); g.click('#sheet form>.go'); g.wait_for_timeout(60); g.click('[data-a=finish]'); g.click('#sheet form>.go'); g.wait_for_selector('#f-post'); g.click('[data-a=close]')
        assert '77 of 184' in T('#right'), T('#right')
        g.click('[data-a=stages]'); assert g.input_value('#f-byPad')=='1' and not g.is_visible('#ew') and g.input_value('#f-padDone')=='77'; g.screenshot(path=f'pset-{w}.png'); g.click('#sheet form>.go'); g.wait_for_timeout(80); S=g.evaluate("D['sites/s']"); assert S['byPad'] is True and S['padDone']==73, S
        g.click('[data-a=well][data-id=well-3]'); g.click('#sheet [data-a=wellEdit]'); assert g.locator('#f-now').count()==0; g.click('#sheet form>.go'); g.wait_for_timeout(80); assert g.evaluate("D['sites/s/items/well-3'].now")==75 and '77 of 184' in T('#right')
        g.click('[data-a=stages]'); g.select_option('#f-byPad','0'); assert g.is_visible('#ew'); g.click('#sheet form>.go'); g.wait_for_timeout(80); assert g.evaluate("D['sites/s'].byPad") is False
    print('ALL OK')
