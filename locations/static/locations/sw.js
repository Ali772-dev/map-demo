const SHELL_CACHE = "geoquest-shell-v2";
const TILE_CACHE = "geoquest-xankendi-tiles-v2";

const SHELL_ASSETS = [
    "/locations/map/",
    "/static/locations/manifest.json",
    "/static/locations/maps-and-flags.png",
];

self.addEventListener("install", (event) => {
    event.waitUntil(
        caches.open(SHELL_CACHE).then((cache) =>
            Promise.allSettled(SHELL_ASSETS.map((url) => cache.add(url)))
        )
    );
    self.skipWaiting();
});

self.addEventListener("activate", (event) => {
    event.waitUntil(
        caches.keys().then((keys) =>
            Promise.all(
                keys
                    .filter((k) => k !== SHELL_CACHE && k !== TILE_CACHE)
                    .map((k) => caches.delete(k))
            )
        )
    );
    self.clients.claim();
});

self.addEventListener("fetch", (event) => {
    const req = event.request;
    if (req.method !== "GET") return;
    const url = new URL(req.url);

    // 1. CARTO Voyager / OSM Xankəndi tile-ları: Cache-first (internetsiz dərhal açılsın)
    if (
        url.hostname.endsWith("basemaps.cartocdn.com") ||
        url.hostname.endsWith("tile.openstreetmap.org")
    ) {
        event.respondWith(
            caches.open(TILE_CACHE).then((cache) =>
                cache.match(req).then((cached) => {
                    if (cached) return cached;
                    return fetch(req).then((resp) => {
                        if (resp && resp.ok) {
                            cache.put(req, resp.clone());
                        }
                        return resp;
                    });
                })
            )
        );
        return;
    }

    // 2. Xəritə səhifəsi və statik fayllar: Network-first, offline olduqda Cache fallback
    if (
        url.origin === self.location.origin &&
        (url.pathname === "/locations/map/" || url.pathname.startsWith("/static/locations/"))
    ) {
        event.respondWith(
            fetch(req)
                .then((resp) => {
                    if (resp && resp.ok) {
                        const clone = resp.clone();
                        caches.open(SHELL_CACHE).then((cache) => cache.put(req, clone));
                    }
                    return resp;
                })
                .catch(() => caches.match(req, { ignoreSearch: true }))
        );
    }
});
