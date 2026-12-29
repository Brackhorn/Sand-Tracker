"""A stack of ticket photos at once, two tickets in a picture: python3 test/pics.py"""
import pathlib
src = (pathlib.Path(__file__).parent / 'ask.py').read_text().split("    g = go(pad()); g.wait_for_selector('#ask')")[0]
exec(src + r'''
    import io
    from PIL import Image, ImageDraw
    MIN = 60000; NO = 'ticket'
    def pic(*nums):
        im = Image.new('RGB', (900, 720), '#8d8f8e'); d = ImageDraw.Draw(im)
        for i, n in enumerate(nums): d.rectangle([40, 30 + i * 345, 860, 335 + i * 345], fill='#f4f4f2'); d.text((80, 80 + i * 345), f'BILL OF LADING   {n}', fill='#222', font_size=40); [d.line([80, 200 + i * 345 + k * 18, 820, 200 + i * 345 + k * 18], fill='#999', width=4) for k in range(6)]
        o = io.BytesIO(); im.save(o, 'JPEG'); return {'name': 'x.jpg', 'mimeType': 'image/jpeg', 'buffer': o.getvalue()}
    def T_(n, trk, lb, drv='Dana Fox'): return {'ticket': n, 'po': 'PO-100', 'truck': trk, 'driver': drv, 'mesh': '40/70', 'lb': lb}
    def go2(reads, n=3, **kw):
        d = pad(coneLb=0)
        for k in [k for k in d if k.split('/')[-1].startswith('l') or k.endswith('/old')]: del d[k]
        for i in range(4): d[P + f'in{i}'] = {'kind': 'load', 'silo': 'silo-4', 'mesh': '40/70', 'at': now - 90 * MIN, 'inAt': now - (50 - i * 9) * MIN, 'lb': 48300 + i * 160, 'tno': f'5000{i + 1}', 'po': 'PO-100', 'trk': str(41 + i), 'driver': 'Ray Hill'}
        d[P + 'bare'] = {'kind': 'load', 'silo': 'silo-2', 'mesh': '40/70', 'at': now - 60 * MIN, 'inAt': now - 5 * MIN, 'lb': 0, 'po': '', 'driver': ''}
        d[P + 'have'] = {'kind': 'load', 'silo': 'silo-3', 'mesh': '100 mesh', 'at': now - 300 * MIN, 'inAt': now - 200 * MIN, 'lb': 48000, 'tno': '40009', 'po': '', 'driver': '', 'pic': 'old-photo-1'}
        g = go(d, *kw.get('size', (390, 844))); g.evaluate("R=>{let i=0;window.kept=[];sandDb.savePhoto=async(id,b)=>{kept.push([id,b.size])};sandDb.readTickets=async()=>{await new Promise(r=>setTimeout(r,120));const r=R[i++];if(r.fail)throw r.fail;return r}}", reads); g.evaluate("render()") if g.evaluate("typeof render") == 'function' else None
        g.click('nav [data-id=silos]'); g.click('nav [data-id=trucks]'); return g
    S = lambda g: g.inner_text('#sheet'); LD = lambda g: {k[len(P):]: v for k, v in g.evaluate('D').items() if v.get('kind') == 'load'}
    # four tickets over two pictures, each to its own truck; a fifth nobody knows, one twice, and one that has its photo
    g = go2([{'tickets': [T_('50001', '41', 48300), T_('50003', '43', 48620)]}, {'tickets': [T_('50002', '42', 48460), T_('5O0O4', '44', 48780)]}, {'tickets': [T_('60001', '77', 51560), T_('50001', '41', 48300), T_('40009', '9', 48000)]}])
    g.screenshot(path=OUT / 'p1-page.png'); g.set_input_files('#pics', [pic('50001', '50003'), pic('50002', '50004'), pic('60001', '50001')]); has(S(g), 'Reading picture 1 of 3'); assert g.is_disabled('#sheet form>.go')
    g.wait_for_selector('#px-say:has-text("Found 7 tickets")'); t = S(g); has(t, 'Goes with B2, 40/70, unloaded', 'Pick the truck for the one that didn’t match', 'Same ticket as another one', 'already has its photo', 'Save 4 photos'); g.wait_for_timeout(200); g.screenshot(path=OUT / 'p2-found.png')
    assert g.locator('#px select').count() == 1 and 'A2, 40/70, no ticket' in g.inner_text('#px select') and '40009' not in g.inner_text('#px select'); g.locator('#px select').scroll_into_view_if_needed(); g.select_option('#px select', 'bare'); has(S(g), 'Save 5 photos', 'Check them, then save'); g.wait_for_timeout(100); g.screenshot(path=OUT / 'p3-picked.png')
    g.click('#sheet form>.go'); has(g.inner_text('#toast'), '5 ticket photos saved'); l = LD(g); assert all(l[f'in{i}']['pic'] for i in range(4)) and len({l[k].get('pic') for k in l}) == 6 and l['have']['pic'] == 'old-photo-1'; assert len(g.evaluate('kept')) == 5 and {k[0] for k in g.evaluate('kept')} == {l[k]['pic'] for k in ('in0', 'in1', 'in2', 'in3', 'bare')}
    assert (l['bare']['tno'], l['bare']['lb'], l['bare']['trk']) == ('60001', 51560, '77') and l['in3']['tno'] == '50004' and l['in0']['driver'] == 'Ray Hill', l['bare']; g.click('#toast button'); assert not LD(g)['in0'].get('pic')
    # a picture it can't read can still go on a truck; no ticket at all; nothing picked doesn't save; closing stops it
    g = go2([{'fail': {'status': 503, 'message': 'Couldn’t read this one. Pick its truck.'}}, {'tickets': []}]); g.set_input_files('#pics', [pic('1'), pic()]); g.wait_for_selector('#px-say:has-text("Found 1 ticket")'); has(S(g), 'Couldn’t read this picture', 'Pick its truck'); assert g.is_disabled('#sheet form>.go'); g.select_option('#px select', 'in1'); g.click('#sheet form>.go'); assert LD(g)['in1']['pic'] and LD(g)['in1']['lb'] == 48460
    g = go2([{'tickets': []}]); g.set_input_files('#pics', [pic()]); g.wait_for_selector('text=There’s no sand ticket in that picture')
    g = go2([{'tickets': [T_('50001', '41', 48300)]}] * 3); g.set_input_files('#pics', [pic('a')] * 3); g.click('#sheet [data-a=close]'); g.wait_for_timeout(500); assert not g.evaluate("document.querySelector('#sheet').open")
    # a small phone, and someone who can only look
    g = go2([{'tickets': [T_('50001', '41', 48300), T_('9', '', 0)]}], size=(320, 640)); g.set_input_files('#pics', [pic('50001', '9')]); g.wait_for_selector('#px-say:has-text("Found 2")'); assert g.evaluate("(()=>{const e=document.querySelector('#sheet');return e.scrollWidth<=e.clientWidth})()"); g.screenshot(path=OUT / 'p4-small.png')
    d = pad(shared={'by': 'x', 'role': 'operator'}); g = go(d); g.evaluate("sandDb.readTickets=async()=>({tickets:[]})"); g.click('nav [data-id=trucks]'); assert not g.locator('[data-a=pics]').count()
    assert not errs, errs; print('pics ok')
''')
