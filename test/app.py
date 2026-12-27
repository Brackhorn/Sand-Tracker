import glob, os, pathlib, tempfile
PAGE=(pathlib.Path(__file__).resolve().parents[1]/'public'/'index.html').as_uri()
os.chdir(tempfile.mkdtemp()); print('pictures in',os.getcwd())
from playwright.sync_api import sync_playwright
MOCK='''const D={},L=[];const snap=p=>({docs:Object.keys(D).filter(k=>k.startsWith(p+'/')&&!k.slice(p.length+1).includes('/')).map(k=>({id:k.split('/').pop(),data:()=>D[k]})),metadata:{fromCache:false}});
const fire=()=>L.forEach(l=>l[1](snap(l[0])));window.D=D;
window.claude={use:async()=>({doc:p=>({set:async b=>{if(window.FAIL)throw{code:'unavailable'};D[p]=JSON.parse(JSON.stringify(b));fire()},delete:async()=>{delete D[p];fire()}}),collection:p=>({onSnapshot:f=>{const l=[p,f];L.push(l);setTimeout(()=>f(snap(p)),50);return()=>L.splice(L.indexOf(l),1)}})})}'''
with sync_playwright() as p:
    ex=glob.glob('/opt/pw-browsers/chromium-*/chrome-linux*/chrome')+glob.glob('/root/.cache/ms-playwright/chromium-*/chrome-linux*/chrome')
    b=p.chromium.launch(executable_path=ex[0] if ex else None)
    g=b.new_context(viewport={'width':390,'height':844},device_scale_factor=2,color_scheme='light').new_page()
    g.on('pageerror',lambda e:print('ERR',e)); g.add_init_script(MOCK)
    g.route('**/web.js',lambda r:r.abort())
    g.route('**/fonts*/**',lambda r:r.abort())
    g.goto(PAGE); g.wait_for_timeout(400); g.screenshot(path='0.png')
    g.fill('#f-name','Test Pad'); g.click('form .go'); g.wait_for_timeout(300)
    assert g.locator('.silos b').all_inner_texts()==['A1','A2','B1','B2']
    for i,(m,l) in enumerate([('100 mesh','250000'),('100 mesh','120,000'),('40/70','300000'),('40/70','380000')],1):
        g.click(f'[data-a=siloEdit][data-id=silo-{i}]') if False else (g.click(f'#view [data-id=silo-{i}]'),g.click('#sheet [data-a=siloEdit]'))
        g.select_option('#f-mesh',m); g.fill('#f-lv',l); g.click('#sheet form>.go')
    g.click('#view [data-a=order]'); g.select_option('#f-silo','silo-4'); print(g.inner_text('#room')); g.screenshot(path='1.png'); g.set_default_timeout(3000)
    g.select_option('#f-silo','silo-2'); g.click('[data-a=plus]'); g.click('[data-a=plus]'); print(g.inner_text('#room'));g.fill('#f-po','4471'); g.click('#sheet form>.go')
    g.wait_for_timeout(200); g.click('#view .come'); g.locator('#sheet [data-a=unload]').first.click(); g.fill('#f-lb','48,000'); g.click('#sheet form>.go')
    g.wait_for_timeout(400); print(g.inner_text('.silos')); g.screenshot(path='2.png')
    g.click('nav [data-id=wells]')
    W=lambda k:g.locator('#view section').filter(has=g.locator(f'[data-a=well][data-id=well-{k+1}]'))
    def go(k,a,**f):
        W(k).locator(f'[data-a={a}]').click()
        for x,v in f.items(): g.fill('#f-'+x,v)
        g.click('#sheet form>.go'); g.wait_for_timeout(150)
    print('W2',W(1).inner_text()); go(1,'start'); print('W2',W(1).inner_text()); g.screenshot(path='6.png'); go(1,'finish'); print('W2',W(1).inner_text())
    go(1,'start'); W(1).locator('[data-a=well]').click(); g.click('#sheet [data-a=wellEdit]'); g.fill('#f-now','17'); g.click('#sheet form>.go'); print('W2 17',W(1).inner_text())
    go(1,'finish'); print('W2 18',W(1).inner_text()); W(1).locator('[data-a=well]').click(); print(g.inner_text('#sheet')); g.screenshot(path='7.png'); g.click('[data-a=close]')
    g.evaluate("(()=>{const k=Object.keys(D).find(k=>k.endsWith('well-4')),b=k.replace('well-4','');D[k]={kind:'well',name:'Old',order:4,total:20,done:5,plan:[]};D[b+'stage-well-4-6']={kind:'stage',well:'well-4',n:6,start:1,end:2,plan:[]};D[b+'stage-well-4-7']={kind:'stage',well:'well-4',n:7,start:Date.now(),end:0,plan:[]}})()")
    go(2,'start',n='3'); print('W3',W(2).inner_text()); print('OLD',W(3).inner_text()); go(3,'finish'); print('OLD8',W(3).inner_text())
    W(0).locator('[data-a=well]').click(); g.click('#sheet [data-a=wellEdit]'); g.fill('#f-total','42'); g.fill('#f-now','14')
    g.select_option('#f-m0','100 mesh'); g.fill('#f-p0','150000'); g.select_option('#f-m1','40/70'); g.fill('#f-p1','200000'); g.click('#sheet form>.go')
    g.click('[data-a=start]'); g.click('#sheet form>.go'); g.click('[data-a=log]'); g.fill('#f-s-silo-1','90000'); g.click('#sheet form>.go'); g.wait_for_timeout(200); g.screenshot(path='3.png')
    g.click('[data-a=finish]'); g.click('[data-a=fill]'); g.screenshot(path='4.png'); g.click('#sheet form>.go'); g.wait_for_timeout(200)
    print(W(0).inner_text())
    g.click('#toast button'); g.wait_for_timeout(200); print('UNDO',W(0).inner_text()[:40], W(0).inner_text().count('90,000'))
    g.click('nav [data-id=trucks]'); g.fill('#q','4471'); print(g.locator('#view .list li').count())
    g.click('nav [data-id=silos]'); g.click('[data-a=report]'); print(g.inner_text('#sheet pre')); g.click('[data-a=close]')
    g.evaluate('window.FAIL=1'); g.click('#view [data-a=order]'); g.click('#sheet form>.go'); g.wait_for_timeout(200); print(g.inner_text('#note'), g.inner_text('#sub'))
    g.evaluate('window.FAIL=0'); g.wait_for_timeout(3500); print('note hidden',g.is_hidden('#note'), g.evaluate('localStorage["swt-outbox"]'))
    g.click('nav [data-id=site]'); g.click('[data-a=newSite]'); g.select_option('#f-type','Solaris'); g.click('#sheet form .go'); g.wait_for_timeout(300); names=lambda:g.locator('.silos b').all_inner_texts(); assert names()==[f'Silo {n}' for n in range(1,7)],names()
    g.click('nav [data-id=site]'); g.click('[data-a=newSite]'); g.select_option('#f-type','Solaris2'); g.click('#sheet form .go'); g.wait_for_timeout(300); assert names()==[f'Silo {n}' for n in range(7,13)],names(); assert g.inner_text('#sub').startswith('Solaris,'); print('silo names ok'); g.emulate_media(color_scheme='dark'); g.screenshot(path='5.png')
    print('overflow',g.evaluate('document.documentElement.scrollWidth'))
    b.close()
