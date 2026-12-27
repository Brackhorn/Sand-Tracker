// Saving for sandtracker.bid: accounts, and a store the app uses like a database.
// Each collection is kept on the phone too, so the app opens with the last numbers when there's no signal.
{
const get = k => { try { return JSON.parse(localStorage.getItem(k)); } catch { return null; } };
const put = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch {} };
const cols = {};
let asking = false, me = get('swt-user'); // {account, name}: whose data this phone holds
const forget = () => { for (const k of Object.keys(localStorage)) if (k.startsWith('swt-')) localStorage.removeItem(k); };

async function call(method, path, body) {
  let r;
  try { r = await fetch('/api/' + path, { method, headers: { 'x-sand': me?.account || 'new', ...(body ? { 'content-type': 'application/json' } : {}) }, body: body && JSON.stringify(body), signal: AbortSignal.timeout(15000) }); }
  catch { throw { code: 'unavailable', message: 'No connection. Try again when you have signal.' }; }
  const o = await r.json().catch(() => ({}));
  if (r.ok) return o;
  if (r.status === 401 && !['create', 'sign-in', 'reset'].includes(path)) ask();
  throw { code: 'unavailable', status: r.status, message: o.error || 'Something went wrong. Try again.' };
}
// The password stays on the phone. What's sent is a key that takes real work to make from it, so guessing is slow.
async function key(name, password) {
  const e = new TextEncoder(), k = await crypto.subtle.importKey('raw', e.encode(password), 'PBKDF2', false, ['deriveBits']);
  const b = await crypto.subtle.deriveBits({ name: 'PBKDF2', hash: 'SHA-256', salt: e.encode('sandtracker.bid ' + name.trim().toLowerCase()), iterations: 600000 }, k, 256);
  return [...new Uint8Array(b)].map(x => x.toString(16).padStart(2, '0')).join('');
}

const field = (id, label, type, auto, hint = '') => `<label for="${id}">${label}${hint ? `<small>${hint}</small>` : ''}<input id="${id}" name="${id}" type="${type}" autocomplete="${auto}" autocapitalize="none" spellcheck="false" required></label>`;
const NEW = () => field('a-new', me && !asking ? 'New password' : 'Password', 'password', 'new-password', '10 characters or more');
const forms = {
  create: () => ['Create your account', field('a-name', 'Username', 'text', 'username') + NEW(), 'Create account', [['in', 'I already have an account']]],
  in: () => ['Sign in', field('a-name', 'Username', 'text', 'username') + field('a-pw', 'Password', 'password', 'current-password'), 'Sign in', [['create', 'Create an account'], ['reset', 'I forgot my password']]],
  reset: () => ['Reset your password', field('a-name', 'Username', 'text', 'username') + field('a-code', 'Recovery code', 'text', 'off', 'You got it when you made your account') + NEW(), 'Set new password', [['in', 'Back to sign in']]],
  account: () => ['Your account', '<p id="a-who"></p>', '', [['password', 'Change password'], ['delete', 'Delete account'], ['', 'Close']]],
  password: () => ['Change password', field('a-pw', 'Current password', 'password', 'current-password') + NEW() + '<p>Your other devices will be signed out.</p>', 'Change password', [['account', 'Back']]],
  delete: () => ['Delete account', '<p>This deletes your account and every site, well and truck in it. It can’t be undone.</p>' + field('a-pw', 'Password', 'password', 'current-password'), 'Delete everything', [['account', 'Back']]],
};
let panel;
function show(name) {
  if (!name) { panel?.remove(); panel = null; return; }
  if (!panel) { panel = document.createElement('div'); panel.id = 'signin'; document.body.append(panel); }
  const [title, body, go, links] = forms[name]();
  panel.innerHTML = `<form novalidate><h1>${title}</h1>${body}<p role="alert"></p>${go ? `<button class="go">${go}</button>` : ''}${links.map(([to, t]) => `<button type="button" data-to="${to}">${t}</button>`).join('')}</form>`;
  const f = panel.firstChild, p = f.querySelector('[role=alert]'), b = f.querySelector('.go'), v = id => f.elements[id]?.value || '';
  if (f.querySelector('#a-who')) f.querySelector('#a-who').textContent = 'Signed in as ' + me.name;
  if (f.elements['a-name'] && me) f.elements['a-name'].value = me.name;
  for (const x of f.querySelectorAll('[data-to]')) x.onclick = () => show(x.dataset.to);
  f.onsubmit = async e => {
    e.preventDefault(); e.stopPropagation(); if (b.disabled) return;
    p.textContent = '';
    const who = v('a-name') || me?.name || '', pw = v('a-pw'), fresh = v('a-new');
    if (f.elements['a-name'] && !who.trim()) return p.textContent = 'Enter a username.';
    if (f.elements['a-new'] && fresh.length < 10) return p.textContent = 'Use at least 10 characters for the password.';
    b.disabled = true; b.textContent = 'One moment…';
    try {
      const k = pw && await key(who, pw), n = fresh && await key(who, fresh);
      const r = await call('POST', { create: 'create', in: 'sign-in', reset: 'reset', password: 'password', delete: 'delete' }[name],
        { name: who, key: name === 'in' ? k : n, old: k, code: v('a-code') });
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
  const go = () => { if (other) { location.reload(); return; } show(''); asking = false; for (const c in cols) cols[c].poll(); dispatchEvent(new Event('online')); };
  if (!r.code) return go();
  panel.innerHTML = `<form><h1>Save your recovery code</h1><p>If you forget your password, this is the only way back in. Take a screenshot or put it in your notes.</p><p id="a-codeis"></p><button type="button" id="a-copy">Copy code</button><button class="go">I saved it</button></form>`;
  panel.querySelector('#a-codeis').textContent = r.code;
  panel.querySelector('#a-copy').onclick = e => navigator.clipboard.writeText(r.code).then(() => e.target.textContent = 'Copied', () => e.target.textContent = 'Press and hold the code to copy it');
  panel.firstChild.onsubmit = e => { e.preventDefault(); e.stopPropagation(); go(); };
}
function ask() { if (asking) return; asking = true; show(me ? 'in' : 'create'); }

function collection(name) {
  if (cols[name]) return cols[name];
  const key = 'swt-saved:' + name, saved = get(key) || { rev: 0, docs: {} }, revs = {}, subs = new Set();
  let live = false, busy = false, again = false;
  const snap = () => ({ docs: Object.entries(saved.docs).map(([id, v]) => ({ id, data: () => v })), metadata: { fromCache: !live } });
  const tell = () => subs.forEach(f => f(snap()));
  const c = cols[name] = {
    apply(id, data, rev) { if (rev < (revs[id] || 0)) return false; revs[id] = rev; if (data) saved.docs[id] = data; else delete saved.docs[id]; return true; },
    wrote(id, data, rev) { if (c.apply(id, data, rev)) { put(key, saved); tell(); } },
    async poll() {
      if (busy) { again = true; return; } busy = true;
      try {
        let changed = !live, r;
        do { r = await call('GET', `docs?c=${encodeURIComponent(name)}&since=${saved.rev}`);
          for (const d of r.docs) { if (c.apply(d.id, d.data, d.rev)) changed = true; saved.rev = d.rev; } } while (r.more);
        live = true; if (changed) { put(key, saved); tell(); }
      } catch {} finally { busy = false; }
      if (again) { again = false; c.poll(); }
    },
    onSnapshot(f) { subs.add(f); if (live || Object.keys(saved.docs).length) queueMicrotask(() => subs.has(f) && f(snap())); c.poll(); return () => subs.delete(f); },
    used: () => subs.size > 0,
  };
  return c;
}
const pollAll = () => { if (!document.hidden && !asking) for (const c in cols) if (cols[c].used()) cols[c].poll(); };
setInterval(pollAll, 15000); addEventListener('online', pollAll); document.addEventListener('visibilitychange', pollAll);

window.sandDb = {
  collection,
  doc(path) {
    const i = path.lastIndexOf('/'), col = path.slice(0, i), id = path.slice(i + 1), p = 'docs?p=' + encodeURIComponent(path);
    return { set: async b => collection(col).wrote(id, b, (await call('PUT', p, b)).rev), delete: async () => collection(col).wrote(id, null, (await call('DELETE', p)).rev) };
  },
account: () => show('account'),
  async signOut() { await call('POST', 'sign-out', {}); forget(); location.reload(); },
};
navigator.serviceWorker?.register('/sw.js').catch(() => {});
}
