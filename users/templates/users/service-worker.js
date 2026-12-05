// Cambia este nombre para descartar la caché anterior en los dispositivos.
const CACHE_NAME = "iterrunners-v4";
const APP_SHELL = [
  "/static/css/style.css",
  "/static/manifest.webmanifest?v=3",
  "/static/imagen/icono.jpg?v=3"
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(APP_SHELL))
  );
  self.skipWaiting();
});

// Al activar una versión nueva, elimina las cachés con otro nombre.
self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((key) => key !== CACHE_NAME).map((key) => caches.delete(key)))
    )
  );
  self.clients.claim();
});

self.addEventListener("fetch", (event) => {
  if (event.request.method !== "GET") {
    return;
  }

  const requestUrl = new URL(event.request.url);
  const isSameOrigin = requestUrl.origin === self.location.origin;

  if (!isSameOrigin) {
    return;
  }

  if (
    requestUrl.pathname === "/static/manifest.webmanifest" ||
    requestUrl.pathname === "/service-worker.js"
  ) {
    event.respondWith(fetch(event.request));
    return;
  }

  // Solo los archivos estáticos usan caché; las páginas siempre se piden al servidor.
  const isStaticAsset = requestUrl.pathname.startsWith("/static/");

  if (!isStaticAsset) {
    event.respondWith(fetch(event.request));
    return;
  }

  // Usa primero la copia guardada; si no existe, descarga el archivo y lo guarda.
  event.respondWith(
    caches.match(event.request).then((cachedResponse) => {
      if (cachedResponse) {
        return cachedResponse;
      }

      return fetch(event.request)
        .then((networkResponse) => {
          const responseClone = networkResponse.clone();
          caches.open(CACHE_NAME).then((cache) => {
            cache.put(event.request, responseClone);
          });
          return networkResponse;
        })
        .catch(() => caches.match("/"));
    })
  );
});
