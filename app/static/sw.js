// Service worker: lets Spotter open with the server off.
const VERSION = '__VERSION__';
const STATIC = 'spotter-static-' + VERSION, PAGES = 'spotter-pages';
const A = '/s/' + VERSION + '/';
const CORE = ['/app', A + 'app.css', A + 'settings.js', A + 'workout.js', A + 'sync.js', A + 'offline.js',
              '/static/icon-192.png', '/static/icon-180.png', '/manifest.webmanifest'];

self.addEventListener('install', e => {
  e.waitUntil(caches.open(STATIC).then(c => c.addAll(CORE.map(u => new Request(u, { cache: 'reload' })))).then(() => self.skipWaiting()));
});
self.addEventListener('activate', e => {
  e.waitUntil(caches.keys().then(keys => Promise.all(keys.filter(k => k.startsWith('spotter-static-') && k !== STATIC).map(k => caches.delete(k))))
    .then(() => self.clients.claim()));
});

function timeout(ms) { return new Promise((_, reject) => setTimeout(() => reject(new Error('timeout')), ms)); }

self.addEventListener('fetch', e => {
  const req = e.request, url = new URL(req.url);
  if (req.method !== 'GET' || url.origin !== location.origin || url.pathname.startsWith('/api/')) return;
  if (url.pathname.startsWith('/s/')) {   // app styles and scripts: the address changes with every update
    const file = url.pathname.split('/').pop();
    e.respondWith(caches.match(url.pathname).then(hit => hit || fetch(req).then(r => {
      if (r.ok && url.pathname.startsWith(A)) { const copy = r.clone(); caches.open(STATIC).then(c => c.put(url.pathname, copy)); }
      return r;
    }).catch(() => caches.match(A + file).then(now => now || Response.error()))));   // a kept page from before an update, opened with the server off
    return;
  }
  if (url.pathname.startsWith('/static/') || url.pathname === '/manifest.webmanifest') {
    e.respondWith(caches.match(req, { ignoreSearch: true }).then(hit => hit || fetch(req).then(r => {
      if (r.ok) { const copy = r.clone(); caches.open(STATIC).then(c => c.put(req, copy)); }
      return r;
    })));
    return;
  }
  if (url.pathname.startsWith('/media/')) {   // exercise clips: from the phone if kept, with byte ranges so video plays on iPhone
    e.respondWith(caches.match(url.pathname + url.search).then(hit => hit || fetch(new Request(url.pathname + url.search)).then(r => {
      if (r.ok) { const copy = r.clone(); caches.open('spotter-media').then(c => c.put(url.pathname + url.search, copy)); }
      return r;
    })).then(res => {
      const range = req.headers.get('range');
      if (!range || !res.ok) return res;
      return res.arrayBuffer().then(buf => {
        const m = /bytes=(\d*)-(\d*)/.exec(range) || [], size = buf.byteLength;
        let start = m[1] ? parseInt(m[1], 10) : size - parseInt(m[2] || '0', 10);
        let end = m[1] && m[2] ? Math.min(parseInt(m[2], 10), size - 1) : size - 1;
        start = Math.max(0, Math.min(start, size - 1));
        return new Response(buf.slice(start, end + 1), { status: 206, statusText: 'Partial Content', headers: {
          'Content-Type': res.headers.get('Content-Type') || 'video/mp4', 'Content-Range': 'bytes ' + start + '-' + end + '/' + size,
          'Content-Length': String(end - start + 1), 'Accept-Ranges': 'bytes' } });
      });
    }));
    return;
  }
  if (req.mode !== 'navigate') return;
  const local = url.pathname === '/app' || url.pathname.startsWith('/offline/');
  e.respondWith(
    Promise.race([fetch(req), timeout(4000)]).then(r => {
      if (r.ok && url.pathname.startsWith('/offline/')) { const copy = r.clone(); caches.open(PAGES).then(c => c.put(url.pathname, copy)); }
      return r;
    }).catch(() => {
      // server is off or unreachable
      if (local) return caches.match(url.pathname, { ignoreSearch: true }).then(hit => hit || caches.match('/app'));
      return caches.match('/app').then(hit => hit ? Response.redirect('/app', 302) : Response.error());
    })
  );
});

// ---------- reminders sent from the server ----------
self.addEventListener('push', e => {
  let d = {};
  try { d = e.data ? e.data.json() : {}; } catch (err) { d = { body: e.data ? e.data.text() : '' }; }
  e.waitUntil(self.registration.showNotification(d.title || 'Spotter', { body: d.body || '', icon: '/static/icon-192.png', badge: '/static/icon-192.png', data: { url: d.url || '/' } }));
});
self.addEventListener('notificationclick', e => {
  e.notification.close();
  const url = (e.notification.data && e.notification.data.url) || '/';
  e.waitUntil(self.clients.matchAll({ type: 'window', includeUncontrolled: true }).then(list => {
    for (const c of list) { if ('focus' in c) { if ('navigate' in c) c.navigate(url).catch(() => {}); return c.focus(); } }
    return self.clients.openWindow(url);
  }));
});
