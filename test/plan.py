"""The order plan and the shift handoff, on his numbers from the night of Dec 27: python3 test/plan.py"""
import pathlib
src = (pathlib.Path(__file__).parent / 'ask.py').read_text().split("    g = go(pad()); g.wait_for_selector('#ask')")[0]
exec(src + r'''
    MIN = 60000
    def night(**site):
        d = pad(coneLb=0, padDone=79, po={'lb': 48300, 'len': 140, 'gap': 60}, **site)
        for i, l in enumerate([124135, 41048, 427628, 247163], 1): d[P + f'silo-{i}'].update(baseLb=l, baseAt=now - 8 * MIN)
        for k in [k for k in d if k.split('/')[-1].startswith('l') or k.endswith(('/old', '/d1', '/st'))]: del d[k]
        for n, w in enumerate([3, 1, 2, 4], 1): d[P + f'well-{w}']['order'] = n
        d[P + 'r79'] = {'kind': 'stage', 'well': 'well-4', 'n': 79, 'start': now - 132 * MIN, 'end': now - 8 * MIN, 'plan': [{'mesh': '100 mesh', 'lb': 233150}, {'mesh': '40/70', 'lb': 233475}]}
        for i, (s, m, l) in enumerate([('silo-1', '100 mesh', 251230), ('silo-2', '40/70', 264712)]): d[P + f'g{i}'] = {'kind': 'draw', 'stage': 'r79', 'well': 'well-4', 'silo': s, 'mesh': m, 'lb': l, 'at': now - 9 * MIN}
        for i in range(7): d[P + f'w{i}'] = {'kind': 'load', 'silo': 'silo-1' if i < 4 else 'silo-4', 'mesh': '100 mesh' if i < 4 else '40/70', 'at': now - 30 * MIN, 'inAt': 0, 'lb': 48300, 'po': '', 'driver': ''}
        for i in range(5): d[P + f'in{i}'] = {'kind': 'load', 'silo': 'silo-3', 'mesh': '100 mesh', 'at': now - 100 * MIN, 'inAt': now - (20 + i) * MIN, 'lb': 48260, 'tno': str(i)}
        return d
    g = go(night()); T = lambda: g.inner_text('#sheet'); mp = lambda: g.evaluate("(()=>{const p=0;return null})()")
    has(g.inner_text('[data-plan]'), '9 trucks of 100 mesh', 'for 82 Blue'); g.locator('[data-plan]').scroll_into_view_if_needed(); g.screenshot(path=OUT / '1-row.png')
    g.click('[data-plan]'); t = T(); has(t, '9 trucks of 100 mesh', 'here for Blue, stage 82', '80 Black', '81 White', '82 Blue', '83 Red', '9 trucks short', '6 trucks short', '5 trucks of 100 mesh. Order by', '1 truck of 40/70. Order by', 'Enough'); print(t[:900]); g.screenshot(path=OUT / '2-plan.png')
    by = g.evaluate("(()=>{const t=document.querySelector('.big_ b').textContent;return t})()"); want = dt.datetime.fromtimestamp((now + (52 + 2 * 200 - 270) * MIN) / 1000); assert abs((dt.datetime.strptime(by.split(', ')[-1].replace('By ', ''), '%I:%M %p') - want.replace(year=1900, month=1, day=1, second=0, microsecond=0)).total_seconds()) % 86400 <= 120, (by, want)
    n = sum(int(x.split()[0]) for x in g.locator('.ranc').first.locator('.kv b').all_inner_texts()); assert n == 9, n
    g.click('[data-a=planSet]'); g.screenshot(path=OUT / '3-set.png'); g.fill('#f-drivers', '0'); g.click('#sheet form>.go'); has(g.inner_text('#toast'), 'how many drivers'); g.fill('#f-drivers', '9'); g.select_option('#f-trip', '60'); g.fill('#f-plb', '50,000'); g.click('#sheet form>.go'); g.wait_for_timeout(150); has(T(), 'Order plan'); by2 = g.inner_text('.big_ b'); assert by2 != by; assert g.evaluate("D['sites/s'].po.drivers") == 9
    # added trucks go on the way, with when they can unload, and the plan then has enough for Blue
    k = g.evaluate("Object.values(D).filter(x=>x.kind==='load'&&!x.inAt).length"); g.click('[data-a=planAdd]'); g.wait_for_timeout(100); a = g.evaluate("Object.values(D).filter(x=>x.kind==='load'&&!x.inAt)"); assert len(a) - k == int(g.inner_text('#toast span').split()[0]) >= 8 and any(x.get('hold') for x in a); has(g.inner_text('[data-plan]'), '83 Red'); g.click('nav [data-id=trucks]'); g.click('#view [data-a=filter][data-id=way]'); has(g.inner_text('#view'), 'Unload after'); g.click('#toast button'); g.wait_for_timeout(80); assert g.evaluate("Object.values(D).filter(x=>x.kind==='load'&&!x.inAt).length") == k
    # handoff
    g.click('nav [data-id=silos]'); g.evaluate("navigator.share=async o=>{window.sent=o};navigator.canShare=()=>true"); g.click('#rep'); g.select_option('#f-hk', '0') if g.input_value('#f-hk') != '0' else None
    t = T(); print(t); has(t, '79 Red', 'Sand it ran', '80 Black', '124,135 lb', '7\ncoming'); g.fill('#f-hnote', 'B1 is full. Send 100 mesh to A1 (not B1).'); g.screenshot(path=OUT / '4-hand.png')
    g.click('[data-a=handPdf]'); g.wait_for_timeout(100); raw = g.evaluate("sent.files[0].text()"); (OUT / 'h.pdf').write_text(raw, newline=''); assert raw.startswith('%PDF') and g.evaluate("D['sites/s'].hand.text").startswith('B1 is full')
    g.click('#sheet form>.go'); has(g.evaluate('sent.text'), 'Test Pad shift handoff', '79 Red', '515,942 lb', 'Next: 80 Black', 'Coming: 7', 'A1, 100 mesh: 124,135 lb, 2/8', 'Note: B1 is full'); print(g.evaluate('sent.text'))
    # a running stage counts first, what's left of it; no plan at all; a small phone; a pad that numbers wells on their own
    d = night(); d[P + 'run'] = {'kind': 'stage', 'well': 'well-3', 'n': 80, 'start': now - 5 * MIN, 'end': 0, 'plan': [{'mesh': '100 mesh', 'lb': 233150}, {'mesh': '40/70', 'lb': 233475}]}; g = go(d, 320, 640); has(g.inner_text('[data-plan]'), '9 trucks of 100 mesh', '82 Blue'); g.click('[data-plan]'); has(g.inner_text('#sheet'), '81 White', '84 Black'); assert g.evaluate("document.querySelector('#sheet').scrollWidth<=innerWidth"); g.click('[data-a=planSet]'); assert g.evaluate("document.querySelector('#sheet').scrollWidth<=innerWidth"); g.screenshot(path=OUT / '5-small.png')
    d = night(); [d[P + f'well-{i}'].update(plan=[]) for i in range(1, 5)]; g = go(d); assert not g.locator('[data-plan]').count()
    d = night(padTotal=0, byPad=False); [d[P + f'well-{i}'].update(now=i, total=10) for i in range(1, 5)]; g = go(d); g.click('[data-plan]'); has(g.inner_text('#sheet'), '3 Black', '1 White')
    assert not errs, errs; print('plan ok')
''')
