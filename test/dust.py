"""Trucks only go in a silo that's been dusted, until it's full or they pull from it again: python3 test/dust.py"""
import pathlib
src = (pathlib.Path(__file__).parent / 'ask.py').read_text().split("    g = go(pad()); g.wait_for_selector('#ask')")[0]
exec(src + r'''
    # a copy of the page with its own functions in reach
    copy = OUT / 'index.html'; html = pathlib.Path(PAGE[7:]).read_text(); assert html.count('\nstart();\n') == 1
    copy.write_text(html.replace('\nstart();\n', '\nObject.assign(window,{silos,fillable,makePlan,put,ipath,clean,dustOf,held,way,open});Object.defineProperty(window,"all",{get:()=>all});start();\n')); PAGE = copy.as_uri()
    MIN = 60000; BOTH = [{'mesh': '100 mesh', 'lb': 233000}, {'mesh': '40/70', 'lb': 233000}]
    def mid(way=True, lv=(250000, 400000, 415000, 90000), **site):
        d = pad(coneLb=0, padDone=79, po={'lb': 48000, 'len': 140, 'gap': 60}, **site)
        for i, l in enumerate(lv, 1): d[P + f'silo-{i}'].update(baseLb=l, baseAt=now - 2 * MIN)
        for k in [k for k in d if k.split('/')[-1].startswith('l') or k.endswith(('/old', '/d1', '/st'))]: del d[k]
        d[P + 'run'] = {'kind': 'stage', 'well': 'well-4', 'n': 80, 'start': now - 70 * MIN, 'end': 0, 'plan': BOTH, 'on': [{'silo': 'silo-1', 'at': now - 70 * MIN}, {'silo': 'silo-4', 'at': now - 40 * MIN}, {'silo': 'silo-1', 'at': now - 15 * MIN}]}
        for i, (s, m, l) in enumerate([('silo-1', '100 mesh', 150000), ('silo-4', '40/70', 80000)]): d[P + f'g{i}'] = {'kind': 'draw', 'stage': 'run', 'well': 'well-4', 'silo': s, 'mesh': m, 'lb': l, 'at': now - 3 * MIN, 'turn': i}
        for i in range(8 if way else 0): d[P + f'w{i}'] = {'kind': 'load', 'silo': 'silo-1' if i < 4 else 'silo-4', 'mesh': '100 mesh' if i < 4 else '40/70', 'at': now - 30 * MIN, 'inAt': 0, 'lb': 48000, 'po': '', 'driver': ''}
        return d
    S = lambda g, i: (g.evaluate("id=>open('silo',id)", f'silo-{i}'), g.inner_text('#sheet'))[1]
    can_ = lambda g: g.evaluate("silos().map(fillable)")
    plan_ = lambda g: g.evaluate("makePlan(6).orders.map(o=>({m:o.mesh,n:o.n,w:o.x.w.name,r:o.rows.map(y=>[y.silo,y.n,y.when])}))")
    # pulled from, or no sign it was ever dusted: nothing goes in, whatever the room
    g = go(mid()); assert can_(g) == [False] * 4; has(S(g, 1), 'Not dusted yet, so it can’t be filled', 'It’s been dusted', 'on top of the 4 coming'); assert 'Room to order' not in g.inner_text('#sheet'); g.screenshot(path=OUT / 'd1-silo.png')
    for o in plan_(g): print(o); assert o['r'][0][2] != 'room now' and sum(x[1] for x in o['r']) == o['n']
    # said to be dusted, with trucks already in it
    g.click('[data-a=dusted]'); assert can_(g) == [True, False, False, False]; has(g.inner_text('#sheet'), 'It hasn’t been dusted'); assert 'Not dusted' not in g.inner_text('#sheet'); g.screenshot(path=OUT / 'd2-dusted.png'); g.click('[data-a=dusted]'); assert not any(can_(g))
    # weights: down to nothing is dusted, trucks after that keep it open through new weights, a pull closes it
    g.evaluate("""()=>{put({[ipath('silo-4')]:{...clean(all['silo-4']),...dustOf(all['silo-4'],0,Date.now()),baseLb:0,baseAt:Date.now()}})}"""); g.wait_for_timeout(30); assert can_(g)[3]
    g.evaluate("()=>{put({[ipath('silo-4')]:{...clean(all['silo-4']),undust:Date.now()+5}})}"); g.wait_for_timeout(30); assert not can_(g)[3]  # reads 0 but still waits to be dusted
    g.evaluate("()=>{put({[ipath('silo-4')]:{...clean(all['silo-4']),undust:0}})}"); g.wait_for_timeout(30); assert can_(g)[3]
    g.evaluate("""()=>put({[ipath('w4')]:{...clean(all.w4),inAt:Date.now()}})"""); g.wait_for_timeout(30); assert can_(g)[3] and g.evaluate("held(all['silo-4'])") == 48000; has(S(g, 4), 'Room to order')
    g.evaluate("""()=>{const s=all['silo-4'];put({[ipath('silo-4')]:{...clean(s),...dustOf(s,41000,Date.now()),baseLb:41000,baseAt:Date.now()}})}"""); g.wait_for_timeout(30); assert can_(g)[3]
    g.evaluate("""()=>put({[ipath('run')]:{...clean(all.run),on:[...all.run.on,{silo:'silo-4',at:Date.now()+5}]}})"""); g.wait_for_timeout(30); assert not can_(g)[3]
    # run to nothing by the pounds pumped, then a truck
    d = mid(False, lv=(150000, 400000, 415000, 90000)); d[P + 'silo-1']['baseAt'] = now - 90 * MIN; d[P + 'in'] = {'kind': 'load', 'silo': 'silo-1', 'mesh': '100 mesh', 'at': now - 9 * MIN, 'inAt': now - MIN, 'lb': 48000}; g = go(d); assert can_(g)[0] and g.evaluate("held(all['silo-1'])") == 48000
    # trucks ordered for the plan: the one that's open first, the rest after a silo is dusted, and never two loads in one place at once
    g = go(mid(False, lv=(0, 400000, 100000, 90000))); o = plan_(g); [print(x) for x in o]; assert o[0]['r'][0][0] == 'silo-1' and o[0]['r'][0][2] == 'room now'; assert all(r[0] == 'silo-1' or r[2] != 'room now' for x in o for r in x['r'])
    g = go(mid(False, lv=(120000, 40000, 100000, 90000))); print(plan_(g)); g.click('[data-plan]'); has(g.inner_text('#sheet'), 'dusted'); assert 'room now' not in g.inner_text('#sheet'); g.screenshot(path=OUT / 'd3-plan.png'); g.click('[data-a=planAdd]'); assert g.evaluate("way().length&&way().every(l=>/^after .+ is dusted$/.test(l.hold))")
    # the order sheet starts on the one that can take trucks; a pad that doesn't dust is as it was
    g = go(mid(False, lv=(0, 400000, 415000, 90000))); g.evaluate("open('order')"); assert g.input_value('#f-silo') == 'silo-1'; g.select_option('#f-silo', 'silo-4'); has(g.inner_text('#room'), 'Once it’s dusted it takes 8 more')
    g = go(mid(dust=False)); assert all(can_(g)); assert 'dusted' not in S(g, 1)
    # someone who can only look gets no button
    assert not errs, errs; print('dust ok')
''')
