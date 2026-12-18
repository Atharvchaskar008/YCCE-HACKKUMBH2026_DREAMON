/**
 * Offline service worker for DREAMON Field.
 *
 * Offline is the PRIMARY mode, not a fallback. There is no signal inside a
 * reserve, so a field tool that needs a network is not a field tool.
 *
 * What is cached, and the rule behind each choice:
 *
 *   The app shell          - cached on install, served cache-first. Every
 *                            screen must open with the radio off.
 *   The habitat grid       - cached on first use. It is a static reference
 *                            file that changes when we publish a new one,
 *                            not something that goes stale hourly.
 *   A scientific RESULT    - NEVER cached. A stale habitat figure presented
 *                            as current is worse than no figure at all, and
 *                            this is the one place where being helpful would
 *                            be dishonest.
 *   The guard's own reports- not here; they live in localStorage, which
 *                            survives the app being closed and does not
 *                            depend on this worker running.
 */

const VERSION = "dreamon-field-v2";
const SHELL = [
  "/field/",
  "/field/index.html",
  "/field/field.css",
  "/field/field.js",
  "/field/i18n.js",
  "/field/map.js",
  "/field/icons.js",
  "/field/manifest.webmanifest",
  "/real_data/habitat/central_india_tiger_climate_elev.csv",
];

self.addEventListener("install", (event) => {
  event.waitUntil((async () => {
    const cache = await caches.open(VERSION);
    // addAll fails the whole install if any single file 404s, which would
    // leave the app with no offline copy at all. Each is added on its own so
    // one missing file costs only that file.
    await Promise.all(SHELL.map(async (url) => {
      try { await cache.add(new Request(url, { cache: "reload" })); }
      catch { /* that one file will be fetched from the network instead */ }
    }));
    await self.skipWaiting();
  })());
});

self.addEventListener("activate", (event) => {
  event.waitUntil((async () => {
    for (const key of await caches.keys()) {
      if (key !== VERSION) await caches.delete(key);
    }
    await self.clients.claim();
  })());
});

self.addEventListener("fetch", (event) => {
  const { request } = event;
  if (request.method !== "GET") return;

  const url = new URL(request.url);
  if (url.origin !== self.location.origin) return;

  // A computed scientific result is never served from cache. If the network
  // is gone the caller gets the failure and can say so, rather than being
  // handed a figure from an unknown time as though it were current.
  if (url.pathname.startsWith("/api/")) return;

  event.respondWith((async () => {
    const cached = await caches.match(request);
    if (cached) {
      // Refresh in the background so the next launch is current, without
      // making this one wait for a network that may not be there.
      event.waitUntil((async () => {
        try {
          const fresh = await fetch(request);
          if (fresh && fresh.ok) {
            const cache = await caches.open(VERSION);
            await cache.put(request, fresh.clone());
          }
        } catch { /* offline: the cached copy stands */ }
      })());
      return cached;
    }
    try {
      const fresh = await fetch(request);
      if (fresh && fresh.ok && (url.pathname.startsWith("/field/")
                                || url.pathname.startsWith("/real_data/"))) {
        const cache = await caches.open(VERSION);
        await cache.put(request, fresh.clone());
      }
      return fresh;
    } catch {
      // Last resort for a navigation: the shell, so the app opens and can
      // explain itself rather than showing the browser's error page.
      if (request.mode === "navigate") {
        const shell = await caches.match("/field/index.html");
        if (shell) return shell;
      }
      throw new Error("offline and not cached");
    }
  })());
});
