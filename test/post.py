"""The stage post, trucks at location, and stage numbers that count the whole pad: python3 test/post.py"""
import pathlib, os, tempfile
PAGE=(pathlib.Path(__file__).resolve().parents[1]/"public"/"index.html").as_uri(); T_=tempfile.mkdtemp(); os.chdir(T_); print(T_)
import glob, os, re, json, time
from playwright.sync_api import sync_playwright
F=''
for f in sorted(glob.glob('/opt/frame-emulator/run/**/*.woff2',recursive=True)):
    b=os.path.basename(f).lower(); n=next((n for n in('Sora','Figtree') if re.match(n.lower()+'-latin-',b)),None)
    if n and 'italic' not in b and '-ext-' not in b: w=re.search(r'-(\d00)-',b); F+=f"@font-face{{font-family:{n};src:url(file://{f});font-weight:{w[1] if w else '100 900'}}}"
now=int(time.time()*1000); H=3600000
def site(kind,wells,stages=(),silos=None):
    P='sites/s/items/'; D={'sites/s':{'name':'Test Pad','type':kind,'truckLb':50000,'meshes':['100 mesh','40/70'],'created':1}}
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
        d={'sites/s':{'name':'Test Pad','type':'Sandmax','truckLb':50000,'meshes':['100 mesh','40/70'],'created':1,'padTotal':184,'padDone':73,'padAt':st_+60000}}
        for i,(n,m,l) in enumerate([('A1','100 mesh',385540),('A2','40/70',310635),('B1','100 mesh',0),('B2','40/70',398093)],1): d[P+f'silo-{i}']={'kind':'silo','name':n,'mesh':m,'order':i,'baseLb':l,'baseAt':base-9e5,'cone':False}
        for i,(n,now_) in enumerate([('Black',None),('White',None),('Blue',74),('Red',None)],1): d[P+f'well-{i}']={'kind':'well','name':n,'order':i,'total':0,'now':now_,'plan':[]}
        for i in range(7): d[P+f'l{i}']={'kind':'load','silo':'silo-3','mesh':'100 mesh','at':st_,'inAt':base-(600000-i) if i<3 else 0,'lb':[48800,54900,49540][i] if i<3 else 0,'po':'','driver':''}
        d[P+'st']={'kind':'stage','well':'well-3','n':74,'start':st_,'end':0,'plan':[{'mesh':'100 mesh','lb':500000}]}
        return d
    # a silo taken off by mistake: it takes two taps, and one added back goes to its own place
    g=go(pad()); N=lambda:g.locator('#view .silos b').all_inner_texts(); g.click('#view .silos [data-id=silo-1]'); g.click('#sheet [data-a=siloEdit]'); g.click('#sheet [data-a=drop]'); g.wait_for_timeout(80); assert 'Tap again to remove A1' in g.inner_text('#toast') and len(N())==4; g.click('#sheet [data-a=drop]'); g.wait_for_timeout(80); assert N()==['A2','B1','B2']
    g.click('nav [data-id=site]'); g.click('[data-a=addSilo]'); assert g.input_value('#f-name')=='A1'; g.select_option('#f-mesh','100 mesh'); g.fill('#f-lv','417000'); g.click('#sheet form>.go'); g.click('nav [data-id=silos]'); assert N()==['A1','A2','B1','B2'],N()
    g.click('#view .silos [data-id=silo-3]'); g.click('#sheet [data-a=siloEdit]'); g.click('#sheet [data-a=drop]'); g.wait_for_timeout(80); assert '4 trucks coming to it' in g.inner_text('#toast'); g.click('#sheet [data-a=close]')
    # the order the wells take turns, and the one that's next
    g=go(pad()); g.click('nav [data-id=wells]'); assert 'Next in order' not in g.inner_text('#view'); g.click('nav [data-id=site]'); g.click('[data-a=rota]'); R=lambda:g.locator('#ro b').all_inner_texts(); assert R()==['Black','White','Blue','Red']
    g.locator('#ro [data-a=roUp]').nth(0).click(); g.locator('#ro [data-a=roUp]').nth(1).click(); assert R()==['White','Blue','Black','Red'],R(); g.screenshot(path='rota.png'); g.click('#sheet form>.go'); g.wait_for_timeout(80); assert 'Stages go White, Blue, Black, Red, then around again' in g.inner_text('#view')
    g.click('nav [data-id=wells]'); X=lambda:[n.strip() for n in g.locator('#view .next .name').all_inner_texts()]; assert X()==['Black','Red','White'] and 'Next in order' in g.locator('#view .next').first.inner_text(),X(); g.evaluate("document.querySelector('#toast').hidden=true"); g.locator('#view .next').first.scroll_into_view_if_needed(); g.screenshot(path='rota2.png')
    g.click('[data-a=finish]'); g.click('#sheet form>.go'); g.wait_for_selector('#f-post'); g.click('[data-a=close]'); g.click('[data-a=start][data-id=well-4]'); g.click('#sheet form>.go'); g.wait_for_timeout(80); assert X()[0]=='White',X()
    # dusting: a silo is emptied completely before it's refilled
    g=go(pad()); g.evaluate("D['sites/s/items/st'].end=Date.now()"); g.click('nav [data-id=site]'); g.click('[data-a=siteEdit]'); g.select_option('#f-dust','1'); g.click('#sheet form>.go'); g.wait_for_timeout(80); assert g.evaluate("D['sites/s'].dust===true&&D['sites/s'].padTotal===184")
    g.click('nav [data-id=site]'); g.click('[data-a=wellEdit][data-id=well-2]'); g.select_option('#f-m0','100 mesh'); g.fill('#f-p0','466000'); g.click('#sheet form>.go'); g.click('nav [data-id=wells]'); g.click('#view .setb [data-a=sch]'); g.select_option('#f-schw','well-2'); g.click('[data-a=schFill]'); g.wait_for_timeout(60)
    b1=48800+54900+49540; assert [g.input_value(f'#f-r-silo-{i}') for i in (1,2,3,4)]==[f'{466000-b1:,}','',f'{b1:,}',''] and 'Dusted' in g.inner_text('.sc[data-s=silo-3]') and '1st' in g.inner_text('.sc[data-s=silo-3]'),g.inner_text('#sheet'); g.evaluate("document.querySelector('#toast').hidden=true"); g.locator('.sc[data-s=silo-3]').scroll_into_view_if_needed(); g.screenshot(path='dust.png'); g.click('#sheet [data-a=close]')
    g.click('nav [data-id=silos]'); g.click('#view [data-a=order]'); g.select_option('#f-silo','silo-1'); assert 'Once it’s dusted it takes 8 more' in g.inner_text('#room'),g.inner_text('#room'); g.select_option('#f-silo','silo-3'); assert 'takes 4 more, on top of the 4 coming' in g.inner_text('#room'),g.inner_text('#room'); g.screenshot(path='dust2.png'); g.click('#sheet [data-a=close]')
    # a dispatch app's order list, scrolled over two screenshots: matched by order number, statuses kept, and trucks it doesn't have pointed out
    def disp(d,*lists):
        g=go(d); g.evaluate("L=>{let i=0;sandDb.findSign=async()=>null;sandDb.readScreen=async()=>({silos:[],...L[i++]})}",[{'total':t,'orders':[{'ord':o,'tno':'','po':'','trk':'','driver':'','silo':'','sand':'','lb':0,'status':st} for o,st in rows]} for t,rows in lists]); f=pathlib.Path(T_)/'x.jpg'; f.write_bytes(b'x'); g.set_input_files('#scr',[{'name':f'{i}.jpg','mimeType':'image/jpeg','buffer':b'x'} for i in range(len(lists))]); g.wait_for_selector('#sc-off p'); return g
    d=pad(); [d.pop(P+f'l{i}') for i in range(3)]; d[P+'l3']['ord']='901'; d[P+'l4']['ord']='902'; d[P+'l5']['ord']='880'
    A=(5,[('905','Not Assigned'),('904','Not Assigned'),('902','Driver Accepted')]); B_=(None,[('904','Not Assigned'),('902','Driver Accepted'),('901','En Route To Stage'),('900','Arrived At Well')])
    g=disp(d,A,B_); tags=g.locator('#sc-ord [data-tag]').all_inner_texts(); assert tags==['Fills in one you ordered','New truck','Already here','Already here','New truck'],tags; o=g.inner_text('#sc-off'); assert 'Order 880' in o and 'Not on their list' in o and 'Their list has 5. You’ll have 6' in o,o
    g.select_option('[data-off]','in'); assert 'Matches: 5 on their list and 5 here' in g.inner_text('#sc-off'); g.evaluate("document.querySelector('#sheet').scrollTop=9999"); g.screenshot(path='disp.png'); g.click('#sheet form>.go'); g.wait_for_timeout(80); W=g.evaluate("Object.values(D).filter(x=>x.kind==='load')"); by={x.get('ord'):x for x in W}
    assert len(W)==6 and by['880']['inAt'] and by['901']['ls']=='En Route To Stage' and not by['901'].get('hereAt') and by['900']['hereAt'] and {x['silo'] for x in W}=={'silo-3'},W; assert '2 with no driver yet' in g.inner_text('#view') and '1 at location' in g.inner_text('#view'),g.inner_text('#view'); g.evaluate("document.querySelector('#toast').hidden=true"); g.screenshot(path='disp2.png')
    D2=g.evaluate('D'); g=disp(D2,A); o=g.inner_text('#sc-off'); assert 'show 3 of their 5 orders' in o and 'Not on the way' not in o,o
    g=disp(D2,(4,[('905','Not Assigned'),('904','Not Assigned'),('902','Driver Accepted'),('901','En Route To Well')])); o=g.inner_text('#sc-off'); assert 'Order 900' in o and 'looks done' in o and g.input_value('[data-off]')=='in' and 'Matches: 4' in o,o
    g=disp(D2,(None,[('902','En Route To Stage')])); g.click('[data-a=close]'); g.evaluate("sandDb.readScreen=async()=>({silos:[],total:null,orders:[{ord:'902',tno:'',po:'',trk:'K204',driver:'',silo:'',sand:'100 Regional',lb:50000,status:'En Route To Stage',eta:'12/27/26, 11:41 PM'},{ord:'999',tno:'',po:'',trk:'K1',driver:'',silo:'',sand:'100 Regional',lb:50000,status:'En Route To Stage',eta:'x'}]})"); g.set_input_files('#scr',[{'name':'a.jpg','mimeType':'image/jpeg','buffer':b'x'}]); g.wait_for_selector('#sc-off p'); assert 'ETA' in g.inner_text('#sc-ord') and g.input_value('[data-to="1"]')=='silo-3'; g.click('#sheet form>.go'); g.wait_for_timeout(80); W={x.get('ord'):x for x in g.evaluate("Object.values(D).filter(x=>x.kind==='load')")}; assert W['902']['trk']=='K204' and not W['902']['lb'] and dt.datetime.fromtimestamp(W['902']['eta']/1000).strftime('%m/%d/%y %H:%M')=='12/27/26 23:41' and 'eta' not in W['999'] and 'next ETA' in g.inner_text('#view'),W
    g=disp(D2,(None,[('905','Delivered'),('904','Canceled'),('902','Loading Complete')])); assert g.eval_on_selector_all('[data-off]','e=>e.map(x=>x.value)')==['in','cancel'] and 'include the Job Info screenshot with the count' in g.inner_text('#sc-off'),g.inner_text('#sc-off'); g.click('#sheet form>.go'); g.wait_for_timeout(80); W={x.get('ord'):x for x in g.evaluate("Object.values(D).filter(x=>x.kind==='load')")}; assert W['905']['inAt'] and '904' not in W and not W['902']['inAt'] and W['902']['ls']=='Loading Complete'
    # the sand schematic: which silo runs 1st and 2nd, how much, and what it leaves; made-up numbers
    def two():
        d=pad(); del d[P+'st']; d[P+'silo-3']['baseLb']=351000
        for i in range(7): del d[P+f'l{i}']
        for i,pl in ((1,[('100 mesh',233000),('40/70',233500)]),(2,[('100 mesh',466000)]),(3,[('100 mesh',466000)]),(4,[('100 mesh',233000),('40/70',233500)])): d[P+f'well-{i}'].update(plan=[{'mesh':m,'lb':l} for m,l in pl],now=None)
        return d
    for w in (320,390):
        g=go(two(),w); g.click('nav [data-id=wells]'); assert '100 mesh 233,000 lb, 40/70 233,500 lb' in g.inner_text('#view'); g.screenshot(path=f'sch-wells-{w}.png',full_page=True); g.click('#view .setb [data-a=sch]')
        assert g.locator('.sc b').all_inner_texts()==['B2','A2','B1','A1']; C=lambda s:g.inner_text(f'.sc[data-s=silo-{s}]').split('\n')
        g.click('[data-a=schFill]'); g.wait_for_timeout(60); assert [g.input_value(f'#f-r-silo-{i}') for i in (1,2,3,4)]==['','233,500','233,000',''],C(3)
        g.fill('#f-r-silo-2',''); g.fill('#f-r-silo-3',''); g.fill('#f-r-silo-1','233,000'); g.fill('#f-r-silo-4','200,000'); assert '33,500 lb short of the plan' in g.inner_text('#sch-sum'); g.fill('#f-r-silo-4','233,500')
        a=' '.join(C(1)); assert '1st' in a and '413,040' in a and '83.8%' in a and '180,040' in a and '33.2%' in a and '50.7%' in a, a; assert '2nd' in ' '.join(C(4)) and 'matches the plan' in g.inner_text('#sch-sum')
        g.click('.sc[data-s=silo-4] .nth'); assert '1st' in ' '.join(C(4)); g.click('.sc[data-s=silo-4] button.nth'); assert '1st' in ' '.join(C(1))
        g.evaluate("document.querySelector('#toast').hidden=true"); assert g.evaluate("(()=>{const e=document.querySelector('#sheet');return e.scrollWidth<=e.clientWidth})()"); g.screenshot(path=f'sch-{w}.png'); assert g.evaluate("[...document.querySelectorAll('.sch input')].every(i=>i.scrollWidth<=i.clientWidth)"); g.evaluate("document.querySelector('#sheet').scrollTop=9999"); g.screenshot(path=f'sch2-{w}.png'); g.fill('#f-r-silo-4','500000'); g.click('#sheet form>.go'); g.wait_for_timeout(60); assert 'B2 doesn’t have that much' in g.inner_text('#toast'); g.fill('#f-r-silo-4','233500'); g.click('#sheet form>.go'); g.wait_for_timeout(80); assert 'A1 1st, 233,000 lb. B2 2nd, 233,500 lb' in g.inner_text('#view')
        # it goes with the stage when it starts, the next one counts what this one will take, and it fills in the finish
        g.click('[data-a=start][data-id=well-1]'); assert g.input_value('#f-p0')=='233,000' and g.input_value('#f-p1')=='233,500'; g.click('#sheet form>.go'); g.wait_for_timeout(80); assert g.evaluate("D['sites/s/items/well-1'].sch.length")==0
        g.screenshot(path=f'sch-run-{w}.png',full_page=True); O=g.evaluate('D'); O['sites/s']['shared']={'role':'operator','by':'Test'}; o=go(O,w); o.click('nav [data-id=wells]'); o.click('#view .setb [data-a=sch]'); o.wait_for_timeout(60); assert o.locator('.sch input').count()==0 and o.locator('#sheet .go').count()==0 and '180,040' in o.inner_text('.sc[data-s=silo-1]') and o.locator('.sc span.nth').all_inner_texts()==['2nd','','','1st'],o.inner_text('#sheet'); o.screenshot(path=f'sch-op-{w}.png')
        g.click('#view .setb [data-a=sch]'); g.select_option('#f-schw','well-2'); g.wait_for_timeout(60); assert '180,040' in ' '.join(C(1)) and 'once the running stage' in g.inner_text('#sheet'); g.click('[data-a=schFill]'); g.wait_for_timeout(60); assert '116,460' not in g.inner_text('#sheet') and 'matches the plan' in g.inner_text('#sch-sum'),g.inner_text('#sheet'); g.click('#sheet [data-a=close]')
        g.click('[data-a=finish]'); g.click('[data-a=fill]'); assert [g.input_value(f'#f-s-silo-{i}') for i in (1,2,3,4)]==['233,000','','','233,500']; g.click('#sheet form>.go'); g.wait_for_selector('#f-post'); g.click('[data-a=close]'); g.click('nav [data-id=silos]'); g.click('#view .silos [data-id=silo-1]'); assert '152,540' in g.inner_text('#sheet'); g.click('#sheet [data-a=close]')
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
