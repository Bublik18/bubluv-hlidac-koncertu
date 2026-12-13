// GigRadar service worker – potřeba pro instalaci z Chromu (PWA).
// koncerty.json jde vždy ze sítě (čerstvá data), ostatní
// cache-first s aktualizací na pozadí. Při změně vzhledu
// zvýšit verzi cache, stará se při aktivaci smaže.
const CACHE = "gigradar-v1";
const ASSETS = [
  "./",
  "index.html",
  "manifest.json",
  "pozadi.jpg",
  "panel.jpg",
  "karta.jpg",
  "oranzova.jpg",
  "logo.jpg",
  "parohac.png",
  "parohac-cerny.png",
  "ikona-192.png",
  "ikona-512.png",
  "apple-touch-icon.png",
  "favicon-32.png",
  "favicon.ico"
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE)
      .then((cache) => cache.addAll(ASSETS))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(
        keys.filter((key) => key !== CACHE)
          .map((key) => caches.delete(key))
      ))
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (event) => {
  const url = new URL(event.request.url);
  if (event.request.method !== "GET" || url.origin !== self.location.origin) {
    return;
  }
  // Čerstvá data koncertů vždy ze sítě, cache jen jako záloha offline.
  if (url.pathname.endsWith("koncerty.json")) {
    event.respondWith(
      fetch(event.request)
        .then((response) => {
          const copy = response.clone();
          caches.open(CACHE).then((cache) => cache.put(event.request, copy));
          return response;
        })
        .catch(() => caches.match(event.request))
    );
    return;
  }
  // Ostatní: cache-first, na pozadí aktualizovat.
  event.respondWith(
    caches.match(event.request, { ignoreSearch: true }).then((cached) => {
      const network = fetch(event.request)
        .then((response) => {
          if (response && response.ok) {
            const copy = response.clone();
            caches.open(CACHE).then((cache) => cache.put(event.request, copy));
          }
          return response;
        })
        .catch(() => cached);
      return cached || network;
    })
  );
});
