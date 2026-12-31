// Saving for sandtracker.bid: accounts, and a store the app uses like a database.
// Each collection is kept on the phone too, so the app opens with the last numbers when there's no signal.
{
const get = k => { try { return JSON.parse(localStorage.getItem(k)); } catch { return null; } };
const put = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch {} };
const cols = {};
let shelf = null, asking = false, me = get('swt-user'); // {account, name}: whose data this phone holds
const forget = () => { shelf?.close(); shelf = null; try { indexedDB.deleteDatabase('sand'); } catch {} for (const k of Object.keys(localStorage)) if (k.startsWith('swt-')) localStorage.removeItem(k); };

async function call(method, path, body) {
  const raw = body instanceof Blob;
  let r;
  try { r = await fetch('/api/' + path, { method, headers: { 'x-sand': me?.account || 'new', ...(body ? { 'content-type': raw ? 'image/jpeg' : 'application/json' } : {}) }, body: raw ? body : body && JSON.stringify(body), signal: AbortSignal.timeout(raw ? 60000 : 15000) }); }
  catch { throw { code: 'unavailable', message: 'No connection. Try again when you have signal.' }; }
  const o = await r.json().catch(() => ({}));
  if (r.ok) return o;
  if (r.status === 401 && !['create', 'sign-in', 'reset', 'peek', 'reset-peek', 'reset-use'].includes(path)) ask();
  throw { code: r.status === 403 ? 'denied' : 'unavailable', status: r.status, message: o.error || 'Something went wrong. Try again.', pad: o.pad, role: o.role };
}
// The password stays on the phone. What's sent is a key that takes real work to make from it, so guessing is slow.
async function key(name, password) {
  const e = new TextEncoder(), k = await crypto.subtle.importKey('raw', e.encode(password), 'PBKDF2', false, ['deriveBits']);
  const b = await crypto.subtle.deriveBits({ name: 'PBKDF2', hash: 'SHA-256', salt: e.encode('sandtracker.bid ' + name.trim().toLowerCase()), iterations: 600000 }, k, 256);
  return [...new Uint8Array(b)].map(x => x.toString(16).padStart(2, '0')).join('');
}

const field = (id, label, type, auto, hint = '') => `<label for="${id}">${label}${hint ? `<small>${hint}</small>` : ''}<input id="${id}" name="${id}" type="${type}" autocomplete="${auto}" autocapitalize="none" spellcheck="false" required></label>`;
const NEW = () => field('a-new', me && !asking ? 'New password' : 'Password', 'password', 'new-password', '10 characters or more');
const ROLE = { coordinator: 'a coordinator', operator: 'an operator', solaris: 'a Solaris tech', sandmax: 'a Sandmax tech', engineer: 'an engineer', management: 'management' };
const REAL = () => field('a-real', 'Your name', 'text', 'name', 'First and last. People on the pad see it').replace('autocapitalize="none"', 'autocapitalize="words" maxlength="60"');
const isName = n => /\p{L}.*\p{L}/u.test(n);
let naming = null; // who still has to say their name: {pad, role, token when they're joining}
const invited = () => invite ? `<p class="inv"></p>` : '';
const forms = {
  create: () => ['Create your account', invited() + (invite && !invite.board ? REAL() : '') + field('a-name', 'Username', 'text', 'username') + NEW(), 'Create account', [['in', 'I already have an account']]],
  name: () => ['What’s your name?', '<p id="a-why"></p>' + REAL(), naming.token ? 'Join' : 'Save', naming.token ? [['later', 'Not now']] : [['out', 'Sign out']]],
  in: () => ['Sign in', invited() + field('a-name', 'Username', 'text', 'username') + field('a-pw', 'Password', 'password', 'current-password'), 'Sign in', [['create', 'Create an account'], ['reset', 'I forgot my password']]],
  reset: () => ['Reset your password', field('a-name', 'Username', 'text', 'username') + field('a-code', 'Recovery code', 'text', 'off', 'You got it when you made your account. Lost it? Ask whoever runs this site for a reset link') + NEW(), 'Set new password', [['in', 'Back to sign in']]],
  fresh: () => ['Pick a new password', '<p id="a-for"></p>' + NEW() + '<p>Your old password stops working and your other devices are signed out.</p>', 'Set new password', [['stop', 'Not now']]],
  account: () => ['Your account', '<p id="a-who"></p>', '', [['password', 'Change password'], ['delete', 'Delete account'], ['', 'Close']]],
  password: () => ['Change password', field('a-pw', 'Current password', 'password', 'current-password') + NEW() + '<p>Your other devices will be signed out.</p>', 'Change password', [['account', 'Back']]],
  delete: () => ['Delete account', '<p>This deletes your account and every site, well and truck in it. Anyone you invited loses those pads too. It can’t be undone.</p>' + field('a-pw', 'Password', 'password', 'current-password'), 'Delete everything', [['account', 'Back']]],
};
let panel, renew = null, hold = false; // a reset link that was opened: {token, name}; while its page is up, the sign-in page waits
function show(name) {
  if (name === 'stop') { renew = null; note('reset'); name = asking || !me ? 'in' : ''; }
  if (name === 'later') { naming = null; dropInvite(); name = ''; }
  if (name === 'out') { window.sandDb.signOut().catch(x => { const e = panel?.querySelector('[role=alert]'); if (e) e.textContent = x.message; }); return; }
  if (name !== 'fresh' && name !== 'account') hold = false;
  if (!name) { panel?.remove(); panel = null; return; }
  if (!panel) { panel = document.createElement('div'); panel.id = 'signin'; document.body.append(panel); }
  const [title, body, go, links] = forms[name]();
  panel.innerHTML = `<form novalidate><h1>${title}</h1>${body}<p role="alert"></p>${go ? `<button class="go">${go}</button>` : ''}${links.map(([to, t]) => `<button type="button" data-to="${to}">${t}</button>`).join('')}<p class="sm dim own">© 2026 Brackhorn. All rights reserved.</p></form>`;
  const f = panel.firstChild, p = f.querySelector('[role=alert]'), b = f.querySelector('.go'), v = id => f.elements[id]?.value || '';
  if (f.querySelector('.inv')) f.querySelector('.inv').textContent = `${invite.by} invited you to ${invite.pad} as ${ROLE[invite.role]}. ${name === 'create' ? 'Create an account to see it, or sign in if you have one.' : 'Sign in to see it.'}`;
  if (f.querySelector('#a-who')) f.querySelector('#a-who').textContent = 'Signed in as ' + (me?.name || '');
  if (f.querySelector('#a-for')) f.querySelector('#a-for').textContent = `This is for the account ${renew.name}.${me && me.name !== renew.name ? ` You’re signed in here as ${me.name}, and this will sign you out of that.` : ''}`;
  if (f.querySelector('#a-why')) f.querySelector('#a-why').textContent = `${naming.token ? 'You’re joining' : 'You’re on'} ${naming.pad} as ${ROLE[naming.role]}. Put in your name so the crew knows who you are.`;
  if (f.elements['a-name'] && me) f.elements['a-name'].value = me.name;
  for (const x of f.querySelectorAll('[data-to]')) x.onclick = () => show(x.dataset.to);
  f.onsubmit = async e => {
    e.preventDefault(); e.stopPropagation(); if (b.disabled) return;
    p.textContent = '';
    const real = v('a-real').replace(/\s+/g, ' ').trim();
    if (f.elements['a-real'] && !isName(real)) return p.textContent = 'Enter your name.';
    if (name === 'name') {
      b.disabled = true; b.textContent = 'One moment…';
      try {
        if (naming.token) { note('name', real); await join(naming.token); return; }
        const r = await call('PUT', 'profile', { ...get('swt-profile'), name: real }); put('swt-profile', r.profile); naming = null; show(''); dispatchEvent(new Event('sand-profile'));
      } catch (x) { p.textContent = x.message; b.disabled = false; b.textContent = go; }
      return;
    }
    if (real) note('name', real); // kept for this tab until they're on the pad
    const who = name === 'fresh' ? renew.name : v('a-name') || me?.name || '', pw = v('a-pw'), fresh = v('a-new');
    if (f.elements['a-name'] && !who.trim()) return p.textContent = 'Enter a username.';
    if (f.elements['a-new'] && fresh.length < 10) return p.textContent = 'Use at least 10 characters for the password.';
    b.disabled = true; b.textContent = 'One moment…';
    try {
      const k = pw && await key(who, pw), n = fresh && await key(who, fresh);
      const r = await call('POST', { create: 'create', in: 'sign-in', reset: 'reset', password: 'password', delete: 'delete', fresh: 'reset-use' }[name],
        { name: who, key: name === 'in' ? k : n, old: k, code: v('a-code'), ...(name === 'fresh' ? { token: renew.token } : {}) });
      renew = null; note('reset');
      if (name === 'delete') { forget(); location.reload(); return; }
      entered(r);
    } catch (x) { p.textContent = x.message || 'Something went wrong. Try again.'; b.disabled = false; b.textContent = go; }
  };
  f.querySelector('input')?.focus();
}
function entered(r) {
  const other = me?.account !== r.account; // someone else, or a first sign-in: nothing kept on this phone is theirs
  if (other) forget();
  me = { account: r.account, name: r.name }; put('swt-user', me);
  const go = () => { if (other) { location.reload(); return; } show(''); asking = false; for (const c in cols) cols[c].poll(); dispatchEvent(new Event('online')); if (invite) joinNow(); };
  if (invite) note('ok', 1);
  if (!r.code) return go();
  panel.innerHTML = `<form><h1>Save your recovery code</h1><p>If you forget your password, this is the only way back in. Take a screenshot or put it in your notes.</p><p id="a-codeis"></p><button type="button" id="a-copy">Copy code</button><button class="go">I saved it</button></form>`;
  panel.querySelector('#a-codeis').textContent = r.code;
  panel.querySelector('#a-copy').onclick = e => navigator.clipboard.writeText(r.code).then(() => e.target.textContent = 'Copied', () => e.target.textContent = 'Press and hold the code to copy it');
  panel.firstChild.onsubmit = e => { e.preventDefault(); e.stopPropagation(); go(); };
}
function ask() { if (asking) return; asking = true; if (!hold) show(me ? 'in' : 'create'); }

// An invite link is sandtracker.bid/#join=<secret>. The part after # never goes to a server by itself, and it's taken out of
// the address right away. It's kept for this tab only, through making an account.
const note = (k, v) => { try { v == null ? sessionStorage.removeItem('join-' + k) : sessionStorage.setItem('join-' + k, JSON.stringify(v)); } catch {} };
const noted = k => { try { return JSON.parse(sessionStorage.getItem('join-' + k)); } catch { return null; } };
const secret = t => /(?:#join=|^\s*)([0-9a-f]{32})\s*$/.exec(String(t || ''))?.[1];
let invite = noted('invite');
const dropInvite = () => { invite = null; note('invite'); note('ok'); };
async function join(token) {
  let r;
  try { r = await call('POST', 'join', { token, name: noted('name') || '' }); }
  catch (x) { if (x.status !== 428) throw x; naming = { token, pad: x.pad, role: x.role }; note('name'); show('name'); return; } // they have to say who they are first
  note('name'); dropInvite();
  try { localStorage.setItem('swt-site', JSON.stringify(r.site)); sessionStorage.setItem('joined', JSON.stringify(r)); } catch {}
  location.reload();
}
async function joinNow() { try { await join(invite.token); } catch (x) { if (x.status !== 401) { const m = x.message; if (x.status) dropInvite(); tell(m); } } }
function tell(text, go, yes) { // a small full-screen message, with a yes when there's something to agree to
  show('account'); panel.innerHTML = `<form><h1>${yes ? 'You’re invited' : 'Invite'}</h1><p></p>${yes ? `<button class="go">${go}</button>` : ''}<button type="button">${yes ? 'Not now' : 'Close'}</button></form>`;
  const f = panel.firstChild; f.querySelector('p').textContent = text; f.querySelector('[type=button]').onclick = () => { dropInvite(); show(asking ? (me ? 'in' : 'create') : ''); };
  f.onsubmit = e => { e.preventDefault(); e.stopPropagation(); if (yes) { f.querySelector('.go').disabled = true; yes(); } };
}
async function opened() {
  // a reset link is sandtracker.bid/#reset=<secret>, handled like an invite's
  const back = /^#reset=([0-9a-f]{32})\s*$/.exec(location.hash)?.[1]; if (back) note('reset', back);
  if (location.hash.startsWith('#reset=')) history.replaceState(null, '', location.pathname);
  if (noted('reset')) {
    hold = true;
    try { renew = { ...await call('POST', 'reset-peek', { token: noted('reset') }), token: noted('reset') }; return show('fresh'); }
    catch (x) { if (x.status && x.status !== 429) note('reset'); tell(x.message); panel.querySelector('h1').textContent = 'Password reset'; return; }
  }
  const fresh = secret(location.hash), token = fresh || noted('token'); if (fresh) note('token', fresh); // kept until it's been looked up, so a reload or no signal doesn't lose it
  if (location.hash.startsWith('#join=')) history.replaceState(null, '', location.pathname);
  if (token) {
    try { invite = { ...await call('POST', 'peek', { token }), token }; note('invite', invite); note('ok'); note('token'); }
    catch (x) { if (x.status && x.status !== 429) note('token'); return tell(x.message); }
  }
  if (!invite) return;
  if (asking || !me) { asking = true; return show(me ? 'in' : 'create'); }
  if (noted('ok')) return joinNow();
  tell(`${invite.by} invited you to ${invite.pad} as ${ROLE[invite.role]}. You’re signed in as ${me.name}.`, 'Join ' + (invite.pad.length < 24 ? invite.pad : 'this pad').replace(/[&<>"]/g, ''), joinNow);
}
addEventListener('hashchange', opened);

function collection(name) {
  if (cols[name]) return cols[name];
  const key = 'swt-saved:' + name, saved = get(key) || { rev: 0, docs: {} }, all = () => ({ ...saved.docs, ...saved.shared }), revs = {}, subs = new Set();
  let live = false, busy = false, again = false;
  const snap = () => ({ docs: Object.entries(all()).map(([id, v]) => ({ id, data: () => v })), metadata: { fromCache: !live } });
  const tell = () => subs.forEach(f => f(snap()));
  const c = cols[name] = {
    apply(id, data, rev) { if (rev < (revs[id] || 0)) return false; revs[id] = rev; if (id.startsWith('shr_') && name === 'sites') { if (data) (saved.shared ||= {})[id] = data; return true; } if (data) saved.docs[id] = data; else delete saved.docs[id]; return true; },
    wrote(id, data, rev) { if (c.apply(id, data, rev)) { put(key, saved); tell(); } },
    async poll() {
      if (busy) { again = true; return; } busy = true;
      try {
        let changed = !live, r;
        do { r = await call('GET', `docs?c=${encodeURIComponent(name)}&since=${saved.rev}`);
          for (const d of r.docs) { if (c.apply(d.id, d.data, d.rev)) changed = true; saved.rev = d.rev; } } while (r.more);
        if (r.shared) {
          const was = JSON.stringify(saved.shared || {}), gone = Object.keys(saved.shared || {}).filter(id => !r.shared.some(d => d.id === id));
          for (const id of gone) { delete saved.shared[id]; try { localStorage.removeItem(`swt-saved:sites/${id}/items`); } catch {} }
          for (const d of r.shared) c.apply(d.id, d.data, d.rev);
          if (JSON.stringify(saved.shared || {}) !== was) changed = true;
        }
        live = true; if (changed) { put(key, saved); tell(); }
      } catch {} finally { busy = false; }
      if (again) { again = false; c.poll(); }
    },
    onSnapshot(f) { subs.add(f); if (live || Object.keys(all()).length) queueMicrotask(() => subs.has(f) && f(snap())); c.poll(); return () => subs.delete(f); },
    used: () => subs.size > 0,
  };
  return c;
}
const pollAll = () => { if (!document.hidden && !asking) for (const c in cols) if (cols[c].used()) cols[c].poll(); };
setInterval(pollAll, 8000); addEventListener('online', pollAll); document.addEventListener('visibilitychange', pollAll);

// Ticket photos wait on the phone (IndexedDB) until they're saved online, so no signal at the pad doesn't lose one.
const wait = r => new Promise((ok, no) => { r.onsuccess = () => ok(r.result); r.onerror = () => no(r.error); });
async function photos(mode, f) {
  if (!shelf) { const r = indexedDB.open('sand', 1); r.onupgradeneeded = () => r.result.createObjectStore('photos'); shelf = await wait(r); shelf.onversionchange = () => { shelf?.close(); shelf = null; }; }
  return wait(f(shelf.transaction('photos', mode).objectStore('photos')));
}
let sending = false;
async function sendPhotos() {
  if (sending || !me || asking) return; sending = true;
  try {
    for (const id of await photos('readonly', s => s.getAllKeys())) {
      const p = await photos('readonly', s => s.get(id)); if (!p || p.account !== me.account) continue;
      await call('PUT', `photo?id=${id}&s=${p.site || ''}`, new Blob([p.data], { type: 'image/jpeg' })).catch(x => { if (x.code !== 'denied') throw x; }); await photos('readwrite', s => s.delete(id));
    }
  } catch {} finally { sending = false; }
}
setInterval(sendPhotos, 20000); addEventListener('online', sendPhotos); setTimeout(sendPhotos, 1500);
// Big enough to read small print, small enough to send from a pad
async function shrink(file) {
  let img; const url = URL.createObjectURL(file);
  try { img = new Image(); img.src = url; await img.decode(); } catch { throw { message: 'That picture didn’t open. Try taking it again.' }; } finally { setTimeout(() => URL.revokeObjectURL(url), 5000); }
  const k = Math.min(1, 1800 / Math.max(img.naturalWidth, img.naturalHeight)), c = document.createElement('canvas');
  c.width = Math.round(img.naturalWidth * k); c.height = Math.round(img.naturalHeight * k); c.getContext('2d').drawImage(img, 0, 0, c.width, c.height);
  return new Promise((ok, no) => c.toBlob(b => b ? ok(b) : no({ message: 'That picture didn’t open. Try taking it again.' }), 'image/jpeg', .82));
}

// The lit red sign on a silo is a small part of a photo taken from the ground. This finds it by its glow and cuts out the panel
// around it, big enough to read. Nothing red and sign-shaped means no crop, and the whole picture is read.
async function findSign(file) {
  if (/png/i.test(file.type)) return null; // a screenshot
  const url = URL.createObjectURL(file), img = new Image();
  try { img.src = url; await img.decode(); } catch { return null; } finally { setTimeout(() => URL.revokeObjectURL(url), 5000); }
  const W = img.naturalWidth, H = img.naturalHeight, k = 400 / Math.max(W, H), c = document.createElement('canvas'), w = c.width = Math.round(W * k), h = c.height = Math.round(H * k), x = c.getContext('2d', { willReadFrequently: true });
  x.drawImage(img, 0, 0, w, h); const d = x.getImageData(0, 0, w, h).data, lit = new Uint8Array(w * h);
  for (let i = 0; i < w * h; i++) { const r = d[i * 4], g = d[i * 4 + 1], b = d[i * 4 + 2]; lit[i] = r > 170 && r > g * 1.7 && r > b * 1.7 ? 1 : 0; }
  let best = null; const stack = []; // the biggest patch of glow, joining what's within 2 dots
  for (let s = 0; s < w * h; s++) if (lit[s] === 1) {
    let n = 0, a = w, e = 0, t = h, m = 0; stack.push(s); lit[s] = 2;
    while (stack.length) { const p = stack.pop(), px = p % w, py = (p - px) / w; n++; a = Math.min(a, px); e = Math.max(e, px); t = Math.min(t, py); m = Math.max(m, py);
      for (let dy = -2; dy <= 2; dy++) for (let dx = -2; dx <= 2; dx++) { const qx = px + dx, qy = py + dy; if (qx >= 0 && qy >= 0 && qx < w && qy < h && lit[qy * w + qx] === 1) { lit[qy * w + qx] = 2; stack.push(qy * w + qx); } } }
    if (!best || n > best.n) best = { n, x: a, y: t, w: e - a + 1, h: m - t + 1 };
  }
  if (!best || best.w < 12 || best.w > w * .8 || best.w < best.h * 1.3 || best.w > best.h * 9 || best.n < best.w * best.h * .3) return null;
  let white = 0; // the sign has bright numbers in it; a plain red block or button on a computer screen doesn't
  for (let j = best.y; j < best.y + best.h; j++) for (let i = best.x; i < best.x + best.w; i++) { const p = (j * w + i) * 4; if (d[p] > 190 && d[p + 1] > 90 && d[p + 2] > 90) white++; }
  if (white < best.w * best.h * .1) return null;
  const L = Math.max(0, best.x - best.w * 1.15) / k, T = Math.max(0, best.y - best.h * 2.4) / k, R = Math.min(w, best.x + best.w * 2.15) / k, B = Math.min(h, best.y + best.h * 2.2) / k, z = Math.min(3, 1400 / (R - L)), o = document.createElement('canvas');
  o.width = Math.round((R - L) * z); o.height = Math.round((B - T) * z); const y = o.getContext('2d'); y.imageSmoothingQuality = 'high'; y.drawImage(img, L, T, R - L, B - T, 0, 0, o.width, o.height);
  return new Promise(ok => o.toBlob(ok, 'image/jpeg', .88));
}

window.sandDb = {
  findSign,
  shrink,
  readTicket: blob => call('POST', 'read', blob),
  readTickets: blob => call('POST', 'read?of=tickets', blob),
  readScreen: (blob, sign) => call('POST', 'read?of=' + (sign ? 'sign' : 'screen'), blob),
  ask: b => call('POST', 'ask', b),
  async savePhoto(id, blob, site) { const data = await blob.arrayBuffer(); await photos('readwrite', s => s.put({ account: me.account, site, data }, id)); sendPhotos(); },
  async photoBlob(id, site) { const p = await photos('readonly', s => s.get(id)).catch(() => null); if (p) return new Blob([p.data], { type: 'image/jpeg' }); const r = await fetch(`/api/photo?id=${id}&s=${site}`); return r.ok ? r.blob() : null; },
  async photoUrl(id, site) { const p = await photos('readonly', s => s.get(id)).catch(() => null); return p ? URL.createObjectURL(new Blob([p.data], { type: 'image/jpeg' })) : `/api/photo?id=${id}&s=${site}`; },
  async deletePhoto(id, site) { await photos('readwrite', s => s.delete(id)).catch(() => {}); await call('DELETE', `photo?id=${id}&s=${site}`); },
  waiting: () => photos('readonly', s => s.count()).catch(() => 0),
  collection,
  doc(path) {
    const i = path.lastIndexOf('/'), col = path.slice(0, i), id = path.slice(i + 1), p = 'docs?p=' + encodeURIComponent(path);
    return { set: async b => collection(col).wrote(id, b, (await call('PUT', p, b)).rev), delete: async () => collection(col).wrote(id, null, (await call('DELETE', p)).rev) };
  },
  account: () => show('account'),
  people: site => call('GET', 'people?s=' + encodeURIComponent(site)),
  change: (what, body) => call('POST', what, body),
  join: text => { const t = secret(text); if (!t) throw { message: 'That isn’t an invite link. Copy the whole link and paste it here.' }; return join(t); },
  profile: () => get('swt-profile') || {},
  async saveProfile(f) { const r = await call('PUT', 'profile', f); put('swt-profile', r.profile); },
  me: () => me,
  admin: () => get('swt-admin') === true,
  accounts: () => call('GET', 'accounts'),
  joined() { try { const j = JSON.parse(sessionStorage.getItem('joined')); sessionStorage.removeItem('joined'); return j; } catch { return null; } },
  async signOut() { try { const s = PM() && await theSub(); if (s) await s.unsubscribe(); } catch {} await call('POST', 'sign-out', {}); forget(); location.reload(); },
};
opened();
if (me) call('GET', 'me').then(r => { if (r.account === me.account) { put('swt-profile', r.profile || {}); put('swt-admin', r.admin === true); dispatchEvent(new Event('sand-profile')); if (r.needsName && !panel && !invite) { naming = r.needsName; show('name'); } } }).catch(() => {});
// The app stays current without being closed. Every minute, and whenever it's opened again, it looks for a new version. One that's found
// takes over by itself (sw.js), and then the page loads again on its own, once nobody is typing, has a page open or is sending a photo.
const SW = navigator.serviceWorker; let had = !!SW?.controller, stale = false;
const reg = SW?.register('/sw.js').catch(() => null), look = () => reg?.then(r => r?.update()).catch(() => {});
const busyNow = () => panel || sending || document.hidden || document.querySelector('dialog[open]') || /^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement?.tagName);
function renewPage() {
  if (!stale || busyNow() || Date.now() - (Number(sessionStorage.getItem('swt-renewed')) || 0) < 20000) return;
  stale = false; sessionStorage.setItem('swt-renewed', Date.now()); sessionStorage.setItem('swt-back', JSON.stringify(window.sandPlace?.() || {})); location.reload();
}
SW?.addEventListener('controllerchange', () => { if (had) { stale = true; renewPage(); } had = true; });
setInterval(() => document.hidden || look(), 60000); document.addEventListener('visibilitychange', () => document.hidden || (look(), renewPage())); setInterval(renewPage, 2000);
// Alerts on this phone. The phone gives an address only this site can send to; which alerts it wants is kept with that address, for each pad.
const PM = () => reg && 'PushManager' in window && 'Notification' in window; let pushKey = null;
const theSub = async () => { const r = await navigator.serviceWorker.ready; return r.pushManager.getSubscription(); };
const alertCall = (what, site, sub, more) => call('POST', 'alerts', { do: what, site, sub: sub?.toJSON(), tz: Intl.DateTimeFormat().resolvedOptions().timeZone, ...more });
window.sandDb.alerts = {
  can: () => !!PM(),
  async get(site) { if (!PM()) return null; pushKey ||= (await call('POST', 'alerts', { do: 'key' })).key; const s = Notification.permission === 'granted' && await theSub(); return s ? (await alertCall('get', site, s)).picks : null; },
  async on(site, picks) {
    if (await Notification.requestPermission() !== 'granted') throw { message: 'Your phone is blocking alerts for this app. Turn them on in your phone’s Settings, under Notifications, then try again.' };
    const r = await navigator.serviceWorker.ready; let s = await r.pushManager.getSubscription();
    if (!s) { const k = pushKey || (await call('POST', 'alerts', { do: 'key' })).key, raw = Uint8Array.from(atob(k.replace(/-/g, '+').replace(/_/g, '/')), c => c.charCodeAt(0)); try { s = await r.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: raw }); } catch { throw { message: 'This phone couldn’t turn alerts on. Check your signal and try again.' }; } }
    return (await alertCall('set', site, s, { picks })).picks;
  },
  async set(site, picks) { return (await alertCall('set', site, await theSub(), { picks })).picks; },
  async off(site) { const s = await theSub(); if (s) await alertCall('off', site, s); },
  async test(site) { await alertCall('test', site, await theSub()); },
  due: (site, due) => call('POST', 'alerts', { do: 'due', site, due }),
};
window.sandDb.refresh = async () => { await call('GET', 'me'); sendPhotos(); await Promise.all([...Object.values(cols).filter(c => c.used()).map(c => c.poll()), look()]); };
}
