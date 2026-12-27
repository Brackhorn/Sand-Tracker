"""Runs the whole site (Worker, database, sign-in) on this computer and tries it in a browser: python3 test/web.py"""
import glob, json, os, pathlib, re, shutil, subprocess, tempfile, time, urllib.request, urllib.error
from playwright.sync_api import sync_playwright
ROOT = pathlib.Path(__file__).resolve().parents[1]; U = 'http://localhost:8799'; PW = 'only-for-this-test-123'; K = 'ab' * 32
tmp = tempfile.mkdtemp()
cfg = json.loads(re.sub(r'^\s*//.*$', '', (ROOT / 'wrangler.jsonc').read_text(), flags=re.M)); cfg.pop('ai'); cfg.pop('routes'); cfg['main'] = 'test-worker.js'; cfg['services'] = []
(ROOT / 'test-worker.js').write_text('''import app from './src/worker.js';
const AI = { async run(m, q) { const u = q.messages[0].content[1].image_url.url; if (!u.startsWith('data:image/jpeg;base64,')) throw 1; if (globalThis.down) throw new Error('down');
  return { response: '```json\\n{"is_ticket":true,"ticket":"00718264","po":"PO-44719-B","truck":"T-318","driver":"Miguel Ortega","mesh":"100 MESH","net":"24.22","net_unit":"ton"}\\n```' }; } };
export default { fetch(r, e) { if (r.url.endsWith('/api/test-down')) { globalThis.down = !globalThis.down; return new Response('ok'); } return app.fetch(r, { ...e, AI }); } };''')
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
            g.set_default_timeout(8000); g.goto(U); return c, g
        def until(g, js, timeout=8000):
            end = time.time() + timeout / 1000
            while not g.evaluate(js):
                assert time.time() < end, js
                g.wait_for_timeout(100)
        def login(g, pw=PW, name='Driver.One'):
            if g.locator('#signin h1:has-text("Create")').count(): g.click('[data-to=in]')
            g.fill('#a-name', name); g.fill('#a-pw', pw); g.click('#signin .go')
        def create(g, name, pw=PW):
            g.wait_for_selector('#signin h1:has-text("Create")'); g.fill('#a-name', name); g.fill('#a-new', pw); g.click('#signin .go')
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
        assert g.locator('.silos b').all_inner_texts() == ['A1', 'A2', 'B1', 'B2'] and 'Moved Pad' in g.inner_text('#title'); g.wait_for_timeout(300); g.screenshot(path=tmp + '/silos.png')
        # a second device sees it, and sees changes
        c2, g2 = phone(True); g2.wait_for_selector('#signin'); login(g2, 'wrong password'); g2.wait_for_selector('text=isn’t right'); g2.screenshot(path=tmp + '/signin.png'); login(g2, name=' driver.one '); g2.wait_for_selector('.silos button'); assert '3 coming' in g2.inner_text('#tot')
        g.click('#view [data-a=order]'); g.click('[data-a=plus]'); g.click('#sheet form>.go'); until(g, "localStorage['swt-outbox']==='{}'")
        g2.evaluate("dispatchEvent(new Event('online'))"); until(g2, "document.querySelector('#tot').textContent.includes('5 coming')"); g2.screenshot(path=tmp + '/dark.png')
        g.click('#toast button'); until(g, "localStorage['swt-outbox']==='{}'"); g2.evaluate("dispatchEvent(new Event('online'))"); until(g2, "document.querySelector('#tot').textContent.includes('3 coming')")
        # names are text, never markup
        g.click('nav [data-id=wells]'); assert g.locator('.name:has-text("Well <b>1</b>")').count() == 1
        # copy out equals what came in
        g.click('nav [data-id=site]'); g.click('[data-a=copySite]'); out = json.loads(g.input_value('#f-out')); assert out == copy, out; g.click('[data-a=close]')
        # no signal: opens with the last numbers, keeps a new order, saves it later
        g.evaluate('navigator.serviceWorker.ready.then(()=>1)'); g.reload(); g.wait_for_selector('.silos button'); g.wait_for_timeout(500)
        c.set_offline(True); g.reload(); g.wait_for_selector('.silos button'); assert g.locator('#signin').count() == 0
        g.click('#view [data-a=order]'); g.click('#sheet form>.go'); g.wait_for_selector('text=Not saved yet'); assert '4 coming' in g.inner_text('#tot')
        g.reload(); g.wait_for_selector('.silos button'); assert '4 coming' in g.inner_text('#tot')
        c.set_offline(False); g.evaluate("dispatchEvent(new Event('online'))"); until(g, "localStorage['swt-outbox']==='{}'", timeout=40000)
        g2.evaluate("dispatchEvent(new Event('online'))"); until(g2, "document.querySelector('#tot').textContent.includes('4 coming')")
        ck = next(k for k in c.cookies() if 'sand' in k['name']); assert ck['httpOnly'] and ck['secure'] and ck['sameSite'] == 'Strict'
        H = {**J, 'x-sand': g.evaluate("JSON.parse(localStorage['swt-user']).account"), 'cookie': f"{ck['name']}={ck['value']}"}
        assert req('GET', '/api/docs?c=sites', **H)[0] == 200
        for bad in ['sessions/x', 'sites/a/other/b', 'sites', 'sites/a/items/../x']: assert req('PUT', '/api/docs?p=' + bad, b'{}', **H)[0] == 400, bad
        assert req('PUT', '/api/docs?p=sites/a', b'[1]', **H)[0] == 400
        # a ticket photo: read, matched to the first truck on the way, checked, saved, found again
        T = ROOT / 'test/tickets/ticket-a.jpg'; g.click('nav [data-id=silos]'); before = g.inner_text('#tot'); assert '4' in before and 'Total trucks' in before, before
        def shoot(sel='#view [data-a=cam]'):
            with g.expect_file_chooser() as fc: g.click(sel)
            fc.value.set_files(T)
        shoot(); g.wait_for_selector('text=Check these before'); assert (g.input_value('#f-lb'), g.input_value('#f-tno'), g.input_value('#f-po'), g.input_value('#f-trk'), g.input_value('#f-driver')) == ('48,440', '00718264', 'PO-44719-B', 'T-318', 'Miguel Ortega')
        assert 'Matches 100 mesh. Fills in' in g.inner_text('#tk-note') and g.inner_text('#tk-into') == 'Going into A1'; g.wait_for_timeout(200); g.screenshot(path=tmp + '/ticket.png'); g.click('#sheet form>.go'); until(g, "localStorage['swt-outbox']==='{}'"); assert '1 in, 3 coming' in g.inner_text('#tot'), g.inner_text('#tot')
        until(g, "sandDb.waiting().then(n=>n===0)"); g.click('nav [data-id=trucks]'); g.fill('#q', '718264'); assert g.locator('#view .list li').count() == 1; g.screenshot(path=tmp + '/trucks.png')
        g.click('#view .open'); g.click('[data-a=photo]'); until(g, "document.querySelector('#ph')?.naturalWidth>0"); g.screenshot(path=tmp + '/photo.png'); pid = g.evaluate("document.querySelector('#ph').src").split('id=')[1]; g.click('[data-a=close]'); g.fill('#q', '')
        # the same ticket twice is questioned; no signal and no reader both still keep the photo
        g.click('nav [data-id=silos]'); shoot(); g.wait_for_selector('text=Check these before'); g.click('#sheet form>.go'); g.wait_for_selector('text=is already saved'); g.click('[data-a=close]')
        req('GET', '/api/test-down'); shoot(); g.wait_for_selector('text=read this one'); g.click('[data-a=close]'); req('GET', '/api/test-down')
        c.set_offline(True); shoot(); g.wait_for_selector('text=No signal to read it'); g.fill('#f-tno', 'OFFLINE-1'); g.fill('#f-lb', '47,000'); g.click('#sheet form>.go'); g.wait_for_timeout(300); assert g.evaluate('sandDb.waiting()') == 1
        c.set_offline(False); g.evaluate("dispatchEvent(new Event('online'))"); until(g, "localStorage['swt-outbox']==='{}'", 40000); until(g, "sandDb.waiting().then(n=>n===0)", 30000)
        assert req('GET', '/api/photo?id=' + pid)[0] == 401 and req('PUT', '/api/photo?id=abcdefgh1', b'not a jpeg' * 30, **{**H, 'content-type': 'image/jpeg'})[0] == 400
        # another person: their own empty app, can't take the name, can't see or touch the first one's data
        c3, g3 = phone(); create(g3, 'DRIVER.ONE'); g3.wait_for_selector('text=is taken'); create(g3, 'driver.two'); saved(g3); g3.click('#signin .go'); g3.wait_for_selector('#view form'); assert 'Moved' not in g3.content()
        k3 = next(k for k in c3.cookies() if 'sand' in k['name']); id3 = g3.evaluate("JSON.parse(localStorage['swt-user']).account"); H3 = {**J, 'x-sand': id3, 'cookie': f"{k3['name']}={k3['value']}"}
        for col in ['sites', 'sites/moved1/items']: assert json.loads(req('GET', '/api/docs?c=' + col, **H3)[1])['docs'] == []
        assert req('PUT', '/api/docs?p=sites/moved1', b'{"name":"theirs"}', **H3)[0] == 200 and json.loads(req('GET', '/api/docs?c=sites', **H)[1])['docs'][0]['data']['name'] == 'Moved Pad'
        assert req('GET', '/api/photo?id=' + pid, **H3)[0] == 404
        assert req('GET', '/api/docs?c=sites', **{**H3, 'x-sand': H['x-sand']})[0] == 401, 'one account’s page with another’s sign-in'
        # deleting an account takes its data and sign-in with it, and only its own
        g3.reload(); g3.wait_for_selector('.silos, #view section'); g3.evaluate('sandDb.account()'); g3.click('[data-to=delete]'); g3.fill('#a-pw', 'not it at all'); g3.click('#signin .go'); g3.wait_for_selector('text=isn’t your current')
        g3.fill('#a-pw', PW); g3.click('#signin .go'); g3.wait_for_selector('#signin h1:has-text("Create")'); assert req('GET', '/api/docs?c=sites', **H3)[0] == 401 and req('GET', '/api/docs?c=sites', **H)[0] == 200
        # forgot the password: the code works once, and signs every device out
        c4, g4 = phone(); g4.wait_for_selector('#signin'); g4.click('[data-to=in]'); g4.click('[data-to=reset]')
        def reset(cd, pw): g4.fill('#a-name', 'driver.one'); g4.fill('#a-code', cd); g4.fill('#a-new', pw); g4.click('#signin .go')
        reset('AAAAA-AAAAA-AAAAA-AAAAA', 'brand new pass'); g4.wait_for_selector('text=recovery code isn’t right'); reset(code.lower().replace('-', ' '), 'brand new pass'); code2 = saved(g4); assert code2 != code
        g4.click('#signin .go'); g4.wait_for_selector('.silos button'); assert req('GET', '/api/docs?c=sites', **H)[0] == 401
        # the first phone is asked to sign in again and keeps its unsaved edit
        g.click('nav [data-id=silos]'); g.click('#view [data-a=order]'); g.click('#sheet form>.go'); g.wait_for_selector('#signin h1:has-text("Sign in")'); login(g, 'brand new pass'); g.wait_for_selector('#signin', state='detached'); until(g, "localStorage['swt-outbox']==='{}'", 40000)
        g4.evaluate("dispatchEvent(new Event('online'))"); until(g4, "document.querySelector('#tot').textContent.includes('3 coming')")
        g.click('nav [data-id=site]'); g.click('[data-a=account]'); g.wait_for_selector('text=Signed in as driver.one'); g.screenshot(path=tmp + '/account.png'); g.click('[data-to=password]'); g.fill('#a-pw', 'brand new pass'); g.fill('#a-new', PW); g.click('#signin .go'); saved(g); g.click('#signin .go'); g.wait_for_selector('#signin', state='detached')
        ck = next(k for k in c.cookies() if 'sand' in k['name']); H['cookie'] = f"{ck['name']}={ck['value']}"; assert req('GET', '/api/docs?c=sites', **H)[0] == 200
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
