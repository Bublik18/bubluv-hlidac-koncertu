// GigRadar service worker – potřeba pro instalaci z Chromu (PWA).
// Stránka (HTML) a koncerty.json jdou vždy nejdřív ze sítě,
// aby se úpravy ukázaly hned; cache je jen záloha offline.
// Ostatní soubory (obrázky, ikony) cache-first s aktualizací
// na pozadí. Při změně vzhledu zvýšit verzi cache, stará se
// při aktivaci smaže.
const CACHE = "gigradar-v56";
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
  "favicon.ico",
  "qr.png",
  "noviny.jpg",
  "ohen.webp"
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

// Ze sítě nejdřív, čerstvou kopii uložit do cache, offline
// sáhnout do cache. Pro stránku i data koncertů.
function networkFirst(event) {
  return fetch(event.request)
    .then((response) => {
      if (response && response.ok) {
        const copy = response.clone();
        caches.open(CACHE).then((cache) => cache.put(event.request, copy));
      }
      return response;
    })
    .catch(() => caches.match(event.request, { ignoreSearch: true }));
}

self.addEventListener("fetch", (event) => {
  const url = new URL(event.request.url);
  if (event.request.method !== "GET" || url.origin !== self.location.origin) {
    return;
  }
  // Stránka samotná: vždy čerstvá ze sítě, jinak by telefon
  // po úpravě dál ukazoval starou verzi z cache.
  const isPage = event.request.mode === "navigate" ||
    url.pathname.endsWith("/") ||
    url.pathname.endsWith(".html");
  // Čerstvá data koncertů vždy ze sítě, cache jen jako záloha offline.
  if (isPage || url.pathname.endsWith("koncerty.json")) {
    event.respondWith(networkFirst(event));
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
