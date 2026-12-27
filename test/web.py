"""Runs the whole site (Worker, database, sign-in) on this computer and tries it in a browser: python3 test/web.py"""
import glob, json, os, pathlib, re, shutil, subprocess, tempfile, time, urllib.request, urllib.error
from playwright.sync_api import sync_playwright
ROOT = pathlib.Path(__file__).resolve().parents[1]; U = 'http://localhost:8799'; PW = 'only-for-this-test-123'
tmp = tempfile.mkdtemp()
srv = subprocess.Popen(['npx', 'wrangler', 'dev', '--local', '--port', '8799', '--persist-to', tmp, '--var', 'APP_PASSWORD:' + PW], cwd=ROOT,
                       stdout=open(tmp + '/log', 'w'), stderr=subprocess.STDOUT, start_new_session=True, env={**os.environ, 'WRANGLER_SEND_METRICS': 'false', 'CI': '1'})
def req(m, p, body=None, **h):
    try: r = urllib.request.urlopen(urllib.request.Request(U + p, method=m, data=body, headers=h)); return r.status, r.read().decode(), r.headers
    except urllib.error.HTTPError as e: return e.code, e.read().decode(), e.headers
try:
    for _ in range(60):
        try: req('GET', '/'); break
        except Exception: time.sleep(1)
    J = {'x-sand': '1', 'content-type': 'application/json'}
    assert req('GET', '/api/docs?c=sites')[0] == 401
    assert req('PUT', '/api/docs?p=sites/a', b'{}', **J)[0] == 401
    assert req('POST', '/api/sign-in', json.dumps({'password': PW}).encode())[0] == 403, 'needs the header'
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
        def login(g, pw=PW): g.fill('#pw', pw); g.click('#signin button')
        c, g = phone(); login(g, 'wrong'); g.wait_for_selector('text=isn’t right'); g.screenshot(path=tmp + '/signin.png'); login(g)
        g.wait_for_selector('#view form'); g.screenshot(path=tmp + '/new.png')
        copy = {'sandTracker': 1, 'id': 'moved1', 'site': {'name': 'Moved Pad', 'type': 'Sandmax', 'truckLb': 50000, 'meshes': ['100 mesh', '40/70'], 'created': 5}, 'items': {
            **{f'silo-{i+1}': {'kind': 'silo', 'name': n, 'order': i + 1, 'mesh': '100 mesh', 'baseLb': 90000 * (i + 1), 'baseAt': 5} for i, n in enumerate(['A1', 'A2', 'B1', 'B2'])},
            'well-1': {'kind': 'well', 'name': 'Well <b>1</b>', 'order': 1, 'total': 0, 'now': None, 'plan': []},
            **{f'l{i}': {'kind': 'load', 'silo': 'silo-1', 'mesh': '100 mesh', 'at': 6, 'inAt': 0, 'po': '', 'lb': 0, 'driver': ''} for i in range(3)}}}
        g.click('[data-a=bring]'); g.fill('#f-text', '{"sandTracker":1'); g.click('#sheet .go'); g.wait_for_selector('text=whole copy')
        g.fill('#f-text', json.dumps(copy)); g.click('#sheet .go'); g.wait_for_selector('.silos button'); until(g, "localStorage['swt-outbox']==='{}'")
        assert g.locator('.silos b').all_inner_texts() == ['A1', 'A2', 'B1', 'B2'] and 'Moved Pad' in g.inner_text('#title'); g.wait_for_timeout(300); g.screenshot(path=tmp + '/silos.png')
        # a second device sees it, and sees changes
        c2, g2 = phone(True); login(g2); g2.wait_for_selector('.silos button'); assert '3 coming' in g2.inner_text('.silos')
        g.click('#view [data-a=order]'); g.click('[data-a=plus]'); g.click('#sheet form>.go'); until(g, "localStorage['swt-outbox']==='{}'")
        g2.evaluate("dispatchEvent(new Event('online'))"); until(g2, "document.querySelector('#sub').textContent.includes('5 on the way')"); g2.screenshot(path=tmp + '/dark.png')
        g.click('#toast button'); until(g, "localStorage['swt-outbox']==='{}'"); g2.evaluate("dispatchEvent(new Event('online'))"); until(g2, "document.querySelector('#sub').textContent.includes('3 on the way')")
        # names are text, never markup
        g.click('nav [data-id=wells]'); assert g.locator('h2:has-text("Well <b>1</b>")').count() == 1
        # copy out equals what came in
        g.click('nav [data-id=site]'); g.click('[data-a=copySite]'); out = json.loads(g.input_value('#f-out')); assert out == copy, out; g.click('[data-a=close]')
        # no signal: opens with the last numbers, keeps a new order, saves it later
        g.evaluate('navigator.serviceWorker.ready.then(()=>1)'); g.reload(); g.wait_for_selector('.silos button'); g.wait_for_timeout(500)
        c.set_offline(True); g.reload(); g.wait_for_selector('.silos button'); assert g.locator('#signin').count() == 0
        g.click('#view [data-a=order]'); g.click('#sheet form>.go'); g.wait_for_selector('text=Not saved yet'); assert '4 on the way' in g.inner_text('#sub')
        g.reload(); g.wait_for_selector('.silos button'); assert '4 on the way' in g.inner_text('#sub')
        c.set_offline(False); g.evaluate("dispatchEvent(new Event('online'))"); until(g, "localStorage['swt-outbox']==='{}'", timeout=40000)
        g2.evaluate("dispatchEvent(new Event('online'))"); until(g2, "document.querySelector('#sub').textContent.includes('4 on the way')")
        ck = next(k for k in c.cookies() if 'sand' in k['name']); assert ck['httpOnly'] and ck['secure'] and ck['sameSite'] == 'Strict'
        H = {**J, 'cookie': f"{ck['name']}={ck['value']}"}
        assert req('GET', '/api/docs?c=sites', **H)[0] == 200
        for bad in ['sessions/x', 'sites/a/other/b', 'sites', 'sites/a/items/../x']: assert req('PUT', '/api/docs?p=' + bad, b'{}', **H)[0] == 400, bad
        assert req('PUT', '/api/docs?p=sites/a', b'[1]', **H)[0] == 400
        # signing out ends the session itself and clears the phone
        g.click('nav [data-id=site]'); g.click('[data-a=signOut]'); g.wait_for_selector('#signin'); assert req('GET', '/api/docs?c=sites', **H)[0] == 401 and 'Moved' not in g.evaluate('JSON.stringify(localStorage)')
        assert not errs, errs; b.close()
    codes = [req('POST', '/api/sign-in', b'{"password":"nope"}', **J)[0] for _ in range(12)]; assert codes == [401] * 10 + [429] * 2, codes
    assert req('POST', '/api/sign-in', json.dumps({'password': PW}).encode(), **J)[0] == 429
    print('web ok, pictures in', tmp)
except Exception: print(open(tmp + '/log').read()[-1500:]); raise
finally: os.killpg(srv.pid, 15)
