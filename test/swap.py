"""Swapping silos during a stage: the turns, reading the screen, what each silo gave, and ending from the last weights: python3 test/swap.py"""
import json, pathlib, re
src = (pathlib.Path(__file__).parent / 'ask.py').read_text().split("    g = go(pad()); g.wait_for_selector('#ask')")[0]
exec(src + r'''
    both = [{'mesh': '100 mesh', 'lb': 233150}, {'mesh': '40/70', 'lb': 233475}]
    def run(**st):
        d = pad(coneLb=0)
        for i, l in enumerate([375365, 305760, 287953, 194903], 1): d[P + f'silo-{i}'].update(baseLb=l, baseAt=now - 90 * 60000)
        for k in [k for k in d if k.split('/')[-1].startswith('l') or k.endswith(('/old', '/d1'))]: del d[k]
        d[P + 'run'] = {'kind': 'stage', 'well': 'well-4', 'n': 79, 'start': now - 80 * 60000, 'end': 0, 'plan': both, 'guess': True, 'from': ['silo-1', 'silo-2'], 'sch': [{'silo': 'silo-1', 'lb': 233150}, {'silo': 'silo-2', 'lb': 233475}], **st}; return d
    draws = lambda g: g.evaluate("Object.values(D).filter(x=>x.kind==='draw'&&x.stage==='run').map(d=>[d.silo,d.lb,d.turn])")
    base = lambda g: g.evaluate("[1,2,3,4].map(i=>D['sites/s/items/silo-'+i].baseLb)")
    screen = lambda g, *w: g.evaluate("w=>{sandDb.readScreen=async()=>({silos:['A1','A2','B1','B2'].map((n,i)=>({name:n,lb:w[i]})),orders:[]})}", list(w))
    IMG = {'name': 's.jpg', 'mimeType': 'image/jpeg', 'buffer': b'x'}
    def swap(g, to, *w):
        g.click('.turn [data-a=swap]'); g.click(f'#sheet [data-a=swapTo][data-id={to}]')
        if not w: g.click('[data-a=swapNo]'); g.wait_for_timeout(80); return
        screen(g, *w)
        with g.expect_file_chooser() as f: g.click('[data-a=swapPic]')
        f.value.set_files(IMG); g.wait_for_selector('#sw .swr')
    save = lambda g: (g.click('#sheet form>.go'), g.wait_for_timeout(100))
    # his stage 79, with its real weights
    g = go(run()); g.click('nav [data-id=wells]'); has(g.inner_text('.turn'), 'Pulling from', 'A1', '1 hr 20 min so far', 'A2\nnext'); g.screenshot(path=OUT / '1-card.png')
    g.click('.turn [data-a=swap]'); assert g.get_attribute('#sheet [aria-pressed=true]', 'data-id') == 'silo-2' and g.is_disabled('#sheet [data-a=swapTo][data-id=silo-1]'); g.screenshot(path=OUT / '2-pick.png', full_page=False); g.click('#sheet [data-a=close]')
    swap(g, 'silo-2', 289988, 305760, 287953, 194903); has(g.inner_text('#sheet'), 'Swapped to A2', 'That pull from A1', '85,377 lb', '85,377 of 233,150 lb', 'No change'); save(g)
    assert draws(g) == [['silo-1', 85377, 0]] and base(g) == [289988, 305760, 287953, 194903], draws(g)
    g.evaluate("k=>{D[k]={kind:'load',silo:'silo-3',mesh:'100 mesh',at:Date.now()-9e6,inAt:Date.now()+1,lb:48380,tno:'1'};fire()}", P + 'tr'); g.evaluate("D['sites/s/items/run'].on.forEach(x=>x.at-=3e6)")
    has(g.inner_text('.turn'), '85,377', 'A2\nnow', 'A1\nnext'); swap(g, 'silo-1', 289433, 202020, 335035, 194903)
    t = g.inner_text('#sheet'); has(t, 'That pull from A2', '103,740 lb', 'Ran 555 so far', '1 truck in', 'was 287,953'); g.screenshot(path=OUT / '3-read.png', full_page=False); save(g)
    assert draws(g)[1:] == [['silo-1', 555, 2], ['silo-2', 103740, 1]] and base(g)[2] == 335035, draws(g)
    # the same screen read in the middle of a turn counts what's gone, unless told not to
    screen(g, 209698, 202215, 335035, 194805); g.click('nav [data-id=silos]')
    def read():
        with g.expect_file_chooser() as f: g.click('[data-a=screen]')
        f.value.set_files(IMG); g.wait_for_selector('#sw .cks')
    read(); has(g.inner_text('#sw'), 'Red ran', 'A1 79,735 lb'); g.click('#sw input'); save(g); assert len(draws(g)) == 3 and base(g)[0] == 209698
    g.click('#toast button'); g.wait_for_timeout(80); assert base(g)[0] == 289433; read(); save(g); assert draws(g)[-1] == ['silo-1', 79735, 2], draws(g)
    # over the plan is said; a wrong number can be fixed before saving
    g.click('nav [data-id=wells]'); g.evaluate("D['sites/s/items/run'].on.forEach(x=>x.at-=2e6)"); swap(g, 'silo-2', 125060, 185055, 335035, 194805); has(g.inner_text('#sheet'), '164,928 lb', '250,305 of 233,150 lb', 'About 17,200 lb over', 'Ran 17,160 so far')
    g.click('#sw-fix'); g.fill('#f-v-silo-1', '125,000'); has(g.inner_text('#sw'), '164,988 lb'); g.fill('#f-v-silo-1', '125,060'); save(g); has(g.inner_text('.turn'), '85,377', '103,740', '164,928', 'A2\nnow'); g.locator('.turn').scroll_into_view_if_needed(); g.screenshot(path=OUT / '4-turns.png')
    # ending from the last screen
    screen(g, 124135, 41048, 335035, 194805); g.click('.duo [data-a=finish]')
    with g.expect_file_chooser() as f: g.click('[data-a=endPic]')
    f.value.set_files(IMG); g.wait_for_selector('#sw .swr'); has(g.inner_text('#sheet'), 'Last weights', 'That pull from A2', '161,167 lb'); save(g); g.wait_for_selector('#sheet >> text=End stage 79'); save(g); g.wait_for_selector('#f-post')
    s = {}; [s.__setitem__(d[0], s.get(d[0], 0) + d[1]) for d in draws(g)]; assert base(g)[:2] == [124135, 41048] and abs(s['silo-1'] - 251230) < 1000 and abs(s['silo-2'] - 264712) < 300, s
    # no picture: the swap is kept, the pull is counted when a weight comes in. A mistake in the first 3 minutes is replaced.
    g = go(run(on=[{'silo': 'silo-1', 'at': now - 40 * 60000}])); g.click('nav [data-id=wells]'); swap(g, 'silo-4'); swap(g, 'silo-2'); on = g.evaluate("D['sites/s/items/run'].on.map(x=>x.silo)"); assert on == ['silo-1', 'silo-2'], on; has(g.inner_text('.turn'), 'no weight')
    screen(g, 300000, 300000, 287953, 194903); g.click('nav [data-id=silos]'); read(); save(g); assert draws(g) == [['silo-1', 75365, 0], ['silo-2', 5760, 1]], draws(g)
    # a picture it can't read: type the weights, or save just the swap
    g.click('nav [data-id=wells]'); g.click('.turn [data-a=swap]'); g.click('#sheet [data-a=swapTo][data-id=silo-3]'); g.evaluate("sandDb.readScreen=async()=>({silos:[],orders:[]})")
    with g.expect_file_chooser() as f: g.click('[data-a=swapPic]')
    f.value.set_files(IMG); g.wait_for_selector('text=I don’t see silo weights'); 
    if g.is_hidden('#sc-lv'): g.wait_for_selector('#sw-fix'); g.click('#sw-fix')
    save(g); assert g.evaluate("D['sites/s/items/run'].on.at(-1).silo") == 'silo-3' and len(draws(g)) == 2
    # the first silo is known from the start of a stage; the apps row; small phones; and a Solaris pad
    d = run(); del d[P + 'run']; g = go(d, 320, 640); hr = lambda: g.evaluate("[...document.querySelectorAll('.apps a')].map(a=>a.getAttribute('href'))"); assert hr() == ['https://logistixiq.com/', 'slack://open'], hr()
    g.click('nav [data-id=wells]'); g.click('.setb [data-a=start]'); save(g); assert g.evaluate("Object.values(D).find(x=>x.kind==='stage'&&!x.end).on[0].silo"), 'no first silo'; assert g.evaluate('document.documentElement.scrollWidth<=innerWidth'); g.click('.turn [data-a=swap]'); assert g.evaluate("document.querySelector('#sheet').scrollWidth<=innerWidth"); g.screenshot(path=OUT / '5-small.png')
    d = {k: v for k, v in run().items()}; d['sites/s']['type'] = 'Solaris'
    for i in range(1, 7): d[P + f'silo-{i}'] = {'kind': 'silo', 'name': f'Silo {i}', 'mesh': '100 mesh' if i % 2 else '40/70', 'order': i, 'baseLb': 200000, 'baseAt': now - 5400000}
    g = go(d); has(g.inner_text('.apps'), 'Open Solaris Vision', 'Open Slack'); g.click('nav [data-id=wells]'); g.click('.turn [data-a=swap]'); assert g.locator('#sheet [data-a=swapTo]').count() == 6; has(g.inner_text('#sheet'), 'the silo screen'); g.screenshot(path=OUT / '6-solaris.png')
    # an iPhone: the App Store page, then his own shortcut once he turns it on
    c = b.new_context(viewport={'width': 390, 'height': 844}, user_agent='Mozilla/5.0 (iPhone; CPU iPhone OS 26_0 like Mac OS X)', device_scale_factor=3); g = c.new_page(); g.set_default_timeout(5000); g.add_init_script(M % json.dumps(run())); g.route('**/web.js', lambda r: r.abort()); g.goto(PAGE); g.add_style_tag(content=F); g.wait_for_selector('.apps a'); assert hr()[0] == 'itms-apps://apps.apple.com/app/id1624741794'
    g.locator('.apps').scroll_into_view_if_needed(); g.screenshot(path=OUT / '7-apps.png'); g.click('[data-a=apps]'); g.screenshot(path=OUT / '8-one-tap.png'); g.select_option('#f-one', '1'); save(g); assert hr()[0] == 'shortcuts://run-shortcut?name=LogistixIQ' and not g.locator('[data-a=apps]').count()
    assert not errs, errs; print('swap ok')
''')
