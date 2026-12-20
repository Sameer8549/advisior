const CACHE_NAME = "crop-advisor-v4";
const APP_SHELL = ["/", "/index.html", "/manifest.webmanifest", "/favicon.png"];
const CACHEABLE_API_PREFIXES = [
  "/v1/weather",
  "/v1/outlook",
  "/v1/advisor/days",
  "/v1/crops",
  "/v1/languages",
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches
      .open(CACHE_NAME)
      .then((cache) => cache.addAll(APP_SHELL))
      .catch(() => undefined),
  );
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) =>
        Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k))),
      ),
  );
  self.clients.claim();
});

self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.method !== "GET") return;

  const url = new URL(req.url);
  const isCacheableApi = CACHEABLE_API_PREFIXES.some((prefix) => url.pathname.startsWith(prefix));

  if (isCacheableApi) {
    event.respondWith(
      fetch(req)
        .then(async (resp) => {
          if (resp.ok) {
            const clone = resp.clone();
            const headers = new Headers(clone.headers);
            headers.set("X-Advisior-Cached-At", new Date().toISOString());
            const body = await clone.arrayBuffer();
            const cache = await caches.open(CACHE_NAME);
            await cache.put(
              req,
              new Response(body, { status: clone.status, statusText: clone.statusText, headers }),
            );
          }
          return resp;
        })
        .catch(async () => {
          const cached = await caches.match(req);
          if (cached) {
            const headers = new Headers(cached.headers);
            headers.set("X-Advisior-Offline-Cache", "1");
            return new Response(cached.body, {
              status: cached.status,
              statusText: cached.statusText,
              headers,
            });
          }
          return new Response(
            JSON.stringify({ status: "unavailable", detail: "Offline with no cached data" }),
            { status: 503, headers: { "Content-Type": "application/json" } },
          );
        }),
    );
    return;
  }

  if (url.origin === self.location.origin) {
    // Self-hosted Anek WOFF2 fonts: cache-first for fast offline rendering
    if (url.pathname.endsWith(".woff2")) {
      event.respondWith(
        caches.match(req).then((cached) => {
          if (cached) return cached;
          return fetch(req).then((resp) => {
            if (resp.ok) {
              const copy = resp.clone();
              void caches.open(CACHE_NAME).then((cache) => cache.put(req, copy));
            }
            return resp;
          });
        }),
      );
      return;
    }

    const isHtmlNav =
      req.mode === "navigate" || url.pathname === "/" || url.pathname === "/index.html";
    if (isHtmlNav) {
      event.respondWith(
        fetch(req)
          .then((resp) => {
            if (resp.ok) {
              const copy = resp.clone();
              void caches.open(CACHE_NAME).then((cache) => cache.put(req, copy));
            }
            return resp;
          })
          .catch(async () => (await caches.match(req)) || (await caches.match("/index.html"))),
      );
      return;
    }

    event.respondWith(
      caches.match(req).then((cached) => {
        const net = fetch(req)
          .then((resp) => {
            if (resp.ok) {
              const copy = resp.clone();
              void caches.open(CACHE_NAME).then((cache) => cache.put(req, copy));
            }
            return resp;
          })
          .catch(() => cached);
        return cached || net;
      }),
    );
  }
});
