"""Runs the whole site (Worker, database, sign-in) on this computer and tries it in a browser: python3 test/web.py"""
import glob, json, os, pathlib, re, shutil, subprocess, tempfile, time, urllib.request, urllib.error
from playwright.sync_api import sync_playwright
COM = "(()=>{const b=document.querySelectorAll('#view .silos button');return b.length?[...b].reduce((a,e)=>a+ +e.getAttribute('aria-label').match(/([0-9]+) coming/)[1],0):+(document.querySelector('#title').textContent.match(/^[0-9]+/)||[0])[0]})()"  # trucks on the way, off the silo drawing or the Tickets title
ROOT = pathlib.Path(__file__).resolve().parents[1]; U = 'http://localhost:8799'; PW = 'only-for-this-test-123'; K = 'ab' * 32
tmp = tempfile.mkdtemp()
cfg = json.loads(re.sub(r'^\s*//.*$', '', (ROOT / 'wrangler.jsonc').read_text(), flags=re.M)); cfg.pop('ai'); cfg.pop('routes'); cfg.pop('triggers'); cfg['main'] = 'test-worker.js'; cfg['services'] = []
(ROOT / 'test-worker.js').write_text('''import app from './src/worker.js';
const AI = { async run(m, q) { if (typeof q.messages[0].content === 'string') { globalThis.lastAsk = q.messages[0].content; if (globalThis.down) throw new Error('down'); if (/weird/.test(q.messages[0].content)) return { response: 'no idea' }; return { response: '```json\\n{"how":"finish","about":"","answer":"<b>x</b>"}\\n```' }; } const u = q.messages[0].content[1].image_url.url; if (!u.startsWith('data:image/jpeg;base64,')) throw 1; if (globalThis.down) throw new Error('down');
  if (globalThis.sign) { const k = globalThis.sign, u = q.messages[0].content[1].image_url.url, seen = globalThis.seen ||= []; if (!seen.includes(u)) seen.push(u); if (!q.messages[0].content[0].text.includes('lit red display') || /[0-9]{2}/.test(q.messages[0].content[0].text)) throw 1; const S = seen.indexOf(u) ? k === 3 ? [['A1', 171], ['A2', 155]] : [['B1', 38], ['B2', 199]] : [['A1', m.includes('gemma') ? 177 : k === 2 ? 171 : 1227], ['A2', 155]]; return { response: JSON.stringify({ silos: S.map(([name, weight]) => ({ name, weight, unit: 'T' })), orders: [] }) }; }
  if (q.messages[0].content[0].text.includes('one or more frac sand')) return { response: '```json\\n{"tickets":[{"ticket":"50001","truck":"41","driver":null,"mesh":"40/70","gross":"79,340","tare":"29,440","net":"49,900","net_unit":"lb"},{"ticket":"50002","truck":"42","gross":79950,"tare":32020,"net":47980},{"ticket":null,"net":null}]}\\n```' };
  if (q.messages[0].content[0].text.includes('frac sand app')) return globalThis.orders ? { response: ORDERS } : { response: '{"is_silo_screen":true,"silos":[{"name":"SILO A1","weight":"212,440","unit":"lb","sand":"100 mesh"},{"name":"a2","weight":98.5,"unit":"ton"},{"name":"B1","weight":0,"unit":"lb"},{"name":"B2","weight":null},{"name":"<i>Spare</i>","weight":5000,"unit":"lb"}]}' };
  return { response: '```json\\n{"is_ticket":true,"ticket":"00718264","po":"PO-44719-B","truck":"T-318","driver":"Miguel Ortega","mesh":"100 MESH","net":"24.22","net_unit":"ton"}\\n```' }; } };
const ORDERS = JSON.stringify({ silos: [], orders: [{ order: 5001, truck: 'T-1', driver: 'Ann <b>Lee</b>', silo: 'Silo A1', weight: 24.5, unit: 'ton', status: 'En route' }, { order: '5002', silo: 'A1', status: 'Loading' }, { silo: 'A1', status: 'Loading' },
  { order: '5003', sand: '100 MESH', status: 'Dispatched' }, { order: '#5001', truck: 'T-1', silo: 'A1' }, { order: '5004', silo: 'Z9', status: 'Undelivered' }, { order: '5005', silo: 'A1', status: 'Delivered' }, { order: '5006', silo: 'B2', weight: '49,000', unit: 'lb', po: null }] });
export default { async fetch(r, e) { if (r.url.includes('/api/test-admin')) { await e.DB.prepare('INSERT INTO admins SELECT id FROM accounts WHERE name = ?').bind(new URL(r.url).searchParams.get('n')).run(); return new Response('ok'); } if (r.url.includes('/api/test-age')) { await e.DB.prepare('UPDATE docs SET at = at - 3600000 WHERE path = ?').bind(new URL(r.url).searchParams.get('p')).run(); return new Response('ok'); } if (r.url.includes('/api/test-cron')) { await app.scheduled({}, e); return new Response('ok'); } if (r.url.includes('/api/test-noname')) { await e.DB.prepare('DELETE FROM profiles WHERE account = (SELECT id FROM accounts WHERE name = ?)').bind(new URL(r.url).searchParams.get('n')).run(); return new Response('ok'); } if (r.url.endsWith('/api/test-sign')) { globalThis.sign = ((globalThis.sign || 0) + 1) % 4; globalThis.seen = []; return new Response('ok'); } if (r.url.endsWith('/api/test-orders')) { globalThis.orders = !globalThis.orders; return new Response('ok'); } if (r.url.endsWith('/api/test-down')) { globalThis.down = !globalThis.down; return new Response('ok'); } return app.fetch(r, { ...e, AI }); } };''')
(ROOT / 'test-wrangler.json').write_text(json.dumps(cfg))
srv = subprocess.Popen(['npx', 'wrangler', 'dev', '--config', 'test-wrangler.json', '--local', '--port', '8799', '--persist-to', tmp], cwd=ROOT,
                       stdout=open(tmp + '/log', 'w'), stderr=subprocess.STDOUT, start_new_session=True, env={**os.environ, 'WRANGLER_SEND_METRICS': 'false', 'CI': '1'})
def req(m, p, body=None, **h):
    try: r = urllib.request.urlopen(urllib.request.Request(U + p, method=m, data=body, headers=h)); return r.status, r.read().decode(), r.headers
    except urllib.error.HTTPError as e: return e.code, e.read().decode(), e.headers
try:
    for _ in range(60):
        try: req('GET', '/'); break
        except Exception: time.sleep(1)
    J = {'x-sand': 'new', 'content-type': 'application/json'}
    assert req('GET', '/api/docs?c=sites')[0] == 401
    assert req('PUT', '/api/docs?p=sites/a', b'{}', **J)[0] == 401
    assert req('POST', '/api/sign-in', b'{}')[0] == 403, 'needs the header'
    s, _, h = req('GET', '/'); assert s == 200 and "frame-ancestors 'none'" in h['content-security-policy'] and 'noindex' in h['x-robots-tag']
    with sync_playwright() as p:
        ex = glob.glob('/opt/pw-browsers/chromium-*/chrome-linux*/chrome'); b = p.chromium.launch(executable_path=ex[0] if ex else None)
        errs = []
        def phone(dark=False):
            c = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=3, color_scheme='dark' if dark else 'light'); g = c.new_page()
            g.on('pageerror', lambda e: errs.append(str(e))); g.on('console', lambda m: errs.append(m.text) if 'Content Security' in m.text else None)
            c.add_init_script("try{localStorage.getItem('swt-days')??localStorage.setItem('swt-days','1')}catch{}"); g.set_default_timeout(8000); g.goto(U); return c, g # days off is put away for now, but still tested
        def until(g, js, timeout=8000):
            end = time.time() + timeout / 1000
            while not g.evaluate(js):
                assert time.time() < end, js
                g.wait_for_timeout(100)
        def login(g, pw=PW, name='Driver.One'):
            if g.locator('#signin h1:has-text("Create")').count(): g.click('[data-to=in]')
            g.fill('#a-name', name); g.fill('#a-pw', pw); g.click('#signin .go')
        def create(g, name, pw=PW):
            g.wait_for_selector('#signin h1:has-text("Create")')
            if g.locator('#a-real').count() and not g.input_value('#a-real'): g.fill('#a-real', 'Pat Long')
            g.fill('#a-name', name); g.fill('#a-new', pw); g.click('#signin .go')
        def saved(g):
            g.wait_for_selector('#a-codeis'); c = g.inner_text('#a-codeis'); assert re.fullmatch(r'([A-Z0-9]{5}-){3}[A-Z0-9]{5}', c), c; return c
        c, g = phone(); g.wait_for_selector('#signin'); g.screenshot(path=tmp + '/create.png'); create(g, 'Driver.One', 'short'); g.wait_for_selector('text=at least 10')
        create(g, 'Driver.One'); code = saved(g); g.screenshot(path=tmp + '/code.png'); g.click('#signin .go')
        g.wait_for_selector('#view form'); g.screenshot(path=tmp + '/new.png')
        copy = {'sandTracker': 1, 'id': 'moved1', 'site': {'name': 'Moved Pad', 'type': 'Sandmax', 'truckLb': 50000, 'meshes': ['100 mesh', '40/70'], 'created': 5}, 'items': {
            **{f'silo-{i+1}': {'kind': 'silo', 'name': n, 'order': i + 1, 'mesh': '100 mesh', 'baseLb': 90000 * (i + 1), 'baseAt': 5} for i, n in enumerate(['A1', 'A2', 'B1', 'B2'])},
            'well-1': {'kind': 'well', 'name': 'Well <b>1</b>', 'order': 1, 'total': 0, 'now': None, 'plan': []},
            **{f'l{i}': {'kind': 'load', 'silo': 'silo-1', 'mesh': '100 mesh', 'at': 6, 'inAt': 0, 'po': '', 'lb': 0, 'driver': ''} for i in range(3)}}}
        g.click('[data-a=bring]'); g.fill('#f-text', '{"sandTracker":1'); g.click('#sheet .go'); g.wait_for_selector('text=whole copy')
        g.fill('#f-text', json.dumps(copy)); g.click('#sheet .go'); g.wait_for_selector('.silos button'); until(g, "localStorage['swt-outbox']==='{}'")
        assert sorted(b.split(',')[0] for b in g.eval_on_selector_all('.silos button', 'e=>e.map(x=>x.getAttribute("aria-label"))')) == ['A1', 'A2', 'B1', 'B2'] and 'Moved Pad' in g.inner_text('#title'); g.wait_for_timeout(300); g.screenshot(path=tmp + '/silos.png')
        # a second device sees it, and sees changes
        c2, g2 = phone(True); g2.wait_for_selector('#signin'); login(g2, 'wrong password'); g2.wait_for_selector('text=isn’t right'); g2.screenshot(path=tmp + '/signin.png'); login(g2, name=' driver.one '); g2.wait_for_selector('.silos button'); assert g2.evaluate(COM) == 3
        g.click('nav [data-id=trucks]'); g.click('#view [data-a=order]'); g.click('[data-a=plus]'); g.click('#sheet form>.go'); until(g, "localStorage['swt-outbox']==='{}'")
        g2.evaluate("dispatchEvent(new Event('online'))"); until(g2, COM + '===5'); g2.screenshot(path=tmp + '/dark.png')
        g.click('#toast button'); until(g, "localStorage['swt-outbox']==='{}'"); g2.evaluate("dispatchEvent(new Event('online'))"); until(g2, COM + '===3')
        # names are text, never markup
        g.click('nav [data-id=wells]'); assert g.locator('.name:has-text("Well <b>1</b>")').count() == 1
        # copy out equals what came in
        g.click('nav [data-id=site]'); g.click('[data-a=backup]'); g.click('[data-a=copySite]'); out = json.loads(g.input_value('#f-out')); assert out == copy, out; g.click('[data-a=close]')
        # no signal: opens with the last numbers, keeps a new order, saves it later
        g.evaluate('navigator.serviceWorker.ready.then(()=>1)'); g.reload(); g.wait_for_selector('.silos button'); g.wait_for_timeout(500)
        c.set_offline(True); g.reload(); g.wait_for_selector('.silos button'); assert g.locator('#signin').count() == 0
        g.click('nav [data-id=trucks]'); g.click('#view [data-a=order]'); g.click('#sheet form>.go'); g.wait_for_selector('text=Not saved yet'); assert g.evaluate(COM) == 4
        g.reload(); g.wait_for_selector('.silos button'); assert g.evaluate(COM) == 4
        c.set_offline(False); g.evaluate("dispatchEvent(new Event('online'))"); until(g, "localStorage['swt-outbox']==='{}'", timeout=40000)
        g2.evaluate("dispatchEvent(new Event('online'))"); until(g2, COM + '===4')
        ck = next(k for k in c.cookies() if 'sand' in k['name']); assert ck['httpOnly'] and ck['secure'] and ck['sameSite'] == 'Strict'
        H = {**J, 'x-sand': g.evaluate("JSON.parse(localStorage['swt-user']).account"), 'cookie': f"{ck['name']}={ck['value']}"}
        assert req('GET', '/api/docs?c=sites', **H)[0] == 200
        for bad in ['sessions/x', 'sites/a/other/b', 'sites', 'sites/a/items/../x']: assert req('PUT', '/api/docs?p=' + bad, b'{}', **H)[0] == 400, bad
        assert req('PUT', '/api/docs?p=sites/a', b'[1]', **H)[0] == 400
        # a ticket photo: read, matched to the first truck on the way, checked, saved, found again
        T = ROOT / 'test/tickets/ticket-a.jpg'; g.click('nav [data-id=silos]'); assert g.evaluate(COM) == 4
        def shoot(sel='#do [data-a=cam]'):
            with g.expect_file_chooser() as fc: g.click(sel)
            fc.value.set_files(T)
        shoot(); g.wait_for_selector('text=Check these before'); assert (g.input_value('#f-lb'), g.input_value('#f-tno'), g.input_value('#f-po'), g.input_value('#f-trk'), g.input_value('#f-driver')) == ('48,440', '00718264', 'PO-44719-B', 'T-318', 'Miguel Ortega')
        assert 'Matches 100 mesh. Fills in' in g.inner_text('#tk-note') and g.inner_text('#tk-into') == 'Going into A1'; g.wait_for_timeout(200); g.screenshot(path=tmp + '/ticket.png'); g.click('#sheet form>.go'); until(g, "localStorage['swt-outbox']==='{}'"); assert g.evaluate(COM) == 3
        until(g, "sandDb.waiting().then(n=>n===0)"); g.click('nav [data-id=trucks]'); g.click('#look'); g.fill('#q', '718264'); assert g.locator('#view .list li').count() == 1; g.screenshot(path=tmp + '/trucks.png')
        g.click('#view .open'); g.click('[data-a=photo]'); until(g, "document.querySelector('#ph')?.naturalWidth>0"); g.screenshot(path=tmp + '/photo.png'); pid = g.evaluate("document.querySelector('#ph').src").split('id=')[1].split('&')[0]; g.click('[data-a=close]'); g.fill('#q', '')
        # the same ticket twice is questioned; no signal and no reader both still keep the photo
        g.click('nav [data-id=silos]'); shoot(); g.wait_for_selector('text=Check these before'); g.click('#sheet form>.go'); g.wait_for_selector('text=is already saved'); g.click('[data-a=close]')
        req('GET', '/api/test-down'); shoot(); g.wait_for_selector('text=read this one'); g.click('[data-a=close]'); req('GET', '/api/test-down')
        c.set_offline(True); shoot(); g.wait_for_selector('text=No signal to read it'); g.fill('#f-tno', 'OFFLINE-1'); g.fill('#f-lb', '47,000'); g.click('#sheet form>.go'); g.wait_for_timeout(300); assert g.evaluate('sandDb.waiting()') == 1
        c.set_offline(False); g.evaluate("dispatchEvent(new Event('online'))"); until(g, "localStorage['swt-outbox']==='{}'", 40000); until(g, "sandDb.waiting().then(n=>n===0)", 30000)
        # two tickets in one picture; a weight that isn't gross minus tare is dropped, and so is a ticket with nothing on it
        r = req('POST', '/api/read?of=tickets', b'\xff\xd8\xff' + b'0' * 200, **{**H, 'content-type': 'image/jpeg'}); t = json.loads(r[1])['tickets']; assert r[0] == 200 and [(x['ticket'], x['truck'], x['lb'], x['driver']) for x in t] == [('50001', '41', 49900, ''), ('50002', '42', 0, '')], r
        assert req('POST', '/api/read?of=tickets', b'\xff\xd8\xff' + b'0' * 200, **J)[0] == 401
        assert req('GET', '/api/photo?id=' + pid)[0] == 401 and req('PUT', '/api/photo?id=abcdefgh1', b'not a jpeg' * 30, **{**H, 'content-type': 'image/jpeg'})[0] == 400
        # another person: their own empty app, can't take the name, can't see or touch the first one's data
        c3, g3 = phone(); create(g3, 'DRIVER.ONE'); g3.wait_for_selector('text=is taken'); create(g3, 'driver.two'); saved(g3); g3.click('#signin .go'); g3.wait_for_selector('#view form'); assert 'Moved' not in g3.content()
        k3 = next(k for k in c3.cookies() if 'sand' in k['name']); id3 = g3.evaluate("JSON.parse(localStorage['swt-user']).account"); H3 = {**J, 'x-sand': id3, 'cookie': f"{k3['name']}={k3['value']}"}
        for col in ['sites', 'sites/moved1/items']: assert json.loads(req('GET', '/api/docs?c=' + col, **H3)[1])['docs'] == []
        assert req('PUT', '/api/docs?p=sites/moved1', b'{"name":"theirs"}', **H3)[0] == 200 and json.loads(req('GET', '/api/docs?c=sites', **H)[1])['docs'][0]['data']['name'] == 'Moved Pad'
        assert req('GET', '/api/photo?id=' + pid, **H3)[0] == 404
        assert req('GET', '/api/docs?c=sites', **{**H3, 'x-sand': H['x-sand']})[0] == 401, 'one account’s page with another’s sign-in'
        # silo weights off a screenshot: filled in by name, checked, then saved; a silo it couldn't read is left alone
        g.click('nav [data-id=silos]')
        with g.expect_file_chooser() as fc: g.click('#do [data-a=screen]')
        fc.value.set_files(sorted((ROOT / 'test/screens').glob('*.jpg'))[0]); g.wait_for_selector('text=Read 3 of your 4 silos. Check'); vals = [g.input_value(f'#f-v-silo-{i}') for i in (1, 2, 3, 4)]; assert vals == ['212,440', '197,000', '0', ''], vals
        assert '<i>Spare</i>, 5,000 lb' in g.inner_text('#sc-more') and 'B2, weight not readable' in g.inner_text('#sc-more'); g.wait_for_timeout(200); g.screenshot(path=tmp + '/screen.png')
        g.fill('#f-v-silo-3', '440,000'); g.click('#sheet form>.go'); g.wait_for_selector('text=B1 would be over the 215 tons max'); g.fill('#f-v-silo-3', '0'); was = g.evaluate("JSON.parse(localStorage['swt-saved:sites/moved1/items']).docs['silo-4'].baseLb"); g.click('#sheet form>.go'); g.wait_for_selector('text=3 silos updated'); until(g, "localStorage['swt-outbox']==='{}'")
        now_ = g.evaluate("JSON.parse(localStorage['swt-saved:sites/moved1/items']).docs"); assert [now_[f'silo-{i}']['baseLb'] for i in (1, 2, 3, 4)] == [212440, 197000, 0, was] and now_['silo-3']['cone'] is True; g.click('#toast button'); until(g, "localStorage['swt-outbox']==='{}'"); assert g.evaluate("JSON.parse(localStorage['swt-saved:sites/moved1/items']).docs['silo-1'].baseLb") == 90000
        # a photo of the lit sign is cut down to the sign before it's read; pictures that disagree fill nothing in
        signs = lambda *n: [ROOT / f'test/screens/sign-{x}.jpg' for x in n]; req('GET', '/api/test-sign')
        with g.expect_file_chooser() as fc: g.click('#do [data-a=screen]')
        fc.value.set_files(signs('a', 'b')); g.wait_for_selector('text=Read 4 of your 4 silos'); assert [g.input_value(f'#f-v-silo-{i}') for i in (1, 2, 3, 4)] == ['354,000', '310,000', '76,000', '398,000']
        assert g.evaluate("(()=>{const i=document.querySelector('#sc-pic');return i.naturalWidth>i.naturalHeight})()"), 'the sign, not the whole photo'; g.wait_for_timeout(150); g.screenshot(path=tmp + '/sign.png'); g.click('[data-a=close]')
        def pick(*n):
            req('GET', '/api/test-sign')
            with g.expect_file_chooser() as fc: g.click('#do [data-a=screen]')
            fc.value.set_files(signs(*n))
        assert g.evaluate("async b=>(await sandDb.findSign(new Blob([Uint8Array.from(atob(b),c=>c.charCodeAt(0))],{type:'image/jpeg'})))===null", __import__('base64').b64encode((ROOT / 'test/screens/screen-f.jpg').read_bytes()).decode()), 'a red block on a computer screen is not the sign'
        pick('a'); g.wait_for_selector('text=Read 1 of your 4 silos'); assert g.input_value('#f-v-silo-1') == '' and g.input_value('#f-v-silo-2') == '310,000' and 'A1, weight not readable' in g.inner_text('#sc-more'); g.click('[data-a=close]') # the two readers saw different numbers
        pick('a', 'b'); g.wait_for_selector('text=don’t agree on A1'); assert g.input_value('#f-v-silo-1') == '' and g.input_value('#f-v-silo-2') == '310,000'; g.click('[data-a=close]'); req('GET', '/api/test-sign')
        # truck orders off a screenshot: filled into the ones ordered without details, added when new, never counted twice
        load_ = lambda: {d['id']: d['data'] for d in json.loads(req('GET', '/api/docs?c=sites/moved1/items', **H)[1])['docs'] if d['data'] and d['data']['kind'] == 'load'}; H = {**J, 'x-sand': g.evaluate("JSON.parse(localStorage['swt-user']).account"), 'cookie': next(f"{k['name']}={k['value']}" for k in c.cookies() if 'sand' in k['name'])}
        was = load_(); req('GET', '/api/test-orders'); blank = [k for k, v in was.items() if not v['inAt'] and not v.get('tno') and not v.get('trk')]; print('blank', len(blank))
        def orders():
            with g.expect_file_chooser() as fc: g.click('#do [data-a=screen]')
            fc.value.set_files(sorted((ROOT / 'test/screens').glob('*.jpg'))[0]); g.wait_for_selector('text=Check everything before you save'); return g.locator('#sc-ord [data-tag]').all_inner_texts()
        tags = orders(); N_, F_, H_ = 'New truck', 'Fills in one you ordered', 'Already here'; assert tags == [F_, N_, N_, F_, 'Pick a silo', N_], (len(blank), tags); assert '1 load marked delivered' in g.inner_text('#sc-ord') and not g.is_visible('#sc-lv') and 'Ann <b>Lee</b>' in g.inner_text('#sc-ord'); g.wait_for_timeout(200); g.screenshot(path=tmp + '/orders.png')
        g.click('#sheet form>.go'); g.wait_for_selector('text=Pick a silo for each truck'); g.select_option('[data-to="4"]', 'silo-2'); g.click('#sheet form>.go'); g.wait_for_selector('text=2 trucks filled in'); until(g, "localStorage['swt-outbox']==='{}'")
        aft = load_(); by = {v.get('ord'): v for v in aft.values() if v.get('ord')}; assert set(by) == {'5001', '5002', '5003', '5004', '5006'} and len(aft) == len(was) + 4, aft; assert by['5001']['lb'] == 49000 and by['5001']['trk'] == 'T-1' and by['5006']['silo'] == 'silo-4' and by['5004']['silo'] == 'silo-2' and not any(v['inAt'] for v in by.values())
        again = orders(); assert set(again) == {H_}, again; g.click('#sheet form>.go'); g.wait_for_selector('text=already here.'); g.click('[data-a=close]'); assert load_() == aft
        for k in set(aft) | set(was): assert req('PUT' if k in was else 'DELETE', f'/api/docs?p=sites/moved1/items/{k}', json.dumps(was[k]).encode() if k in was else None, **H)[0] == 200
        req('GET', '/api/test-orders'); g.evaluate("dispatchEvent(new Event('online'))"); g.wait_for_timeout(600)
        # invites: a link per role, and the server holds everyone to it
        def account(g): return g.evaluate("JSON.parse(localStorage['swt-user']).account")
        def head(c, g): k = next(k for k in c.cookies() if 'sand' in k['name']); return {**J, 'x-sand': account(g), 'cookie': f"{k['name']}={k['value']}"}
        def api(m, p, H, body=None): s, t, _ = req(m, '/api/' + p, None if body is None else json.dumps(body).encode(), **H); return s, json.loads(t)
        def ping(g): g.evaluate("dispatchEvent(new Event('online'))")
        H = head(c, g)
        g.click('nav [data-id=site]'); g.click('[data-a=mine]'); g.click('[data-a=profile]'); g.fill('#f-pname', 'Chris <b>T</b>'); g.select_option('#f-job', 'coordinator'); g.select_option('#f-shift', 'nights'); g.fill('#f-phone', '555-0100 <x>'); g.screenshot(path=tmp + '/profile.png'); g.click('#sheet form>.go'); g.wait_for_selector('text=Profile saved')
        def link(role):
            g.click('nav [data-id=site]'); g.click('#view [data-a=people]'); g.click(f'[data-a=inviteAs][data-id={role}]'); g.wait_for_selector('#f-link'); u = g.input_value('#f-link'); g.screenshot(path=tmp + f'/invite-{role}.png'); g.click('[data-a=close]'); return u
        op, co, ma = link('operator'), link('coordinator'), link('management'); assert re.fullmatch(re.escape(U) + r'/#join=[0-9a-f]{32}', op), op
        # a new person taps the operator link: sees what it's for, makes an account, lands on the pad
        c5, g5 = phone(); g5.goto(op); g5.reload(); g5.wait_for_selector('.inv'); assert 'Chris <b>T</b> invited you to Moved Pad as an operator' in g5.inner_text('.inv') and '#' not in g5.url; g5.screenshot(path=tmp + '/invited.png')
        g5.fill('#a-name', 'op.one'); g5.fill('#a-new', PW); g5.click('#signin .go'); g5.wait_for_selector('text=Enter your name.'); g5.fill('#a-real', '  Olive   Park '); create(g5, 'op.one'); saved(g5); g5.click('#signin .go'); g5.wait_for_selector('.silos button'); g5.wait_for_selector('text=You’re on Moved Pad now'); H5 = head(c5, g5); sh = g5.evaluate("JSON.parse(localStorage['swt-site'])"); assert sh.startswith('shr_')
        assert api('GET', 'me', H5)[1]['profile']['name'] == 'Olive Park' and api('GET', 'me', H5)[1]['profile']['job'] == 'operator' and 'needsName' not in api('GET', 'me', H5)[1]
        assert api('PUT', 'profile', H5, {'name': ' '})[0] == 400 and api('PUT', 'profile', H5, {'name': 'Olive Park', 'job': ''})[1]['profile']['job'] == 'operator'
        assert g5.evaluate(COM) > 0; g5.screenshot(path=tmp + '/operator.png')
        for t in ('silos', 'wells', 'trucks', 'site'):
            g5.click(f'nav [data-id={t}]'); g5.wait_for_timeout(80); left = g5.evaluate("[...document.querySelectorAll('#view [data-a]')].map(b=>b.dataset.a)"); assert not set(left) & {'order', 'cam', 'screen', 'unload', 'stages', 'start', 'finish', 'log', 'siteEdit', 'siloEdit', 'wellEdit', 'addSilo', 'addWell', 'copySite'}, (t, left); g5.screenshot(path=tmp + f'/operator-{t}.png')
        g5.click('nav [data-id=trucks]'); g5.evaluate("document.querySelector('#look').hidden||document.querySelector('#look').click()"); g5.fill('#q', '718264'); g5.click('#view .open'); assert g5.locator('#sheet input:enabled').count() == 0 and g5.locator('#sheet form>.go').count() == 0; g5.click('[data-a=photo]'); until(g5, "document.querySelector('#ph')?.naturalWidth>0"); g5.click('[data-a=close]'); g5.fill('#q', '')
        P = f'docs?p=sites/{sh}'
        for m, p2, b2 in [('PUT', P, {'name': 'x'}), ('DELETE', P, None), ('PUT', P + '/items/silo-1', {'kind': 'silo'}), ('DELETE', P + '/items/silo-1', None), ('DELETE', f'photo?id={pid}&s={sh}', None), ('POST', 'invite', {'site': sh, 'role': 'management'}), ('POST', 'role', {'site': sh, 'id': sh, 'role': 'management'}), ('POST', 'remove', {'site': sh, 'id': sh})]: assert api(m, p2, H5, b2)[0] == 403, (m, p2)
        s5, who = api('GET', f'people?s={sh}', H5); assert s5 == 200 and who['links'] == [] and who['madeBy'] == {'user': 'driver.one', 'name': 'Chris <b>T</b>', 'job': 'coordinator', 'shift': 'nights', 'phone': '555-0100 x'}, who
        assert api('GET', f'docs?c=sites/{sh}/items', H3)[0] == 403 and api('GET', f'photo?id={pid}&s={sh}', H3)[0] == 403 and api('GET', f'people?s={sh}', H3)[0] == 403 and api('PUT', P, H3, {'name': 'x'})[0] == 403, 'someone not on the pad'
        # techs look, like operators, whichever kind they are
        for k in ('solaris', 'sandmax'):
            tk = api('POST', 'invite', H, {'site': 'moved1', 'role': k})[1]; assert tk['most'] == 50; assert api('POST', 'join', H3, {'token': tk['token'], 'name': '7'})[0] == (428 if k == 'solaris' else 200); j = api('POST', 'join', H3, {'token': tk['token'], 'name': 'Tess Ray'})[1]; assert j['role'] == k and api('GET', 'me', H3)[1]['profile']['job'] == k, j
            assert api('GET', f"docs?c=sites/{j['site']}/items", H3)[0] == 200 and api('PUT', f"docs?p=sites/{j['site']}/items/silo-1", H3, {'kind': 'silo'})[0] == 403 and api('POST', 'invite', H3, {'site': j['site'], 'role': k})[0] == 403
        link('sandmax'); ping(g3); g3.wait_for_timeout(900); g3.evaluate("k=>localStorage.setItem('swt-site',JSON.stringify(k))", j['site']); g3.reload(); g3.wait_for_selector('.silos button'); g3.click('nav [data-id=site]'); g3.wait_for_selector('text=You’re on it as Sandmax tech'); assert g3.locator('[data-a=siteEdit]').count() == 0; assert api('POST', 'leave', H3, {'site': j['site']})[0] == 200
        g.click('#view [data-a=people]'); g.wait_for_timeout(300); g.screenshot(path=tmp + '/roles.png'); g.click('[data-a=close]')
        # an engineer: the schematic, starting a stage and ending it, by hand in the app and then everything else straight at the server
        en = link('engineer'); cE, gE = phone(); gE.goto(en); gE.reload(); gE.wait_for_selector('.inv'); assert 'as an engineer' in gE.inner_text('.inv'); create(gE, 'eng.one'); saved(gE); gE.click('#signin .go'); gE.wait_for_selector('.silos button'); HE = head(cE, gE); she = gE.evaluate("JSON.parse(localStorage['swt-site'])")
        pE = lambda i, b=None, m='PUT', hh=None: api(m, f'docs?p=sites/{she}/items/{i}', hh or HE, b)[0]; doc = lambda i, b: api('PUT', f'docs?p=sites/moved1/items/{i}', H, b)[0] == 200 or 1 / 0; its = lambda: {d['id']: d['data'] for d in api('GET', 'docs?c=sites/moved1/items', H)[1]['docs'] if d['data']}
        assert api('GET', 'me', HE)[1]['profile']['job'] == 'engineer' and gE.locator('#view [data-a=order],#view [data-a=cam],#view [data-a=screen]').count() == 0; sm = next(k for k, v in its().items() if v['kind'] == 'silo' and v.get('mesh')); mm = its()[sm]['mesh']
        doc('ew', {'kind': 'well', 'name': 'Gold', 'order': 8, 'total': 0, 'now': None, 'plan': [{'mesh': mm, 'lb': 3000}]}); ping(gE); gE.click('nav [data-id=wells]'); gE.wait_for_selector('.next:has-text("Gold")'); assert gE.locator('#view [data-a=stages],#view [data-a=log]').count() == 0; gE.wait_for_timeout(100); gE.screenshot(path=tmp + '/engineer.png')
        gE.click('#view [data-a=sch] >> nth=0'); gE.select_option('#f-schw', 'ew'); gE.fill(f'#f-r-{sm}', '3,000'); gE.wait_for_timeout(100); gE.screenshot(path=tmp + '/engineer-sch.png'); gE.click('#sheet form>.go'); gE.wait_for_timeout(200)
        if gE.is_visible('#sheet'): gE.click('#sheet form>.go')
        until(gE, "localStorage['swt-outbox']==='{}'"); assert its()['ew']['sch'] == [{'silo': sm, 'lb': 3000}], its()['ew']
        gE.click('.next:has-text("Gold") [data-a=start]'); gE.click('#sheet form>.go'); gE.wait_for_selector('#view [data-a=finish]'); until(gE, "localStorage['swt-outbox']==='{}'"); es, ev = next((k, v) for k, v in its().items() if v['kind'] == 'stage' and v['well'] == 'ew'); assert ev['sch'] and not ev['end'] and ev['eng'] == she, ev
        gE.click('#view [data-a=finish]'); gE.click('#sheet [data-a=fill]'); assert gE.input_value(f'#f-s-{sm}') == '3,000'; gE.click('#sheet form>.go'); gE.wait_for_selector('#f-post'); gE.click('#sheet [data-a=close]'); until(gE, "localStorage['swt-outbox']==='{}'")
        I_ = its(); dE = next(k for k, v in I_.items() if v['kind'] == 'draw' and v['stage'] == es); assert I_[es]['end'] and I_[dE]['lb'] == 3000
        ws, ss, sl = I_['ew'], I_[es], I_[sm]; wl = {'kind': 'load', 'silo': sm, 'mesh': mm, 'at': 1, 'inAt': 0, 'lb': 0}
        assert [pE('ew', {**ws, 'plan': []}), pE('ew', {**ws, 'name': 'X'}), pE('ew', {**ws, 'kind': 'silo'}), pE('nope', ws), pE(sm, {**sl, 'baseLb': 1}), pE('ld', wl), pE('ew', None, 'DELETE'), pE(sm, None, 'DELETE'), pE(es, {**ss, 'n': 99}), pE(es, {**ss, 'start': 5}), pE(dE, {**I_[dE], 'lb': 1}), pE('d9', {**I_[dE], 'stage': 'gone'}), pE('d9', {**I_[dE], 'lb': -5}), pE('d9', {**I_[dE], 'silo': 'ew'}), pE('s9', {**ss}), pE('s9', {**ss, 'end': 0, 'well': 'gone'})] == [403] * 16
        assert api('PUT', f'docs?p=sites/{she}', HE, {'name': 'X', 'type': 'Sandmax'})[0] == 403 and api('DELETE', f'docs?p=sites/{she}', HE)[0] == 403 and api('GET', f'people?s={she}', HE)[1]['links'] == [] and api('POST', 'invite', HE, {'site': she, 'role': 'operator'})[0] == 403 and req('PUT', f'/api/photo?id=pic-12345678&s={she}', b'\xff\xd8\xff' + b'0' * 200, **{**HE, 'content-type': 'image/jpeg'})[0] == 403
        assert pE(es, {**ss, 'end': 0, 'eng': 'someone'}) == 200 and its()[es]['eng'] == she and pE(dE, None, 'DELETE') == 200 and pE(es, ss) == 200, 'taking back what they just did'
        req('GET', '/api/test-age?p=sites/moved1/items/' + es); assert pE(es, {**ss, 'end': 0}) == 403 and pE(es, None, 'DELETE') == 403 and pE('d9', I_[dE]) == 403, 'not an old one'
        assert api('POST', 'leave', HE, {'site': she})[0] == 200 and pE(es, ss) == 403
        for i in ('ew', es): api('DELETE', f'docs?p=sites/moved1/items/{i}', H)
        # an account that's already signed in is asked first; a coordinator can change the pad but not the people
        c6, g6 = phone(); create(g6, 'co.one'); saved(g6); g6.click('#signin .go'); g6.wait_for_selector('#view form'); g6.click('#view [data-a=joinPad]'); g6.fill('#f-invite', 'not a link'); g6.click('#sheet .go'); g6.wait_for_selector('text=isn’t an invite link'); g6.click('[data-a=close]')
        g6.goto(co); g6.wait_for_selector('text=You’re signed in as co.one'); g6.screenshot(path=tmp + '/join.png'); g6.click('#signin .go'); g6.wait_for_selector('text=What’s your name?'); g6.wait_for_timeout(100); g6.screenshot(path=tmp + '/name.png'); assert 'as a coordinator' in g6.inner_text('#a-why'); g6.click('#signin .go'); g6.wait_for_selector('text=Enter your name.'); g6.fill('#a-real', 'Cole Ortiz'); g6.click('#signin .go'); g6.wait_for_selector('.silos button'); H6 = head(c6, g6); assert api('GET', 'me', H6)[1]['profile'] == {'name': 'Cole Ortiz', 'job': 'coordinator', 'shift': '', 'phone': '', 'opens': 'silos'} or api('GET', 'me', H6)[1]['profile'] == {'name': 'Cole Ortiz', 'job': 'coordinator'}; sc = g6.evaluate("JSON.parse(localStorage['swt-site'])")
        assert api('POST', 'join', H3, {'token': co[-32:]})[0] == 404, 'a coordinator link works once'
        g6.click('nav [data-id=wells]'); g6.click('[data-a=stages]'); g6.fill('#f-padTotal', '90'); g6.click('#sheet form>.go'); until(g6, "localStorage['swt-outbox']==='{}'")
        ping(g); g.click('nav [data-id=wells]'); g.wait_for_selector('text=stages on the pad'); mine = json.loads(req('GET', '/api/docs?c=sites', **H)[1]); assert mine['docs'][0]['data']['padTotal'] == 90 and 'shared' not in mine['docs'][0]['data'] and mine['shared'] == []
        ping(g5); g5.click('nav [data-id=wells]'); g5.wait_for_selector('#view >> text=90 stages')
        # someone who joined before names were asked for has to give one the next time they open it; a changed role changes their job too
        req('GET', '/api/test-noname?n=op.one'); g5.reload(); g5.wait_for_selector('text=What’s your name?'); assert 'You’re on Moved Pad as an operator' in g5.inner_text('#a-why') and not g5.locator('text=Not now').count(); g5.wait_for_timeout(100); g5.screenshot(path=tmp + '/name-later.png')
        g5.fill('#a-real', 'Olive Park'); g5.click('#signin .go'); g5.wait_for_selector('#signin', state='detached'); assert api('GET', 'me', H5)[1]['profile']['job'] == 'operator'
        o_ = next(x for x in api('GET', 'people?s=moved1', H)[1]['people'] if x['user'] == 'op.one'); api('POST', 'role', H, {'site': 'moved1', 'id': o_['id'], 'role': 'coordinator'}); assert api('GET', 'me', H5)[1]['profile']['job'] == 'coordinator'; api('POST', 'role', H, {'site': 'moved1', 'id': o_['id'], 'role': 'operator'})
        assert api('PUT', f'docs?p=sites/{sc}', H6, {**mine['docs'][0]['data'], 'shared': {'role': 'management'}})[0] == 200 and 'shared' not in api('GET', 'docs?c=sites', H)[1]['docs'][0]['data']
        assert api('POST', 'invite', H6, {'site': sc, 'role': 'operator'})[0] == 403 and api('DELETE', f'docs?p=sites/{sc}', H6)[0] == 403
        g6.click('nav [data-id=silos]')
        with g6.expect_file_chooser() as fc: g6.click('#do [data-a=cam]')
        fc.value.set_files(T); g6.wait_for_selector('text=Check these before'); g6.fill('#f-tno', 'FROM-CO'); g6.click('#sheet form>.go'); until(g6, "localStorage['swt-outbox']==='{}'"); until(g6, "sandDb.waiting().then(n=>n===0)")
        pic = next(d['data']['pic'] for d in json.loads(req('GET', '/api/docs?c=sites/moved1/items', **H)[1])['docs'] if (d['data'] or {}).get('tno') == 'FROM-CO')
        ping(g); g.click('nav [data-id=trucks]'); g.evaluate("document.querySelector('#look').hidden||document.querySelector('#look').click()"); g.fill('#q', 'FROM-CO'); g.wait_for_selector('#view .open'); g.click('#view .open'); g.click('[data-a=photo]'); until(g, "document.querySelector('#ph')?.naturalWidth>0"); g.click('[data-a=close]'); g.fill('#q', '')
        # management runs the pad: invites, changes roles, removes people, and makes pads of their own
        c7, g7 = phone(); g7.goto(ma); g7.reload(); g7.wait_for_selector('.inv'); create(g7, 'boss.one'); saved(g7); g7.click('#signin .go'); g7.wait_for_selector('.silos button'); H7 = head(c7, g7); sm = g7.evaluate("JSON.parse(localStorage['swt-site'])")
        g7.click('nav [data-id=site]'); g7.click('#view [data-a=people]'); g7.wait_for_selector('#ppl select'); assert g7.locator('#ppl select').count() == 2; g7.wait_for_timeout(200); g7.screenshot(path=tmp + '/people.png')
        g7.locator('#ppl li', has_text='op.one').locator('select').select_option('coordinator'); g7.wait_for_selector('text=Role changed'); ping(g5); g5.click('nav [data-id=trucks]'); g5.wait_for_selector('#view [data-a=order]')
        r7 = g7.locator('#ppl li', has_text='op.one').locator('[data-a=dropPerson]'); r7.click(); g7.wait_for_selector('text=Tap Remove again'); r7.click(); until(g7, "!document.querySelector('#ppl').innerText.includes('op.one')"); g7.click('[data-a=close]')
        # removed: an edit that was waiting is dropped, the pad and its numbers leave the phone, nothing else opens
        g5.click('nav [data-id=trucks]'); g5.click('#view [data-a=order]'); g5.click('#sheet form>.go'); g5.wait_for_selector('text=can’t change this pad anymore'); ping(g5); until(g5, "!JSON.stringify(localStorage).includes('Moved Pad')"); g5.wait_for_selector('#view form'); assert api('GET', f'docs?c=sites/{sh}/items', H5)[0] == 403 and g5.evaluate("localStorage['swt-outbox']") == '{}'
        g7.click('nav [data-id=site]'); g7.click('[data-a=pads]'); g7.click('[data-a=newSite]'); g7.fill('#f-name', 'Boss Pad'); g7.click('#sheet form .go, #view form .go'); g7.wait_for_selector('#title:has-text("Boss Pad")'); until(g7, "localStorage['swt-outbox']==='{}'"); assert 'Boss Pad' not in json.dumps(api('GET', 'docs?c=sites', H)[1])
        # a link that's turned off stops working; your own link isn't for you
        op2 = link('operator'); assert api('POST', 'join', H, {'token': op2[-32:]})[0] == 400; lid = [l['id'] for l in api('GET', 'people?s=moved1', H)[1]['links']]; [api('POST', 'uninvite', H, {'site': 'moved1', 'id': i}) for i in lid]
        assert api('POST', 'join', H5, {'token': op2[-32:]})[0] == 404 and api('POST', 'peek', J, {'token': op[-32:]})[0] == 404 and api('POST', 'peek', J, {'token': "' OR 1=1 --"})[0] == 404
        g6.click('nav [data-id=site]'); g6.click('#view [data-a=people]'); g6.click('[data-a=leave]'); g6.click('[data-a=leave]'); g6.wait_for_selector('#view form')
        # days off: a board with its own invites; people ask for their own, management confirms
        import datetime as dt
        T0 = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=6)).date(); W1 = T0 + dt.timedelta(days=(2 - T0.weekday()) % 7 or 7); D = lambda n: (W1 + dt.timedelta(days=n)).isoformat()
        g.click('nav [data-id=site]'); assert g.locator('nav [data-id=days]').count() == 0; g.click('[data-a=offStart]'); g.wait_for_selector('#title:has-text("Days off")'); until(g, "localStorage['swt-outbox']==='{}'"); assert g.locator('nav button').count() == 5
        bd = next(d['id'] for d in api('GET', 'docs?c=sites', H)[1]['docs'] if (d['data'] or {}).get('type') == 'Crew'); N = ['Ava Stone', 'Ben Ruiz', 'Cole Hart', 'Dana Webb', 'Eli Marsh', 'Finn Cole', 'Gia Long']
        for i, n in enumerate(N):
            assert api('PUT', f'docs?p=sites/{bd}/items/person-{i}', H, {'kind': 'person', 'name': n, 'crew': 'Operators' if i > 4 else 'Coordinators', 'note': ''})[0] == 200
            for j, (x, y) in enumerate([(-7 + 7 * (i % 3), 6 + 7 * (i % 3)), (56 + 7 * i, 69 + 7 * i)]): assert api('PUT', f'docs?p=sites/{bd}/items/off-{i}{j}', H, {'kind': 'off', 'who': n, 'crew': 'Operators' if i > 4 else 'Coordinators', 's': D(x), 'e': D(y), 'req': j == 1 and i % 2 == 0})[0] == 200
        ping(g); g.wait_for_selector('text=requests to confirm'); g.wait_for_timeout(200); g.screenshot(path=tmp + '/days-now.png'); g.set_viewport_size({'width': 320, 'height': 700}); g.wait_for_timeout(80); assert g.evaluate('document.documentElement.scrollWidth') == 320; g.screenshot(path=tmp + '/days-320.png'); g.set_viewport_size({'width': 390, 'height': 844})
        g.click('#view [data-a=people]'); g.wait_for_selector('text=Started this board'); g.click('[data-a=inviteAs][data-id=coordinator]'); g.wait_for_selector('#f-link'); bl = g.input_value('#f-link'); g.click('[data-a=close]')
        # someone with only a board: no pad needed, sees who's off, asks for their own days
        c8, g8 = phone(); g8.goto(bl); g8.reload(); g8.wait_for_selector('.inv'); create(g8, 'ben.r'); saved(g8); g8.click('#signin .go'); g8.wait_for_selector('text=Your days off'); H8 = head(c8, g8); sb = g8.evaluate("JSON.parse(localStorage['swt-board'])"); assert g8.locator('nav button').all_inner_texts() == ['Days off', 'Site'] and g8.locator('[data-a=offOk]').count() == 0
        ask = lambda s, e: api('POST', 'off', H8, {'site': sb, 'do': 'ask', 's': s, 'e': e}); assert ask(D(0), D(6))[0] == 400 and 'name' in ask(D(0), D(6))[1]['error']
        for m, p2, b2 in [('PUT', f'docs?p=sites/{sb}/items/off-00', {'kind': 'off'}), ('DELETE', f'docs?p=sites/{sb}/items/off-00', None), ('PUT', f'docs?p=sites/{sb}', {'type': 'Sandmax'}), ('POST', 'off', {'site': sb, 'do': 'cancel', 'id': 'off-00'}), ('POST', 'off', {'site': 'shr_nope', 'do': 'ask'})]: assert api(m, p2, H8, b2)[0] == 403, p2
        assert api('POST', 'off', H8, {'site': 'moved1', 'do': 'ask', 's': D(0), 'e': D(6)})[0] == 403 and api('GET', f'docs?c=sites/{sb}/items', H3)[0] == 403
        g8.click('[data-a=offAsk]'); g8.wait_for_selector('#f-pname'); g8.fill('#f-pname', 'Hal North'); g8.click('#sheet form>.go'); g8.wait_for_selector('text=Profile saved')
        for s1, e1, why in [(D(1), D(6), 'Wednesday'), (D(0), D(5), 'Tuesday'), (D(-14), D(-8), 'after today'), (D(0), D(41), 'shorter'), ("x", D(6), 'Pick a start')]: r8 = ask(s1, e1); assert r8[0] == 400 and why in r8[1]['error'], (s1, e1, r8)
        g8.click('[data-a=offAsk]'); g8.wait_for_selector('#pk .can'); g8.locator('#pk .can').first.click(); g8.wait_for_selector('text=Now pick the Tuesday'); g8.wait_for_timeout(100); g8.screenshot(path=tmp + '/days-ask.png')
        if not g8.locator('#pk .in ~ .can:not(.in)').count(): g8.click('#pk [data-id="1"][data-a=offMonth]')
        g8.locator('#pk button.can').evaluate_all("(bs)=>bs.find(b=>new Date(b.dataset.id+'T12:00').getDay()===2).click()"); g8.click('#sheet form>.go'); g8.wait_for_selector('#toast:has-text("Request sent")'); g8.wait_for_selector('#view section:has-text("Your days off") .mk.req')
        items = lambda: {d['id']: d['data'] for d in api('GET', f'docs?c=sites/{bd}/items', H)[1]['docs'] if d['data']}; mine = [(k, v) for k, v in items().items() if v.get('who') == 'Hal North' and v['kind'] == 'off']; assert len(mine) == 1 and mine[0][1]['req'] and mine[0][1]['by'] == sb, mine
        e0 = dt.date.fromisoformat(mine[0][1]['e']); assert 'at least 4 work weeks' in ask((e0 + dt.timedelta(days=22)).isoformat(), (e0 + dt.timedelta(days=28)).isoformat())[1]['error'] and ask((e0 + dt.timedelta(days=29)).isoformat(), (e0 + dt.timedelta(days=35)).isoformat())[0] == 200
        ping(g); row = g.locator('.ask', has_text='Hal North').first; row.wait_for(); row.locator('[data-a=offOk]').click(); until(g, "localStorage['swt-outbox']==='{}'"); assert not items()[mine[0][0]]['req'] and any(v['kind'] == 'person' and v['name'] == 'Hal North' and v.get('member') == sb for v in items().values())
        # taking someone else's name gets nowhere: it's only ever a request, and their days can't be canceled
        assert api('PUT', 'profile', H8, {'name': 'Ava Stone'})[0] == 200 and api('POST', 'off', H8, {'site': sb, 'do': 'cancel', 'id': 'off-01'})[0] == 403
        ping(g8); g8.wait_for_selector('#view section:has-text("Your days off") .mk:not(.req)'); cx = g8.locator('[data-a=offCancel]').first; cx.click(); cx.click(); g8.wait_for_selector('#toast:has-text("Canceled")'); assert mine[0][0] not in items()
        # management adds for anyone, and is warned about the 4 weeks
        g.click('[data-a=offAsk]'); g.select_option('#f-who', ''); g.fill('#f-new', 'Ivy Banks'); g.locator('#pk .can').first.click()
        if not g.locator('#pk .can:not(.in)').evaluate_all("bs=>bs.some(b=>new Date(b.dataset.id+'T12:00').getDay()===2)"): g.click('#pk [data-id="1"][data-a=offMonth]')
        g.locator('#pk button.can').evaluate_all("(bs)=>bs.find(b=>new Date(b.dataset.id+'T12:00').getDay()===2).click()"); g.screenshot(path=tmp + '/days-add.png'); g.click('#sheet form>.go'); until(g, "localStorage['swt-outbox']==='{}'"); assert any(v.get('who') == 'Ivy Banks' and v['kind'] == 'off' and not v['req'] for v in items().values())
        for v in ('weeks', 'days', 'people', 'log'): g.click(f'[data-a=offView][data-id={v}]'); g.wait_for_timeout(80); g.screenshot(path=tmp + f'/days-{v}.png'); assert g.evaluate('document.documentElement.scrollWidth') == 390, v
        g.click('[data-a=offView][data-id=people]'); g.type('#off-q', 'ava'); assert g.locator('#view .list [data-a=offWho]').count() == 1; g.click('#view .list [data-a=offWho]'); g.wait_for_timeout(100); g.screenshot(path=tmp + '/days-who.png'); g.click('[data-a=close]'); g.fill('#off-q', '')
        # put away: no tab, no section, nothing in the profile, and nothing lost when it comes back
        g.evaluate("localStorage['swt-days']='0'"); g.reload(); g.wait_for_selector('nav [data-id=site]'); g.click('nav [data-id=site]'); g.wait_for_timeout(600); assert g.locator('nav [data-id=days]').count() == 0 and g.locator('nav button:visible').count() == 4 and 'days off' not in g.inner_text('body').lower(), g.inner_text('body'); g.screenshot(path=tmp + '/days-away.png'); g.click('[data-a=mine]'); g.click('[data-a=profile]'); assert 'Days off' not in g.inner_html('#sheet'); g.click('[data-a=close]')
        g.evaluate("localStorage['swt-days']='1'"); g.reload(); g.wait_for_selector('nav [data-id=days]')
        g.click('nav [data-id=site]'); g.wait_for_selector('#view [data-a=people]'); assert 'Crew days off' not in g.inner_text('#view')
        # deleting an account takes its data and sign-in with it, and only its own
        g3.reload(); g3.wait_for_selector('.silos, #view section'); g3.evaluate('sandDb.account()'); g3.click('[data-to=delete]'); g3.fill('#a-pw', 'not it at all'); g3.click('#signin .go'); g3.wait_for_selector('text=isn’t your current')
        g3.fill('#a-pw', PW); g3.click('#signin .go'); g3.wait_for_selector('#signin h1:has-text("Create")'); assert req('GET', '/api/docs?c=sites', **H3)[0] == 401 and req('GET', '/api/docs?c=sites', **H)[0] == 200
        # locked out with no code: whoever runs the site makes a link, and the person picks their own password
        me_ = lambda gg: json.loads(gg.evaluate("localStorage['swt-user']"))['account']; ids = {'id': me_(g8)}
        call_ = lambda at, bd, hh: req('POST', '/api/' + at, json.dumps(bd).encode(), **{**hh, 'content-type': 'application/json'})
        g.click('nav [data-id=site]'); assert g.locator('[data-a=accounts]').count() == 0 and req('GET', '/api/accounts', **H)[0] == 403 and call_('reset-link', ids, H)[0] == 403 and call_('reset-link', {'id': me_(g)}, H8)[0] == 403 and req('GET', '/api/accounts')[0] == 401
        req('GET', '/api/test-admin?n=driver.one'); g.reload(); until(g, "localStorage['swt-admin']==='true'"); g.click('nav [data-id=site]'); g.click('[data-a=accounts]'); g.wait_for_selector('#acc .list'); assert 'ben.r' in g.inner_text('#acc'); g.wait_for_timeout(150); g.screenshot(path=tmp + '/accounts.png')
        rb = g.locator('#acc li:has-text("ben.r") [data-a=resetGo]'); rb.click(); assert 'Tap again' in g.inner_text('#toast'); rb.click(); g.wait_for_selector('#f-link'); rl = g.input_value('#f-link'); g.wait_for_timeout(150); g.screenshot(path=tmp + '/reset-link.png'); assert req('GET', '/api/docs?c=sites', **H8)[0] == 200, 'nothing changes until it is used'
        g.click('#sheet [data-a=accounts]'); g.wait_for_selector('text=Reset link works until'); g.click('[data-a=resetStop]'); g.wait_for_selector('text=That link is off'); cx9, gx9 = phone(); gx9.goto('about:blank'); gx9.goto(rl); gx9.wait_for_selector('text=doesn’t work anymore'); gx9.wait_for_timeout(700); assert gx9.is_visible('text=doesn’t work anymore'); gx9.click('#signin [type=button]'); gx9.wait_for_selector('#signin h1:has-text("Create")')
        rb.click(); rb.click(); g.wait_for_selector('#f-link'); rl = g.input_value('#f-link'); g.set_viewport_size({'width': 320, 'height': 700}); assert g.evaluate("(()=>{const e=document.querySelector('#sheet');return e.scrollWidth<=e.clientWidth})()"); g.set_viewport_size({'width': 390, 'height': 844}); g.click('[data-a=close]')
        c9, g9 = phone(); g9.goto('about:blank'); g9.goto(rl); g9.wait_for_selector('#a-for'); g9.wait_for_timeout(700); assert 'ben.r' in g9.inner_text('#a-for') and '#' not in g9.url; g9.wait_for_timeout(150); g9.screenshot(path=tmp + '/reset-new.png'); g9.fill('#a-new', 'bens new pass'); g9.click('#signin .go'); saved(g9); g9.click('#signin .go'); g9.wait_for_selector('#signin', state='detached')
        assert req('GET', '/api/docs?c=sites', **H8)[0] == 401 and call_('reset-use', {'token': rl.split('=')[1], 'key': 'a' * 64}, {'x-sand': 'new'})[0] == 404 and call_('reset-link', {'id': me_(g)}, H)[0] == 400
        cy, gy = phone(); gy.wait_for_selector('#signin h1'); login(gy, 'bens new pass', 'ben.r'); gy.wait_for_selector('#signin', state='detached')
        # forgot the password: the code works once, and signs every device out
        c4, g4 = phone(); g4.wait_for_selector('#signin'); g4.click('[data-to=in]'); g4.click('[data-to=reset]')
        def reset(cd, pw): g4.fill('#a-name', 'driver.one'); g4.fill('#a-code', cd); g4.fill('#a-new', pw); g4.click('#signin .go')
        reset('AAAAA-AAAAA-AAAAA-AAAAA', 'brand new pass'); g4.wait_for_selector('text=recovery code isn’t right'); reset(code.lower().replace('-', ' '), 'brand new pass'); code2 = saved(g4); assert code2 != code
        g4.click('#signin .go'); g4.wait_for_selector('.silos button'); assert req('GET', '/api/docs?c=sites', **H)[0] == 401
        # the first phone is asked to sign in again and keeps its unsaved edit (pressed from the page, since the sign-in may already be over it)
        [g.evaluate('q=>document.querySelector(q).click()', q) for q in ('nav [data-id=trucks]', '#view [data-a=order]', '#sheet form>.go')]; g.wait_for_selector('#signin h1:has-text("Sign in")'); login(g, 'brand new pass'); g.wait_for_selector('#signin', state='detached'); until(g, "localStorage['swt-outbox']==='{}'", 40000)
        g4.evaluate("dispatchEvent(new Event('online'))"); until(g4, COM + '===2')
        g.click('nav [data-id=site]'); g.click('[data-a=mine]'); g.click('[data-a=account]'); g.wait_for_selector('text=Signed in as driver.one'); g.screenshot(path=tmp + '/account.png'); g.click('[data-to=password]'); g.fill('#a-pw', 'brand new pass'); g.fill('#a-new', PW); g.click('#signin .go'); saved(g); g.click('#signin .go'); g.wait_for_selector('#signin', state='detached')
        ck = next(k for k in c.cookies() if 'sand' in k['name']); H['cookie'] = f"{ck['name']}={ck['value']}"; assert req('GET', '/api/docs?c=sites', **H)[0] == 200
        # a stage set to end by itself: only once it's due, only if nothing on the pad changed since, and with the sand it was going to use
        doc = lambda i, b: api('PUT', f'docs?p=sites/moved1/items/{i}', H, b)[0] == 200 or 1 / 0
        its = lambda: {d['id']: d['data'] for d in api('GET', 'docs?c=sites/moved1/items', H)[1]['docs'] if d['data']}; cron = lambda: req('GET', '/api/test-cron'); nw = int(time.time() * 1000)
        doc('aw', {'kind': 'well', 'name': 'Blue', 'order': 9, 'total': 0, 'now': 76, 'plan': []}); st = {'kind': 'stage', 'well': 'aw', 'n': 76, 'start': nw - 9e6, 'end': 0, 'plan': [{'mesh': '100 mesh', 'lb': 9000}], 'sch': [{'silo': 'silo-1', 'lb': 5000}, {'silo': 'silo-2', 'lb': 4000}]}
        doc('ad', {'kind': 'draw', 'stage': 'as', 'well': 'aw', 'silo': 'silo-1', 'mesh': '100 mesh', 'lb': 1000, 'at': nw - 8e6}); doc('as', {**st, 'autoEnd': nw + 9e6}); cron(); assert its()['as']['autoEnd'] and not its()['as']['end']
        ping(g); g.click('nav [data-id=wells]'); g.wait_for_selector('text=Ends by itself at'); g.wait_for_timeout(150); g.locator('.run1').scroll_into_view_if_needed(); g.screenshot(path=tmp + '/auto-on.png'); g.click('[data-a=autoOff]'); until(g, "localStorage['swt-outbox']==='{}'"); assert 'autoEnd' not in its()['as']
        doc('as', {**st, 'autoEnd': nw - 6e5}); doc('ax', {'kind': 'draw', 'stage': 'zz', 'well': 'aw', 'silo': 'silo-1', 'mesh': '100 mesh', 'lb': 1, 'at': 1}); cron(); assert not its()['as']['end'] and 'autoEnd' not in its()['as'], 'someone was on it'
        doc('as', {**st, 'autoEnd': nw - 6e5}); cron(); I_ = its(); dr = sorted((d['silo'], d['lb'], d['at']) for d in I_.values() if d['kind'] == 'draw' and d['stage'] == 'as'); assert I_['as']['end'] == nw - 6e5 and I_['as']['auto'] and I_['aw']['now'] == 77 and dr == [('silo-1', 1000, nw - 8e6), ('silo-1', 4000, nw - 6e5), ('silo-2', 4000, nw - 6e5)], (I_['as'], dr)
        cron(); assert len(its()) == len(I_); ping(g); g.wait_for_selector('text=Check stage 76 on Blue'); g.evaluate('scrollTo(0,600)'); g.wait_for_timeout(150); g.screenshot(path=tmp + '/auto-done.png'); g.click('button:has-text("Fix the end time")'); g.click('#sheet form>.go'); g.wait_for_selector('text=Check stage 76', state='detached'); until(g, "localStorage['swt-outbox']==='{}'")
        # pull down to refresh, and a new version that loads itself: same page after, and never while something is open
        g.click('nav [data-id=wells]'); g.evaluate('scrollTo(0,0)'); pl = lambda *ys: g.evaluate("ys=>{const f=(n,y)=>{const e=new Event(n,{bubbles:true});e.touches=n==='touchend'?[]:[{clientY:y}];dispatchEvent(e)};f('touchstart',ys[0]);ys.slice(1).forEach(y=>f('touchmove',y));const t=document.querySelector('#ptr').hidden?'':document.querySelector('#ptr').textContent;f('touchend');return t}", list(ys))
        assert pl(100, 140) == 'Pull to refresh'; g.wait_for_timeout(400); assert not g.is_visible('#ptr'); req('PUT', '/api/docs?p=sites/moved1/items/fr', json.dumps({'kind': 'well', 'name': 'Fresh', 'order': 9, 'total': 0, 'now': None, 'plan': []}).encode(), **H)
        assert pl(100, 150, 260) == 'Let go to refresh'; g.wait_for_selector('#toast:has-text("Up to date")', timeout=5000); g.wait_for_selector('#view :text("Fresh")', timeout=1500); req('DELETE', '/api/docs?p=sites/moved1/items/fr', **H)
        sw = ROOT / 'public/sw.js'; was = sw.read_text(); g.evaluate("navigator.serviceWorker.ready.then(()=>1)"); until(g, '!!navigator.serviceWorker.controller'); g.evaluate('window.mark=1')
        try:
            sw.write_text(was.replace("const NAME = 'sand-", "const NAME = 'test-")); g.click('#ask'); g.wait_for_timeout(1500); g.evaluate('sandDb.refresh().catch(()=>{})'); g.wait_for_timeout(5000); assert g.evaluate('window.mark') == 1 and g.is_visible('#sheet'), 'never while something is open'
            assert 'test-' in str(g.evaluate('caches.keys()')); g.click('#sheet .hd [data-a=close]'); g.wait_for_selector('#toast:has-text("The app updated itself")', timeout=12000); assert g.evaluate('window.mark') is None; assert g.get_attribute('nav [data-id=wells]', 'aria-current') == 'true'; g.evaluate('window.mark=1'); g.wait_for_timeout(3000); assert g.evaluate('window.mark') == 1, 'once'
        finally: sw.write_text(was)
        # the Ask helper: signed in and on the pad only, what the AI sends is tidied, and 100 a day for the whole site
        askq = lambda q, hh=None, **k: req('POST', '/api/ask', json.dumps({'site': 'moved1', 'q': q, 'facts': 'Silo A1: 5 lb', 'silos': 'A1', **k}).encode(), **{**(hh or H), 'content-type': 'application/json'})
        g.click('nav [data-id=silos]'); g.click('#ask'); g.fill('#f-ask', 'how do i end one'); g.press('#f-ask', 'Enter'); g.wait_for_selector('.an:has-text("End it from the Wells page")'); g.click('.hd [data-a=close]')
        s, t, _ = askq('hi'); assert s == 200 and json.loads(t) == {'about': 'how', 'sand': '', 'silo': '', 'well': '', 'find': '', 'how': 'finish', 'answer': ''}, t
        assert askq('hi', {'x-sand': H['x-sand']})[0] == 401 and askq('hi', site='shr_nope')[0] == 403 and askq(' ')[0] == 400 and askq('x', facts='y' * 13000)[0] == 400 and askq('weird')[0] == 503 and req('GET', '/api/ask', **H)[0] == 404
        cs = [askq('hi')[0] for _ in range(100)]; assert cs[0] == 200 and cs[-1] == 429 and cs.count(200) in (96, 97), cs.count(200)
        # signing out ends the session itself and clears the phone
        g.click('nav [data-id=site]'); g.click('[data-a=signOut]'); g.wait_for_selector('#signin'); assert req('GET', '/api/docs?c=sites', **H)[0] == 401 and 'Moved' not in g.evaluate('JSON.stringify(localStorage)')
        assert not errs, errs; b.close()
    bad = json.dumps({'name': 'driver.one', 'key': K}).encode()
    codes = [req('POST', '/api/sign-in', bad, **J)[0] for _ in range(12)]; assert codes[0] == 401 and codes[-1] == 429 and set(codes) == {401, 429}, codes
    assert req('POST', '/api/create', json.dumps({'name': 'no spaces please', 'key': K}).encode(), **J)[0] == 400
    print('web ok, pictures in', tmp)
except Exception: print(open(tmp + '/log').read()[-1500:]); raise
finally:
    os.killpg(srv.pid, 15)
    for f in ('test-worker.js', 'test-wrangler.json'): (ROOT / f).unlink(missing_ok=True)
