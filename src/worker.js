// Sand Tracker's API: accounts, sign-ins, and a small document store where each account sees
// its own data and the pads it was invited to.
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
  'CREATE TABLE IF NOT EXISTS shares (id TEXT PRIMARY KEY, owner TEXT NOT NULL, site TEXT NOT NULL, account TEXT NOT NULL, role TEXT NOT NULL, at INTEGER NOT NULL, UNIQUE (owner, site, account))',
  'CREATE INDEX IF NOT EXISTS shares_account ON shares (account)',
  'CREATE TABLE IF NOT EXISTS profiles (account TEXT PRIMARY KEY, body TEXT NOT NULL)',
  'CREATE TABLE IF NOT EXISTS invites (id TEXT PRIMARY KEY, owner TEXT NOT NULL, site TEXT NOT NULL, role TEXT NOT NULL, ends INTEGER NOT NULL, uses INTEGER NOT NULL DEFAULT 0, most INTEGER NOT NULL)',
  'CREATE INDEX IF NOT EXISTS invites_site ON invites (owner, site)',
  'CREATE TABLE IF NOT EXISTS admins (account TEXT PRIMARY KEY)', // who may reset passwords; only ever added in the database itself
  'CREATE TABLE IF NOT EXISTS resets (id TEXT PRIMARY KEY, account TEXT NOT NULL UNIQUE, ends INTEGER NOT NULL)',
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
    db.prepare('DELETE FROM resets WHERE account = ?').bind(row.id),
    db.prepare('DELETE FROM logins WHERE account = ?').bind(row.id)]);
  return letIn(db, row.id, row.name, { code });
}

// Password resets for people who are locked out and lost their recovery code. An admin makes a link; the person opens it and picks
// their own new password, so the admin never sees one. Until it's used, nothing about the account changes. A link works once, for a day.
const isAdmin = async (db, id) => !!await db.prepare('SELECT 1 FROM admins WHERE account = ?').bind(id).first(), SPENT = 'This reset link doesn’t work anymore. Ask for a new one.', TOKEN = /^[0-9a-f]{32}$/;
async function resetting(at, req, db, me) {
  if (!await isAdmin(db, me.account)) return no('Only the person who runs this site can do that.', 403);
  if (at === 'accounts') {
    const { results } = await db.prepare('SELECT a.id, a.name, a.at, p.body, r.ends, d.account AS admin FROM accounts a LEFT JOIN profiles p ON p.account = a.id LEFT JOIN resets r ON r.account = a.id AND r.ends > ? LEFT JOIN admins d ON d.account = a.id ORDER BY a.name').bind(Date.now()).all();
    return json({ accounts: results.map(r => { const f = r.body ? JSON.parse(r.body) : {}; return { id: r.id, user: r.name, name: f.name || '', job: f.job || '', at: r.at, admin: !!r.admin, you: r.id === me.account, ends: r.ends || 0 }; }) });
  }
  const b = await req.json().catch(() => null) || {}, who = await db.prepare('SELECT id, name FROM accounts WHERE id = ?').bind(String(b.id)).first();
  if (!who) return no('That account isn’t here anymore.', 404);
  if (at === 'reset-stop') { await db.prepare('DELETE FROM resets WHERE account = ?').bind(who.id).run(); return json({ ok: true }); }
  if (who.id === me.account) return no('Use Change password for your own account.');
  if (await isAdmin(db, who.id)) return no('That account can only be reset with its own recovery code.', 403);
  if (await tooMany(db, 'link ' + me.account, 40, DAY)) return no('That’s all the resets for today. Try again tomorrow.', 429);
  const token = rand(16), ends = Date.now() + DAY;
  await db.prepare('INSERT INTO resets (id, account, ends) VALUES (?, ?, ?) ON CONFLICT (account) DO UPDATE SET id = excluded.id, ends = excluded.ends').bind(await sha(token), who.id, ends).run();
  return json({ token, ends, user: who.name });
}
async function byLink(at, req, db) {
  if (await tooMany(db, 'peek ' + from(req), 60, QUARTER)) return no(WAIT, 429);
  const b = await req.json().catch(() => null) || {}; if (!TOKEN.test(b.token)) return no(SPENT, 404);
  const id = await sha(b.token), find = 'SELECT a.id, a.name FROM resets r JOIN accounts a ON a.id = r.account WHERE r.id = ? AND r.ends > ?', row = await db.prepare(find).bind(id, Date.now()).first();
  if (!row) return no(SPENT, 404);
  if (at === 'reset-peek') return json({ name: row.name });
  if (!KEY.test(b.key)) return no('Something went wrong. Try again.');
  if (!(await db.prepare('DELETE FROM resets WHERE id = ?').bind(id).run()).meta.changes) return no(SPENT, 404); // two at once: only one gets it
  return changeKey(db, row, b.key);
}

// Ticket photos live in a private bucket under the pad owner's id. Someone invited to a pad can only reach that pad's photos.
const PIC = /^[\w-]{8,80}$/, MAX_PIC = 3e6;
async function jpeg(req) {
  if (Number(req.headers.get('content-length')) > MAX_PIC) return null;
  const b = new Uint8Array(await req.arrayBuffer());
  return b.length > 100 && b.length <= MAX_PIC && b[0] === 0xff && b[1] === 0xd8 && b[2] === 0xff ? b : null;
}
async function photo(req, env, me, id, sid) {
  if (!PIC.test(id)) return no('Bad photo.');
  const w = await where(env.DB, me, sid), m = req.method;
  if (!w || (m !== 'GET' && !w.edit)) return no(LOOK, 403);
  const key = w.owner + '/' + id;
  if (!w.mine) {
    const o = await env.PHOTOS.head(key);
    const ours = o && (o.customMetadata?.site === w.site || await env.DB.prepare("SELECT 1 FROM docs WHERE account = ? AND col = ? AND json_extract(body, '$.pic') = ?").bind(w.owner, `sites/${w.site}/items`, id).first());
    if (o ? !ours : m !== 'PUT') return no('Photo not found.', 404);
  }
  if (m === 'GET') {
    const o = await env.PHOTOS.get(key);
    return o ? new Response(o.body, { headers: { 'content-type': 'image/jpeg', 'cache-control': 'private, no-store', 'x-content-type-options': 'nosniff', 'content-security-policy': "default-src 'none'" } }) : no('Photo not found.', 404);
  }
  if (m === 'DELETE') { await env.PHOTOS.delete(key); return json({ ok: true }); }
  if (m !== 'PUT') return no('Not found.', 404);
  if (await tooMany(env.DB, 'pic ' + me.account, 400, DAY)) return no('Too many photos today. They stay on this phone and save tomorrow.', 429);
  const b = await jpeg(req); if (!b) return no('That photo can’t be saved.');
  await env.PHOTOS.put(key, b, { httpMetadata: { contentType: 'image/jpeg' }, customMetadata: { site: w.site } });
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
// A screenshot (or a photo of a screen) from another silo or trucking system: silo weights and truck orders are taken off it.
// The picture isn't kept.
const ASK_SCREEN = `This is a screenshot or photo of a screen from a frac sand app. It may show silos with the weight of sand in each, a list of truck orders or loads, or both. Copy what is shown, exactly as printed, and answer with only a JSON object:
{"silos": [{"name": "the silo's name or number", "weight": the weight of sand in it now as a number, "unit": "lb" or "ton"}],
"orders": [{"order": "order or load number", "ticket": "ticket or BOL number", "po": "PO number", "truck": "truck, tractor or unit number", "driver": "driver's name", "silo": "silo it is going to", "sand": "sand size such as 100 mesh or 40/70", "weight": load weight as a number, "unit": "lb" or "ton", "status": "status as shown", "eta": "ETA date and time as shown"}],
"orders_total": the count of all orders if the screen prints one, such as beside "All Statuses", as a number, else null}
A heading over a group of loads, such as a sand type, applies to each load under it. Put one entry in "silos" for each silo that has its own weight, and one entry in "orders" for each truck or load in a list. Use an empty list for what isn't on the screen. Read every line and column of each load, and fill in every field that is printed for it, the PO and truck included; leave out only what isn't shown. A silo's weight is not its capacity, a total, a rate or a percent; if it can't be read, use null. Totals and counts are not orders. A sheet that lists Total, Run and Leave for each silo is a plan for a stage, not weights: use empty lists for it. Never guess or work anything out.`;
// The lit sign on the silos. No sample numbers in here: a reader that can't make out the picture will hand a sample back as if it saw it.
const ASK_SIGN = `This is a photo of a sign on frac sand silos. Two silo names are painted on it, one at each side, and a lit red display has two lines. Each line is a line number, then percent full, then tons of sand followed by the letter T. Copy the display digit by digit and answer with only a JSON object:
{"silos": [{"name": "silo name painted on the sign", "percent": the percent on that line, "weight": the tons on that line, "unit": "ton"}], "orders": []}
Line 1 is the silo whose painted name ends in 1 and line 2 is the one whose name ends in 2. If you can't clearly see the display, or a painted name, or any digit of a number, use null for it. Never guess.`;
function agree(second, main) { // the better reader's weights, unless the other one saw a different believable weight; then a person types it
  if (!main) return null;
  const key = n => n.toUpperCase().replace(/[^A-Z0-9]/g, '').replace(/^SILO/, ''), fits = lb => lb !== null && lb <= 6e5, other = new Map((second?.silos || []).map(s => [key(s.name), s.lb]));
  return { silos: main.silos.map(s => { const o = other.get(key(s.name)) ?? null; return { ...s, lb: fits(s.lb) && !(fits(o) && o !== s.lb) ? s.lb : null }; }), orders: [] };
}
function tidyScreen(x) {
  let o = x; if (typeof x === 'string') { try { o = JSON.parse(x.slice(x.indexOf('{'), x.lastIndexOf('}') + 1)); } catch { return null; } }
  if (!o || typeof o !== 'object' || (!Array.isArray(o.silos) && !Array.isArray(o.orders))) return null;
  const t = (v, n = 40) => v == null || typeof v === 'object' || /^(null|none|n\/a|unknown|-+|—)$/i.test(String(v).trim()) ? '' : String(v).replace(/\s+/g, ' ').trim().slice(0, n);
  const w = (v, unit) => { const raw = String(v ?? '').replace(/,/g, ''); return /^\s*\d/.test(raw) ? Math.round(parseFloat(raw) * (/^t/i.test(String(unit || '')) ? 2000 : 1)) : null; };
  const silos = (o.silos || []).slice(0, 24).map(s => ({ name: t(s?.name, 30), lb: w(s?.weight, s?.unit) })).filter(s => s.name).map(s => ({ ...s, lb: s.lb !== null && s.lb <= 1e6 ? s.lb : null }));
  const orders = (o.orders || []).slice(0, 40).map(r => { let lb = w(r?.weight, r?.unit) || 0; if (lb > 0 && lb < 200) lb *= 2000; // tons with the unit missed
    const tno = t(r?.ticket).replace(/^#\s*/, ''), ord = t(r?.order).replace(/^#\s*/, '');
    return { ord: ord === tno ? '' : ord, tno, po: t(r?.po), trk: t(r?.truck), driver: t(r?.driver), silo: t(r?.silo, 30), sand: t(r?.sand, 30), status: t(r?.status, 30), eta: t(r?.eta, 30), lb: lb >= 1000 && lb <= 200000 ? lb : 0 }; })
    .filter(r => r.ord || r.tno || r.po || r.trk || r.driver || r.silo || r.sand);
  const all = Number(o.orders_total), total = orders.some(r => r.eta) ? null : // the page of trucks with ETAs counts only the ones a driver has
    o.orders_total != null && Number.isInteger(all) && all >= 0 && all < 1000 ? all : null;
  return { silos: orders.length ? silos.filter(s => s.lb !== null) : silos, orders, total }; // a silo named only as where a truck is going isn't a reading
}
async function readPicture(req, env, me, screen, sign) {
  if (await tooMany(env.DB, 'read ' + me.account, 150, DAY) || await tooMany(env.DB, 'read all', 400, DAY)) return no('That’s all the pictures it can read today. Type the numbers in.', 429);
  const b = await jpeg(req); if (!b) return no('That photo can’t be read.');
  let s = ''; for (let i = 0; i < b.length; i += 8190) s += btoa(String.fromCharCode(...b.subarray(i, i + 8190)));
  const read = async model => {
    try {
      const r = await env.AI.run(model, { messages: [{ role: 'user', content: [{ type: 'text', text: sign ? ASK_SIGN : screen ? ASK_SCREEN : ASK }, { type: 'image_url', image_url: { url: 'data:image/jpeg;base64,' + s } }] }], max_tokens: screen ? 5000 : 700, temperature: 0, ...(model.includes('gemma') ? { chat_template_kwargs: { enable_thinking: false } } : {}) });
      return (screen ? tidyScreen : tidy)(r.response ?? r.choices?.[0]?.message?.content);
    } catch (e) { console.error(model, e); return null; }
  };
  if (sign) { const o = agree(...await Promise.all(READERS.map(read))); if (o) return json(o); }
  else for (const model of READERS) { const o = await read(model); if (o) return json(o); }
  return no(screen ? 'Couldn’t read this one. Try another screenshot, with fewer trucks on it if the list is long.' : 'Couldn’t read this one. Type the numbers in; the photo still saves.', 503);
}

// A pad belongs to the account that made it. For everyone invited it's a site named by their share's id (shr_...),
// and this turns that name into whose data it is and what they may do with it: operators and techs look, coordinators also change
// what's on the pad, and management also invites and removes people.
const LOOK = 'You can see this pad but not change it.', RANK = { operator: 0, solaris: 0, sandmax: 0, coordinator: 1, management: 2 }, ROLES = Object.keys(RANK) /* 0 can only look */, WEEK = 7 * DAY, MAX_PEOPLE = 100;
async function where(db, me, sid) {
  if (!String(sid).startsWith('shr_')) return { owner: me.account, site: sid, mine: true, edit: true, manage: true };
  const s = await db.prepare(`SELECT s.owner, s.site, s.role, json_extract(d.body, '$.type') AS type FROM shares s LEFT JOIN docs d ON d.account = s.owner AND d.path = 'sites/' || s.site
    WHERE s.id = ? AND s.account = ?`).bind(sid, me.account).first();
  return s && { owner: s.owner, site: s.site, mine: false, edit: RANK[s.role] === 2 || (RANK[s.role] === 1 && s.type !== 'Crew'), manage: s.role === 'management' };
}
const shared = async (db, me) => (await db.prepare(`SELECT s.id, s.role, COALESCE(NULLIF(json_extract(p.body, '$.name'), ''), a.name) AS by, d.body, d.rev FROM shares s JOIN accounts a ON a.id = s.owner LEFT JOIN profiles p ON p.account = a.id
  JOIN docs d ON d.account = s.owner AND d.path = 'sites/' || s.site WHERE s.account = ? AND d.body IS NOT NULL`).bind(me.account).all())
  .results.map(r => ({ id: r.id, rev: r.rev, data: { ...JSON.parse(r.body), shared: { role: r.role, by: r.by } } }));
const invite = (db, token) => sha(String(token)).then(id => db.prepare(`SELECT i.id, i.owner, i.site, i.role, COALESCE(NULLIF(json_extract(p.body, '$.name'), ''), a.name) AS by, json_extract(d.body, '$.name') AS pad, json_extract(d.body, '$.type') = 'Crew' AS board FROM invites i JOIN accounts a ON a.id = i.owner LEFT JOIN profiles p ON p.account = a.id
  JOIN docs d ON d.account = i.owner AND d.path = 'sites/' || i.site WHERE i.id = ? AND i.ends > ? AND i.uses < i.most AND d.body IS NOT NULL`).bind(id, Date.now()).first());
const OLD = 'This invite has expired or was turned off. Ask for a new one.';
async function people(at, req, env, me, url) {
  const db = env.DB, b = at === 'people' ? { site: url.searchParams.get('s') } : await req.json().catch(() => null) || {}, now = Date.now();
  if (at === 'join') {
    if (await tooMany(db, 'join ' + me.account, 30, QUARTER)) return no(WAIT, 429);
    const i = await invite(db, b.token); if (!i) return no(OLD, 404);
    if (i.owner === me.account) return no('This is your own pad. Send the link to someone else.');
    const had = await db.prepare('SELECT id, role FROM shares WHERE owner = ? AND site = ? AND account = ?').bind(i.owner, i.site, me.account).first();
    if (had && (had.role === i.role || RANK[had.role] > RANK[i.role])) return json({ site: had.id, pad: i.pad, role: had.role, board: !!i.board });
    if (!had && (await db.prepare('SELECT COUNT(*) AS n FROM shares WHERE owner = ? AND site = ?').bind(i.owner, i.site).first()).n >= MAX_PEOPLE) return no('This pad has as many people as it can hold.', 403);
    // counted and checked in one step, so a one-person link can't let two in
    if (!(await db.prepare('UPDATE invites SET uses = uses + 1 WHERE id = ? AND ends > ? AND uses < most RETURNING id').bind(i.id, now).first())) return no(OLD, 404);
    const row = await db.prepare('INSERT INTO shares (id, owner, site, account, role, at) VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT (owner, site, account) DO UPDATE SET role = excluded.role RETURNING id')
      .bind('shr_' + rand(12), i.owner, i.site, me.account, i.role, now).first();
    return json({ site: row.id, pad: i.pad, role: i.role, board: !!i.board });
  }
  if (at === 'leave') { await db.prepare('DELETE FROM shares WHERE id = ? AND account = ?').bind(String(b.site), me.account).run(); return json({ ok: true }); }
  // The rest is for whoever runs the pad: the account that made it, and management. Every query names that one pad.
  const w = await where(db, me, String(b.site || '')), NOPE = 'Only management can do that.';
  if (!w || (at !== 'people' && !w.manage)) return no(NOPE, 403);
  const { owner, site } = w, o = await db.prepare('SELECT a.name, p.body FROM docs d JOIN accounts a ON a.id = d.account LEFT JOIN profiles p ON p.account = a.id WHERE d.account = ? AND d.path = ? AND d.body IS NOT NULL').bind(owner, 'sites/' + site).first();
  if (!o) return no(NOPE, 403);
  if (at === 'invite') {
    if (!ROLES.includes(b.role)) return no('Pick a role.');
    if (await tooMany(db, 'invite ' + me.account, 60, DAY)) return no('That’s all the invites for today. Try again tomorrow.', 429);
    const token = rand(16), most = RANK[b.role] ? 1 : 50;
    await db.batch([db.prepare('DELETE FROM invites WHERE ends < ?').bind(now),
      db.prepare('INSERT INTO invites (id, owner, site, role, ends, most) VALUES (?, ?, ?, ?, ?, ?)').bind(await sha(token), owner, site, b.role, now + WEEK, most)]);
    return json({ token, ends: now + WEEK, most });
  }
  if (at === 'uninvite') await db.prepare('DELETE FROM invites WHERE id = ? AND owner = ? AND site = ?').bind(String(b.id), owner, site).run();
  if (at === 'remove') await db.prepare('DELETE FROM shares WHERE id = ? AND owner = ? AND site = ?').bind(String(b.id), owner, site).run();
  if (at === 'role') {
    if (!ROLES.includes(b.role)) return no('Pick a role.');
    await db.prepare('UPDATE shares SET role = ? WHERE id = ? AND owner = ? AND site = ?').bind(b.role, String(b.id), owner, site).run();
  }
  const [p, l] = await db.batch([
    db.prepare('SELECT s.id, s.role, s.account, a.name, p.body FROM shares s JOIN accounts a ON a.id = s.account LEFT JOIN profiles p ON p.account = a.id WHERE s.owner = ? AND s.site = ? ORDER BY s.at').bind(owner, site),
    db.prepare('SELECT id, role, ends, uses, most FROM invites WHERE owner = ? AND site = ? AND ends > ? AND uses < most ORDER BY ends').bind(owner, site, now)]);
  const show = x => { const f = x.body ? JSON.parse(x.body) : {}; return { user: x.name, name: f.name || '', job: f.job || '', shift: f.shift || '', phone: f.phone || '' }; };
  return json({ madeBy: show(o), people: p.results.map(x => ({ id: x.id, role: x.role, you: x.account === me.account, ...show(x) })), links: w.manage ? l.results : [] });
}
// What someone says about themselves. People on the same pad see the name, job, shift and phone.
const JOBS = ['', ...ROLES], profileOf = async (db, id) => { const r = await db.prepare('SELECT body FROM profiles WHERE account = ?').bind(id).first(); return r ? JSON.parse(r.body) : {}; };
const tidyProfile = b => { const t = (v, n) => String(v ?? '').replace(/\s+/g, ' ').trim().slice(0, n), one = (v, of) => of.includes(v) ? v : ''; // short text only
  return { name: t(b.name, 60), job: one(b.job, JOBS), shift: one(b.shift, ['', 'days', 'nights']), phone: t(b.phone, 24).replace(/[^0-9+()\-. x]/g, ''), opens: one(b.opens, ['silos', 'wells', 'trucks', 'days']) || 'silos' }; };
// One document saved for whoever owns the pad, with the next number in their list of changes
const keep = (db, owner, path, body) => db.prepare(`INSERT INTO docs (account, path, col, body, rev, at) VALUES (?1, ?2, ?3, ?4, (SELECT COALESCE(MAX(rev), 0) + 1 FROM docs WHERE account = ?1), ?5)
      ON CONFLICT (account, path) DO UPDATE SET body = excluded.body, rev = excluded.rev, at = excluded.at RETURNING rev`)
  .bind(owner, path, path.slice(0, path.lastIndexOf('/')), body, Date.now());

// Days off. A days off board is a site of type "Crew" holding people, their days off, and a log of changes. Only management writes to it
// directly. Everyone else comes through here, and can only ask for days, or cancel their own.
const DATE = /^20\d\d-\d\d-\d\d$/, day = s => Date.parse(s + 'T12:00:00Z'), GAP = 28, nice = s => new Date(day(s)).toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric', timeZone: 'UTC' });
async function daysOff(req, env, me) {
  const db = env.DB, b = await req.json().catch(() => null) || {}, w = await where(db, me, String(b.site || ''));
  const board = w && await db.prepare("SELECT 1 FROM docs WHERE account = ? AND path = ? AND json_extract(body, '$.type') = 'Crew'").bind(w.owner, 'sites/' + w.site).first();
  if (!board) return no('You’re not on this board anymore.', 403);
  if (await tooMany(db, 'off ' + me.account, 40, DAY)) return no('That’s a lot of changes for one day. Try again tomorrow.', 429);
  const col = `sites/${w.site}/items`, mine = w.mine ? 'owner' : String(b.site), f = await profileOf(db, me.account), today = new Date(Date.now() - 6 * 36e5).toISOString().slice(0, 10); // the crew is on Central time
  const all = (await db.prepare('SELECT path, body FROM docs WHERE account = ? AND col = ? AND body IS NOT NULL').bind(w.owner, col).all()).results.map(r => ({ id: r.path.slice(col.length + 1), ...JSON.parse(r.body) }));
  const linked = all.find(x => x.kind === 'person' && x.member === mine), who = linked?.name || f.name;
  const log = (type, what) => keep(db, w.owner, `${col}/log-${rand(8)}`, JSON.stringify({ kind: 'log', type, who, what, by: f.name || me.name, at: Date.now() }));
  if (b.do === 'cancel') {
    const o = all.find(x => x.id === b.id && x.kind === 'off');
    if (!o || !(o.by === mine || (linked && o.who === linked.name))) return no('You can only cancel your own days off.', 403);
    if (o.e < today) return no('Those days have already passed.');
    await keep(db, w.owner, `${col}/${o.id}`, null).run(); await log('rm', `Canceled ${nice(o.s)} to ${nice(o.e)}`).run();
    return json({ ok: true });
  }
  if (!who) return no('Add your name in your profile first, so everyone can see whose days these are.');
  const { s, e } = b;
  if (!DATE.test(s) || !DATE.test(e) || !(day(s) > 0) || !(day(e) > 0) || e < s) return no('Pick a start and an end.');
  if (new Date(day(s)).getUTCDay() !== 3 || new Date(day(e)).getUTCDay() !== 2) return no('Days off start on a Wednesday and end on a Tuesday.');
  if (s <= today) return no('Pick a Wednesday after today.');
  if (day(e) - day(s) > 28 * DAY || day(s) - Date.now() > 750 * DAY) return no('Pick a shorter or sooner break.');
  for (const o of all.filter(x => x.kind === 'off' && (x.who === who || x.by === mine))) {
    if (o.s <= e && o.e >= s) return no(`You already have ${nice(o.s)} to ${nice(o.e)}.`);
    if (Math.round((o.e < s ? day(s) - day(o.e) : day(o.s) - day(e)) / DAY) - 1 < GAP) return no(`You need at least 4 work weeks between breaks. The closest one is ${nice(o.s)} to ${nice(o.e)}.`);
  }
  const crew = all.find(x => x.kind === 'person' && x.name === who)?.crew || (f.job === 'operator' ? 'Operators' : 'Coordinators');
  if (!all.some(x => x.kind === 'person' && x.name === who)) await keep(db, w.owner, `${col}/person-${rand(8)}`, JSON.stringify({ kind: 'person', name: who, crew, note: '' })).run();
  await keep(db, w.owner, `${col}/off-${rand(8)}`, JSON.stringify({ kind: 'off', who, crew, s, e, req: true, by: mine })).run(); await log('mv', `Asked for ${nice(s)} to ${nice(e)}`).run();
  return json({ ok: true });
}
const ADMIN = ['accounts', 'reset-link', 'reset-stop'], PEOPLE = ['off', 'invite', 'uninvite', 'remove', 'role', 'join', 'leave'];

const PATH = /^(sites|sites\/[\w-]{1,80}\/items)\/[\w-]{1,80}$/, COL = /^(sites|sites\/[\w-]{1,80}\/items)$/, PAGE = 1000;

async function api(req, env) {
  const url = new URL(req.url), at = url.pathname.slice(5), m = req.method, db = env.DB;
  // Changes only from this site's own page: other sites can't send this header.
  const as = req.headers.get('x-sand');
  if (m !== 'GET' && !as) return no('Refused.', 403);
  await setup(db);
  if (m === 'POST' && ['create', 'sign-in', 'reset'].includes(at)) return accounts(at, req, env);
  if (m === 'POST' && ['reset-peek', 'reset-use'].includes(at)) return byLink(at, req, db);
  if (at === 'peek' && m === 'POST') { // what an invite is for, shown before making an account; needs the link's secret
    if (await tooMany(db, 'peek ' + from(req), 60, QUARTER)) return no(WAIT, 429);
    const b = await req.json().catch(() => null) || {}, i = await invite(db, b.token);
    return i ? json({ pad: i.pad, role: i.role, by: i.by }) : no(OLD, 404);
  }
  const me = await current(req, env);
  // The page also says whose data it holds, so one person's unsaved edits never land in another's account.
  if (!me || ((at === 'docs' || at === 'people' || ADMIN.includes(at) || (m !== 'GET' && (at === 'profile' || PEOPLE.includes(at))) || (m !== 'GET' && (at === 'photo' || at === 'read'))) && as !== me.account)) return no('Sign in.', 401);
  if (at === 'me' && m === 'GET') return json({ account: me.account, name: me.name, admin: await isAdmin(db, me.account), profile: await profileOf(db, me.account) }, 200, me.renew);
  if (at === 'profile' && m === 'PUT') {
    const f = tidyProfile(await req.json().catch(() => null) || {});
    await db.prepare('INSERT INTO profiles (account, body) VALUES (?, ?) ON CONFLICT (account) DO UPDATE SET body = excluded.body').bind(me.account, JSON.stringify(f)).run();
    return json({ profile: f }, 200, me.renew);
  }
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
    await db.batch(['DELETE FROM shares WHERE owner = ?', 'DELETE FROM shares WHERE account = ?', 'DELETE FROM invites WHERE owner = ?', 'DELETE FROM profiles WHERE account = ?', 'DELETE FROM docs WHERE account = ?', 'DELETE FROM resets WHERE account = ?', 'DELETE FROM admins WHERE account = ?', 'DELETE FROM logins WHERE account = ?', 'DELETE FROM accounts WHERE id = ?'].map(s => db.prepare(s).bind(me.account)));
    return json({ ok: true }, 200, { 'set-cookie': cookie('', 0) });
  }
  if (at === 'photo') return photo(req, env, me, url.searchParams.get('id') || '', url.searchParams.get('s') || '');
  if (at === 'read' && m === 'POST') { const of = url.searchParams.get('of'); return readPicture(req, env, me, of === 'screen' || of === 'sign', of === 'sign'); }
  if (at === 'off' && m === 'POST') return daysOff(req, env, me);
  if ((at === 'people' && m === 'GET') || (PEOPLE.includes(at) && m === 'POST')) return people(at, req, env, me, url);
  if ((at === 'accounts' && m === 'GET') || (ADMIN.includes(at) && at !== 'accounts' && m === 'POST')) return resetting(at, req, db, me);
  if (at !== 'docs') return no('Not found.', 404);
  if (m === 'GET') { // everything in a collection that changed after `since`; a deleted document comes back as null
    const col = url.searchParams.get('c') || '', since = Number(url.searchParams.get('since')) || 0;
    if (!COL.test(col)) return no('Bad collection.');
    const w = await where(db, me, col.split('/')[1] || ''); if (!w) return no('You’re not on this pad anymore.', 403);
    const real = w.mine ? col : `sites/${w.site}/items`;
    const { results } = await db.prepare('SELECT path, body, rev FROM docs WHERE account = ? AND col = ? AND rev > ? ORDER BY rev LIMIT ?').bind(w.owner, real, since, PAGE).all();
    return json({ docs: results.map(r => ({ id: r.path.slice(real.length + 1), rev: r.rev, data: r.body ? JSON.parse(r.body) : null })), more: results.length === PAGE, ...(col === 'sites' ? { shared: await shared(db, me) } : {}) }, 200, me.renew);
  }
  if (m === 'PUT' || m === 'DELETE') {
    const path = url.searchParams.get('p') || '';
    if (!PATH.test(path)) return no('Bad path.');
    const bits = path.split('/'), w = await where(db, me, bits[1]);
    if (!w) return no('You’re not on this pad anymore.', 403);
    if (!w.edit || (!w.mine && m === 'DELETE' && bits.length === 2)) return no(LOOK, 403);
    bits[1] = w.site; const real = bits.join('/');
    let body = null;
    if (m === 'PUT') {
      const text = await req.text(); let o;
      try { o = JSON.parse(text); } catch {}
      if (text.length > 32768 || !o || typeof o !== 'object' || Array.isArray(o)) return no('Bad document.');
      if (bits.length === 2) delete o.shared; // who it's shared with is never the page's to say
      body = JSON.stringify(o);
    }
    const day = Math.floor(Date.now() / DAY);
    const count = await db.prepare('UPDATE accounts SET writes = CASE WHEN day = ?1 THEN writes + 1 ELSE 1 END, day = ?1 WHERE id = ?2 RETURNING writes').bind(day, me.account).first();
    if (!count || count.writes > MAX_WRITES) return no('Too many saves today. Entries stay on this phone and save tomorrow.', 429);
    const row = await keep(db, w.owner, real, body).first();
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
