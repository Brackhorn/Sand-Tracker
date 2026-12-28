"""Phone alerts end to end on this computer: signing up a phone, what each change sends, and that only that phone can read it: python3 test/alerts.py"""
import base64, glob, json, os, pathlib, re, subprocess, tempfile, time, urllib.request, urllib.error
from cryptography.hazmat.primitives.asymmetric import ec, utils
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
ROOT = pathlib.Path(__file__).resolve().parents[1]; U = 'http://localhost:8798'; tmp = tempfile.mkdtemp()
cfg = json.loads(re.sub(r'^\s*//.*$', '', (ROOT / 'wrangler.jsonc').read_text(), flags=re.M)); [cfg.pop(k) for k in ('ai', 'routes', 'triggers')]; cfg['main'] = 'test-alerts-worker.js'; cfg['services'] = []
(ROOT / 'test-alerts-worker.js').write_text('''import app from './src/worker.js';
const real = globalThis.fetch, got = []; let status = 201;
globalThis.fetch = async (u, o) => { const h = new URL(String(u?.url || u)).hostname; if (!/push\\.apple|googleapis/.test(h)) return real(u, o); got.push({ url: String(u), h: o.headers, body: btoa(String.fromCharCode(...new Uint8Array(o.body))) }); return new Response('', { status }); };
export default { async fetch(r, e, c) { const u = new URL(r.url); if (u.pathname === '/api/t-got') { const l = got.splice(0); return Response.json(l); } if (u.pathname === '/api/t-status') { status = +u.searchParams.get('s'); return new Response('ok'); } if (u.pathname === '/api/t-cron') { await app.scheduled({}, e); return new Response('ok'); } return app.fetch(r, e, c); } };''')
(ROOT / 'test-alerts.json').write_text(json.dumps(cfg))
srv = subprocess.Popen(['npx', 'wrangler', 'dev', '--config', 'test-alerts.json', '--local', '--port', '8798', '--persist-to', tmp], cwd=ROOT, stdout=open(tmp + '/log', 'w'), stderr=subprocess.STDOUT, start_new_session=True, env={**os.environ, 'WRANGLER_SEND_METRICS': 'false', 'CI': '1'})
def req(m, p, body=None, **h):
    try: r = urllib.request.urlopen(urllib.request.Request(U + p, method=m, data=None if body is None else json.dumps(body).encode(), headers=h)); return r.status, r.read().decode(), r.headers
    except urllib.error.HTTPError as e: return e.code, e.read().decode(), e.headers
b64 = lambda b: base64.urlsafe_b64encode(b).rstrip(b'=').decode(); un = lambda t: base64.urlsafe_b64decode(t + '=' * (-len(t) % 4)); RAW = (serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
class Phone:
    def __init__(s, n, host='web.push.apple.com'): s.k = ec.generate_private_key(ec.SECP256R1()); s.a = os.urandom(16); s.url = f'https://{host}/{n}'; s.pub = s.k.public_key().public_bytes(*RAW); s.sub = {'endpoint': s.url, 'keys': {'p256dh': b64(s.pub), 'auth': b64(s.a)}}
    def read(s, m, key):
        d = base64.b64decode(m['body']); salt, them, ct = d[:16], d[21:86], d[86:]; assert d[16:21] == b'\0\0\x10\0A' and m['h']['Content-Encoding'] == 'aes128gcm'
        t, k = re.fullmatch(r'vapid t=(\S+), k=(\S+)', m['h']['Authorization']).groups(); assert k == key; h, c, g = t.split('.'); sig = un(g); ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), un(k)).verify(utils.encode_dss_signature(int.from_bytes(sig[:32], 'big'), int.from_bytes(sig[32:], 'big')), f'{h}.{c}'.encode(), ec.ECDSA(hashes.SHA256()))
        c = json.loads(un(c)); assert c['aud'] == s.url[:s.url.index('/', 8)] and time.time() < c['exp'] < time.time() + 86400
        f = lambda salt, key, info, n: HKDF(hashes.SHA256(), n, salt, info).derive(key)
        ikm = f(s.a, s.k.exchange(ec.ECDH(), ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), them)), b'WebPush: info\0' + s.pub + them, 32); p = AESGCM(f(salt, ikm, b'Content-Encoding: aes128gcm\0', 16)).decrypt(f(salt, ikm, b'Content-Encoding: nonce\0', 12), ct, None); assert p[-1] == 2; return json.loads(p[:-1])
try:
    for _ in range(60):
        try: req('GET', '/'); break
        except Exception: time.sleep(1)
    J = {'x-sand': 'new', 'content-type': 'application/json'}
    def account(n):
        s, t, h = req('POST', '/api/create', {'name': n, 'key': 'ab' * 32}, **J); assert s == 200, t; o = json.loads(t); H = {'x-sand': o['account'], 'content-type': 'application/json', 'cookie': h['set-cookie'].split(';')[0]}; assert req('PUT', '/api/profile', {'name': n.title(), 'job': 'coordinator'}, **H)[0] == 200; return H
    A, B, X = account('boss'), account('ann'), account('other'); now = lambda: int(time.time() * 1000)
    put = lambda k, o, H=A, s='pad': req('PUT', f'/api/docs?p=sites/{s}' + (f'/items/{k}' if k else ''), o, **H)
    assert put('', {'name': 'P', 'type': 'Sandmax', 'truckLb': 50000, 'meshes': ['100 mesh', '40/70'], 'coneLb': 0, 'created': 1})[0] == 200
    T = now()
    for i, (n, m, l) in enumerate([('A1', '100 mesh', 209698), ('A2', '40/70', 202215), ('B1', '100 mesh', 382210), ('B2', '40/70', 194805)], 1): put(f'silo-{i}', {'kind': 'silo', 'name': n, 'mesh': m, 'order': i, 'baseLb': l, 'baseAt': T})
    put('red', {'kind': 'well', 'name': 'Red', 'order': 1, 'plan': []}); al = lambda H, **b: (lambda r: (r[0], json.loads(r[1])))(req('POST', '/api/alerts', b, **H))
    tok = json.loads(req('POST', '/api/invite', {'site': 'pad', 'role': 'operator'}, **A)[1])['token']; s, t, _ = req('POST', '/api/join', {'token': tok}, **B); assert s == 200, t; SB = json.loads(t)['site']
    key = al(A, do='key')[1]['key']; assert len(un(key)) == 65 and al(B, do='key')[1]['key'] == key; pa, pb = Phone('a'), Phone('b', 'fcm.googleapis.com'); Z = 'America/Chicago'; ALL = ['stage', 'swap', 'low', 'over', 'order', 'truck']
    assert al(A, do='get', site='pad', sub=pa.sub)[1]['picks'] is None and al(A, do='set', site='pad', sub=pa.sub, picks=ALL + ['junk'], tz=Z)[1]['picks'] == ALL and al(B, do='set', site=SB, sub=pb.sub, picks=['stage', 'truck'], tz='Nope/Zone')[0] == 200
    assert al(X, do='set', site=SB, sub=pb.sub, picks=ALL)[0] == 403 and al(A, do='set', site='pad', sub=Phone('z', 'evil.example.com').sub, picks=ALL)[0] == 400 and req('POST', '/api/alerts', {'do': 'key'}, **J)[0] == 401 and al(B, do='due', site=SB, due=None)[0] == 403
    def heard(wait=5.2):
        time.sleep(wait); l = json.loads(req('GET', '/api/t-got')[1]); return sorted((m['url'][-1], *[(pa if m['url'] == pa.url else pb).read(m, key)[k] for k in ('title', 'body')]) for m in l)
    assert al(A, do='test', site='pad', sub=pa.sub)[0] == 200 and heard(0) == [('a', 'Alerts are working', 'This is what one looks like.')]
    # a stage starts: everyone but the one who did it, once, and in their own time
    st = {'kind': 'stage', 'well': 'red', 'n': 79, 'start': now() - 60000, 'end': 0, 'plan': [{'mesh': '100 mesh', 'lb': 233150}, {'mesh': '40/70', 'lb': 233475}], 'on': [{'silo': 'silo-1', 'at': now() - 60000}]}
    put('s', st); h = heard(); assert len(h) == 1 and h[0][:2] == ('b', 'Red started, stage 79') and re.fullmatch(r'Started at \d+:\d\d [AP]M, pulling from A1\.', h[0][2]), h
    put('s', st); assert heard() == []
    # a swap, with what the last silo ran; low while it's pulled from; and a truck that would overfill one
    co = json.loads(req('POST', '/api/invite', {'site': 'pad', 'role': 'coordinator'}, **A)[1])['token']; C = account('cal'); s, t, _ = req('POST', '/api/join', {'token': co}, **C); assert s == 200, t; SC = json.loads(t)['site']; pc = lambda k, o: put(k, o, C, SC)
    st['on'].append({'silo': 'silo-2', 'at': now()}); assert pc('s', st)[0] == 200; pc('d', {'kind': 'draw', 'stage': 's', 'well': 'red', 'silo': 'silo-1', 'mesh': '100 mesh', 'lb': 84638, 'at': now(), 'turn': 0}); assert heard() == [('a', 'Swapped to A2 on Red', 'A1 ran 84,638 lb.')]
    pc('silo-2', {'kind': 'silo', 'name': 'A2', 'mesh': '40/70', 'order': 2, 'baseLb': 41048, 'baseAt': now()}); assert heard() == [('a', 'A2 is getting low', 'About 41,000 lb left and they’re pulling from it.')]; req('GET', '/api/t-cron'); assert heard(0) == []
    pc('l1', {'kind': 'load', 'silo': 'silo-3', 'mesh': '100 mesh', 'at': now(), 'inAt': 0, 'lb': 0}); assert heard() == [('a', 'B1 is almost full', 'One more truck would put it over 215 tons. Send it to A1.')]
    pc('l2', {'kind': 'load', 'silo': 'silo-3', 'mesh': '100 mesh', 'at': now() + 5, 'inAt': 0, 'lb': 0, 'hold': 'after Black'}); assert heard() == []
    pc('l1', {'kind': 'load', 'silo': 'silo-1', 'mesh': '100 mesh', 'at': now(), 'inAt': now(), 'lb': 48300, 'tno': '777'}); h = heard(); assert h == [('a', 'Truck unloaded into A1', '48,300 lb of 100 mesh. Ticket 777.'), ('b', 'Truck unloaded into A1', '48,300 lb of 100 mesh. Ticket 777.')], h
    # when to order
    due = {'by': now() + 20 * 60000, 'n': 9, 'mesh': '100 mesh', 'well': 'Blue', 'room': 'A1 has room for 2 now.', 'key': 'k1'}; assert al(C, do='due', site=SC, due={**due, 'by': now() + 3 * 3600000})[0] == 200; req('GET', '/api/t-cron'); assert heard(0) == []
    al(C, do='due', site=SC, due=due); req('GET', '/api/t-cron'); h = heard(0); assert len(h) == 1 and h[0][1] == 'Order 9 trucks of 100 mesh' and re.fullmatch(r'By \d+:\d\d [AP]M, so they’re here for Blue\. A1 has room for 2 now\.', h[0][2]), h; req('GET', '/api/t-cron'); assert heard(0) == []
    # the end, one that ends by itself, someone taken off the pad, and a phone that turned alerts off
    pc('s', {**st, 'end': now()}); h = heard(); assert [x[0] for x in h] == ['a', 'b'] and h[0][1] == 'Red ended, stage 79' and h[0][2].startswith('Ran '), h
    put('s2', {'kind': 'stage', 'well': 'red', 'n': 80, 'start': now() - 9000, 'end': 0, 'plan': [], 'autoEnd': now() - 1000}); heard(); req('GET', '/api/t-cron'); h = heard(0); assert len(h) == 2 and h[0][1] == 'Red ended, stage 80' and 'ended by itself' in h[0][2], h
    who = json.loads(req('GET', '/api/people?s=pad', **A)[1])['people']; req('POST', '/api/remove', {'site': 'pad', 'id': next(p['id'] for p in who if p['user'] == 'ann')}, **A)
    pc('l3', {'kind': 'load', 'silo': 'silo-1', 'mesh': '100 mesh', 'at': now(), 'inAt': now(), 'lb': 48300}); assert [x[0] for x in heard()] == ['a']
    req('GET', '/api/t-status?s=410'); assert al(A, do='test', site='pad', sub=pa.sub)[0] == 502; req('GET', '/api/t-got'); req('GET', '/api/t-status?s=201'); assert al(A, do='get', site='pad', sub=pa.sub)[1]['picks'] is None
    al(A, do='set', site='pad', sub=pa.sub, picks=['truck'], tz=Z); assert al(X, do='key')[0] == 200; al(A, do='off', site='pad', sub=pa.sub); pc('l4', {'kind': 'load', 'silo': 'silo-1', 'mesh': '100 mesh', 'at': now(), 'inAt': now(), 'lb': 1}); assert heard() == []
    # the page: what it shows, turning on, a pick, a test, and off (the browser's own push service can't be reached here, so that part is stood in for)
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        ex = glob.glob('/opt/pw-browsers/chromium-*/chrome-linux*/chrome'); b = p.chromium.launch(executable_path=ex[0] if ex else None); c = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=3); n, v = A['cookie'].split('=', 1)
        c.add_init_script(f"localStorage.setItem('swt-user',JSON.stringify({{account:'{A['x-sand']}',name:'boss'}}));Notification.requestPermission=async()=>'granted';Object.defineProperty(Notification,'permission',{{get:()=>'granted'}});let s=null;const S={json.dumps(pa.sub)};PushManager.prototype.getSubscription=async()=>s;PushManager.prototype.subscribe=async o=>{{window.gotKey=o.applicationServerKey.length;return s={{toJSON:()=>S,unsubscribe:async()=>{{s=null}}}}}}")
        c.add_cookies([{'name': n, 'value': v, 'domain': 'localhost', 'path': '/', 'secure': True, 'httpOnly': True, 'sameSite': 'Strict'}]); g = c.new_page(); g.set_default_timeout(8000); errs = []; g.on('pageerror', lambda e: errs.append(str(e))); g.goto(U); g.wait_for_timeout(3000); g.screenshot(path=tmp + '/first.png'); g.wait_for_selector('.silos button'); g.click('nav [data-id=site]'); g.click('[data-a=alerts]'); g.wait_for_selector('[data-a=alertGo]')
        assert g.evaluate("[...document.querySelectorAll('[data-al]')].filter(x=>x.checked).map(x=>x.dataset.al)") == ['stage', 'low', 'over', 'order']; g.wait_for_timeout(300); g.screenshot(path=tmp + '/alerts.png'); g.click('[data-a=alertGo]'); g.wait_for_selector('[data-a=alertTest]'); assert g.evaluate('gotKey') == 65; g.click('[data-al=truck]'); g.wait_for_timeout(500)
        assert al(A, do='get', site='pad', sub=pa.sub)[1]['picks'] == ['stage', 'low', 'over', 'order', 'truck']; g.click('[data-a=alertTest]'); g.wait_for_selector('#toast:has-text("Sent.")'); assert heard(0)[0][1] == 'Alerts are working'; g.click('[data-a=alertOff]'); g.wait_for_selector('[data-a=alertGo]'); assert al(A, do='get', site='pad', sub=pa.sub)[1]['picks'] is None and not errs, errs; b.close()
    print('alerts ok', tmp)
except Exception: print(open(tmp + '/log').read()[-1500:]); raise
finally:
    os.killpg(srv.pid, 15); [(ROOT / f).unlink(missing_ok=True) for f in ('test-alerts-worker.js', 'test-alerts.json')]
