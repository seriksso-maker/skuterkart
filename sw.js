const SHELL = 'sk-shell-v16';
const LIBS = 'sk-lib-v1';
const DATA = 'sk-data-v1';
const TILES = 'sk-tiles-v1';
const SHELL_FILES = ['./', './index.html', './manifest.json'];
const TILE_HOSTS = /(tile\.opentopomap\.org|tile\.openstreetmap\.org|elevation-tiles-prod|s3\.amazonaws\.com|server\.arcgisonline\.com|tiles\.opensnowmap\.org|tile-cyclosm\.openstreetmap\.fr|basemaps\.cartocdn\.com)/;
const STATIC_HOSTS = /(unpkg\.com|demotiles\.maplibre\.org)/;

self.addEventListener('install', e => {
  e.waitUntil(caches.open(SHELL).then(c => c.addAll(SHELL_FILES)).then(() => self.skipWaiting()));
});

self.addEventListener('activate', e => {
  e.waitUntil(
    caches.keys()
      .then(keys => Promise.all(keys.filter(k => k.startsWith('sk-shell-') && k !== SHELL).map(k => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', e => {
  const req = e.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);

  // Kartfliser: cache først, så nett (lagres automatisk)
  if (TILE_HOSTS.test(url.hostname)) {
    e.respondWith((async () => {
      const cache = await caches.open(TILES);
      const hit = await cache.match(req, { ignoreVary: true });
      if (hit) return hit;
      try {
        const res = await fetch(req);
        if (res.ok || res.type === 'opaque') cache.put(req, res.clone());
        return res;
      } catch {
        return new Response('', { status: 504 });
      }
    })());
    return;
  }

  // Bibliotek og skrifttyper har faste adresser: cache først
  if (STATIC_HOSTS.test(url.hostname)) {
    e.respondWith((async () => {
      const cache = await caches.open(LIBS);
      const hit = await cache.match(req, { ignoreVary: true });
      if (hit) return hit;
      const res = await fetch(req);
      if (res.ok) cache.put(req, res.clone());
      return res;
    })());
    return;
  }

  // Løypedata: vis lagret straks, hent ny versjon i bakgrunnen
  if (url.origin === location.origin && url.pathname.includes('/data/')) {
    e.respondWith((async () => {
      const cache = await caches.open(DATA);
      const hit = await cache.match(req);
      const net = fetch(req, { cache: 'no-cache' }).then(async res => { if (res.ok) await cache.put(req, res.clone()); return res; });
      if (hit) { e.waitUntil(net.catch(() => {})); return hit; }
      return net.catch(() => new Response('', { status: 504 }));
    })());
    return;
  }

  // Appen selv: nyeste versjon fra nett, men lagret versjon hvis nettet er tregt eller borte
  if (url.origin === location.origin) {
    e.respondWith((async () => {
      const cache = await caches.open(SHELL);
      const net = fetch(req, { cache: 'no-cache' }).then(res => { if (res.ok) cache.put(req, res.clone()); return res; }).catch(() => null);
      const hit = await cache.match(req, { ignoreSearch: true });
      if (!hit) return (await net) || new Response('Offline', { status: 503 });
      return (await Promise.race([net, new Promise(r => setTimeout(r, 1500, null))])) || hit;
    })());
  }
  // Alt annet (Overpass, vær, søk) går rett til nettet
});
