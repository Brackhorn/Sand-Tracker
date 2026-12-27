// Saving for sandtracker.bid: the sign-in screen, and a store the app uses like a database.
// Each collection is kept on the phone too, so the app opens with the last numbers when there's no signal.
{
const get = k => { try { return JSON.parse(localStorage.getItem(k)); } catch { return null; } };
const put = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch {} };
const cols = {};
let asking = false;

async function call(method, path, body) {
  let r;
  try { r = await fetch('/api/' + path, { method, headers: method === 'GET' ? {} : { 'x-sand': '1', 'content-type': 'application/json' }, body: body && JSON.stringify(body), signal: AbortSignal.timeout(15000) }); }
  catch { throw { code: 'unavailable', message: 'No connection. Try again when you have signal.' }; }
  const o = await r.json().catch(() => ({}));
  if (r.ok) return o;
  if (r.status === 401 && path !== 'sign-in') ask();
  if (r.status === 503) ask(o.error);
  throw { code: 'unavailable', status: r.status, message: o.error || 'Something went wrong. Try again.' };
}

function ask(msg) {
  if (asking) return; asking = true;
  const d = document.createElement('div'); d.id = 'signin';
  d.innerHTML = `<form><h1>Sand Tracker</h1><input name="username" value="sandtracker" autocomplete="username" hidden>
    <label for="pw">Password<input id="pw" name="password" type="password" autocomplete="current-password" required></label>
    <p role="alert"></p><button class="go">Sign in</button></form>`;
  document.body.append(d);
  const f = d.firstChild, p = f.querySelector('p'), b = f.querySelector('button');
  p.textContent = msg || '';
  f.addEventListener('submit', async e => {
    e.preventDefault(); e.stopPropagation(); b.disabled = true; p.textContent = '';
    try { await call('POST', 'sign-in', { password: f.password.value }); d.remove(); asking = false; for (const c in cols) cols[c].poll(); dispatchEvent(new Event('online')); }
    catch (x) { p.textContent = x.message; b.disabled = false; f.password.select(); }
  });
  f.password.focus();
}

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
  async signOut() { await call('POST', 'sign-out', {}); for (const k of Object.keys(localStorage)) if (k.startsWith('swt-')) localStorage.removeItem(k); location.reload(); },
};
navigator.serviceWorker?.register('/sw.js').catch(() => {});
}
