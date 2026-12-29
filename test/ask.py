"""The Ask helper: every answer is worked out by the app from the pad, and the AI's own words can't bring in a number: python3 test/ask.py"""
import glob, json, os, pathlib, re, sys, tempfile, time, datetime as dt
from playwright.sync_api import sync_playwright
PAGE = (pathlib.Path(__file__).resolve().parents[1] / 'public/index.html').as_uri(); OUT = pathlib.Path(tempfile.mkdtemp()); print(OUT)
F = ''
for f in sorted(glob.glob('/opt/frame-emulator/run/**/*.woff2', recursive=True)):
    b = os.path.basename(f).lower(); n = next((n for n in ('Sora', 'Figtree') if re.match(n.lower() + r'-latin-', b)), None)
    if n and 'italic' not in b and '-ext-' not in b: w = re.search(r'-(\d00)-', b); F += f"@font-face{{font-family:{n};src:url(file://{f});font-weight:{w[1] if w else '100 900'}}}"
now = int(time.time() * 1000); H = 3600000; P = 'sites/s/items/'; T0 = now - H
M = '''const D=%s,L=[];const snap=p=>({docs:Object.keys(D).filter(k=>k.startsWith(p+'/')&&!k.slice(p.length+1).includes('/')).map(k=>({id:k.split('/').pop(),data:()=>D[k]})),metadata:{fromCache:false}});const fire=()=>L.forEach(l=>l[1](snap(l[0])));
window.asked=[];window.reply={about:'none'};window.D=D;window.fire=fire;
window.sandDb={ask:async b=>{asked.push(b);await new Promise(r=>setTimeout(r,60));if(reply.fail)throw reply.fail;return reply},readTicket:async()=>({}),readScreen:async()=>({silos:[],orders:[]}),shrink:async f=>f,savePhoto:async()=>{},photoUrl:async()=>'',waiting:async()=>0,signOut(){},account(){},me:()=>({name:'t'}),profile:()=>({}),people:async()=>({madeBy:{user:'x'},people:[],links:[]}),doc:p=>({set:async b=>{D[p]=b;fire()},delete:async()=>{delete D[p];fire()}}),collection:p=>({onSnapshot:f=>{const l=[p,f];L.push(l);setTimeout(()=>f(snap(p)),20);return()=>L.splice(L.indexOf(l),1)}})}'''
def pad(**site):
    d = {'sites/s': {'name': 'Test Pad', 'type': 'Sandmax', 'truckLb': 50000, 'meshes': ['100 mesh', '40/70'], 'created': 1, 'padTotal': 184, 'padDone': 75, 'padAt': now, 'byPad': True, 'coneLb': 25000, 'dust': True, 'rota': True, **site}}
    for i, (n, m, l) in enumerate([('A1', '100 mesh', 110538), ('A2', '40/70', 310440), ('B1', '100 mesh', 399138), ('B2', '40/70', 124605)], 1): d[P + f'silo-{i}'] = {'kind': 'silo', 'name': n, 'mesh': m, 'order': i, 'baseLb': l, 'baseAt': T0}
    both = [{'mesh': '100 mesh', 'lb': 233150}, {'mesh': '40/70', 'lb': 233475}]
    for i, (n, pl) in enumerate([('White', [{'mesh': '100 mesh', 'lb': 466300}]), ('Blue', [{'mesh': '100 mesh', 'lb': 466300}]), ('Black', both), ('Red', both)], 1): d[P + f'well-{i}'] = {'kind': 'well', 'name': n, 'order': i, 'total': 0, 'now': None, 'plan': pl}
    d[P + 'st'] = {'kind': 'stage', 'well': 'well-4', 'n': 75, 'start': T0 - 128 * 60000, 'end': T0, 'plan': both}
    d[P + 'd1'] = {'kind': 'draw', 'stage': 'st', 'well': 'well-4', 'silo': 'silo-1', 'mesh': '100 mesh', 'lb': 243645, 'at': T0 - 1000}
    for i in range(8): d[P + f'l{i}'] = {'kind': 'load', 'silo': 'silo-1', 'mesh': '100 mesh', 'at': now - 2 * H, 'inAt': 0, 'lb': 0, 'po': '', 'driver': ''}
    d[P + 'old'] = {'kind': 'load', 'silo': 'silo-1', 'mesh': '100 mesh', 'at': T0 - 3 * H, 'inAt': T0 - 2 * H, 'lb': 48440, 'tno': '00718264', 'trk': '412', 'po': 'P-9', 'driver': 'Ann <b>Lee</b>', 'pic': 'pic-00000001'}
    return d
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=(glob.glob('/opt/pw-browsers/chromium-*/chrome-linux*/chrome') or [None])[0]); errs = []
    def go(D, w=390, h=844):
        g = b.new_context(viewport={'width': w, 'height': h}, device_scale_factor=3, reduced_motion='reduce').new_page(); g.set_default_timeout(5000); g.on('pageerror', lambda e: errs.append(str(e))); g.on('console', lambda m: errs.append(m.text) if m.type == 'error' and 'ERR_' not in m.text else None)
        g.add_init_script(M % json.dumps(D)); g.route('**/web.js', lambda r: r.abort()); g.route('**/fonts*/**', lambda r: r.abort()); g.goto(PAGE); g.add_style_tag(content=F); g.wait_for_selector('.silos button'); return g
    def ask(g, q, reply=None):
        if reply is not None: g.evaluate('r=>{window.reply=r}', reply)
        g.fill('#f-ask', q); g.press('#f-ask', 'Enter'); g.wait_for_function("!document.querySelector('#log').innerText.includes('Looking…')"); return ' | '.join(g.locator('.an').last.inner_text().split('\n'))
    has = lambda t, *x: [None for y in x if y not in t and (_ for _ in ()).throw(AssertionError(f'{y!r} not in {t!r}'))]
    clock = g_time = dt.datetime.fromtimestamp(T0 / 1000).strftime('%-I:%M %p')
    g = go(pad()); g.wait_for_selector('#ask'); g.screenshot(path=OUT / '1-button.png')
    for t in ('wells', 'trucks', 'site'): g.click(f'nav [data-id={t}]'); assert g.is_visible('#ask') and g.evaluate('document.documentElement.scrollWidth<=innerWidth'), t; g.screenshot(path=OUT / f'1-{t}.png')
    g.click('nav [data-id=silos]'); g.click('#ask'); g.screenshot(path=OUT / '2-start.png')
    assert g.locator('.qs button').all_inner_texts() == ['How much 100 mesh is left?', 'Which well is next?', 'Do I have enough sand for Black?', 'Find a ticket', 'How do I finish a stage?'], g.locator('.qs button').all_inner_texts()
    # the approved mockup's numbers, tapped or typed the same way, with no AI
    g.click('.qs button >> nth=0'); t = g.locator('.an').last.inner_text(); has(t, '559,676 lb of 100 mesh', '135,538 lb', '424,138 lb', 'Coming to A1', '8 trucks', 'Counts the cones.', clock)
    t = ask(g, 'do i have enough sand for black'); has(t, '40/70 yes. 100 mesh no, about 5 trucks short.', 'White and Blue run first, and they use 932,600 lb of 100 mesh.', 'Left for Black, all 8 trucks in', '27,076 lb', '233,150 lb'); g.wait_for_timeout(100); g.screenshot(path=OUT / '3-sand.png')
    t = ask(g, 'which well is next'); has(t, 'White, pad stage 76', '466,300 lb of 100 mesh, dusting A1 first.', '135,538 lb', '330,762 lb'); assert g.evaluate('asked.length') == 0
    t = ask(g, 'Find the ticket for truck 412', {'about': 'ticket', 'find': '412'}); has(t, 'Truck 412, unloaded in A1', '00718264', '48,440 lb', 'Ann <b>Lee</b>', 'See the photo', 'Open the load')
    t = ask(g, 'how far out r my trucks', {'about': 'eta'}); has(t, 'I can’t tell from here', 'None of the 8 trucks has an ETA', 'Read a screenshot'); g.wait_for_timeout(100); g.screenshot(path=OUT / '4-ticket.png')
    q = g.evaluate('asked[1]'); assert q['before'] == 'ticket' and 'A1, A2, B1, B2' == q['silos'] and 'White, Blue, Black, Red' == q['wells'] and 'Silo A1: 100 mesh, 135,538 lb in all' in q['facts'] and 'Lee' not in q['facts'] and '00718264' not in q['facts'], q
    t = ask(g, 'how do I finish a stage?'); has(t, 'End it from the Wells page', 'End stage', 'Fill in from the schematic', 'Go to Wells'); g.screenshot(path=OUT / '5-how.png')
    for r, *want in [({'about': 'silo', 'silo': 'silo b1'}, '424,138 lb in B1', '399,138 lb', '80%', '99%'), ({'about': 'left', 'sand': '40/70'}, '485,045 lb of 40/70'), ({'about': 'left', 'sand': ''}, '1,044,721 lb of sand on site'), ({'about': 'left', 'sand': '30/50'}, 'No 30/50 on this pad'),
                     ({'about': 'room', 'silo': 'A1'}, 'A1', 'Once it’s dusted it takes 0', '215 tons'), ({'about': 'room', 'silo': ''}, 'Room for more trucks'), ({'about': 'coming'}, '8 trucks coming', 'A1, 100 mesh'), ({'about': 'stages', 'well': ''}, '75 of 184 stages done', '109'), ({'about': 'stages', 'well': 'red'}, 'Red: not running'),
                     ({'about': 'last'}, 'Stage 75 on Red', '2 hr 8 min', '243,645 lb', '10,495 lb over'), ({'about': 'enough', 'well': 'white'}, 'Yes, enough for White'), ({'about': 'next', 'well': 'Black'}, 'A stage on Black', '233,150 lb of 100 mesh and 233,475 lb of 40/70'), ({'about': 'last', 'well': 'Blue'}, 'No stage has finished on Blue yet'), ({'about': 'enough', 'well': 'Green'}, 'I don’t see a well called Green'), ({'about': 'ticket', 'find': 'zz9'}, 'Nothing here matches zz9'), ({'about': 'ticket', 'find': 'lee'}, 'Truck 412'),
                     ({'about': 'none'}, 'I can’t tell from here'), ({'about': 'how', 'how': ''}, 'I can’t tell from here'), ({'about': 'other', 'answer': 'A2 is at 78% of the most it should hold.'}, 'A2 is at 78%'), ({'about': 'other', 'answer': 'You have 612,000 lb coming.'}, 'I can’t tell from here'),
                     ({'fail': {'status': 429, 'message': 'That’s all the questions for today.'}}, 'No answer this time', 'all the questions'), ({'fail': {'message': 'No connection. Try again when you have signal.'}}, 'No signal')]:
        has(ask(g, 'anything <img src=x onerror=alert(1)>', r), *want)
    assert not g.locator('#log img').count(); hows = re.findall(r"(?:^ |\{)(\w+):\['", re.search(r'const HOW=(\{.*?\]\});', pathlib.Path(PAGE[7:]).read_text(), re.S)[1], re.M)
    srv = re.search(r"const HOWS = (\[.*?\])", (pathlib.Path(__file__).parents[1] / 'src/worker.js').read_text())[1].replace("'", '"'); assert set(hows) == set(json.loads(srv)), (hows, srv)
    for h in hows: t = ask(g, 'how', {'about': 'how', 'how': h}); assert 'can’t' not in t and '3' in t or h == 'find' or h in ('arrived', 'report', 'find'), (h, t)
    assert g.evaluate("(()=>{const l=document.querySelector('#log'),m=[...l.querySelectorAll('.me')].pop();return m.getBoundingClientRect().top-l.getBoundingClientRect().top<60||l.scrollHeight-l.scrollTop-l.clientHeight<2})()")
    # the buttons in an answer; the chat is still there after; it starts over on its own when it's old
    ask(g, 'truck 412', {'about': 'ticket', 'find': '412'}); g.locator('.an').last.locator('text=Open the load').click(); assert g.input_value('#f-trk') == '412'; g.click('[data-a=close]'); g.click('#ask'); assert g.locator('.me').count() > 5
    ask(g, 'how', {'about': 'how', 'how': 'post'}); g.locator('.an').last.locator('button').click(); assert not g.is_visible('#sheet') and g.get_attribute('nav [data-id=wells]','aria-current') == 'true'
    g.evaluate("(()=>{const n=Date.now;Date.now=()=>n()+36e5})()"); g.click('#ask'); assert g.locator('.qs button').count() == 5 and not g.locator('.me').count()
    # with a stage running, only what it still needs counts, and the line starts after it
    d = pad(); d[P + 'run'] = {'kind': 'stage', 'well': 'well-1', 'n': 76, 'start': now - H // 2, 'end': 0, 'plan': d[P + 'well-1']['plan'], 'sch': [{'silo': 'silo-1', 'lb': 135538}, {'silo': 'silo-3', 'lb': 330762}]}; d[P + 'd2'] = {'kind': 'draw', 'stage': 'run', 'well': 'well-1', 'silo': 'silo-1', 'mesh': '100 mesh', 'lb': 135538, 'at': now - 60000}
    for i in range(3): d[P + f'l{i}'].update(eta=now + (i + 1) * H, trk=f'K{i}', ls='En Route To Stage')
    d[P + 'l7']['hereAt'] = now - 600000
    g = go(d); g.click('#ask'); t = ask(g, 'x', {'about': 'enough', 'well': 'Black'}); has(t, 'White and Blue run first, and they use 797,062 lb of 100 mesh, counting what the running stage still needs.', '27,076 lb')
    has(ask(g, 'x', {'about': 'next'}), 'Blue, pad stage 77', 'White is running now.', '93,376 lb', '372,924 lb'); has(ask(g, 'x', {'about': 'eta'}), 'Next ETA is', 'Truck K0', 'No ETA', '4 trucks'); has(ask(g, 'x', {'about': 'coming'}), 'At location', '1'); has(ask(g, 'x', {'about': 'stages', 'well': 'White'}), 'pad stage 76, running', '30 min'); has(ask(g, 'x', {'about': 'silo', 'silo': 'A1'}), '0 lb in A1', 'plus what’s been logged since')
    # a pad with no order, no plans and no dusting; an operator who can only look; a very small phone
    d = pad(rota=False, dust=False); d.pop('sites/s') and None; s_ = pad(rota=False, dust=False)['sites/s']; s_['shared'] = {'role': 'operator', 'by': 'Boss'}; d['sites/s'] = s_; d[P + 'well-1']['plan'] = []
    g = go(d, 320, 640); assert g.evaluate('document.documentElement.scrollWidth<=innerWidth'); g.screenshot(path=OUT / '6-small.png'); g.click('#ask'); assert 'What stage are we on?' in g.inner_text('.qs'); g.screenshot(path=OUT / '6-small-ask.png')
    has(ask(g, 'x', {'about': 'next'}), 'The stage order isn’t set'); assert not g.locator('.an').last.locator('button').count(); has(ask(g, 'x', {'about': 'enough', 'well': 'White'}), 'White has no sand plan'); has(ask(g, 'x', {'about': 'enough', 'well': 'Black'}), 'The stage order isn’t set', 'Leaves out the cones.')
    has(ask(g, 'x', {'about': 'how', 'how': 'order'}), 'You can’t change this pad', 'Operator'); t = ask(g, 'x', {'about': 'eta'}); assert 'Read a screenshot' not in t; has(ask(g, 'x', {'about': 'how', 'how': 'invite'}), 'Management does that'); g.screenshot(path=OUT / '6-small-chat.png'); assert g.evaluate("document.querySelector('#log').scrollWidth<=document.querySelector('#log').clientWidth")
    # Start a stage under Set stages: the next well is picked already, another one can be, and the line goes on from there
    g = go(pad()); g.click('nav [data-id=wells]'); g.screenshot(path=OUT / '8-wells.png'); g.click('#do [data-a=start]'); assert g.locator('#f-stw option').all_inner_texts() == ['White, next in order', 'Blue', 'Black', 'Red'] and g.input_value('#f-stw') == 'well-1' and 'skips' not in g.inner_text('#sheet')
    g.fill('#f-start', dt.datetime.fromtimestamp(now / 1000 - 600).strftime('%Y-%m-%dT%H:%M')); st = g.input_value('#f-start'); g.select_option('#f-stw', 'well-3'); has(g.inner_text('#sheet'), 'This skips White and Blue. After Black, the app shows Red as next.'); g.select_option('#f-stw', 'well-2'); has(g.inner_text('#sheet'), 'This skips White. After Blue, the app shows Black as next.', 'What silos are they pulling from?', 'The app picked these'); pl = lambda: [x.split('\n') for x in g.locator('.pl button').all_inner_texts()]; assert pl() == [['A1', '1st', '100 mesh', '135,538 lb'], ['B1', '2nd', '100 mesh', '330,762 lb']], pl(); assert g.input_value('#f-start') == st and g.input_value('#f-n') == '76'; g.wait_for_timeout(100); g.screenshot(path=OUT / '8-start.png')
    g.click('#sheet form>.go'); g.wait_for_timeout(100); ss = g.evaluate("Object.values(D).filter(x=>x.kind==='stage'&&!x.end)"); assert len(ss) == 1 and ss[0]['well'] == 'well-2' and ss[0]['n'] == 76 and ss[0]['guess'] and ss[0]['sch'] == [{'silo': 'silo-1', 'lb': 135538}, {'silo': 'silo-3', 'lb': 330762}], ss; assert 'Pulling 135,538 lb from A1, then 330,762 lb from B1' in g.inner_text('.run1')
    assert 'Black goes next' in g.locator('#art').text_content(); assert not g.locator('#do [data-a=start]').count(); g.evaluate('scrollTo(0,0)'); g.wait_for_timeout(100); g.screenshot(path=OUT / '8-end.png'); g.click('.next:has-text("Black") [data-a=start]'); assert g.input_value('#f-stw') == 'well-3' and 'Blue is still running here' in g.inner_text('#sheet') and g.locator('#f-stw option').count() == 3; g.click('[data-a=close]'); g.click('#view [data-a=finish]'); assert 'End stage 76' in g.inner_text('#sheet h2'); g.click('#sheet [data-a=fill]'); assert g.input_value('#f-s-silo-1') == '135,538' and g.input_value('#f-s-silo-3') == '330,762' and g.input_value('#f-s-silo-2') in ('', '0'); g.click('#sheet form>.go'); g.wait_for_selector('#sheet h2:has-text("Stage post")'); g.click('[data-a=close]'); assert g.inner_text('#do [data-a=start]') == 'Start' and 'Black goes next' in g.locator('#art').text_content()
    d_ = pad(); d_['sites/s']['shared'] = {'role': 'operator', 'by': 'Boss'}; g = go(d_); g.click('nav [data-id=wells]'); assert not g.locator('[data-a=start]').count()
    # no schematic and not enough sand yet: trucks that unload during the stage cover the rest, and a real schematic put in later takes over
    d_ = pad(); d_[P + 'silo-3']['baseLb'] = 200000; g = go(d_); g.click('nav [data-id=wells]'); g.click('#do [data-a=start]'); has(g.inner_text('#sheet'), '105,762 lb of 100 mesh short. Trucks have to cover it.'); g.click('#sheet form>.go'); g.wait_for_timeout(100)
    g.evaluate("Object.assign(D,Object.fromEntries(Object.entries(D).filter(([k,v])=>v.kind==='load'&&!v.inAt).slice(0,4).map(([k,v])=>[k,{...v,inAt:Date.now()}])));fire()"); g.wait_for_timeout(100); g.click('#view [data-a=finish]'); g.click('#sheet [data-a=fill]'); assert g.input_value('#f-s-silo-1') == '241,300' and g.input_value('#f-s-silo-3') == '225,000', (g.input_value('#f-s-silo-1'), g.input_value('#f-s-silo-3')); g.click('[data-a=close]')
    g.click('#view [data-a=sch]'); g.fill('#f-r-silo-3', '100,000'); g.click('#sheet form>.go'); g.wait_for_timeout(80)
    if g.is_visible('#sheet'): g.click('#sheet form>.go'); g.wait_for_timeout(80)
    assert not g.evaluate("Object.values(D).find(x=>x.kind==='stage'&&!x.end).guess") and ' lb from ' not in g.inner_text('.run1')
    # the silos they're pulling from: tapped in order, one off and on again goes last, and the pounds follow the plan as it's typed
    g = go(pad()); g.click('nav [data-id=wells]'); g.click('#do [data-a=start]'); g.select_option('#f-stw', 'well-3'); t = lambda: {x[0]: x[1:] for x in pl()}
    assert set(t()) == {'A1', 'A2', 'B1', 'B2'}; T = lambda n: g.click(f'.pl button:has(b:text-is("{n}"))')
    for n in ('A1', 'A2', 'B1', 'B2'):
        if g.get_attribute(f'.pl button:has(b:text-is("{n}"))', 'aria-pressed') == 'true': T(n)
    has(g.inner_text('#pull'), 'No silo picked for 100 mesh.', 'No silo picked for 40/70.', 'Has 424,138 lb'); T('B1'); T('A2'); assert t()['B1'] == ['1st', '100 mesh', '233,150 lb'] and t()['A2'] == ['2nd', '40/70', '233,475 lb'] and not g.locator('#pull .warn').count(); g.wait_for_timeout(100); g.screenshot(path=OUT / '9-pull.png')
    T('B1'); T('A1'); has(g.inner_text('#pull'), '97,612 lb of 100 mesh short. Tap another silo too, or trucks have to cover it.'); T('B1'); assert t()['A1'][0] == '2nd' and t()['B1'] == ['3rd', '100 mesh', '97,612 lb'], t()
    g.locator('#sheet input[id^=f-p]').first.fill('100,000'); assert t()['A1'][-1] == '100,000 lb' and t()['B1'][-1] == '0 lb', t(); g.locator('#sheet input[id^=f-p]').first.fill('233,150'); assert g.evaluate("document.querySelector('#sheet').scrollWidth<=document.querySelector('#sheet').clientWidth")
    g.click('#sheet form>.go'); g.wait_for_timeout(100); st = g.evaluate("Object.values(D).find(x=>x.kind==='stage'&&!x.end)"); assert st['from'] == ['silo-2', 'silo-1', 'silo-3'] and [x['lb'] for x in st['sch']] == [233475, 135538, 97612], st
    has(g.inner_text('.run1'), 'Pulling 233,475 lb from A2, then 135,538 lb from A1, then 97,612 lb from B1'); g.click('#view [data-a=finish]'); g.click('#sheet >> text=Fill in from the silos you picked'); assert [g.input_value(f'#f-s-silo-{i}') for i in (1, 2, 3)] == ['135,538', '233,475', '97,612']; g.click('[data-a=close]')
    # an empty Solaris pad
    g = go({'sites/s': {'name': 'New', 'type': 'Solaris', 'truckLb': 50000, 'meshes': ['100 mesh'], 'created': 1}, P + 'silo-1': {'kind': 'silo', 'name': 'Silo 1', 'mesh': '', 'order': 1, 'baseLb': 0, 'baseAt': 1}}); g.click('#ask'); assert 'your silo or trucking apps' in g.inner_text('#log')
    for r in ('left', 'silo', 'next', 'enough', 'room', 'coming', 'eta', 'ticket', 'stages', 'last', 'other', 'none'): ask(g, 'x', {'about': r}); 
    g = go(pad(), 1100, 800); g.click('#ask'); g.screenshot(path=OUT / '7-wide.png'); g.keyboard.press('Escape'); assert not g.is_visible('#sheet'); g.click('.silos button'); assert g.evaluate("document.querySelector('#sheet').style.height") == ''
    assert not errs, errs
print('ask ok')
