// Sand Tracker's API: one password, sessions kept in the database, and a small document store.
// The password is the Worker secret APP_PASSWORD (Cloudflare dashboard), never in this repo.
const DAY = 864e5, SESSION = 180 * DAY, TRIES = 10, WINDOW = 15 * 6e4;
const enc = new TextEncoder();
const hex = b => [...new Uint8Array(b)].map(x => x.toString(16).padStart(2, '0')).join('');
const sha = async s => hex(await crypto.subtle.digest('SHA-256', enc.encode(s)));
const hmac = async (key, s) => hex(await crypto.subtle.sign('HMAC',
  await crypto.subtle.importKey('raw', enc.encode(key), { name: 'HMAC', hash: 'SHA-256' }, false, ['sign']), enc.encode(s)));
const same = (a, b) => { let d = a.length ^ b.length; for (let i = 0; i < a.length; i++) d |= a.charCodeAt(i) ^ b.charCodeAt(i); return d === 0; };
const json = (o, status = 200, headers = {}) => new Response(JSON.stringify(o), { status,
  headers: { 'content-type': 'application/json', 'cache-control': 'no-store', 'x-content-type-options': 'nosniff', ...headers } });
const cookie = (token, age) => `__Host-sand=${token}; Path=/; Max-Age=${age}; HttpOnly; Secure; SameSite=Strict`;

let tables; // made once per running copy of the Worker
const setup = db => tables ||= db.batch([
  'CREATE TABLE IF NOT EXISTS docs (path TEXT PRIMARY KEY, col TEXT NOT NULL, body TEXT, rev INTEGER NOT NULL, at INTEGER NOT NULL)',
  'CREATE INDEX IF NOT EXISTS docs_rev ON docs (rev)',
  'CREATE INDEX IF NOT EXISTS docs_col ON docs (col, rev)',
  'CREATE TABLE IF NOT EXISTS sessions (id TEXT PRIMARY KEY, mac TEXT NOT NULL, ends INTEGER NOT NULL)',
  'CREATE TABLE IF NOT EXISTS tries (ip TEXT NOT NULL, at INTEGER NOT NULL)',
  'CREATE INDEX IF NOT EXISTS tries_ip ON tries (ip, at)',
].map(s => db.prepare(s))).catch(e => { tables = null; throw e; });

// Home networks get a whole /64 of IPv6 addresses, so count those as one.
const who = req => { const ip = req.headers.get('cf-connecting-ip') || 'local'; return ip.includes(':') ? ip.split(':').slice(0, 4).join(':') : ip; };

async function session(req, env) {
  const token = /(?:^|;\s*)__Host-sand=([0-9a-f]{64})(?:;|$)/.exec(req.headers.get('cookie') || '')?.[1];
  if (!token) return null;
  const id = await sha(token), row = await env.DB.prepare('SELECT mac, ends FROM sessions WHERE id = ?').bind(id).first();
  // The mac ties a session to the password it was made with: change the password and every phone is signed out.
  if (!row || row.ends < Date.now() || !same(row.mac, await hmac(env.APP_PASSWORD, token))) return null;
  let renew;
  if (row.ends - Date.now() < SESSION - 7 * DAY) {
    await env.DB.prepare('UPDATE sessions SET ends = ? WHERE id = ?').bind(Date.now() + SESSION, id).run();
    renew = { 'set-cookie': cookie(token, SESSION / 1000) };
  }
  return { id, renew };
}

async function signIn(req, env) {
  const now = Date.now(), ip = who(req), db = env.DB;
  const [, , n] = await db.batch([
    db.prepare('DELETE FROM tries WHERE at < ?').bind(now - WINDOW),
    db.prepare('INSERT INTO tries (ip, at) VALUES (?, ?)').bind(ip, now),
    db.prepare('SELECT COUNT(*) AS n FROM tries WHERE ip = ?').bind(ip)]);
  if (n.results[0].n > TRIES) return json({ error: 'Too many tries. Wait 15 minutes and try again.' }, 429);
  const { password } = await req.json().catch(() => ({}));
  if (typeof password !== 'string' || password.length > 500 || !same(await sha(password), await sha(env.APP_PASSWORD)))
    return json({ error: 'That password isn’t right.' }, 401);
  const token = hex(crypto.getRandomValues(new Uint8Array(32)));
  await db.batch([
    db.prepare('DELETE FROM tries WHERE ip = ?').bind(ip),
    db.prepare('DELETE FROM sessions WHERE ends < ?').bind(now),
    db.prepare('INSERT INTO sessions (id, mac, ends) VALUES (?, ?, ?)').bind(await sha(token), await hmac(env.APP_PASSWORD, token), now + SESSION)]);
  return json({ ok: true }, 200, { 'set-cookie': cookie(token, SESSION / 1000) });
}

const PATH = /^(sites|sites\/[\w-]{1,80}\/items)\/[\w-]{1,80}$/, COL = /^(sites|sites\/[\w-]{1,80}\/items)$/, PAGE = 1000;

async function api(req, env) {
  const url = new URL(req.url), at = url.pathname.slice(5), m = req.method;
  if ((env.APP_PASSWORD || '').length < 12) return json({ error: 'Not set up yet: add an APP_PASSWORD secret of 12 or more characters in Cloudflare.' }, 503);
  // Changes only from this site's own page: other sites can't send this header.
  if (m !== 'GET' && req.headers.get('x-sand') !== '1') return json({ error: 'Refused.' }, 403);
  await setup(env.DB);
  if (at === 'sign-in' && m === 'POST') return signIn(req, env);
  const s = await session(req, env);
  if (!s) return json({ error: 'Sign in.' }, 401);
  if (at === 'sign-out' && m === 'POST') {
    await env.DB.prepare('DELETE FROM sessions WHERE id = ?').bind(s.id).run();
    return json({ ok: true }, 200, { 'set-cookie': cookie('', 0) });
  }
  if (at !== 'docs') return json({ error: 'Not found.' }, 404);
  if (m === 'GET') { // everything in a collection that changed after `since`; a deleted document comes back as null
    const col = url.searchParams.get('c') || '', since = Number(url.searchParams.get('since')) || 0;
    if (!COL.test(col)) return json({ error: 'Bad collection.' }, 400);
    const { results } = await env.DB.prepare('SELECT path, body, rev FROM docs WHERE col = ? AND rev > ? ORDER BY rev LIMIT ?').bind(col, since, PAGE).all();
    return json({ docs: results.map(r => ({ id: r.path.slice(col.length + 1), rev: r.rev, data: r.body ? JSON.parse(r.body) : null })), more: results.length === PAGE }, 200, s.renew);
  }
  if (m === 'PUT' || m === 'DELETE') {
    const path = url.searchParams.get('p') || '';
    if (!PATH.test(path)) return json({ error: 'Bad path.' }, 400);
    let body = null;
    if (m === 'PUT') {
      const text = await req.text(); let o;
      try { o = JSON.parse(text); } catch {}
      if (text.length > 32768 || !o || typeof o !== 'object' || Array.isArray(o)) return json({ error: 'Bad document.' }, 400);
      body = JSON.stringify(o);
    }
    const row = await env.DB.prepare(`INSERT INTO docs (path, col, body, rev, at) VALUES (?1, ?2, ?3, (SELECT COALESCE(MAX(rev), 0) + 1 FROM docs), ?4)
      ON CONFLICT (path) DO UPDATE SET body = excluded.body, rev = excluded.rev, at = excluded.at RETURNING rev`)
      .bind(path, path.slice(0, path.lastIndexOf('/')), body, Date.now()).first();
    return json({ rev: row.rev }, 200, s.renew);
  }
  return json({ error: 'Not found.' }, 404);
}

export default {
  async fetch(req, env) {
    if (!new URL(req.url).pathname.startsWith('/api/')) return env.ASSETS.fetch(req);
    try { return await api(req, env); }
    catch (e) { console.error(e); return json({ error: 'Something went wrong. Try again.' }, 500); }
  },
};
