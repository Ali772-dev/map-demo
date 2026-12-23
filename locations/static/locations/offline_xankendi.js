// ============================================================================
// GeoQuest — Xankəndi Offline Xəritə (CARTO Voyager Google-tərzi + Tam HUD)
// ============================================================================
(function () {
    const TILE_CACHE_NAME = "geoquest-xankendi-tiles-v4";
    const SPOTS_STORAGE_KEY = "geoquest_xankendi_spots_v1";
    const QUEUE_STORAGE_KEY = "geoquest_offline_visits_v1";
    const PACK_META_KEY = "geoquest_xankendi_pack_meta_v4";
    const QUESTS_CACHE_KEY = "geoquest_cached_quests_v1";

    // Xankəndi şəhəri sərhədləri (mərkəz: 39.8177, 46.7528)
    const XANKENDI_CENTER = { lat: 39.8177, lng: 46.7528 };
    const XANKENDI_BOUNDS = {
        minLat: 39.796,
        maxLat: 39.842,
        minLng: 46.722,
        maxLng: 46.784,
    };
    const XANKENDI_CENTER_Z16 = {
        minLat: 39.808,
        maxLat: 39.828,
        minLng: 46.738,
        maxLng: 46.768,
    };

    const CAT_STYLE = {
        historical: { icon: "🏛️", c1: "#f59e0b", c2: "#d97706" },
        restaurant: { icon: "🍽️", c1: "#fb7185", c2: "#e11d48" },
        landmark: { icon: "📸", c1: "#60a5fa", c2: "#2563eb" },
        park: { icon: "🌿", c1: "#34d399", c2: "#059669" },
        coin: { icon: "🪙", c1: "#facc15", c2: "#d97706" },
    };

    let offlineActive = false;
    let offlineZoom = 15;
    let offlineCenter = { ...XANKENDI_CENTER };
    let offlineUserPos = null;
    let offlineSpots = [];
    let tileBitmapCache = new Map();
    let userAvatarImg = null;
    let isDragging = false;
    let dragStart = null;
    let pinchStartDist = null;
    let offlineWatchId = null;

    function getTileUrl(z, x, y) {
        return `https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/${z}/${y}/${x}`;
    }

    // ------------------------------------------------------------------------
    // Helpers: Web Mercator & Haversine
    // ------------------------------------------------------------------------
    function lngToTileX(lng, z) {
        return ((lng + 180) / 360) * Math.pow(2, z);
    }

    function latToTileY(lat, z) {
        const rad = (lat * Math.PI) / 180;
        return ((1 - Math.log(Math.tan(rad) + 1 / Math.cos(rad)) / Math.PI) / 2) * Math.pow(2, z);
    }

    function tileXToLng(x, z) {
        return (x / Math.pow(2, z)) * 360 - 180;
    }

    function tileYToLat(y, z) {
        const n = Math.PI - (2 * Math.PI * y) / Math.pow(2, z);
        return (180 / Math.PI) * Math.atan(0.5 * (Math.exp(n) - Math.exp(-n)));
    }

    function haversineMeters(lat1, lng1, lat2, lng2) {
        const R = 6371000;
        const dLat = ((lat2 - lat1) * Math.PI) / 180;
        const dLng = ((lng2 - lng1) * Math.PI) / 180;
        const a =
            Math.sin(dLat / 2) * Math.sin(dLat / 2) +
            Math.cos((lat1 * Math.PI) / 180) *
                Math.cos((lat2 * Math.PI) / 180) *
                Math.sin(dLng / 2) *
                Math.sin(dLng / 2);
        return R * 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
    }

    function buildXankendiTileList() {
        const urls = [];
        const addRange = (bounds, z) => {
            const xMin = Math.floor(lngToTileX(bounds.minLng, z));
            const xMax = Math.floor(lngToTileX(bounds.maxLng, z));
            const yMin = Math.floor(latToTileY(bounds.maxLat, z));
            const yMax = Math.floor(latToTileY(bounds.minLat, z));
            for (let x = xMin; x <= xMax; x++) {
                for (let y = yMin; y <= yMax; y++) {
                    urls.push(getTileUrl(z, x, y));
                }
            }
        };
        addRange(XANKENDI_BOUNDS, 13);
        addRange(XANKENDI_BOUNDS, 14);
        addRange(XANKENDI_BOUNDS, 15);
        addRange(XANKENDI_CENTER_Z16, 16);
        return urls;
    }

    // ------------------------------------------------------------------------
    // Cache Spots, Quests & Offline Visit Queue
    // ------------------------------------------------------------------------
    window.cacheXankendiSpots = function (allSpots) {
        if (!Array.isArray(allSpots)) return;
        const xk = allSpots.filter(
            (s) =>
                s.lat >= XANKENDI_BOUNDS.minLat - 0.05 &&
                s.lat <= XANKENDI_BOUNDS.maxLat + 0.05 &&
                s.lng >= XANKENDI_BOUNDS.minLng - 0.05 &&
                s.lng <= XANKENDI_BOUNDS.maxLng + 0.05
        );
        try {
            localStorage.setItem(SPOTS_STORAGE_KEY, JSON.stringify(xk));
        } catch (_) {}
        offlineSpots = xk;
    };

    window.cacheOfflineQuests = function (data) {
        if (!data) return;
        try {
            localStorage.setItem(QUESTS_CACHE_KEY, JSON.stringify(data));
        } catch (_) {}
    };

    window.getCachedOfflineQuests = function () {
        try {
            const raw = localStorage.getItem(QUESTS_CACHE_KEY);
            return raw ? JSON.parse(raw) : null;
        } catch (_) {
            return null;
        }
    };

    function loadCachedSpots() {
        try {
            const raw = localStorage.getItem(SPOTS_STORAGE_KEY);
            offlineSpots = raw ? JSON.parse(raw) : [];
        } catch (_) {
            offlineSpots = [];
        }
        // Online `coins` də mövcuddursa onları da istifadə et
        if ((!offlineSpots || offlineSpots.length === 0) && typeof coins !== "undefined" && Array.isArray(coins)) {
            window.cacheXankendiSpots(coins);
        }
    }

    function getOfflineQueue() {
        try {
            const raw = localStorage.getItem(QUEUE_STORAGE_KEY);
            return raw ? JSON.parse(raw) : [];
        } catch (_) {
            return [];
        }
    }

    function saveOfflineQueue(q) {
        try {
            localStorage.setItem(QUEUE_STORAGE_KEY, JSON.stringify(q));
        } catch (_) {}
    }

    function getCookieSafe(name) {
        if (typeof getCookie === "function") return getCookie(name);
        const match = document.cookie.match(new RegExp("(^| )" + name + "=([^;]+)"));
        return match ? decodeURIComponent(match[2]) : "";
    }

    function notifyUser(msg, type = "success") {
        if (typeof showTopNotification === "function") {
            showTopNotification(msg, type);
        }
    }

    function preloadUserAvatar() {
        const src = (typeof userAvatarUrl !== "undefined" && userAvatarUrl)
            ? userAvatarUrl
            : (typeof defaultAvatarUrl !== "undefined" ? defaultAvatarUrl : "");
        if (!src) return;
        const img = new Image();
        img.crossOrigin = "anonymous";
        img.onload = () => {
            userAvatarImg = img;
            if (offlineActive) drawOfflineMap();
        };
        img.src = src;
    }

    // ------------------------------------------------------------------------
    // Xankəndi Offline Paketini Yüklə (CARTO Voyager — Google Maps tərzi!)
    // ------------------------------------------------------------------------
    window.downloadXankendiOfflinePack = async function () {
        if (!("caches" in window)) {
            notifyUser("Bu brauzer offline yaddaşı dəstəkləmir.", "error");
            return;
        }
        const statusEl = document.getElementById("offline-pack-status");
        const btn = document.getElementById("download-xankendi-offline-btn");
        const urls = buildXankendiTileList();

        if (btn) btn.disabled = true;
        if (statusEl) statusEl.textContent = `📥 Yüklənir: 0 / ${urls.length}...`;

        try {
            const cache = await caches.open(TILE_CACHE_NAME);
            let done = 0;
            const batchSize = 8;
            for (let i = 0; i < urls.length; i += batchSize) {
                const batch = urls.slice(i, i + batchSize);
                await Promise.all(
                    batch.map(async (u) => {
                        try {
                            const existing = await cache.match(u);
                            if (!existing) {
                                const resp = await fetch(u, { mode: "cors" });
                                if (resp && resp.ok) {
                                    await cache.put(u, resp);
                                }
                            }
                        } catch (_) {}
                        done += 1;
                    })
                );
                if (statusEl) {
                    statusEl.textContent = `📥 Xankəndi yüklənir: ${done} / ${urls.length}`;
                }
            }
            if (typeof coins !== "undefined" && Array.isArray(coins) && coins.length > 0) {
                window.cacheXankendiSpots(coins);
            }
            // Tam Profil və Favoritlər səhifələrini də offline yaddaşa əlavə et
            try {
                const shellCache = await caches.open("geoquest-shell-v5");
                await Promise.allSettled([
                    shellCache.add("/locations/map/"),
                    shellCache.add("/locations/profile/"),
                    shellCache.add("/locations/favorites/"),
                ]);
            } catch (_) {}
            const meta = { count: urls.length, updatedAt: new Date().toLocaleDateString("az-AZ") };
            localStorage.setItem(PACK_META_KEY, JSON.stringify(meta));
            if (statusEl) statusEl.textContent = `✅ Xankəndi HD hazırdır (${meta.count} hissə)`;
            notifyUser("✅ Xankəndi HD offline xəritəsi yükləndi! İndi internetsiz də işləyəcək.");
        } catch (err) {
            if (statusEl) statusEl.textContent = "⚠️ Yükləmə yarımçıq qaldı, yenidən yoxlayın.";
            notifyUser("Offline xəritə yüklənərkən xəta baş verdi.", "error");
        } finally {
            if (btn) btn.disabled = false;
        }
    };

    function updateOfflinePackStatusUI() {
        const statusEl = document.getElementById("offline-pack-status");
        if (!statusEl) return;
        try {
            const meta = JSON.parse(localStorage.getItem(PACK_META_KEY) || "null");
            const qCount = getOfflineQueue().length;
            if (meta) {
                statusEl.textContent = `✅ Xankəndi HD yüklüdür (${meta.count} hissə)${qCount ? ` · ${qCount} gözləyən ziyarət` : ""}`;
            } else {
                statusEl.textContent = "Xankəndi HD xəritəsi (~1.5 MB) telefon yaddaşına yüklənir";
            }
        } catch (_) {}
    }

    // ------------------------------------------------------------------------
    // İnternet Gələndə Offline Ziyarətləri Avtomatik Sinxronlaşdır
    // ------------------------------------------------------------------------
    window.syncOfflineVisits = async function () {
        if (!navigator.onLine) return;
        const queue = getOfflineQueue();
        if (!queue.length) return;

        const remaining = [];
        let syncedCoins = 0;
        let syncedCount = 0;

        for (const item of queue) {
            try {
                const resp = await fetch(`/locations/collect-coin/${item.spot_id}/`, {
                    method: "POST",
                    headers: {
                        "X-CSRFToken": getCookieSafe("csrftoken"),
                        "Content-Type": "application/json",
                    },
                    body: JSON.stringify({ lat: item.lat, lng: item.lng }),
                });
                const data = await resp.json().catch(() => null);
                if (resp.ok && data && data.status === "ok") {
                    syncedCount += 1;
                    syncedCoins += item.amount || 0;
                    if (typeof updateWalletUI === "function") {
                        updateWalletUI(data.new_balance, data.total_earned);
                    }
                } else if (resp.status >= 400 && resp.status < 500) {
                    // Artıq ziyarət edilib
                } else {
                    remaining.push(item);
                }
            } catch (_) {
                remaining.push(item);
            }
        }

        saveOfflineQueue(remaining);
        updateOfflinePackStatusUI();
        if (syncedCount > 0) {
            notifyUser(`✅ ${syncedCount} offline ziyarət sinxronlaşdırıldı! (+${syncedCoins} Coin)`);
            if (typeof loadCoinsFromBackend === "function") loadCoinsFromBackend();
            if (typeof refreshQuestBadge === "function") refreshQuestBadge();
        }
    };

    // ------------------------------------------------------------------------
    // Xankəndi Offline Canvas Xəritəsi (Google Maps kimi təmiz görünüş!)
    // ------------------------------------------------------------------------
    function drawOfflineMap() {
        const canvas = document.getElementById("offline-map-canvas");
        if (!canvas || !offlineActive) return;

        const dpr = window.devicePixelRatio || 1;
        const w = canvas.clientWidth || window.innerWidth;
        const h = canvas.clientHeight || window.innerHeight;
        if (canvas.width !== Math.floor(w * dpr) || canvas.height !== Math.floor(h * dpr)) {
            canvas.width = Math.floor(w * dpr);
            canvas.height = Math.floor(h * dpr);
        }

        const ctx = canvas.getContext("2d");
        ctx.save();
        ctx.scale(dpr, dpr);
        ctx.fillStyle = "#f1f5f9";
        ctx.fillRect(0, 0, w, h);

        const z = offlineZoom;
        const tileSize = 256;
        const centerTX = lngToTileX(offlineCenter.lng, z);
        const centerTY = latToTileY(offlineCenter.lat, z);

        const startX = Math.floor(centerTX - w / (2 * tileSize)) - 1;
        const endX = Math.ceil(centerTX + w / (2 * tileSize)) + 1;
        const startY = Math.floor(centerTY - h / (2 * tileSize)) - 1;
        const endY = Math.ceil(centerTY + h / (2 * tileSize)) + 1;

        // Xəritə fonunu Google Maps kimi təmiz, açıq və yumşaq rəng palitrası ilə çək
        ctx.save();
        ctx.filter = "saturate(0.48) brightness(1.07) contrast(0.95)";
        for (let tx = startX; tx <= endX; tx++) {
            for (let ty = startY; ty <= endY; ty++) {
                const px = Math.round(w / 2 + (tx - centerTX) * tileSize);
                const py = Math.round(h / 2 + (ty - centerTY) * tileSize);
                const url = getTileUrl(z, tx, ty);
                const cachedImg = tileBitmapCache.get(url);

                if (cachedImg && cachedImg !== "loading" && cachedImg !== "miss") {
                    ctx.drawImage(cachedImg, px, py, tileSize, tileSize);
                } else {
                    ctx.strokeStyle = "rgba(15, 23, 42, 0.05)";
                    ctx.strokeRect(px, py, tileSize, tileSize);
                    if (!cachedImg) {
                        tileBitmapCache.set(url, "loading");
                        loadTileImage(url);
                    }
                }
            }
        }
        ctx.restore();

        // Kateqoriya filtrinə uyğun rəngli Google Maps tərzi +Coin həbləri çək
        const curCat = (typeof activeCategory !== "undefined" ? activeCategory : "all");
        const queuedIds = new Set(getOfflineQueue().map((q) => q.spot_id));

        if (curCat !== "none" && z >= 14) {
            offlineSpots.forEach((spot) => {
                if (curCat !== "all" && spot.category !== curCat) {
                    spot._px = null;
                    spot._py = null;
                    return;
                }
                const sx = w / 2 + (lngToTileX(spot.lng, z) - centerTX) * tileSize;
                const sy = h / 2 + (latToTileY(spot.lat, z) - centerTY) * tileSize;
                spot._px = sx;
                spot._py = sy;
                if (sx < -70 || sx > w + 70 || sy < -40 || sy > h + 40) return;

                const visited = spot.collected || spot.visited_today || queuedIds.has(spot.id);
                const st = CAT_STYLE[spot.category] || CAT_STYLE.landmark;
                const label = visited ? `${st.icon} ✅` : `${st.icon} +${spot.amount} 🪙`;
                const pillW = visited ? 58 : 78;
                const pillH = 28;

                ctx.save();
                ctx.shadowColor = "rgba(15, 23, 42, 0.28)";
                ctx.shadowBlur = 10;
                ctx.shadowOffsetY = 4;

                const grad = ctx.createLinearGradient(sx - pillW / 2, sy - pillH / 2, sx + pillW / 2, sy + pillH / 2);
                if (visited) {
                    grad.addColorStop(0, "#10b981");
                    grad.addColorStop(1, "#059669");
                } else {
                    grad.addColorStop(0, st.c1);
                    grad.addColorStop(1, st.c2);
                }

                ctx.beginPath();
                ctx.roundRect(sx - pillW / 2, sy - pillH / 2, pillW, pillH, 14);
                ctx.fillStyle = grad;
                ctx.fill();
                ctx.lineWidth = 2;
                ctx.strokeStyle = "#ffffff";
                ctx.stroke();
                ctx.restore();

                ctx.fillStyle = "#ffffff";
                ctx.font = "bold 12px Instrument Sans, -apple-system, sans-serif";
                ctx.textAlign = "center";
                ctx.textBaseline = "middle";
                ctx.fillText(label, sx, sy + 0.5);
            });
        }

        // İstifadəçinin canlı GPS mövqeyi (öz avatarı + mavi halqa!)
        if (offlineUserPos) {
            const ux = w / 2 + (lngToTileX(offlineUserPos.lng, z) - centerTX) * tileSize;
            const uy = h / 2 + (latToTileY(offlineUserPos.lat, z) - centerTY) * tileSize;

            ctx.beginPath();
            ctx.arc(ux, uy, 28, 0, Math.PI * 2);
            ctx.fillStyle = "rgba(37, 99, 235, 0.16)";
            ctx.fill();

            ctx.save();
            ctx.beginPath();
            ctx.arc(ux, uy, 18, 0, Math.PI * 2);
            ctx.closePath();
            ctx.fillStyle = "#ffffff";
            ctx.fill();
            ctx.clip();
            if (userAvatarImg) {
                ctx.drawImage(userAvatarImg, ux - 18, uy - 18, 36, 36);
            } else {
                ctx.fillStyle = "#2563eb";
                ctx.fillRect(ux - 18, uy - 18, 36, 36);
            }
            ctx.restore();

            ctx.beginPath();
            ctx.arc(ux, uy, 18, 0, Math.PI * 2);
            ctx.lineWidth = 3;
            ctx.strokeStyle = "#2563eb";
            ctx.stroke();
        }

        ctx.restore();
    }

    window.redrawXankendiOfflineMap = drawOfflineMap;

    async function loadTileImage(url) {
        try {
            let blob = null;
            if ("caches" in window) {
                const cache = await caches.open(TILE_CACHE_NAME);
                const resp = await cache.match(url);
                if (resp) blob = await resp.blob();
            }
            if (!blob && navigator.onLine) {
                const resp = await fetch(url, { mode: "cors" });
                if (resp && resp.ok) {
                    const clone = resp.clone();
                    if ("caches" in window) {
                        caches.open(TILE_CACHE_NAME).then((c) => c.put(url, clone));
                    }
                    blob = await resp.blob();
                }
            }
            if (!blob) {
                tileBitmapCache.set(url, "miss");
                return;
            }
            const img = new Image();
            const objUrl = URL.createObjectURL(blob);
            img.onload = () => {
                URL.revokeObjectURL(objUrl);
                tileBitmapCache.set(url, img);
                drawOfflineMap();
            };
            img.onerror = () => {
                URL.revokeObjectURL(objUrl);
                tileBitmapCache.set(url, "miss");
            };
            img.src = objUrl;
        } catch (_) {
            tileBitmapCache.set(url, "miss");
        }
    }

    function openOfflineSpotCard(spot) {
        const card = document.getElementById("offline-spot-card");
        const titleEl = document.getElementById("offline-spot-title");
        const metaEl = document.getElementById("offline-spot-meta");
        const btn = document.getElementById("offline-spot-checkin-btn");
        if (!card) return;

        let distStr = "";
        if (offlineUserPos) {
            const d = haversineMeters(offlineUserPos.lat, offlineUserPos.lng, spot.lat, spot.lng);
            distStr = d < 1000 ? ` · ${Math.round(d)} m uzaqda` : ` · ${(d / 1000).toFixed(1)} km uzaqda`;
        }
        if (titleEl) titleEl.textContent = spot.name;
        if (metaEl) metaEl.textContent = `🪙 +${spot.amount} Coin · Radius ${spot.radius_meters || 50} m${distStr}`;

        const queuedIds = new Set(getOfflineQueue().map((q) => q.spot_id));
        if (btn) {
            if (spot.visited_today || queuedIds.has(spot.id)) {
                btn.disabled = true;
                btn.textContent = "✅ Ziyarət qeydə alındı (Sinxronlaşma gözləyir)";
            } else {
                btn.disabled = false;
                btn.textContent = `🪙 Offline Ziyarət Et (+${spot.amount} Coin)`;
                btn.onclick = () => attemptOfflineCheckin(spot);
            }
        }
        card.style.display = "block";
    }

    function attemptOfflineCheckin(spot) {
        if (!offlineUserPos) {
            notifyUser("📍 Offline ziyarət üçün telefonun GPS-i açıq olmalıdır.", "error");
            return;
        }
        const dist = haversineMeters(offlineUserPos.lat, offlineUserPos.lng, spot.lat, spot.lng);
        const maxR = Math.max(spot.radius_meters || 50, 45);
        if (dist > maxR) {
            notifyUser(`📍 Məkana yaxın deyilsiniz! (${Math.round(dist)} m uzaqdasınız, ${maxR} m daxilində olmalısınız)`, "error");
            return;
        }
        const queue = getOfflineQueue();
        if (!queue.some((q) => q.spot_id === spot.id)) {
            queue.push({
                spot_id: spot.id,
                spot_name: spot.name,
                amount: spot.amount,
                lat: offlineUserPos.lat,
                lng: offlineUserPos.lng,
                timestamp: Date.now(),
            });
            saveOfflineQueue(queue);
        }
        notifyUser(`📴 Offline ziyarət yadda saxlanıldı! İnternet gələndə +${spot.amount} Coin əlavə olunacaq.`);
        openOfflineSpotCard(spot);
        drawOfflineMap();
        updateOfflinePackStatusUI();
        if (navigator.onLine) {
            window.syncOfflineVisits();
        }
    }

    // ------------------------------------------------------------------------
    // Offline Modu Aç / Bağla (Üst/Alt Menyu, Cüzdan, Profil, Tapşırıq QALIR!)
    // ------------------------------------------------------------------------
    window.openXankendiOfflineMode = function () {
        loadCachedSpots();
        offlineActive = true;
        document.body.classList.add("offline-map-open");
        const overlay = document.getElementById("offline-map-overlay");
        if (overlay) overlay.style.display = "block";
        const layersPopover = document.getElementById("map-layers-popover");
        if (layersPopover) layersPopover.style.display = "none";

        if (typeof userMarker !== "undefined" && typeof getMarkerLatLng === "function") {
            const p = getMarkerLatLng(userMarker);
            if (p) {
                offlineUserPos = p;
                if (
                    p.lat >= XANKENDI_BOUNDS.minLat - 0.1 &&
                    p.lat <= XANKENDI_BOUNDS.maxLat + 0.1 &&
                    p.lng >= XANKENDI_BOUNDS.minLng - 0.1 &&
                    p.lng <= XANKENDI_BOUNDS.maxLng + 0.1
                ) {
                    offlineCenter = { ...p };
                }
            }
        }

        if (navigator.geolocation && offlineWatchId == null) {
            offlineWatchId = navigator.geolocation.watchPosition(
                (pos) => {
                    offlineUserPos = { lat: pos.coords.latitude, lng: pos.coords.longitude };
                    drawOfflineMap();
                },
                () => {},
                { enableHighAccuracy: true, maximumAge: 2000, timeout: 15000 }
            );
        }

        drawOfflineMap();
    };

    window.closeXankendiOfflineMode = function () {
        offlineActive = false;
        document.body.classList.remove("offline-map-open");
        const overlay = document.getElementById("offline-map-overlay");
        if (overlay) overlay.style.display = "none";
        const card = document.getElementById("offline-spot-card");
        if (card) card.style.display = "none";
        if (offlineWatchId != null && navigator.geolocation) {
            navigator.geolocation.clearWatch(offlineWatchId);
            offlineWatchId = null;
        }
    };

    function bindCanvasEvents() {
        const canvas = document.getElementById("offline-map-canvas");
        if (!canvas) return;

        const panByPixels = (dx, dy) => {
            const z = offlineZoom;
            const tileSize = 256;
            const tx = lngToTileX(offlineCenter.lng, z) - dx / tileSize;
            const ty = latToTileY(offlineCenter.lat, z) - dy / tileSize;
            offlineCenter = {
                lat: Math.max(XANKENDI_BOUNDS.minLat - 0.03, Math.min(XANKENDI_BOUNDS.maxLat + 0.03, tileYToLat(ty, z))),
                lng: Math.max(XANKENDI_BOUNDS.minLng - 0.03, Math.min(XANKENDI_BOUNDS.maxLng + 0.03, tileXToLng(tx, z))),
            };
            drawOfflineMap();
        };

        const handleTap = (clientX, clientY) => {
            const rect = canvas.getBoundingClientRect();
            const x = clientX - rect.left;
            const y = clientY - rect.top;
            const hit = offlineSpots.find((s) => s._px != null && Math.hypot(s._px - x, s._py - y) <= 36);
            if (hit) {
                openOfflineSpotCard(hit);
            } else {
                const card = document.getElementById("offline-spot-card");
                if (card) card.style.display = "none";
            }
        };

        let moved = false;
        canvas.addEventListener("pointerdown", (e) => {
            isDragging = true;
            moved = false;
            dragStart = { x: e.clientX, y: e.clientY };
        });
        canvas.addEventListener("pointermove", (e) => {
            if (!isDragging || !dragStart) return;
            const dx = e.clientX - dragStart.x;
            const dy = e.clientY - dragStart.y;
            if (Math.hypot(dx, dy) > 4) moved = true;
            dragStart = { x: e.clientX, y: e.clientY };
            panByPixels(dx, dy);
        });
        canvas.addEventListener("pointerup", (e) => {
            if (isDragging && !moved) handleTap(e.clientX, e.clientY);
            isDragging = false;
            dragStart = null;
        });

        canvas.addEventListener("touchmove", (e) => {
            if (e.touches.length === 2) {
                const d = Math.hypot(
                    e.touches[0].clientX - e.touches[1].clientX,
                    e.touches[0].clientY - e.touches[1].clientY
                );
                if (pinchStartDist != null) {
                    if (d - pinchStartDist > 45 && offlineZoom < 16) {
                        offlineZoom += 1;
                        pinchStartDist = d;
                        drawOfflineMap();
                    } else if (pinchStartDist - d > 45 && offlineZoom > 13) {
                        offlineZoom -= 1;
                        pinchStartDist = d;
                        drawOfflineMap();
                    }
                } else {
                    pinchStartDist = d;
                }
            }
        }, { passive: true });
        canvas.addEventListener("touchend", () => { pinchStartDist = null; });

        document.getElementById("offline-zoom-in")?.addEventListener("click", () => {
            offlineZoom = Math.min(16, offlineZoom + 1);
            drawOfflineMap();
        });
        document.getElementById("offline-zoom-out")?.addEventListener("click", () => {
            offlineZoom = Math.max(13, offlineZoom - 1);
            drawOfflineMap();
        });
        document.getElementById("offline-center-gps")?.addEventListener("click", () => {
            offlineCenter = offlineUserPos ? { ...offlineUserPos } : { ...XANKENDI_CENTER };
            drawOfflineMap();
        });
        window.addEventListener("resize", () => {
            if (offlineActive) drawOfflineMap();
        });
    }

    // Offline ikən Profil və Mağaza linklərinə basanda səhifə xətası vermədən mini-modalı aç
    function bindOfflineNavInterceptors() {
        const profileLink = document.querySelector(".mobile-bottom-nav a[href*='/profile']");
        if (profileLink) {
            profileLink.addEventListener("click", (e) => {
                if (!navigator.onLine || offlineActive) {
                    e.preventDefault();
                    if (typeof toggleModal === "function") {
                        toggleModal("profileModal", "profileOverlay");
                    }
                }
            });
        }
        const marketLink = document.querySelector(".mobile-bottom-nav a[href*='/market']");
        if (marketLink) {
            marketLink.addEventListener("click", (e) => {
                if (!navigator.onLine) {
                    e.preventDefault();
                    notifyUser("🛍️ Mağaza üçün internet bağlantısı tələb olunur.", "info");
                }
            });
        }
    }

    // ------------------------------------------------------------------------
    // Android Arxa Plan Avtomatik Kəşf Düyməsi & Gözləyən Ziyarətləri Birləşdir
    // ------------------------------------------------------------------------
    function mergeAndroidPendingVisits() {
        if (typeof window.GeoQuestAndroid === "undefined" || !window.GeoQuestAndroid.consumePendingAndroidVisits) return;
        try {
            const raw = window.GeoQuestAndroid.consumePendingAndroidVisits();
            const arr = raw ? JSON.parse(raw) : [];
            if (!Array.isArray(arr) || arr.length === 0) return;
            const queue = getOfflineQueue();
            arr.forEach((item) => {
                if (!queue.some((q) => q.spot_id === item.spot_id)) {
                    queue.push(item);
                }
            });
            saveOfflineQueue(queue);
        } catch (_) {}
    }

    function updateBgExplorerBtnUI() {
        const btn = document.getElementById("bg-explorer-toggle-btn");
        if (!btn) return;
        if (typeof window.GeoQuestAndroid === "undefined" || !window.GeoQuestAndroid.isBackgroundExplorerEnabled) {
            btn.style.display = "none";
            return;
        }
        btn.style.display = "inline-flex";
        try {
            const enabled = Boolean(window.GeoQuestAndroid.isBackgroundExplorerEnabled());
            btn.classList.toggle("active", enabled);
            btn.textContent = enabled ? "🛰️ Arxa Plan Kəşf: Açıq" : "🛰️ Arxa Plan Kəşf: Bağlı";
        } catch (_) {}
    }

    window.toggleAndroidBackgroundExplorer = function () {
        if (typeof window.GeoQuestAndroid === "undefined" || !window.GeoQuestAndroid.setBackgroundExplorerEnabled) return;
        try {
            const cur = Boolean(window.GeoQuestAndroid.isBackgroundExplorerEnabled());
            const next = !cur;
            window.GeoQuestAndroid.setBackgroundExplorerEnabled(next);
            updateBgExplorerBtnUI();
            notifyUser(
                next
                    ? "🛰️ Arxa Plan Avtomatik Kəşf açıldı! Tətbiq bağlı olsa belə məkanlara çatanda coin və bildiriş gələcək."
                    : "🛰️ Arxa Plan Avtomatik Kəşf dayandırıldı.",
                "info"
            );
        } catch (_) {}
    };

    document.addEventListener("DOMContentLoaded", () => {
        if ("serviceWorker" in navigator) {
            navigator.serviceWorker.register("/sw.js", { scope: "/" }).catch(() => {});
        }
        preloadUserAvatar();
        bindCanvasEvents();
        bindOfflineNavInterceptors();
        mergeAndroidPendingVisits();
        updateBgExplorerBtnUI();
        updateOfflinePackStatusUI();

        window.addEventListener("online", () => {
            mergeAndroidPendingVisits();
            notifyUser("🌐 İnternet bərpa olundu! Offline ziyarətlər yoxlanılır...", "info");
            window.syncOfflineVisits();
        });

        window.addEventListener("offline", () => {
            notifyUser("📴 İnternet kəsildi — Xankəndi Offline Xəritəsi açılır...", "info");
            window.openXankendiOfflineMode();
        });

        if (!navigator.onLine) {
            window.openXankendiOfflineMode();
        } else {
            window.syncOfflineVisits();
        }
    });
})();
