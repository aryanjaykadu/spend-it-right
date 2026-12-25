// Lets the app be installed and open its frame without the server. Plans always come fresh from the server and are never stored.
const BOX = 'spend-it-right-1', FRAME = ['/', '/static/app.css', '/static/material.js', '/static/feel.js', '/static/voice.js', '/static/app.js', '/static/fonts/roboto-flex-latin.woff2', '/static/brand/icon-192.png'];
self.addEventListener('install', e => e.waitUntil(caches.open(BOX).then(c => c.addAll(FRAME)).then(() => self.skipWaiting())));
self.addEventListener('activate', e => e.waitUntil(caches.keys().then(k => Promise.all(k.filter(x => x !== BOX).map(x => caches.delete(x)))).then(() => self.clients.claim())));
self.addEventListener('fetch', e => { const u = new URL(e.request.url); if (e.request.method !== 'GET' || u.origin !== location.origin || u.pathname.startsWith('/api')) return;
  e.respondWith(fetch(e.request).then(r => { if (r.ok && !r.redirected) { const k = r.clone(); caches.open(BOX).then(c => c.put(u.pathname, k)); } return r; }).catch(() => caches.match(u.pathname).then(r => r || Response.error()))); });
