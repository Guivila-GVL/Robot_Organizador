/* Service Worker ligero para JARVIS Móvil (/mobile) - habilita WebAPK en Chrome Android */
const CACHE_NAME = "jarvis-mobile-v2";
const SHELL_ASSETS = [
  "/mobile",
  "/static/manifest-mobile.json",
  "/static/icons/icon-192.png",
  "/static/icons/icon-512.png",
  "/static/favicon.svg"
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(SHELL_ASSETS).catch(() => {}))
  );
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k)))
    )
  );
  self.clients.claim();
});

self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);

  // Nunca cachear llamadas dinámicas a la API
  if (url.pathname.startsWith("/api/")) return;

  // Network-first con fallback a caché para shell móvil y estáticos
  event.respondWith(
    fetch(req)
      .then((res) => {
        if (res && res.status === 200 && url.origin === self.location.origin) {
          const clone = res.clone();
          caches.open(CACHE_NAME).then((cache) => cache.put(req, clone)).catch(() => {});
        }
        return res;
      })
      .catch(() => caches.match(req).then((cached) => cached || caches.match("/mobile")))
  );
});
