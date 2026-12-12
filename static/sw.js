const CACHE_NAME = 'bible-shell-v5';
const MAX_DYNAMIC_ENTRIES = 80;
const SHELL = [
  '/bible/',
  '/bible/static/styles.css',
  '/bible/static/verses.js',
  '/bible/static/search.js',
  '/bible/static/search-worker.js',
  '/bible/static/app.webmanifest'
];

self.addEventListener('install', event => {
  event.waitUntil(caches.open(CACHE_NAME).then(cache => cache.addAll(SHELL)));
  self.skipWaiting();
});

self.addEventListener('activate', event => {
  event.waitUntil(
    caches.keys().then(keys => Promise.all(
      keys.filter(key => key.startsWith('bible-shell-') && key !== CACHE_NAME).map(key => caches.delete(key))
    ))
  );
  self.clients.claim();
});

async function cacheResponse(request, response) {
  if (!response.ok) return;

  const cache = await caches.open(CACHE_NAME);
  await cache.put(request, response.clone());
  const keys = await cache.keys();
  const dynamicKeys = keys.filter(key => !SHELL.includes(new URL(key.url).pathname));
  for (const key of dynamicKeys.slice(0, Math.max(0, dynamicKeys.length - MAX_DYNAMIC_ENTRIES))) {
    await cache.delete(key);
  }
}

function fetchAndCache(request) {
  return fetch(request).then(response => {
    cacheResponse(request, response).catch(() => {});
    return response;
  });
}

self.addEventListener('fetch', event => {
  const { origin, pathname: requestPath, searchParams } = new URL(event.request.url);
  if (event.request.method !== 'GET' || origin !== self.location.origin || !requestPath.startsWith('/bible/')) return;
  const isStaticAsset = requestPath.startsWith('/bible/static/');
  const isSearchIndex = requestPath.startsWith('/bible/search-index-');
  const isDocument = requestPath === '/bible/' || requestPath.endsWith('/') || requestPath.endsWith('.html');

  if (isStaticAsset || (isSearchIndex && searchParams.has('rev'))) {
    event.respondWith(
      caches.match(event.request)
        .then(cached => cached || fetchAndCache(event.request))
    );
    return;
  }

  // The homepage supplies the current search index revisions.
  if (requestPath === '/bible/' || requestPath === '/bible/index.html') {
    event.respondWith(fetchAndCache(event.request).catch(() => caches.match('/bible/')));
    return;
  }

  if (isDocument) {
    event.respondWith(
      caches.match(event.request).then(cached => {
        const refresh = fetchAndCache(event.request);
        if (cached) {
          event.waitUntil(refresh.catch(() => undefined));
          return cached;
        }
        return refresh;
      }).catch(() => caches.match(event.request).then(cached => cached || caches.match('/bible/')))
    );
    return;
  }

  event.respondWith(
    fetchAndCache(event.request)
      .catch(() => caches.match(event.request).then(cached => cached || Response.error()))
  );
});

self.addEventListener('message', event => {
  if (event.data?.type === 'CLEAR_CACHE') {
    event.waitUntil(caches.delete(CACHE_NAME).then(() => caches.open(CACHE_NAME).then(cache => cache.addAll(SHELL))));
  }
});
