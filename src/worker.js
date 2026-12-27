// Sand Tracker's API: accounts, sign-ins, and a small document store where each account sees only its own data.
// Passwords never reach this server: the phone stretches the password into a key (see web.js) and sends that.
const DAY = 864e5, STAY = 180 * DAY, QUARTER = 15 * 6e4;
const MAX_ACCOUNTS = 200, MAX_WRITES = 5000; // accounts in all; saves per account per day
const enc = new TextEncoder();
const hex = b => [...new Uint8Array(b)].map(x => x.toString(16).padStart(2, '0')).join('');
const sha = async s => hex(await crypto.subtle.digest('SHA-256', enc.encode(s)));
const rand = n => hex(crypto.getRandomValues(new Uint8Array(n)));
const same = (a, b) => { let d = a.length ^ b.length; for (let i = 0; i < a.length; i++) d |= a.charCodeAt(i) ^ b.charCodeAt(i); return d === 0; };
const json = (o, status = 200, headers = {}) => new Response(JSON.stringify(o), { status,
  headers: { 'content-type': 'application/json', 'cache-control': 'no-store', 'x-content-type-options': 'nosniff', ...headers } });
const no = (error, status = 400) => json({ error }, status);
const cookie = (token, age) => `__Host-sand=${token}; Path=/; Max-Age=${age}; HttpOnly; Secure; SameSite=Strict`;
// 20 characters with no look-alikes (100 bits), shown once
const newCode = () => [...crypto.getRandomValues(new Uint8Array(20))].map(b => 'ABCDEFGHJKMNPQRSTVWXYZ23456789AB'[b & 31]).join('').replace(/(.{5})(?=.)/g, '$1-');
const plain = c => String(c || '').toUpperCase().replace(/[^A-Z0-9]/g, '');

let tables; // made once per running copy of the Worker
const setup = db => tables ||= db.batch([
  'CREATE TABLE IF NOT EXISTS accounts (id TEXT PRIMARY KEY, name TEXT NOT NULL UNIQUE, salt TEXT NOT NULL, hash TEXT NOT NULL, code TEXT NOT NULL, at INTEGER NOT NULL, day INTEGER NOT NULL DEFAULT 0, writes INTEGER NOT NULL DEFAULT 0)',
  'CREATE TABLE IF NOT EXISTS logins (id TEXT PRIMARY KEY, account TEXT NOT NULL, ends INTEGER NOT NULL)',
  'CREATE INDEX IF NOT EXISTS logins_account ON logins (account)',
  'CREATE TABLE IF NOT EXISTS docs (account TEXT NOT NULL, path TEXT NOT NULL, col TEXT NOT NULL, body TEXT, rev INTEGER NOT NULL, at INTEGER NOT NULL, PRIMARY KEY (account, path))',
  'CREATE INDEX IF NOT EXISTS docs_rev ON docs (account, rev)',
  'CREATE INDEX IF NOT EXISTS docs_col ON docs (account, col, rev)',
  'CREATE TABLE IF NOT EXISTS tries (who TEXT NOT NULL, at INTEGER NOT NULL)',
  'CREATE INDEX IF NOT EXISTS tries_who ON tries (who, at)',
].map(s => db.prepare(s))).catch(e => { tables = null; throw e; });

// Home networks get a whole /64 of IPv6 addresses, so count those as one.
const from = req => { const ip = req.headers.get('cf-connecting-ip') || 'local'; return ip.includes(':') ? ip.split(':').slice(0, 4).join(':') : ip; };
// Counts this try, and says whether there have been too many. Counted before checking, so many at once don't slip by.
async function tooMany(db, who, max, span) {
  const now = Date.now();
  const r = await db.batch([
    db.prepare('DELETE FROM tries WHERE at < ?').bind(now - DAY),
    db.prepare('INSERT INTO tries (who, at) VALUES (?, ?)').bind(who, now),
    db.prepare('SELECT COUNT(*) AS n FROM tries WHERE who = ? AND at > ?').bind(who, now - span)]);
  return r[2].results[0].n > max;
}

async function current(req, env) {
  const token = /(?:^|;\s*)__Host-sand=([0-9a-f]{64})(?:;|$)/.exec(req.headers.get('cookie') || '')?.[1];
  if (!token) return null;
  const id = await sha(token);
  const row = await env.DB.prepare('SELECT l.ends, a.id, a.name, a.salt, a.hash FROM logins l JOIN accounts a ON a.id = l.account WHERE l.id = ?').bind(id).first();
  if (!row || row.ends < Date.now()) return null;
  let renew;
  if (row.ends - Date.now() < STAY - 7 * DAY) {
    await env.DB.prepare('UPDATE logins SET ends = ? WHERE id = ?').bind(Date.now() + STAY, id).run();
    renew = { 'set-cookie': cookie(token, STAY / 1000) };
  }
  return { login: id, account: row.id, name: row.name, salt: row.salt, hash: row.hash, renew };
}
async function letIn(db, account, name, extra = {}) {
  const token = rand(32), now = Date.now();
  await db.batch([
    db.prepare('DELETE FROM logins WHERE ends < ?').bind(now),
    db.prepare('INSERT INTO logins (id, account, ends) VALUES (?, ?, ?)').bind(await sha(token), account, now + STAY)]);
  return json({ account, name, ...extra }, 200, { 'set-cookie': cookie(token, STAY / 1000) });
}

const NAME = /^[a-z0-9][a-z0-9._@+-]{2,59}$/, KEY = /^[0-9a-f]{64}$/;
const WAIT = 'Too many tries. Wait 15 minutes and try again.';

async function accounts(at, req, env) {
  const db = env.DB, b = await req.json().catch(() => null) || {}, name = String(b.name || '').trim().toLowerCase();
  if (at === 'create') {
    if (!NAME.test(name)) return no('Usernames are 3 to 60 letters or numbers, with no spaces.');
    if (!KEY.test(b.key)) return no('Something went wrong. Try again.');
    if (await tooMany(db, 'new ' + from(req), 10, DAY)) return no('Too many new accounts from here today. Try again tomorrow.', 429);
    if ((await db.prepare('SELECT COUNT(*) AS n FROM accounts').first()).n >= MAX_ACCOUNTS) return no('New accounts are full right now.', 403);
    const id = rand(16), salt = rand(16), code = newCode();
    const made = await db.prepare('INSERT INTO accounts (id, name, salt, hash, code, at) VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT (name) DO NOTHING')
      .bind(id, name, salt, await sha(salt + b.key), await sha(plain(code)), Date.now()).run();
    if (!made.meta.changes) return no('That username is taken. Pick another one.', 409);
    return letIn(db, id, name, { code });
  }
  if (at === 'sign-in' || at === 'reset') {
    if (await tooMany(db, 'in ' + from(req), 10, QUARTER) || await tooMany(db, 'as ' + name.slice(0, 60), 50, QUARTER)) return no(WAIT, 429);
    const row = await db.prepare('SELECT id, name, salt, hash, code FROM accounts WHERE name = ?').bind(name).first();
    if (at === 'sign-in') {
      const h = await sha((row?.salt || '') + String(b.key));
      if (!row || !same(h, row.hash)) return no('That username or password isn’t right.', 401);
      await db.prepare('DELETE FROM tries WHERE who = ?').bind('in ' + from(req)).run();
      return letIn(db, row.id, row.name);
    }
    if (!KEY.test(b.key) || !row || !same(await sha(plain(b.code)), row.code)) return no('That username or recovery code isn’t right.', 401);
    return changeKey(db, row, b.key);
  }
  return no('Not found.', 404);
}
// A new password signs every device out and makes a new recovery code.
async function changeKey(db, row, key) {
  const salt = rand(16), code = newCode();
  await db.batch([
    db.prepare('UPDATE accounts SET salt = ?, hash = ?, code = ? WHERE id = ?').bind(salt, await sha(salt + key), await sha(plain(code)), row.id),
    db.prepare('DELETE FROM logins WHERE account = ?').bind(row.id)]);
  return letIn(db, row.id, row.name, { code });
}

// Ticket photos live in a private bucket under the account's own id, so one account can't name another's.
const PIC = /^[\w-]{8,80}$/, MAX_PIC = 3e6;
async function jpeg(req) {
  if (Number(req.headers.get('content-length')) > MAX_PIC) return null;
  const b = new Uint8Array(await req.arrayBuffer());
  return b.length > 100 && b.length <= MAX_PIC && b[0] === 0xff && b[1] === 0xd8 && b[2] === 0xff ? b : null;
}
async function photo(req, env, me, id) {
  if (!PIC.test(id)) return no('Bad photo.');
  const key = me.account + '/' + id, m = req.method;
  if (m === 'GET') {
    const o = await env.PHOTOS.get(key);
    return o ? new Response(o.body, { headers: { 'content-type': 'image/jpeg', 'cache-control': 'private, no-store', 'x-content-type-options': 'nosniff', 'content-security-policy': "default-src 'none'" } }) : no('Photo not found.', 404);
  }
  if (m === 'DELETE') { await env.PHOTOS.delete(key); return json({ ok: true }); }
  if (m !== 'PUT') return no('Not found.', 404);
  if (await tooMany(env.DB, 'pic ' + me.account, 400, DAY)) return no('Too many photos today. They stay on this phone and save tomorrow.', 429);
  const b = await jpeg(req); if (!b) return no('That photo can’t be saved.');
  await env.PHOTOS.put(key, b, { httpMetadata: { contentType: 'image/jpeg' } });
  return json({ ok: true });
}

const READERS = ['@cf/mistralai/mistral-small-3.1-24b-instruct', '@cf/google/gemma-4-26b-a4b-it'];
const ASK = `This photo should be a frac sand delivery ticket (bill of lading or scale ticket). Copy these from it, exactly as printed, and answer with only a JSON object:
{"is_ticket": true or false, "ticket": "ticket or BOL number", "po": "purchase order number", "truck": "truck number, not the trailer", "driver": "driver's name", "mesh": "sand size such as 100 mesh or 40/70", "net": net weight as a number, "net_unit": "lb" or "ton"}
Use null for anything not printed or not readable. Never guess. The net weight is gross minus tare.`;
function tidy(x) { // what a reader sends back is only ever short text and one sensible weight
  let o = x; if (typeof x === 'string') { try { o = JSON.parse(x.slice(x.indexOf('{'), x.lastIndexOf('}') + 1)); } catch { return null; } }
  if (!o || typeof o !== 'object') return null;
  const t = v => v == null || /^(null|none|n\/a|unknown)$/i.test(String(v).trim()) ? '' : String(v).replace(/\s+/g, ' ').trim().slice(0, 40);
  let n = parseFloat(String(o.net ?? '').replace(/[^0-9.]/g, '')); if (n > 0 && n < 200) n *= 2000; // printed in tons
  return { isTicket: o.is_ticket !== false, ticket: t(o.ticket), po: t(o.po), truck: t(o.truck), driver: t(o.driver), mesh: t(o.mesh), lb: n >= 1000 && n <= 200000 ? Math.round(n) : 0 };
}
async function readTicket(req, env, me) {
  if (await tooMany(env.DB, 'read ' + me.account, 150, DAY) || await tooMany(env.DB, 'read all', 400, DAY)) return no('That’s all the tickets it can read today. Type the numbers in; the photo still saves.', 429);
  const b = await jpeg(req); if (!b) return no('That photo can’t be read.');
  let s = ''; for (let i = 0; i < b.length; i += 8190) s += btoa(String.fromCharCode(...b.subarray(i, i + 8190)));
  for (const model of READERS) {
    try {
      const r = await env.AI.run(model, { messages: [{ role: 'user', content: [{ type: 'text', text: ASK }, { type: 'image_url', image_url: { url: 'data:image/jpeg;base64,' + s } }] }], max_tokens: 700, temperature: 0, ...(model.includes('gemma') ? { chat_template_kwargs: { enable_thinking: false } } : {}) });
      const o = tidy(r.response ?? r.choices?.[0]?.message?.content); if (o) return json(o);
    } catch (e) { console.error(model, e); }
  }
  return no('Couldn’t read this one. Type the numbers in; the photo still saves.', 503);
}

const PATH = /^(sites|sites\/[\w-]{1,80}\/items)\/[\w-]{1,80}$/, COL = /^(sites|sites\/[\w-]{1,80}\/items)$/, PAGE = 1000;

async function api(req, env) {
  const url = new URL(req.url), at = url.pathname.slice(5), m = req.method, db = env.DB;
  // Changes only from this site's own page: other sites can't send this header.
  const as = req.headers.get('x-sand');
  if (m !== 'GET' && !as) return no('Refused.', 403);
  await setup(db);
  if (m === 'POST' && ['create', 'sign-in', 'reset'].includes(at)) return accounts(at, req, env);
  const me = await current(req, env);
  // The page also says whose data it holds, so one person's unsaved edits never land in another's account.
  if (!me || ((at === 'docs' || (m !== 'GET' && (at === 'photo' || at === 'read'))) && as !== me.account)) return no('Sign in.', 401);
  if (at === 'me' && m === 'GET') return json({ account: me.account, name: me.name }, 200, me.renew);
  if (at === 'sign-out' && m === 'POST') {
    await db.prepare('DELETE FROM logins WHERE id = ?').bind(me.login).run();
    return json({ ok: true }, 200, { 'set-cookie': cookie('', 0) });
  }
  if ((at === 'password' || at === 'delete') && m === 'POST') {
    if (await tooMany(db, 'pw ' + me.account, 10, QUARTER)) return no(WAIT, 429);
    const b = await req.json().catch(() => null) || {};
    if (!same(await sha(me.salt + String(b.old)), me.hash)) return no('That isn’t your current password.', 403);
    if (at === 'password') return KEY.test(b.key) ? changeKey(db, { id: me.account, name: me.name }, b.key) : no('Something went wrong. Try again.');
    for (let l; (l = await env.PHOTOS.list({ prefix: me.account + '/', limit: 1000 })).objects.length;) await env.PHOTOS.delete(l.objects.map(o => o.key));
    await db.batch(['DELETE FROM docs WHERE account = ?', 'DELETE FROM logins WHERE account = ?', 'DELETE FROM accounts WHERE id = ?'].map(s => db.prepare(s).bind(me.account)));
    return json({ ok: true }, 200, { 'set-cookie': cookie('', 0) });
  }
  if (at === 'photo') return photo(req, env, me, url.searchParams.get('id') || '');
  if (at === 'read' && m === 'POST') return readTicket(req, env, me);
  if (at !== 'docs') return no('Not found.', 404);
  if (m === 'GET') { // everything in a collection that changed after `since`; a deleted document comes back as null
    const col = url.searchParams.get('c') || '', since = Number(url.searchParams.get('since')) || 0;
    if (!COL.test(col)) return no('Bad collection.');
    const { results } = await db.prepare('SELECT path, body, rev FROM docs WHERE account = ? AND col = ? AND rev > ? ORDER BY rev LIMIT ?').bind(me.account, col, since, PAGE).all();
    return json({ docs: results.map(r => ({ id: r.path.slice(col.length + 1), rev: r.rev, data: r.body ? JSON.parse(r.body) : null })), more: results.length === PAGE }, 200, me.renew);
  }
  if (m === 'PUT' || m === 'DELETE') {
    const path = url.searchParams.get('p') || '';
    if (!PATH.test(path)) return no('Bad path.');
    let body = null;
    if (m === 'PUT') {
      const text = await req.text(); let o;
      try { o = JSON.parse(text); } catch {}
      if (text.length > 32768 || !o || typeof o !== 'object' || Array.isArray(o)) return no('Bad document.');
      body = JSON.stringify(o);
    }
    const day = Math.floor(Date.now() / DAY);
    const w = await db.prepare('UPDATE accounts SET writes = CASE WHEN day = ?1 THEN writes + 1 ELSE 1 END, day = ?1 WHERE id = ?2 RETURNING writes').bind(day, me.account).first();
    if (!w || w.writes > MAX_WRITES) return no('Too many saves today. Entries stay on this phone and save tomorrow.', 429);
    const row = await db.prepare(`INSERT INTO docs (account, path, col, body, rev, at) VALUES (?1, ?2, ?3, ?4, (SELECT COALESCE(MAX(rev), 0) + 1 FROM docs WHERE account = ?1), ?5)
      ON CONFLICT (account, path) DO UPDATE SET body = excluded.body, rev = excluded.rev, at = excluded.at RETURNING rev`)
      .bind(me.account, path, path.slice(0, path.lastIndexOf('/')), body, Date.now()).first();
    return json({ rev: row.rev }, 200, me.renew);
  }
  return no('Not found.', 404);
}

export default {
  async fetch(req, env) {
    if (!new URL(req.url).pathname.startsWith('/api/')) return env.ASSETS.fetch(req);
    try { return await api(req, env); }
    catch (e) { console.error(e); return no('Something went wrong. Try again.', 500); }
  },
};
