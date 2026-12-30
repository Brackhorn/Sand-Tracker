// Opens the app with no signal: the newest copy from the network, or the last one kept if that takes too long.
const NAME = 'sand-45', SHELL = ['/', '/web.js', '/manifest.webmanifest', '/icon-192.png'];
addEventListener('install', e => { skipWaiting(); e.waitUntil(caches.open(NAME).then(c => c.addAll(SHELL))); });
addEventListener('activate', e => e.waitUntil((async () => { for (const k of await caches.keys()) if (k !== NAME) await caches.delete(k); await clients.claim(); })()));
addEventListener('fetch', e => {
  const u = new URL(e.request.url), mine = u.origin === location.origin, font = /^fonts\.(googleapis|gstatic)\.com$/.test(u.hostname);
  if (e.request.method !== 'GET' || (mine && u.pathname.startsWith('/api/')) || !(mine || font)) return;
  e.respondWith((async () => {
    const c = await caches.open(NAME), old = await c.match(e.request, { ignoreSearch: mine });
    if (font && old) return old;
    const net = fetch(e.request).then(r => { if (r.ok || r.type === 'opaque') e.waitUntil(c.put(e.request, r.clone())); return r; });
    if (!old) return net;
    return Promise.race([net.catch(() => old), new Promise(r => setTimeout(r, 4000, old))]);
  })());
});
// alerts: shown as they come, and tapping one opens the app
addEventListener('push', e => { let d = {}; try { d = e.data.json(); } catch {} e.waitUntil(registration.showNotification(d.title || 'Sand Tracker', { body: d.body || '', tag: d.tag, renotify: !!d.tag, icon: '/icon-192.png' })); });
addEventListener('notificationclick', e => { e.notification.close(); e.waitUntil((async () => { const l = await clients.matchAll({ type: 'window', includeUncontrolled: true }); return l[0] ? l[0].focus() : clients.openWindow('/'); })()); });
