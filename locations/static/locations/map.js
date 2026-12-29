let map;
let markers = [];
let coins = [];
let playerMarkers = [];
let collectingCoins = new Set();

let currentMarker = null;
let userMarker = null;
let userAccuracyCircle = null;
let userMarkerRafId = null;
let gpsKalman = { lat: null, lng: null, variance: -1, timestamp: 0 };
let lastDisplayedUserPos = null;
let routePolyline = null;
let activeTravelMode = "DRIVING";
let activeRouteDestination = null;
let activeRouteName = "";
let activeRouteSpot = null;
let routeWaypoints = [];
let routeStopMarkers = [];
let pendingStopCandidate = null;
let pendingStopPreviewMarker = null;
let navFollowing = false;
let navCompassRotate = false;
let currentRoadHeading = null;
let navVoiceEnabled = false;
let lastSpokenStepIdx = -1;
let lastRerouteTime = 0;
let lastAndroidNotifKey = "";
let lastProgrammaticHeadingTime = 0;
let deviceHeading = null;
let compassListenerAttached = false;
let activeRouteSteps = [];
let currentStepIndex = 0;
let lastRouteResults = { driving: null, walking: null };
let arrivalRewardClaimed = false;
let showingNearbyPlayers = false;
let showingAdminAllUsers = false;
let nearbyRefreshTimer = null;
let lastLocationSyncTime = 0;
let suppressNextMapClick = false;
let activeCategory = "all";
let activeQuestTab = "daily";
let cachedQuestsData = { daily: [], weekly: [], claimable_count: 0 };
let activeShopTab = "backgrounds";
let cachedShopData = null;

const CATEGORY_META = {
    historical: { icon: "🏛️", label: "Tarixi Məkan" },
    restaurant: { icon: "🍽️", label: "Restoran & Kafe" },
    landmark: { icon: "📸", label: "Görməli Yer" },
    park: { icon: "🌿", label: "Park & Bulvar" },
    coin: { icon: "🪙", label: "Coin Nöqtəsi" },
};

// ================================
// HELPERS
// ================================
function getMarkerLatLng(marker) {
    if (!marker) return null;
    const pos = typeof marker.getPosition === "function" ? marker.getPosition() : marker.position;
    if (!pos) return null;
    const lat = typeof pos.lat === "function" ? pos.lat() : pos.lat;
    const lng = typeof pos.lng === "function" ? pos.lng() : pos.lng;
    if (lat == null || lng == null) return null;
    return { lat, lng };
}

function formatDuration(durationValue) {
    if (!durationValue) return "";
    let seconds = 0;
    if (typeof durationValue === "number") {
        seconds = durationValue;
    } else if (typeof durationValue === "string") {
        const match = durationValue.match(/(\d+)/);
        seconds = match ? parseInt(match[1], 10) : 0;
    } else if (typeof durationValue === "object" && durationValue.seconds != null) {
        seconds = durationValue.seconds;
    }
    if (!seconds) return "";
    const mins = Math.max(1, Math.round(seconds / 60));
    if (mins < 60) return ` (${mins} dəq)`;
    const hrs = Math.floor(mins / 60);
    const rem = mins % 60;
    return ` (${hrs} saat ${rem} dəq)`;
}

let lastKnownCoins = null;

function updateWalletUI(newBalance, totalEarned) {
    const bumped = lastKnownCoins !== null && newBalance !== undefined && Number(newBalance) !== Number(lastKnownCoins);
    if (newBalance !== undefined) {
        lastKnownCoins = Number(newBalance);
    }

    const navCount = document.getElementById("navbar-coin-count");
    if (navCount && newBalance !== undefined) {
        navCount.textContent = newBalance;
    }
    const mobileCount = document.getElementById("mobile-coin-count");
    if (mobileCount && newBalance !== undefined) {
        mobileCount.textContent = newBalance;
    }
    const modalBalance = document.getElementById("modal-balance");
    if (modalBalance && newBalance !== undefined) {
        modalBalance.textContent = newBalance;
    }
    const profileBalance = document.getElementById("profile-modal-balance");
    if (profileBalance && newBalance !== undefined) {
        profileBalance.textContent = newBalance;
    }
    const shopBalance = document.getElementById("shop-balance");
    if (shopBalance && newBalance !== undefined) {
        shopBalance.textContent = newBalance;
    }
    const modalTotal = document.getElementById("modal-total-earned");
    if (modalTotal && totalEarned !== undefined) {
        modalTotal.textContent = totalEarned;
    }
    const profileTotal = document.getElementById("profile-modal-total");
    if (profileTotal && totalEarned !== undefined) {
        profileTotal.textContent = totalEarned;
    }

    if (bumped) {
        document.querySelectorAll(".coin-badge").forEach(el => {
            el.classList.remove("coin-updated");
            void el.offsetWidth;
            el.classList.add("coin-updated");
        });
    }
}

function syncLiveUserState() {
    if (typeof isUserAuthenticated === "undefined" || !isUserAuthenticated) return;
    fetch("/locations/live-state/", { cache: "no-store" })
        .then(res => (res.ok ? res.json() : null))
        .then(data => {
            if (!data) return;
            updateWalletUI(data.coins, data.total_earned);
        })
        .catch(() => {});
}

function startLiveStateSync() {
    if (typeof isUserAuthenticated === "undefined" || !isUserAuthenticated) return;
    syncLiveUserState();
    setInterval(() => {
        if (!document.hidden) {
            syncLiveUserState();
            refreshQuestBadge();
        }
    }, 8000);

    document.addEventListener("visibilitychange", () => {
        if (!document.hidden) {
            syncLiveUserState();
            refreshQuestBadge();
        }
    });
    window.addEventListener("pageshow", () => {
        syncLiveUserState();
        refreshQuestBadge();
    });
    window.addEventListener("focus", () => {
        syncLiveUserState();
    });
}

function escapeHtml(str) {
    return String(str || "")
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#039;");
}

// ================================
// MODALS
// ================================
window.closeAllModals = function () {
    document.querySelectorAll(".modal-card, .modal-overlay").forEach(el => {
        el.style.display = "none";
    });
};

window.toggleModal = function (modalId, overlayId) {
    const modal = document.getElementById(modalId);
    const overlay = document.getElementById(overlayId);
    if (!modal || !overlay) return;
    const isOpen = modal.style.display === "block";
    closeAllModals();
    if (!isOpen) {
        modal.style.display = "block";
        overlay.style.display = "block";
    }
};

document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") closeAllModals();
});

window.openLeaderboard = function (city = "all") {
    toggleModal("leaderboardModal", "leaderboardOverlay");
    loadLeaderboardByCity(city);
};

window.loadLeaderboardByCity = function (city = "all") {
    document.querySelectorAll(".lb-city-btn").forEach(btn => {
        btn.classList.toggle("active", btn.getAttribute("data-lb-city") === city);
    });
    const listEl = document.getElementById("leaderboard-list");
    if (!listEl) return;
    listEl.innerHTML = `<p style="text-align:center; color:#64748b; font-size:13px;">Yüklənir...</p>`;

    fetch(`/locations/leaderboard/?city=${encodeURIComponent(city)}`)
        .then(res => res.json())
        .then(data => {
            const rows = data.leaderboard || [];
            if (rows.length === 0) {
                listEl.innerHTML = `<p style="text-align:center; color:#64748b; font-size:13px;">Hələ istifadəçi yoxdur.</p>`;
                return;
            }
            listEl.innerHTML = rows.map(item => {
                const rankClass = item.rank <= 3 ? `rank-${item.rank}` : "";
                const avatar = item.avatar_url || defaultAvatarUrl;
                const frameHtml = item.frame_url
                    ? `<div class="nav-frame-overlay" style="background-image:url('${escapeHtml(item.frame_url)}');"></div>`
                    : "";
                const profileHref = item.public_id ? `/locations/u/${encodeURIComponent(item.public_id)}/` : `/locations/u/${encodeURIComponent(item.username)}/`;
                return `
                    <a href="${profileHref}" class="leaderboard-item ${item.is_current_user ? "is-me" : ""}" style="text-decoration:none; color:inherit;">
                        <div class="lb-rank ${rankClass}">${item.rank}</div>
                        <div class="lb-avatar-wrap">
                            <img src="${escapeHtml(avatar)}" alt="${escapeHtml(item.display_name || item.username)}" class="lb-avatar">
                            ${frameHtml}
                        </div>
                        <div class="lb-info">
                            <div class="lb-username">${escapeHtml(item.display_name || item.username)}${item.is_current_user ? " (Siz)" : ""}</div>
                            <div class="lb-sub">${item.public_id ? "#" + escapeHtml(item.public_id) + " · " : ""}${item.badge_text ? escapeHtml(item.badge_text) + " · " : ""}Balans: ${item.coins} Coin</div>
                        </div>
                        <div class="lb-score">🏆 ${item.total_earned}</div>
                    </a>
                `;
            }).join("");
        })
        .catch(() => {
            listEl.innerHTML = `<p style="text-align:center; color:#dc2626; font-size:13px;">Liderlik cədvəli yüklənmədi.</p>`;
        });
};

// ================================
// GOOGLE MAPS INIT
// ================================
window.initMap = async function () {
    await google.maps.importLibrary("maps");
    await google.maps.importLibrary("marker");
    await google.maps.importLibrary("places");
    await google.maps.importLibrary("geometry");
    await google.maps.importLibrary("routes");

    let lastFocus = { lat: 40.4093, lng: 49.8671 };
    let hasSavedStartPos = false;
    try {
        const rawSaved = localStorage.getItem("gq_last_user_pos");
        if (rawSaved) {
            const parsed = JSON.parse(rawSaved);
            if (parsed && Number.isFinite(Number(parsed.lat)) && Number.isFinite(Number(parsed.lng))) {
                lastFocus = { lat: Number(parsed.lat), lng: Number(parsed.lng) };
                hasSavedStartPos = true;
            }
        }
    } catch (_) {}
    if (!hasSavedStartPos && typeof serverLastPos !== "undefined" && serverLastPos && Number.isFinite(Number(serverLastPos.lat)) && Number.isFinite(Number(serverLastPos.lng))) {
        lastFocus = { lat: Number(serverLastPos.lat), lng: Number(serverLastPos.lng) };
        hasSavedStartPos = true;
    }

    const urlParams = new URLSearchParams(window.location.search);
    const latParam = parseFloat(urlParams.get("lat"));
    const lngParam = parseFloat(urlParams.get("lng"));
    const focusFavorite = !isNaN(latParam) && !isNaN(lngParam);

    if (focusFavorite) {
        lastFocus = { lat: latParam, lng: lngParam };
    }

    const activeMapTheme = (typeof currentMapTheme !== "undefined" && (currentMapTheme === "light" || currentMapTheme === "dark"))
        ? currentMapTheme
        : (localStorage.getItem("gq_map_theme") === "light" ? "light" : "dark");
    document.body.classList.toggle("map-theme-dark", activeMapTheme === "dark");
    document.body.classList.toggle("map-theme-light", activeMapTheme === "light");

    const mapInitOpts = {
        center: lastFocus,
        zoom: 15,
        mapId: "DEMO_MAP_ID",
        renderingType: google.maps.RenderingType ? google.maps.RenderingType.VECTOR : undefined,
        gestureHandling: "greedy",
        headingInteractionEnabled: true,
        tiltInteractionEnabled: true,
        rotateControl: true,
        mapTypeControl: false,
        streetViewControl: false,
        fullscreenControl: false,
    };
    if (google.maps.ColorScheme) {
        mapInitOpts.colorScheme = activeMapTheme === "light"
            ? google.maps.ColorScheme.LIGHT
            : google.maps.ColorScheme.DARK;
    }
    map = new google.maps.Map(document.getElementById("map"), mapInitOpts);

    // Gümüş Minimalist filtri yalnız standart xəritədə (peykdə deyil) aktiv olsun
    const syncMapTypeThemeClass = () => {
        const mt = map.getMapTypeId ? map.getMapTypeId() : "roadmap";
        document.body.classList.toggle("map-is-roadmap", mt === "roadmap" || mt === "terrain");
    };
    syncMapTypeThemeClass();
    map.addListener("maptypeid_changed", syncMapTypeThemeClass);

    // İki barmaqla xəritəni fırlatma və ya 3D əymə zamanı pusula əl hərəkətinə mane olmasın
    map.addListener("heading_changed", () => {
        if (navCompassRotate && performance.now() - lastProgrammaticHeadingTime > 200) {
            navCompassRotate = false;
            updateNavCompassBtnUI();
        }
        if (deviceHeading != null) {
            const cone = document.getElementById("user-heading-cone");
            if (cone) {
                const mapHeading = (typeof map.getHeading === "function" && map.getHeading()) || 0;
                const relAngle = normalizeHeading(deviceHeading - mapHeading);
                cone.style.transform = `rotate(${relAngle.toFixed(1)}deg)`;
            }
        }
    });

    map.addListener("click", (e) => {
        if (suppressNextMapClick) {
            suppressNextMapClick = false;
            return;
        }
        // Aktiv yol tarifi zamanı xəritəyə toxunanda "Yolüstü dayanacaq əlavə et" mini-kartı açılsın
        if (activeRouteDestination) {
            openAddStopPrompt({ lat: e.latLng.lat(), lng: e.latLng.lng() });
            return;
        }
        addMarker({ lat: e.latLng.lat(), lng: e.latLng.lng() }, true);
    });

    // Xəritə çox uzaqlaşdırıldıqda (zoom < 13) coin simgələri üst-üstə düşməsin deyə gizlət
    map.addListener("zoom_changed", () => {
        applyCategoryFilter();
    });

    // İstifadəçi xəritəni əl ilə sürüşdürsə canlı izləməni müvəqqəti dayandır (Google Maps tərzi)
    map.addListener("dragstart", () => {
        if (navFollowing) {
            navFollowing = false;
            updateNavFollowBtnUI();
        }
    });

    setupSearchBar();
    setupCategoryChips();
    setupRouteModeTabs();
    setupNavHudControls();
    initDeviceCompass();

    if (focusFavorite) {
        addMarker(lastFocus, true);
    }

    loadMarkersFromBackend();
    loadCoinsFromBackend();
    trackUserLocation(focusFavorite);
    refreshQuestBadge();
    startLiveStateSync();

    const myLocBtn = document.getElementById("my-location-btn");
    if (myLocBtn) {
        myLocBtn.onclick = () => {
            const userPos = getMarkerLatLng(userMarker);
            if (userPos) {
                if (activeRouteDestination) {
                    navFollowing = true;
                    updateNavFollowBtnUI();
                    if (activeTravelMode === "DRIVING") {
                        navCompassRotate = true;
                        updateNavCompassBtnUI();
                        const roadInfo = getRouteRoadInfo(userPos);
                        if (roadInfo && roadInfo.roadBearing != null) {
                            currentRoadHeading = roadInfo.roadBearing;
                        }
                        applyNavCamera(userPos, 18, currentRoadHeading);
                    } else {
                        // Piyada: tək səfərlik üzərinə gəl və o an baxdığın / yol yönünə hizala (davamlı fırlatma yoxdur)
                        navCompassRotate = false;
                        updateNavCompassBtnUI();
                        const oneShotHeading = deviceHeading != null
                            ? deviceHeading
                            : (getRouteRoadInfo(userPos)?.roadBearing ?? null);
                        applyNavCamera(userPos, 18, oneShotHeading);
                    }
                } else {
                    const oneShotHeading = deviceHeading != null ? deviceHeading : 0;
                    if (typeof map.moveCamera === "function") {
                        lastProgrammaticHeadingTime = performance.now();
                        map.moveCamera({ center: userPos, zoom: 17, tilt: 30, heading: oneShotHeading });
                    } else {
                        map.panTo(userPos);
                        map.setZoom(17);
                    }
                }
                clearURLParams();
            } else {
                showTopNotification("📍 Mövqeyiniz hələ təyin olunmayıb.", "info");
            }
        };
    }

    const liveLocBtn = document.getElementById("toggle-live-loc-btn");
    if (liveLocBtn) {
        liveLocBtn.onclick = () => toggleMyLiveLocation(liveLocBtn);
    }

    const nearbyBtn = document.getElementById("nearby-players-btn");
    if (nearbyBtn) {
        nearbyBtn.onclick = () => toggleNearbyPlayers(nearbyBtn);
    }

    const adminAllBtn = document.getElementById("admin-all-users-btn");
    if (adminAllBtn) {
        adminAllBtn.onclick = () => toggleAdminAllUsers(adminAllBtn);
    }

    setupMapLayersControl();
    setupAppDownloadButton();
    checkAppUpdate();
};

function checkAppUpdate() {
    // Yalnız Android APK daxilində işləyir
    if (typeof window.GeoQuestAndroid === "undefined") return;
    if (!navigator.onLine) return;

    const installedCode = typeof window.GeoQuestAndroid.getAppVersionCode === "function"
        ? Number(window.GeoQuestAndroid.getAppVersionCode())
        : 9; // v1.6 və daha köhnə APK-lar üçün avtomatik köhnə sayılır
    const installedName = typeof window.GeoQuestAndroid.getAppVersionName === "function"
        ? String(window.GeoQuestAndroid.getAppVersionName())
        : "1.6.0";

    setTimeout(() => {
        fetch("/locations/app-version/", { cache: "no-store" })
            .then(res => (res.ok ? res.json() : null))
            .then(data => {
                if (!data || !data.latest_version_code) return;
                if (installedCode >= Number(data.latest_version_code)) return;

                const badge = document.getElementById("app-update-ver-badge");
                const logEl = document.getElementById("app-update-changelog");
                const btn = document.getElementById("app-update-now-btn");

                if (badge) badge.textContent = `v${installedName} → v${data.latest_version_name}`;
                if (logEl) logEl.textContent = data.changelog || "Yeni funksiyalar və performans təkmilləşdirmələri.";
                if (btn) {
                    btn.onclick = () => {
                        const dlUrl = data.download_url || "/locations/download-apk/";
                        showTopNotification("📲 Yeni GeoQuest.apk yüklənir...");
                        if (typeof window.GeoQuestAndroid.openExternalDownload === "function") {
                            window.GeoQuestAndroid.openExternalDownload(dlUrl);
                        } else {
                            window.location.href = dlUrl;
                        }
                    };
                }

                toggleModal("appUpdateModal", "appUpdateOverlay");
            })
            .catch(() => {});
    }, 1500);
}

function setupAppDownloadButton() {
    // Yalnız brauzerdən daxil olunduqda göstər (Android APK və ya iOS PWA daxilində gizlət)
    const isInsideAndroidApk = typeof window.GeoQuestAndroid !== "undefined";
    const isStandalonePwa = (window.matchMedia && window.matchMedia("(display-mode: standalone)").matches)
        || window.navigator.standalone === true;

    if (isInsideAndroidApk || isStandalonePwa) return;

    const desktopBtn = document.getElementById("desktop-download-apk-btn");
    const mobileBtn = document.getElementById("mobile-download-apk-btn");

    const onDownloadClick = () => {
        const isIOS = /iPhone|iPad|iPod/i.test(navigator.userAgent || "");
        if (isIOS) {
            showTopNotification("🍎 iPhone üçün Safari-də aşağıdakı Paylaş (↑) düyməsinə basıb 'Ana Ekrana Əlavə Et' seçin!", "info");
            return;
        }
        showTopNotification("📲 GeoQuest.apk yüklənir... Yükləndikdən sonra açaraq quraşdırın!");
        window.location.href = "/locations/download-apk/";
    };

    if (desktopBtn) {
        desktopBtn.style.display = "inline-flex";
        desktopBtn.onclick = onDownloadClick;
    }
    if (mobileBtn) {
        mobileBtn.style.display = "inline-flex";
        mobileBtn.onclick = onDownloadClick;
    }
}

function setupMapLayersControl() {
    const layersBtn = document.getElementById("map-layers-btn");
    const popover = document.getElementById("map-layers-popover");
    const tiltBtn = document.getElementById("toggle-3d-tilt-btn");
    const northBtn = document.getElementById("reset-north-btn");
    if (!layersBtn || !popover) return;

    layersBtn.onclick = (e) => {
        e.stopPropagation();
        const isOpen = popover.style.display === "block";
        popover.style.display = isOpen ? "none" : "block";
        layersBtn.classList.toggle("active", !isOpen);
    };

    document.addEventListener("click", (e) => {
        if (popover.style.display === "block" && !popover.contains(e.target) && !layersBtn.contains(e.target)) {
            popover.style.display = "none";
            layersBtn.classList.remove("active");
        }
    });

    document.querySelectorAll(".map-layer-opt").forEach(btn => {
        btn.addEventListener("click", () => {
            const type = btn.dataset.mapType || "roadmap";
            if (map) {
                map.setMapTypeId(type);
            }
            document.querySelectorAll(".map-layer-opt").forEach(b => b.classList.remove("active"));
            btn.classList.add("active");
        });
    });

    if (tiltBtn) {
        tiltBtn.onclick = () => {
            if (!map || typeof map.getTilt !== "function") return;
            const curTilt = map.getTilt() || 0;
            const nextTilt = curTilt > 10 ? 0 : 45;
            map.setTilt(nextTilt);
            tiltBtn.classList.toggle("active", nextTilt > 0);
        };
    }

    if (northBtn) {
        northBtn.onclick = () => {
            if (!map) return;
            navCompassRotate = false;
            updateNavCompassBtnUI();
            if (typeof map.setHeading === "function") map.setHeading(0);
            if (typeof map.setTilt === "function") map.setTilt(0);
            if (tiltBtn) tiltBtn.classList.remove("active");
        };
    }
}

// ================================
// PLACES AUTOCOMPLETE SEARCH
// ================================
function setupSearchBar() {
    const input = document.getElementById("place-search-input");
    const clearBtn = document.getElementById("search-clear-btn");
    if (!input) return;

    input.addEventListener("input", () => {
        if (clearBtn) {
            clearBtn.style.display = input.value.trim() ? "inline-block" : "none";
        }
    });

    if (clearBtn) {
        clearBtn.addEventListener("click", () => {
            input.value = "";
            clearBtn.style.display = "none";
            input.focus();
        });
    }

    if (google.maps.places && google.maps.places.Autocomplete) {
        const autocomplete = new google.maps.places.Autocomplete(input, {
            fields: ["geometry", "name", "formatted_address", "place_id"],
        });
        autocomplete.bindTo("bounds", map);

        autocomplete.addListener("place_changed", () => {
            const place = autocomplete.getPlace();
            if (!place.geometry || !place.geometry.location) {
                showTopNotification("Məkan tapılmadı, siyahıdan bir nəticə seçin.", "error");
                return;
            }
            const loc = {
                lat: place.geometry.location.lat(),
                lng: place.geometry.location.lng(),
            };
            map.panTo(loc);
            map.setZoom(16);
            addMarker(loc, true);
        });
    }
}

function setupCategoryChips() {
    document.querySelectorAll(".cat-chip").forEach(chip => {
        chip.addEventListener("click", () => {
            document.querySelectorAll(".cat-chip").forEach(c => c.classList.remove("active"));
            chip.classList.add("active");
            activeCategory = chip.dataset.category || "all";
            applyCategoryFilter();
        });
    });
}

const MIN_SPOT_ZOOM = 14;

function applyCategoryFilter() {
    if (typeof window.redrawXankendiOfflineMap === "function") {
        window.redrawXankendiOfflineMap();
    }
    if (activeCategory === "none") {
        coins.forEach(coin => {
            if (coin.marker) coin.marker.map = null;
        });
        if (typeof mysteryBoxMarker !== "undefined" && mysteryBoxMarker) {
            mysteryBoxMarker.map = null;
        }
        if (typeof adminMysterySpawnMarkers !== "undefined") {
            adminMysterySpawnMarkers.forEach(m => { m.map = null; });
        }
        return;
    }
    const currentZoom = map ? map.getZoom() : 15;
    const zoomOk = currentZoom == null || currentZoom >= MIN_SPOT_ZOOM;
    const compactMode = currentZoom != null && currentZoom < 15;
    coins.forEach(coin => {
        if (!coin.marker) return;
        const categoryOk = activeCategory === "all" || coin.category === activeCategory;
        coin.marker.map = (zoomOk && categoryOk) ? map : null;
        if (coin.marker.content && coin.marker.content.classList) {
            coin.marker.content.classList.toggle("is-compact", compactMode);
        }
    });
    if (typeof mysteryBoxMarker !== "undefined" && mysteryBoxMarker) {
        mysteryBoxMarker.map = zoomOk ? map : null;
    }
    if (typeof adminMysterySpawnMarkers !== "undefined") {
        adminMysterySpawnMarkers.forEach(m => { m.map = zoomOk ? map : null; });
    }
}

function getExplorerRank(visitedCount, totalCount) {
    if (totalCount === 0 || visitedCount === 0) return "🎒 Yeni Turist";
    const ratio = visitedCount / totalCount;
    if (ratio >= 0.9) return "👑 Şəhər Bələdçisi";
    if (ratio >= 0.5) return "🏛️ Tarix Ustası";
    return "🧭 Şəhər Kəşfiyyatçısı";
}

let explorerScope = "local"; // "local" (cari bölgə ~35 km) və ya "all"
const EXPLORER_REGION_RADIUS_M = 35000;

function getExplorerReferencePos() {
    const userPos = getMarkerLatLng(userMarker);
    if (userPos) return userPos;
    if (map && typeof map.getCenter === "function") {
        const c = map.getCenter();
        if (c) return { lat: c.lat(), lng: c.lng() };
    }
    return null;
}

function haversineMetersJS(lat1, lng1, lat2, lng2) {
    const R = 6371000;
    const toRad = d => (d * Math.PI) / 180;
    const dLat = toRad(lat2 - lat1);
    const dLng = toRad(lng2 - lng1);
    const a = Math.sin(dLat / 2) ** 2 + Math.cos(toRad(lat1)) * Math.cos(toRad(lat2)) * Math.sin(dLng / 2) ** 2;
    return 2 * R * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
}

function detectExplorerRegionName(refPos) {
    if (!refPos) return "Bütün şəhərlər";
    const centers = [
        { name: "Xankəndi", lat: 39.8155, lng: 46.7519, r: 30000 },
        { name: "Şuşa", lat: 39.7601, lng: 46.7499, r: 12000 },
        { name: "Antalya - Manavgat", lat: 36.7865, lng: 31.4418, r: 40000 },
        { name: "Bakı", lat: 40.4093, lng: 49.8671, r: 35000 },
        { name: "Sumqayıt", lat: 40.5897, lng: 49.6686, r: 18000 },
        { name: "Gəncə", lat: 40.6828, lng: 46.3606, r: 30000 },
    ];
    let best = null;
    let bestDist = Infinity;
    centers.forEach(c => {
        const d = haversineMetersJS(refPos.lat, refPos.lng, c.lat, c.lng);
        if (d <= c.r && d < bestDist) {
            best = c.name;
            bestDist = d;
        }
    });
    return best || "Cari bölgə";
}

window.setExplorerScope = function (scope) {
    explorerScope = scope === "all" ? "all" : "local";
    const lBtn = document.getElementById("exp-scope-local");
    const aBtn = document.getElementById("exp-scope-all");
    if (lBtn) {
        lBtn.style.borderColor = explorerScope === "local" ? "var(--primary)" : "";
        lBtn.style.color = explorerScope === "local" ? "var(--primary)" : "";
    }
    if (aBtn) {
        aBtn.style.borderColor = explorerScope === "all" ? "var(--primary)" : "";
        aBtn.style.color = explorerScope === "all" ? "var(--primary)" : "";
    }
    renderExplorerList();
    const toursPane = document.getElementById("explorer-tours-pane");
    if (toursPane && toursPane.style.display !== "none") {
        loadGuidedTours();
    }
};

window.openExplorer = function () {
    toggleModal("explorerModal", "explorerOverlay");
    setExplorerScope(explorerScope);
};

function renderExplorerList() {
    const listEl = document.getElementById("explorer-spots-list");
    const progressText = document.getElementById("explorer-progress-text");
    const rankBadge = document.getElementById("explorer-rank-badge");
    const barFill = document.getElementById("explorer-bar-fill");
    const regionLabelEl = document.getElementById("explorer-region-label");
    if (!listEl) return;

    const refPos = getExplorerReferencePos();
    const regionName = detectExplorerRegionName(refPos);
    if (regionLabelEl) {
        regionLabelEl.textContent = explorerScope === "local" ? regionName : "Bütün şəhərlər";
    }

    const regionCoins = (explorerScope === "local" && refPos)
        ? coins.filter(c => haversineMetersJS(refPos.lat, refPos.lng, c.lat, c.lng) <= EXPLORER_REGION_RADIUS_M)
        : coins;

    const totalCount = regionCoins.length;
    const visitedCount = regionCoins.filter(c => c.collected).length;
    const pct = totalCount > 0 ? Math.round((visitedCount / totalCount) * 100) : 0;

    if (progressText) progressText.textContent = `${visitedCount} / ${totalCount} məkan kəşf edildi (${pct}%)`;
    if (rankBadge) rankBadge.textContent = getExplorerRank(visitedCount, totalCount);
    if (barFill) barFill.style.width = `${pct}%`;

    const filtered = regionCoins.filter(c => activeCategory === "all" || activeCategory === "none" || c.category === activeCategory);
    if (filtered.length === 0) {
        listEl.innerHTML = explorerScope === "local"
            ? `<p style="text-align:center; color:var(--text-muted); font-size:13px;">Bu bölgədə hələ məkan yoxdur. <button type="button" class="admin-mini-btn" style="margin-left:6px;" onclick="setExplorerScope('all')">Bütün şəhərlər</button></p>`
            : `<p style="text-align:center; color:#64748b; font-size:13px;">Bu kateqoriyada məkan yoxdur.</p>`;
        return;
    }

    const userPos = refPos;
    const enriched = filtered.map(spot => {
        let distMeters = null;
        if (userPos && google.maps.geometry && google.maps.geometry.spherical) {
            distMeters = google.maps.geometry.spherical.computeDistanceBetween(
                new google.maps.LatLng(userPos.lat, userPos.lng),
                new google.maps.LatLng(spot.lat, spot.lng)
            );
        }
        return { ...spot, distMeters };
    }).sort((a, b) => {
        if (a.collected !== b.collected) return a.collected ? 1 : -1;
        if (a.distMeters != null && b.distMeters != null) return a.distMeters - b.distMeters;
        return b.amount - a.amount;
    });

    listEl.innerHTML = enriched.map(spot => {
        const meta = CATEGORY_META[spot.category] || CATEGORY_META.landmark;
        const distBadge = spot.distMeters != null
            ? (spot.distMeters < 1000 ? ` · ${Math.round(spot.distMeters)} m` : ` · ${(spot.distMeters / 1000).toFixed(1)} km`)
            : "";
        const rewardHtml = spot.collected
            ? `<span class="spot-pill visited">✅ Ziyarət edildi</span>`
            : `<span class="spot-pill reward">🪙 +${spot.amount} Coin</span>`;
        return `
            <div class="explorer-spot-card">
                <div class="explorer-spot-top">
                    <div>
                        <div class="explorer-spot-title">${meta.icon} ${escapeHtml(spot.name)}</div>
                        <div style="font-size:11.5px; color:#64748b; margin-top:2px;">${escapeHtml(spot.category_label || meta.label)}${distBadge}</div>
                    </div>
                    ${rewardHtml}
                </div>
                ${spot.description ? `<p class="explorer-spot-desc">${escapeHtml(spot.description)}</p>` : ""}
                <div class="explorer-spot-actions">
                    <button type="button" class="explorer-mini-btn focus" onclick="focusTouristSpot(${spot.id})">📍 Xəritədə Bax</button>
                    <button type="button" class="explorer-mini-btn route" onclick="routeToTouristSpot(${spot.id})">🗺️ Yol Tarifi</button>
                </div>
            </div>
        `;
    }).join("");
}

window.focusTouristSpot = function (spotId) {
    const spot = coins.find(c => c.id === spotId);
    if (!spot) return;
    closeAllModals();
    map.panTo({ lat: spot.lat, lng: spot.lng });
    map.setZoom(16);
    openSpotSidebar(spot);
};

window.routeToTouristSpot = function (spotId) {
    const spot = coins.find(c => c.id === spotId);
    if (!spot) return;
    closeAllModals();
    const userPos = getMarkerLatLng(userMarker);
    if (!userPos) {
        map.panTo({ lat: spot.lat, lng: spot.lng });
        openSpotSidebar(spot);
        showTopNotification("📍 Yol tarifi üçün mövqeyiniz təyin olunmalıdır!", "error");
        return;
    }
    showRoute(userPos, { lat: spot.lat, lng: spot.lng }, { name: spot.name, spot });
};

function setupRouteModeTabs() {
    document.querySelectorAll(".route-mode-btn").forEach(btn => {
        btn.addEventListener("click", () => {
            syncTravelModeUI(btn.dataset.mode || "DRIVING");

            const userPos = getMarkerLatLng(userMarker);
            if (activeRouteDestination && userPos) {
                showRoute(userPos, activeRouteDestination, { name: activeRouteName, spot: activeRouteSpot, keepWaypoints: true });
            }
        });
    });
}

function syncTravelModeUI(mode) {
    activeTravelMode = mode || "DRIVING";
    document.querySelectorAll(".route-mode-btn").forEach(b => {
        b.classList.toggle("active", b.dataset.mode === activeTravelMode);
    });
    document.querySelectorAll(".nav-mode-btn").forEach(b => {
        b.classList.toggle("active", b.dataset.navMode === activeTravelMode);
    });
}

function updateNavFollowBtnUI() {
    const btn = document.getElementById("nav-follow-btn");
    if (!btn) return;
    btn.classList.toggle("active", navFollowing);
    btn.textContent = "📍 İzlə";
}

function updateNavCompassBtnUI() {
    const btn = document.getElementById("nav-compass-btn");
    if (!btn) return;
    btn.classList.toggle("active", navCompassRotate);
    btn.title = navCompassRotate
        ? "Jiroskop 3D yönləndirmə AÇIQDIR (Şimala qaytarmaq üçün basın)"
        : "Jiroskop 3D yönləndirmə (xəritəni baxdığınız tərəfə çevir)";
}

// ================================
// JİROSKOP / PUSULA (3D TILT-COMPENSATED DEVICE ORIENTATION)
// ================================
function normalizeHeading(deg) {
    if (deg == null || isNaN(deg)) return null;
    return ((deg % 360) + 360) % 360;
}

function smoothAngle(prev, next, alpha = 0.22) {
    if (prev == null) return next;
    let diff = ((next - prev + 540) % 360) - 180;
    // Kiçik sensor titrəmələrini (1.5° altı) süzgəcdən keçir
    if (Math.abs(diff) < 1.5) return prev;
    return normalizeHeading(prev + diff * alpha);
}

/**
 * Telefonu istər düz (0°), istər əldə (45°), istərsə də tam dik (90°+) tutduqda
 * Gimbal Lock olmadan real kompas istiqamətini (0°=Şimal, 90°=Şərq) hesablayır.
 */
function computeTiltCompensatedHeading(alphaDeg, betaDeg, gammaDeg) {
    if (alphaDeg == null || isNaN(alphaDeg)) return null;
    const deg2rad = Math.PI / 180;
    const a = alphaDeg * deg2rad;
    const b = (betaDeg != null && !isNaN(betaDeg) ? betaDeg : 0) * deg2rad;
    const g = (gammaDeg != null && !isNaN(gammaDeg) ? gammaDeg : 0) * deg2rad;

    const cA = Math.cos(a), sA = Math.sin(a);
    const cB = Math.cos(b), sB = Math.sin(b);
    const cG = Math.cos(g), sG = Math.sin(g);

    // +Y (telefonun üst kənarı — düz tutduqda irəli baxır)
    const yx = -sA * cB;
    const yy = cA * cB;

    // -Z (telefonun arxa kamerası — 90° dik tutduqda irəli baxır)
    const zx = -cA * sG - sA * sB * cG;
    const zy = -sA * sG + cA * sB * cG;

    // 0° -> 90°+ arası hamar keçid (beta 90° keçsə belə 180° sıçramır!)
    const wY = Math.max(0, cB);
    const wZ = Math.max(0, sB);

    let vx = yx * wY + zx * wZ;
    let vy = yy * wY + zy * wZ;

    // Telefon tam tərsinə / üfüqi aşağı çevrilibsə fallback
    if (Math.hypot(vx, vy) < 0.05) {
        vx = -sA;
        vy = cA;
    }

    let heading = Math.atan2(vx, vy) * (180 / Math.PI);
    const screenAngle = (window.screen && window.screen.orientation && window.screen.orientation.angle)
        || window.orientation || 0;
    if (screenAngle) {
        heading += screenAngle;
    }
    return normalizeHeading(heading);
}

function getCardinalLabel(deg) {
    if (deg == null) return "--°";
    const dirs = ["Şm", "Şm-Şq", "Şq", "C-Şq", "C", "C-Q", "Q", "Şm-Q"];
    const idx = Math.round(deg / 45) % 8;
    return `${Math.round(deg)}° ${dirs[idx]}`;
}

const NAV_TILT_DEG = 30;

function applyNavCamera(centerPos, targetZoom = null, explicitHeading = null) {
    if (!map) return;
    lastProgrammaticHeadingTime = performance.now();
    const cam = {};
    if (centerPos) cam.center = centerPos;
    if (targetZoom != null) cam.zoom = targetZoom;
    if (activeRouteDestination && navFollowing) {
        cam.tilt = NAV_TILT_DEG;
        if (explicitHeading != null) {
            cam.heading = explicitHeading;
        } else if (activeTravelMode === "DRIVING" && navCompassRotate && currentRoadHeading != null) {
            cam.heading = currentRoadHeading;
        }
    }
    if (typeof map.moveCamera === "function") {
        map.moveCamera(cam);
    } else {
        if (cam.center) map.panTo(cam.center);
        if (cam.zoom != null) map.setZoom(cam.zoom);
        if (cam.tilt != null && typeof map.setTilt === "function") map.setTilt(cam.tilt);
        if (cam.heading != null && typeof map.setHeading === "function") map.setHeading(cam.heading);
    }
}

function applyHeadingToUI(rawDeg) {
    const clean = normalizeHeading(rawDeg);
    if (clean == null) return;
    deviceHeading = smoothAngle(deviceHeading, clean, 0.25);

    const badge = document.getElementById("nav-heading-badge");
    if (badge) {
        badge.textContent = `🧭 ${getCardinalLabel(deviceHeading)}`;
    }

    // Xəritə yalnız Avtomobil modunda YOLUN istiqamətinə görə dönür; jiroskop yalnız karakterin mavi işığını çevirir
    const cone = document.getElementById("user-heading-cone");
    if (cone) {
        cone.classList.add("active");
        const mapHeading = (map && typeof map.getHeading === "function" && map.getHeading()) || 0;
        const relAngle = normalizeHeading(deviceHeading - mapHeading);
        cone.style.transform = `rotate(${relAngle.toFixed(1)}deg)`;
    }
}

function handleDeviceOrientation(e) {
    let heading = null;
    if (typeof e.webkitCompassHeading === "number" && !isNaN(e.webkitCompassHeading)) {
        // iOS Safari / WebView artıq tilt-compensated kompas verir
        heading = e.webkitCompassHeading;
    } else if (typeof e.alpha === "number" && !isNaN(e.alpha)) {
        // Android Chrome / WebView — 3D tilt-compensated hesablama (90° dik tutanda da dəqiqdir!)
        heading = computeTiltCompensatedHeading(e.alpha, e.beta, e.gamma);
    }
    if (heading != null) {
        applyHeadingToUI(heading);
    }
}

function speakTurnInstruction(text) {
    if (!navVoiceEnabled || !text || typeof window.speechSynthesis === "undefined") return;
    try {
        window.speechSynthesis.cancel();
        const utter = new SpeechSynthesisUtterance(text);
        utter.lang = "tr-TR";
        utter.rate = 1.05;
        window.speechSynthesis.speak(utter);
    } catch (err) {}
}

function initDeviceCompass() {
    if (compassListenerAttached || typeof window === "undefined") return;
    if ("ondeviceorientationabsolute" in window) {
        window.addEventListener("deviceorientationabsolute", handleDeviceOrientation, true);
        compassListenerAttached = true;
    } else if ("ondeviceorientation" in window) {
        window.addEventListener("deviceorientation", handleDeviceOrientation, true);
        compassListenerAttached = true;
    }
}

async function requestCompassPermissionIfNeeded() {
    if (typeof DeviceOrientationEvent !== "undefined" && typeof DeviceOrientationEvent.requestPermission === "function") {
        try {
            const state = await DeviceOrientationEvent.requestPermission();
            if (state === "granted") {
                initDeviceCompass();
                return true;
            }
            showTopNotification("🧭 Pusula/Jiroskop icazəsi verilmədi.", "info");
            return false;
        } catch (err) {
            return false;
        }
    }
    initDeviceCompass();
    return true;
}

// ================================
// TURN-BY-TURN DÖNÜŞ SİMGƏLƏRİ & MƏTNİ
// ================================
function getManeuverInfo(maneuver) {
    const m = String(maneuver || "").toLowerCase();
    if (m.includes("uturn")) {
        return {
            label: "Geri dönün",
            svg: `<svg viewBox="0 0 24 24"><path d="M9 14 4 9l5-5"/><path d="M20 20v-7a4 4 0 0 0-4-4H4"/></svg>`,
        };
    }
    if (m.includes("roundabout")) {
        return {
            label: "Dairədən çıxın",
            svg: `<svg viewBox="0 0 24 24"><circle cx="12" cy="13" r="4"/><path d="M12 17v5"/><path d="M15 10l4-4"/><path d="M15 6h4v4"/></svg>`,
        };
    }
    if (m.includes("sharp-right")) {
        return {
            label: "Kəskin sağa dönün",
            svg: `<svg viewBox="0 0 24 24"><path d="M8 20V8l9 7"/><path d="M17 10v5h-5"/></svg>`,
        };
    }
    if (m.includes("sharp-left")) {
        return {
            label: "Kəskin sola dönün",
            svg: `<svg viewBox="0 0 24 24"><path d="M16 20V8l-9 7"/><path d="M7 10v5h5"/></svg>`,
        };
    }
    if (m.includes("slight-right") || m.includes("keep-right")) {
        return {
            label: "Azca sağa davam edin",
            svg: `<svg viewBox="0 0 24 24"><path d="M10 20v-7l6-7"/><path d="M11 6h5v5"/></svg>`,
        };
    }
    if (m.includes("slight-left") || m.includes("keep-left")) {
        return {
            label: "Azca sola davam edin",
            svg: `<svg viewBox="0 0 24 24"><path d="M14 20v-7L8 6"/><path d="M13 6H8v5"/></svg>`,
        };
    }
    if (m.includes("right")) {
        return {
            label: "Sağa dönün",
            svg: `<svg viewBox="0 0 24 24"><path d="M9 20v-9a2 2 0 0 1 2-2h8"/><path d="m15 5 4 4-4 4"/></svg>`,
        };
    }
    if (m.includes("left")) {
        return {
            label: "Sola dönün",
            svg: `<svg viewBox="0 0 24 24"><path d="M15 20v-9a2 2 0 0 0-2-2H5"/><path d="m9 5-4 4 4 4"/></svg>`,
        };
    }
    if (m === "arrive") {
        return {
            label: "Hədəfə çatdınız!",
            svg: `<svg viewBox="0 0 24 24"><path d="M4 15s1-1 4-1 5 2 8 2 4-1 4-1V3s-1 1-4 1-5-2-8-2-4 1-4 1z"/><line x1="4" y1="22" x2="4" y2="15"/></svg>`,
        };
    }
    return {
        label: "Düz davam edin",
        svg: `<svg viewBox="0 0 24 24"><path d="M12 19V5"/><path d="m6 11 6-6 6 6"/></svg>`,
    };
}

function stripHtmlTags(html) {
    const tmp = document.createElement("div");
    tmp.innerHTML = html || "";
    return (tmp.textContent || tmp.innerText || "").replace(/\s+/g, " ").trim();
}

function formatStepDistance(meters) {
    if (meters == null || isNaN(meters)) return "";
    if (meters < 20) return "İndi";
    if (meters < 1000) {
        const rounded = meters < 100 ? Math.round(meters / 5) * 5 : Math.round(meters / 10) * 10;
        return `${rounded} m sonra`;
    }
    return `${(meters / 1000).toFixed(1)} km sonra`;
}

function getManeuverArrowChar(maneuver) {
    const m = String(maneuver || "").toLowerCase();
    if (m.includes("uturn")) return "↶";
    if (m.includes("roundabout")) return "⟳";
    if (m.includes("sharp-right") || m.includes("right")) return "↱";
    if (m.includes("sharp-left") || m.includes("left")) return "↰";
    if (m === "arrive") return "🏁";
    return "↑";
}

function pushAndroidNavNotification(title, body, maneuver = "straight") {
    if (typeof window.GeoQuestAndroid === "undefined") return;
    const key = `${title}||${body}||${maneuver}`;
    if (key === lastAndroidNotifKey) return;
    lastAndroidNotifKey = key;
    try {
        if (window.GeoQuestAndroid.updateNavigationWithIcon) {
            window.GeoQuestAndroid.updateNavigationWithIcon(title, body, maneuver);
        } else if (window.GeoQuestAndroid.updateNavigation) {
            window.GeoQuestAndroid.updateNavigation(title, body);
        }
    } catch (err) {}
}

function stopAndroidNavNotification() {
    lastAndroidNotifKey = "";
    if (typeof window.GeoQuestAndroid === "undefined" || !window.GeoQuestAndroid.stopNavigation) return;
    try {
        window.GeoQuestAndroid.stopNavigation();
    } catch (err) {}
}

function updateTurnByTurnUI(userPos) {
    const banner = document.getElementById("nav-turn-banner");
    const iconEl = document.getElementById("nav-turn-icon");
    const distEl = document.getElementById("nav-turn-distance");
    const textEl = document.getElementById("nav-turn-text");
    const nextEl = document.getElementById("nav-turn-next");
    if (!banner || !activeRouteDestination) return;

    banner.style.display = "flex";

    if (!activeRouteSteps || activeRouteSteps.length === 0) {
        const directDist = (userPos && google.maps.geometry && google.maps.geometry.spherical)
            ? google.maps.geometry.spherical.computeDistanceBetween(
                new google.maps.LatLng(userPos.lat, userPos.lng),
                new google.maps.LatLng(activeRouteDestination.lat, activeRouteDestination.lng)
            )
            : null;
        const info = getManeuverInfo(directDist != null && directDist <= 35 ? "arrive" : "straight");
        if (iconEl) iconEl.innerHTML = info.svg;
        if (distEl) distEl.textContent = directDist != null ? formatStepDistance(directDist) : "Hədəfə doğru";
        if (textEl) textEl.textContent = activeRouteName || info.label;
        if (nextEl) nextEl.style.display = "none";
        return;
    }

    // İstifadəçinin mövqeyinə görə növbəti dönüş addımını canlı hesabla
    if (userPos && google.maps.geometry && google.maps.geometry.spherical) {
        const uLatLng = new google.maps.LatLng(userPos.lat, userPos.lng);
        while (currentStepIndex < activeRouteSteps.length - 1) {
            const cur = activeRouteSteps[currentStepIndex];
            const distToEnd = google.maps.geometry.spherical.computeDistanceBetween(
                uLatLng,
                new google.maps.LatLng(cur.endLat, cur.endLng)
            );
            if (distToEnd <= 25) {
                currentStepIndex += 1;
            } else {
                break;
            }
        }
    }

    const curStep = activeRouteSteps[currentStepIndex];
    const nextStep = activeRouteSteps[currentStepIndex + 1] || null;

    // Növbəti dönüş nöqtəsinə qalan real məsafə (curStep-in sonuna qədər -> nextStep dönüşü!)
    let distToTurn = curStep.distanceMeters;
    if (userPos && google.maps.geometry && google.maps.geometry.spherical) {
        distToTurn = google.maps.geometry.spherical.computeDistanceBetween(
            new google.maps.LatLng(userPos.lat, userPos.lng),
            new google.maps.LatLng(curStep.endLat, curStep.endLng)
        );
    }

    // Əgər növbəti addım varsa, istifadəçiyə "100 m sonra → Sağa dönün" göstər (Google Maps məntiqi!)
    const displayStep = nextStep || curStep;
    const isNearDest = !nextStep && distToTurn <= 35;
    const maneuverInfo = getManeuverInfo(isNearDest ? "arrive" : (displayStep.maneuver || curStep.maneuver));

    if (iconEl) iconEl.innerHTML = maneuverInfo.svg;
    if (distEl) distEl.textContent = isNearDest ? "Çatdınız!" : formatStepDistance(distToTurn);
    if (textEl) {
        textEl.textContent = isNearDest
            ? (activeRouteName || "Hədəfə çatdınız")
            : (displayStep.instruction || maneuverInfo.label);
    }

    // Səsli yönləndirmə aktivdirsə yeni dönüş addımını səsləndir
    if (navVoiceEnabled && lastSpokenStepIdx !== currentStepIndex) {
        lastSpokenStepIdx = currentStepIndex;
        const spokenDist = isNearDest ? "" : formatStepDistance(distToTurn);
        speakTurnInstruction(isNearDest ? "Hədəfə çatdınız" : `${spokenDist}, ${maneuverInfo.label}`);
    }

    // Alt naviqasiya barında canlı qalan məsafəni yenilə
    const navMeta = document.getElementById("nav-hud-meta");
    let remSummary = "";
    if (distToTurn != null) {
        let remainingMeters = Math.max(0, distToTurn);
        for (let i = currentStepIndex + 1; i < activeRouteSteps.length; i++) {
            remainingMeters += (activeRouteSteps[i].distanceMeters || 0);
        }
        const modeIcon = activeTravelMode === "WALKING" ? "🚶" : "🚗";
        const speedMps = activeTravelMode === "WALKING" ? 1.35 : 11.5;
        const estSecs = Math.max(60, Math.round(remainingMeters / speedMps));
        const remText = remainingMeters < 1000
            ? `${Math.round(remainingMeters)} m`
            : `${(remainingMeters / 1000).toFixed(1)} km`;
        remSummary = `${modeIcon} ${remText}${formatDuration(estSecs)}`;
        if (navMeta) {
            navMeta.textContent = `${remSummary} · +15 Coin çatma bonusu`;
        }
    }

    // Android APK arxa plan üst bildirimini canlı yenilə (Google Maps kimi təmiz məsafə + dönüş simgəsi)
    const maneuverKey = isNearDest ? "arrive" : (displayStep.maneuver || curStep.maneuver || "straight");
    const shortDist = isNearDest
        ? "Çatdınız!"
        : (distToTurn < 1000
            ? `${Math.max(0, Math.round(distToTurn / 5) * 5)} m`
            : `${(distToTurn / 1000).toFixed(1)} km`);
    const notifTitle = shortDist;
    const notifBody = isNearDest
        ? (activeRouteName || "Hədəfə çatdınız")
        : `${displayStep.instruction || maneuverInfo.label}${remSummary ? ` · ${remSummary}` : ""}`;
    pushAndroidNavNotification(notifTitle, notifBody, maneuverKey);

    // Marşrutdan kənara çıxma (off-route > 70m) olarsa avtomatik yenidən hesabla
    if (userPos && routePolyline && google.maps.geometry && google.maps.geometry.poly && Date.now() - lastRerouteTime > 12000) {
        const uLatLng = new google.maps.LatLng(userPos.lat, userPos.lng);
        const onRoute = google.maps.geometry.poly.isLocationOnEdge(uLatLng, routePolyline, 0.0007);
        if (!onRoute) {
            lastRerouteTime = Date.now();
            showRoute(userPos, activeRouteDestination, { name: activeRouteName, spot: activeRouteSpot, isReroute: true });
        }
    }

    const afterStep = activeRouteSteps[currentStepIndex + 2] || null;
    if (nextEl) {
        if (afterStep) {
            const afterInfo = getManeuverInfo(afterStep.maneuver);
            nextEl.style.display = "block";
            nextEl.textContent = `Sonra: ${afterInfo.label}${afterStep.distanceMeters ? ` (${formatStepDistance(afterStep.distanceMeters).replace(" sonra", "")})` : ""}`;
        } else if (nextStep) {
            nextEl.style.display = "block";
            nextEl.textContent = `Hədəf: ${activeRouteName || "Seçilmiş məkan"}`;
        } else {
            nextEl.style.display = "none";
        }
    }
}

function setupNavHudControls() {
    document.querySelectorAll(".nav-mode-btn").forEach(btn => {
        btn.addEventListener("click", () => {
            syncTravelModeUI(btn.dataset.navMode || "DRIVING");
            const userPos = getMarkerLatLng(userMarker);
            if (activeRouteDestination && userPos) {
                showRoute(userPos, activeRouteDestination, { name: activeRouteName, spot: activeRouteSpot, keepWaypoints: true });
            }
        });
    });

    const stopBtn = document.getElementById("nav-stop-btn");
    if (stopBtn) {
        stopBtn.onclick = () => {
            cancelRoute();
            clearURLParams();
        };
    }

    const followBtn = document.getElementById("nav-follow-btn");
    if (followBtn) {
        followBtn.onclick = () => {
            const userPos = getMarkerLatLng(userMarker);
            if (!userPos) {
                showTopNotification("📍 Mövqeyiniz hələ təyin olunmayıb.", "info");
                return;
            }
            navFollowing = true;
            updateNavFollowBtnUI();
            if (activeTravelMode === "DRIVING") {
                navCompassRotate = true;
                updateNavCompassBtnUI();
                const roadInfo = getRouteRoadInfo(userPos);
                if (roadInfo && roadInfo.roadBearing != null) {
                    currentRoadHeading = roadInfo.roadBearing;
                }
                applyNavCamera(userPos, 18, currentRoadHeading);
            } else {
                // Piyada modunda bir dəfə üzərinə gəlib baxdığı / yol yönünə hizalanır
                navCompassRotate = false;
                updateNavCompassBtnUI();
                const oneShotHeading = deviceHeading != null
                    ? deviceHeading
                    : (getRouteRoadInfo(userPos)?.roadBearing ?? null);
                applyNavCamera(userPos, 18, oneShotHeading);
            }
        };
    }

    const voiceBtn = document.getElementById("nav-voice-btn");
    if (voiceBtn) {
        voiceBtn.onclick = () => {
            navVoiceEnabled = !navVoiceEnabled;
            voiceBtn.classList.toggle("active", navVoiceEnabled);
            voiceBtn.textContent = navVoiceEnabled ? "🔊" : "🔇";
            if (navVoiceEnabled) {
                lastSpokenStepIdx = -1;
                const userPos = getMarkerLatLng(userMarker);
                updateTurnByTurnUI(userPos);
            } else if (typeof window.speechSynthesis !== "undefined") {
                window.speechSynthesis.cancel();
            }
        };
    }

    const compassBtn = document.getElementById("nav-compass-btn");
    if (compassBtn) {
        compassBtn.onclick = async () => {
            const ok = await requestCompassPermissionIfNeeded();
            if (!ok) return;
            navCompassRotate = !navCompassRotate;
            updateNavCompassBtnUI();
            if (navCompassRotate) {
                navFollowing = true;
                updateNavFollowBtnUI();
                const userPos = getMarkerLatLng(userMarker);
                const roadInfo = userPos ? getRouteRoadInfo(userPos) : null;
                if (roadInfo && roadInfo.roadBearing != null) {
                    currentRoadHeading = roadInfo.roadBearing;
                }
                const targetH = activeTravelMode === "DRIVING"
                    ? (currentRoadHeading ?? deviceHeading)
                    : (deviceHeading ?? currentRoadHeading);
                applyNavCamera(userPos, 18, targetH);
                showTopNotification(
                    activeTravelMode === "DRIVING"
                        ? "🚗 Yola uyğun 30° avtomatik yönləndirmə aktivdir!"
                        : "🚶 Baxdığınız yönə hizalandı.",
                    "info"
                );
            } else {
                lastProgrammaticHeadingTime = performance.now();
                if (typeof map.moveCamera === "function") {
                    map.moveCamera({ heading: 0, tilt: 0 });
                } else {
                    if (typeof map.setHeading === "function") map.setHeading(0);
                    if (typeof map.setTilt === "function") map.setTilt(0);
                }
                showTopNotification("🧭 Şimal yuxarı rejiminə qayıdıldı.", "info");
            }
        };
    }

    const overviewBtn = document.getElementById("nav-overview-btn");
    if (overviewBtn) {
        overviewBtn.onclick = () => {
            if (!routePolyline) return;
            navFollowing = false;
            updateNavFollowBtnUI();
            const bounds = new google.maps.LatLngBounds();
            routePolyline.getPath().forEach(pt => bounds.extend(pt));
            const userPos = getMarkerLatLng(userMarker);
            if (userPos) bounds.extend(userPos);
            if (activeRouteDestination) bounds.extend(activeRouteDestination);
            map.fitBounds(bounds, { top: 115, right: 30, bottom: 185, left: 30 });
        };
    }

    const detailsBtn = document.getElementById("nav-details-btn");
    if (detailsBtn) {
        detailsBtn.onclick = () => {
            if (activeRouteSpot) {
                openSpotSidebar(activeRouteSpot);
            } else if (currentMarker) {
                const sidebar = document.getElementById("sidebar");
                if (sidebar) {
                    sidebar.style.display = "block";
                    document.body.classList.add("sidebar-open");
                }
            }
        };
    }

    const navCheckinBtn = document.getElementById("nav-checkin-btn");
    if (navCheckinBtn) {
        navCheckinBtn.onclick = () => {
            if (!activeRouteSpot) return;
            if (!isUserAuthenticated) {
                showTopNotification("Coin qazanmaq üçün daxil olun!", "info");
                window.location.href = "/login/";
                return;
            }
            const userPos = getMarkerLatLng(userMarker);
            if (!userPos) {
                showTopNotification("📍 GPS konumunuz aktiv olmalıdır.", "error");
                return;
            }
            collectCoin(activeRouteSpot, userPos, true);
        };
    }

    const confirmStopBtn = document.getElementById("nav-confirm-add-stop-btn");
    if (confirmStopBtn) {
        confirmStopBtn.onclick = () => confirmAddPendingStop();
    }
    const cancelStopBtn = document.getElementById("nav-cancel-add-stop-btn");
    if (cancelStopBtn) {
        cancelStopBtn.onclick = () => dismissAddStopPrompt();
    }
}

// ================================
// YOLÜSTÜ DAYANACAQLAR (BOŞ DAİRƏ / A, B, C)
// ================================
function clearRouteStopMarkers() {
    routeStopMarkers.forEach(m => { m.map = null; });
    routeStopMarkers = [];
}

function createRouteStopMarkerEl(labelText, extraClass = "") {
    const el = document.createElement("div");
    el.className = `route-stop-marker${extraClass ? " " + extraClass : ""}`;
    if (labelText) el.textContent = labelText;
    return el;
}

function renderRouteStopMarkersAndChips() {
    clearRouteStopMarkers();
    const stopsRow = document.getElementById("nav-stops-row");

    if (!activeRouteDestination) {
        if (stopsRow) { stopsRow.style.display = "none"; stopsRow.innerHTML = ""; }
        return;
    }

    const allStops = [
        ...routeWaypoints.map(w => ({ lat: w.lat, lng: w.lng, name: w.name || "Dayanacaq", isWaypoint: true })),
        { lat: activeRouteDestination.lat, lng: activeRouteDestination.lng, name: activeRouteName || "Hədəf", isWaypoint: false },
    ];

    if (allStops.length === 1) {
        // Tək nöqtə varsa Google Maps kimi boş ağ dairə göstər
        const dest = allStops[0];
        const m = new google.maps.marker.AdvancedMarkerElement({
            position: { lat: dest.lat, lng: dest.lng },
            map: map,
            title: dest.name,
            content: createRouteStopMarkerEl("", "is-single"),
        });
        routeStopMarkers.push(m);
        if (stopsRow) { stopsRow.style.display = "none"; stopsRow.innerHTML = ""; }
        return;
    }

    // 2 və ya daha çox nöqtə varsa A, B, C, ... dairələri göstər
    const letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZ";
    allStops.forEach((st, idx) => {
        const letter = letters[idx] || String(idx + 1);
        const m = new google.maps.marker.AdvancedMarkerElement({
            position: { lat: st.lat, lng: st.lng },
            map: map,
            title: `${letter}: ${st.name}`,
            content: createRouteStopMarkerEl(letter),
        });
        routeStopMarkers.push(m);
    });

    if (stopsRow) {
        stopsRow.style.display = "flex";
        stopsRow.innerHTML = allStops.map((st, idx) => {
            const letter = letters[idx] || String(idx + 1);
            const rmBtn = st.isWaypoint
                ? `<button type="button" class="nav-stop-chip-rm" onclick="removeRouteWaypoint(${idx})" title="Dayanacağı sil">×</button>`
                : "";
            return `<span class="nav-stop-chip"><span class="nav-stop-chip-letter">${letter}</span><span>${escapeHtml(st.name)}</span>${rmBtn}</span>`;
        }).join("");
    }
}

function openAddStopPrompt(pos, presetName = null) {
    dismissAddStopPrompt();
    if (!activeRouteDestination) return;

    pendingStopCandidate = { lat: pos.lat, lng: pos.lng, name: presetName || "Yolüstü nöqtə" };
    pendingStopPreviewMarker = new google.maps.marker.AdvancedMarkerElement({
        position: pos,
        map: map,
        title: pendingStopCandidate.name,
        content: createRouteStopMarkerEl("", "is-preview"),
    });

    const bar = document.getElementById("nav-add-stop-bar");
    const nameEl = document.getElementById("nav-add-stop-name");
    if (nameEl) nameEl.textContent = presetName || "Ünvan axtarılır...";
    if (bar) bar.style.display = "flex";

    if (!presetName && google.maps && google.maps.Geocoder) {
        const geocoder = new google.maps.Geocoder();
        geocoder.geocode({ location: pos }, (results, status) => {
            if (!pendingStopCandidate) return;
            if (status === "OK" && results && results[0]) {
                const shortName = results[0].formatted_address.split(",")[0] || "Yolüstü nöqtə";
                pendingStopCandidate.name = shortName;
                if (nameEl) nameEl.textContent = shortName;
            } else {
                pendingStopCandidate.name = `${pos.lat.toFixed(4)}, ${pos.lng.toFixed(4)}`;
                if (nameEl) nameEl.textContent = pendingStopCandidate.name;
            }
        });
    }
}

function dismissAddStopPrompt() {
    pendingStopCandidate = null;
    if (pendingStopPreviewMarker) {
        pendingStopPreviewMarker.map = null;
        pendingStopPreviewMarker = null;
    }
    const bar = document.getElementById("nav-add-stop-bar");
    if (bar) bar.style.display = "none";
}

function confirmAddPendingStop() {
    if (!pendingStopCandidate || !activeRouteDestination) return;
    if (routeWaypoints.length >= 8) {
        showTopNotification("Ən çoxu 8 yolüstü dayanacaq əlavə etmək olar.", "info");
        dismissAddStopPrompt();
        return;
    }
    routeWaypoints.push({ ...pendingStopCandidate });
    dismissAddStopPrompt();
    const userPos = getMarkerLatLng(userMarker);
    if (userPos) {
        showRoute(userPos, activeRouteDestination, {
            name: activeRouteName,
            spot: activeRouteSpot,
            keepWaypoints: true,
        });
    }
}

window.removeRouteWaypoint = function (index) {
    if (index < 0 || index >= routeWaypoints.length) return;
    routeWaypoints.splice(index, 1);
    const userPos = getMarkerLatLng(userMarker);
    if (userPos && activeRouteDestination) {
        showRoute(userPos, activeRouteDestination, {
            name: activeRouteName,
            spot: activeRouteSpot,
            keepWaypoints: true,
        });
    }
};

// ================================
// MARKERS & SIDEBAR
// ================================
function removeMarker(marker) {
    if (!marker) return;
    marker.map = null;
    markers = markers.filter(m => m !== marker);
    if (currentMarker === marker) {
        currentMarker = null;
    }
}

function addMarker(location, clearOld = false) {
    if (clearOld) {
        markers.forEach(m => { m.map = null; });
        markers = [];
    }

    const marker = new google.maps.marker.AdvancedMarkerElement({
        position: location,
        map: map,
        title: "Yüklənir...",
        gmpClickable: true,
    });

    markers.push(marker);
    updateSidebar(marker);

    marker.addListener("gmp-click", (e) => {
        if (e && e.domEvent && typeof e.domEvent.stopPropagation === "function") {
            e.domEvent.stopPropagation();
        }
        suppressNextMapClick = true;
        setTimeout(() => { suppressNextMapClick = false; }, 100);
        removeMarker(marker);
        hideSidebar();
    });
}

function updateSidebar(marker) {
    currentMarker = marker;
    const sidebar = document.getElementById("sidebar");
    sidebar.style.display = "block";
    document.body.classList.add("sidebar-open");

    const photosDiv = document.getElementById("place-photos");
    const badgesDiv = document.getElementById("spot-badges");
    const descEl = document.getElementById("spot-description");
    const checkinBtn = document.getElementById("sidebar-checkin-btn");
    const removeMarkerBtn = document.getElementById("sidebar-remove-marker-btn");
    const adminAddBox = document.getElementById("admin-add-spot-box");
    const adminDeleteBtn = document.getElementById("admin-delete-spot-btn");
    const nameEl = document.getElementById("place-name");
    const addressEl = document.getElementById("place-address");
    const phoneEl = document.getElementById("place-phone");
    const coordsEl = document.getElementById("place-coords");
    const directionsBtn = document.getElementById("sidebar-directions-btn");
    const routeInfoDiv = document.getElementById("route-info");

    photosDiv.innerHTML = "";
    if (badgesDiv) { badgesDiv.style.display = "none"; badgesDiv.innerHTML = ""; }
    if (descEl) { descEl.style.display = "none"; descEl.textContent = ""; }
    if (checkinBtn) { checkinBtn.style.display = "none"; }
    if (removeMarkerBtn) { removeMarkerBtn.style.display = "inline-flex"; }
    const adminStayBox = document.getElementById("admin-edit-stay-box");
    if (adminStayBox) { adminStayBox.style.display = "none"; }
    if (adminDeleteBtn) { adminDeleteBtn.style.display = "none"; }
    if (adminAddBox && typeof isSuperuser !== "undefined" && isSuperuser) {
        adminAddBox.style.display = "block";
        const nameInput = document.getElementById("admin-spot-name");
        const descInput = document.getElementById("admin-spot-desc");
        if (nameInput) nameInput.value = "";
        if (descInput) descInput.value = "";
        const saveBtn = document.getElementById("admin-save-spot-btn");
        if (saveBtn) {
            saveBtn.onclick = () => adminSaveSpotFromMarker(marker);
        }
        const saveMysteryBtn = document.getElementById("admin-save-mystery-spawn-btn");
        if (saveMysteryBtn) {
            saveMysteryBtn.onclick = () => adminSaveMysterySpawnFromMarker(marker);
        }
    }
    nameEl.textContent = "Yüklənir...";
    addressEl.textContent = "";
    phoneEl.textContent = "";
    coordsEl.textContent = "";
    routeInfoDiv.style.display = "none";

    const pos = getMarkerLatLng(marker);
    if (!pos) return;

    const geocoder = new google.maps.Geocoder();
    geocoder.geocode({ location: pos }, async (results, status) => {
        if (status === "OK" && results[0]) {
            addressEl.textContent = results[0].formatted_address;
            coordsEl.textContent = `${pos.lat.toFixed(6)}, ${pos.lng.toFixed(6)}`;

            try {
                const { Place } = await google.maps.importLibrary("places");
                const placeReq = new Place({ id: results[0].place_id });
                await placeReq.fetchFields({
                    fields: ["displayName", "formattedAddress", "photos", "internationalPhoneNumber"],
                });

                nameEl.textContent = placeReq.displayName || "Ad tapılmadı";
                marker.title = placeReq.displayName || "Ad tapılmadı";
                const adminNameInput = document.getElementById("admin-spot-name");
                if (adminNameInput && !adminNameInput.value && placeReq.displayName) {
                    adminNameInput.value = placeReq.displayName;
                }

                if (placeReq.photos && placeReq.photos.length > 0) {
                    const uri = placeReq.photos[0].getURI({ maxHeight: 360 });
                    photosDiv.innerHTML = `<img src="${escapeHtml(uri)}" alt="${escapeHtml(marker.title)}" />`;
                }
                if (placeReq.internationalPhoneNumber) {
                    phoneEl.textContent = "📞 " + placeReq.internationalPhoneNumber;
                }
            } catch (err) {
                console.error(err);
                nameEl.textContent = results[0].formatted_address.split(",")[0] || "Seçilmiş Məkan";
                marker.title = nameEl.textContent;
            }

            checkIfFavorite(marker);
        } else {
            nameEl.textContent = "Ünvan tapılmadı";
            coordsEl.textContent = `${pos.lat.toFixed(6)}, ${pos.lng.toFixed(6)}`;
            checkIfFavorite(marker);
        }
    });

    if (removeMarkerBtn) {
        removeMarkerBtn.onclick = () => {
            removeMarker(marker);
            hideSidebar();
        };
    }

    directionsBtn.onclick = () => {
        const userPos = getMarkerLatLng(userMarker);
        const targetPos = getMarkerLatLng(marker);
        if (!userPos) {
            showTopNotification("📍 Sənin mövqeyin hələ tapılmadı!", "error");
            return;
        }
        const label = document.getElementById("place-name")?.textContent || marker.title || "Seçilmiş Məkan";
        showRoute(userPos, targetPos, { name: label, spot: null });
        setURLParams(targetPos);
    };
}

// ================================
// FAVORITES
// ================================
function checkIfFavorite(marker) {
    const sidebarFavBtn = document.getElementById("sidebar-favorite-btn");
    if (typeof isUserAuthenticated !== "undefined" && !isUserAuthenticated) {
        sidebarFavBtn.textContent = "❤️ Favoritə əlavə et";
        sidebarFavBtn.onclick = () => {
            showTopNotification("Favoritə əlavə etmək üçün daxil olun.", "info");
            window.location.href = "/login/";
        };
        return;
    }

    const pos = getMarkerLatLng(marker);
    if (!pos) return;

    fetch(`/locations/is_favorite/?lat=${pos.lat}&lng=${pos.lng}`)
        .then(res => {
            if (!res.ok) throw new Error("Favorite check failed");
            return res.json();
        })
        .then(data => {
            if (data.is_favorite) {
                sidebarFavBtn.textContent = "❌ Favoritdən sil";
                sidebarFavBtn.onclick = () => removeFavoriteByCoords(marker);
            } else {
                sidebarFavBtn.textContent = "❤️ Favoritə əlavə et";
                sidebarFavBtn.onclick = () => addToFavorites(marker);
            }
        })
        .catch(err => console.error(err));
}

function addToFavorites(marker) {
    const pos = getMarkerLatLng(marker);
    if (!pos) return;

    const name = marker.title || "Unknown Place";
    const address = document.getElementById("place-address")?.textContent || "";
    const photoImg = document.querySelector("#place-photos img");
    const photoUrl = photoImg ? photoImg.src : "";

    const formData = new FormData();
    formData.append("name", name);
    formData.append("latitude", pos.lat);
    formData.append("longitude", pos.lng);
    formData.append("description", address);
    formData.append("photo_url", photoUrl);

    fetch("/locations/add-favorite/", {
        method: "POST",
        headers: { "X-CSRFToken": getCookie("csrftoken") },
        body: formData,
    })
        .then(res => res.json())
        .then(data => {
            if (data.status === "ok") {
                showTopNotification("❤️ Favoritlərə əlavə olundu!");
                checkIfFavorite(marker);
                refreshQuestBadge();
            } else {
                showTopNotification("Xəta baş verdi!", "error");
            }
        })
        .catch(() => showTopNotification("Xəta baş verdi!", "error"));
}

function removeFavoriteByCoords(marker) {
    const pos = getMarkerLatLng(marker);
    if (!pos) return;

    const formData = new FormData();
    formData.append("lat", pos.lat);
    formData.append("lng", pos.lng);

    fetch("/locations/remove-favorite-by-coords/", {
        method: "POST",
        headers: { "X-CSRFToken": getCookie("csrftoken") },
        body: formData,
    })
        .then(res => res.json())
        .then(data => {
            if (data.status === "ok") {
                showTopNotification("Favoritdən silindi.", "info");
                checkIfFavorite(marker);
                clearURLParams();
                const userPos = getMarkerLatLng(userMarker);
                if (userPos) map.panTo(userPos);
            } else {
                showTopNotification("Xəta baş verdi!", "error");
            }
        })
        .catch(() => showTopNotification("Xəta baş verdi!", "error"));
}

window.hideSidebar = function (keepRoute = false) {
    const sidebar = document.getElementById("sidebar");
    if (sidebar) sidebar.style.display = "none";
    document.body.classList.remove("sidebar-open");
    if (!keepRoute && !activeRouteDestination) {
        if (currentMarker) {
            removeMarker(currentMarker);
        }
        cancelRoute();
        clearURLParams();
    } else if (!keepRoute && activeRouteDestination && currentMarker) {
        const mPos = getMarkerLatLng(currentMarker);
        const isRouteDest = mPos
            && Math.abs(mPos.lat - activeRouteDestination.lat) < 0.0001
            && Math.abs(mPos.lng - activeRouteDestination.lng) < 0.0001;
        if (!isRouteDest) {
            removeMarker(currentMarker);
        }
    }
};

function loadMarkersFromBackend() {
    if (typeof isUserAuthenticated !== "undefined" && !isUserAuthenticated) return;

    fetch("/locations/get_markers/")
        .then(res => {
            if (!res.ok) throw new Error("Failed to load markers");
            return res.json();
        })
        .then(data => {
            data.forEach(m => addMarker({ lat: m.lat, lng: m.lng }, false));
        })
        .catch(err => console.error(err));
}

// ================================
// USER MARKER (AVATAR + FRAME) & GEOLOCATION
// ================================
function createUserMarkerElement() {
    const container = document.createElement("div");
    container.className = "map-user-marker";

    const cone = document.createElement("div");
    cone.id = "user-heading-cone";
    cone.className = "map-user-heading-cone";
    const arrow = document.createElement("div");
    arrow.className = "map-user-heading-arrow";
    cone.appendChild(arrow);
    container.appendChild(cone);

    const pulse = document.createElement("div");
    pulse.className = "map-user-pulse";
    container.appendChild(pulse);

    const img = document.createElement("img");
    img.className = "map-user-avatar";
    img.src = (typeof userAvatarUrl !== "undefined" && userAvatarUrl) ? userAvatarUrl : defaultAvatarUrl;
    img.alt = currentUsername || "Siz";
    container.appendChild(img);

    if (typeof userFrameUrl !== "undefined" && userFrameUrl) {
        const frame = document.createElement("div");
        frame.className = "map-user-frame";
        frame.style.backgroundImage = `url('${userFrameUrl}')`;
        container.appendChild(frame);
    }

    return container;
}

// ================================
// GOOGLE MAPS TƏRZİ GPS KALMAN FİLTRİ + ROTA YAPIŞDIRMA
// ================================
function filterGpsPosition(rawLat, rawLng, rawAccuracy, speedMps, timestampMs) {
    const acc = Math.max(rawAccuracy || 15, 4);
    const now = timestampMs || Date.now();

    // İlk mövqe — birbaşa qəbul et
    if (gpsKalman.variance < 0 || gpsKalman.lat == null) {
        gpsKalman = { lat: rawLat, lng: rawLng, variance: acc * acc, timestamp: now };
        return { lat: rawLat, lng: rawLng, accuracy: acc, rejected: false };
    }

    const dtSec = Math.max(0.2, (now - gpsKalman.timestamp) / 1000);

    // Çox zəif / xətalı siqnal sıçramasını (məs: 70m+ mobil qüllə xətası) rədd et
    if (acc > 70 && gpsKalman.variance < 900) {
        return { lat: gpsKalman.lat, lng: gpsKalman.lng, accuracy: Math.sqrt(gpsKalman.variance), rejected: true };
    }

    // Fiziki olaraq mümkün olmayan ani ışınlanmanı (məs: 1 saniyədə 80 metr) rədd et
    if (google.maps.geometry && google.maps.geometry.spherical) {
        const jumpMeters = google.maps.geometry.spherical.computeDistanceBetween(
            new google.maps.LatLng(gpsKalman.lat, gpsKalman.lng),
            new google.maps.LatLng(rawLat, rawLng)
        );
        const impliedSpeed = jumpMeters / dtSec;
        if (impliedSpeed > 55 && acc > 15 && dtSec < 10) {
            return { lat: gpsKalman.lat, lng: gpsKalman.lng, accuracy: Math.sqrt(gpsKalman.variance), rejected: true };
        }
    }

    // Proses səs-küyü (hərəkət sürətinə uyğunlaşdırılmış Q)
    const qSpeed = (typeof speedMps === "number" && !isNaN(speedMps) && speedMps > 1.5)
        ? Math.min(speedMps, 25)
        : 2.2;
    gpsKalman.variance += dtSec * qSpeed * qSpeed;

    // Kalman qazancı (K): dəqiq GPS daha çox, 20-40m xətalı GPS daha az təsir edir
    const K = gpsKalman.variance / (gpsKalman.variance + acc * acc);
    gpsKalman.lat += K * (rawLat - gpsKalman.lat);
    gpsKalman.lng += K * (rawLng - gpsKalman.lng);
    gpsKalman.variance = (1 - K) * gpsKalman.variance;
    gpsKalman.timestamp = now;

    return { lat: gpsKalman.lat, lng: gpsKalman.lng, accuracy: acc, rejected: false };
}

function getRouteRoadInfo(pos, maxSnapMeters = 25) {
    if (!routePolyline || !google.maps.geometry || !google.maps.geometry.spherical) return null;
    const path = routePolyline.getPath();
    if (!path || path.getLength() < 2) return null;

    let bestPt = null;
    let bestDist = Infinity;
    let bestSegIdx = 0;
    const cosLat = Math.cos(pos.lat * Math.PI / 180);

    for (let i = 0; i < path.getLength() - 1; i++) {
        const a = path.getAt(i);
        const b = path.getAt(i + 1);
        const ax = a.lng() * cosLat, ay = a.lat();
        const bx = b.lng() * cosLat, by = b.lat();
        const px = pos.lng * cosLat, py = pos.lat;

        const dx = bx - ax, dy = by - ay;
        const lenSq = dx * dx + dy * dy;
        let t = lenSq > 0 ? ((px - ax) * dx + (py - ay) * dy) / lenSq : 0;
        t = Math.max(0, Math.min(1, t));

        const projLat = a.lat() + t * (b.lat() - a.lat());
        const projLng = a.lng() + t * (b.lng() - a.lng());
        const d = google.maps.geometry.spherical.computeDistanceBetween(
            new google.maps.LatLng(pos.lat, pos.lng),
            new google.maps.LatLng(projLat, projLng)
        );
        if (d < bestDist) {
            bestDist = d;
            bestPt = { lat: projLat, lng: projLng };
            bestSegIdx = i;
        }
    }

    if (!bestPt) return null;

    // Yolun irəli istiqamət bucağını (bearing) ~18m irəlidəki nöqtəyə görə hesabla (düz yolda sabit, dönəndə və dairədə hamar!)
    const fromLatLng = new google.maps.LatLng(bestPt.lat, bestPt.lng);
    let lookAheadLatLng = path.getAt(Math.min(bestSegIdx + 1, path.getLength() - 1));
    let accum = google.maps.geometry.spherical.computeDistanceBetween(fromLatLng, lookAheadLatLng);
    let idx = bestSegIdx + 1;
    while (accum < 18 && idx < path.getLength() - 1) {
        const nextPt = path.getAt(idx + 1);
        accum += google.maps.geometry.spherical.computeDistanceBetween(lookAheadLatLng, nextPt);
        lookAheadLatLng = nextPt;
        idx += 1;
    }

    const rawBearing = google.maps.geometry.spherical.computeHeading(fromLatLng, lookAheadLatLng);
    const roadBearing = normalizeHeading(rawBearing);

    return {
        snappedPos: bestDist <= maxSnapMeters ? bestPt : pos,
        projPos: bestPt,
        segIdx: bestSegIdx,
        distMeters: bestDist,
        roadBearing,
    };
}

let lastGpsAnimTickMs = 0;

function trimPassedRoutePolyline(pos) {
    if (!routePolyline || !activeRouteDestination || !google.maps.geometry || !google.maps.geometry.spherical) return;
    const path = routePolyline.getPath();
    if (!path || path.getLength() < 2) return;

    // Yalnız 45m daxilində marşrut üzərindəyiksə arxada qalan mavi xətti kəs
    const info = getRouteRoadInfo(pos, 45);
    if (!info || info.distMeters > 45 || !info.projPos) return;

    const segIdx = info.segIdx;
    const newStart = new google.maps.LatLng(info.projPos.lat, info.projPos.lng);

    if (segIdx > 0) {
        const remaining = [newStart];
        const total = path.getLength();
        for (let i = segIdx + 1; i < total; i++) {
            remaining.push(path.getAt(i));
        }
        if (remaining.length >= 2) {
            routePolyline.setPath(remaining);
        }
    } else {
        // Eyni seqment üzərində irəliləyərkən ilk nöqtəni maşının dəqiq mövqeyinə çək
        path.setAt(0, newStart);
    }
}

function snapToRouteIfClose(pos, maxSnapMeters = 22) {
    const info = getRouteRoadInfo(pos, maxSnapMeters);
    return info ? info.snappedPos : pos;
}

function handleGpsFix(rawLat, rawLng, rawAccuracy, speedMps, rawHeading, timestampMs, skipCenter = false) {
    const filtered = filterGpsPosition(rawLat, rawLng, rawAccuracy, speedMps, timestampMs);
    if (filtered.rejected) return;

    let pos = { lat: filtered.lat, lng: filtered.lng };

    // Yalnız Avtomobil yol tarifi zamanı yola 22m daxilindəsə xəttə hamar yapışdır; Piyada modunda real olduğun yeri göstər
    if (activeRouteDestination && routePolyline && activeTravelMode === "DRIVING") {
        pos = snapToRouteIfClose(pos, 22);
    }

    // 1. Turistik Məkan / Coin yoxlaması (avtomatik giriş mükafatı — eyni gün 1 dəfə)
    coins.forEach(coin => {
        if (!coin || coin.visited_today || !coin.marker) return;
        const coinPos = { lat: coin.lat, lng: coin.lng };

        const distance = google.maps.geometry.spherical.computeDistanceBetween(
            new google.maps.LatLng(pos.lat, pos.lng),
            new google.maps.LatLng(coinPos.lat, coinPos.lng)
        );

        const triggerRadius = Math.max(coin.radius_meters || 45, 35);
        if (distance <= triggerRadius && !collectingCoins.has(coin.id)) {
            collectingCoins.add(coin.id);
            collectCoin(coin, pos);
        }
    });

    // 2. Aktiv marşrut hədəfinə çatma yoxlaması (+15 Coin)
    if (activeRouteDestination && !arrivalRewardClaimed && isUserAuthenticated) {
        const destDist = google.maps.geometry.spherical.computeDistanceBetween(
            new google.maps.LatLng(pos.lat, pos.lng),
            new google.maps.LatLng(activeRouteDestination.lat, activeRouteDestination.lng)
        );
        if (destDist <= 50) {
            arrivalRewardClaimed = true;
            claimArrivalReward(pos, activeRouteDestination);
        }
    }

    // 3. Son bilinən konumu yerli yaddaşda saxla (növbəti açılışda xəritə birbaşa buradan başlasın)
    try {
        localStorage.setItem("gq_last_user_pos", JSON.stringify({ lat: pos.lat, lng: pos.lng, ts: Date.now() }));
    } catch (_) {}

    // 3b. Canlı konumu backend-ə sinxronlaşdır (yalnız paylaşım AÇIQ olduqda, 15 sn-də bir)
    if (isUserAuthenticated && typeof shareLiveLocation !== "undefined" && shareLiveLocation && Date.now() - lastLocationSyncTime > 15000) {
        lastLocationSyncTime = Date.now();
        syncLiveLocation(pos);
    }

    // 4. İstifadəçi markerini və dəqiqlik halqasını yarat və ya hamar hərəkət etdir
    const haloRadius = Math.min(Math.max(filtered.accuracy || 12, 6), 55);
    if (!userMarker) {
        userMarker = new google.maps.marker.AdvancedMarkerElement({
            position: pos,
            map: map,
            title: "Sənin mövqeyin",
            content: createUserMarkerElement(),
        });
        userAccuracyCircle = new google.maps.Circle({
            map: map,
            center: pos,
            radius: haloRadius,
            fillColor: "#3b82f6",
            fillOpacity: 0.11,
            strokeColor: "#3b82f6",
            strokeOpacity: 0.28,
            strokeWeight: 1,
            clickable: false,
        });
        lastDisplayedUserPos = pos;

        if (!skipCenter) {
            map.setCenter(pos);
        }
    } else {
        if (userAccuracyCircle) {
            userAccuracyCircle.setRadius(haloRadius);
        }

        // Sabit dayanarkən 3.5m altı GPS titrəməsini (ışınlanmanı) əngəllə
        let movedMeters = 999;
        if (lastDisplayedUserPos && google.maps.geometry && google.maps.geometry.spherical) {
            movedMeters = google.maps.geometry.spherical.computeDistanceBetween(
                new google.maps.LatLng(lastDisplayedUserPos.lat, lastDisplayedUserPos.lng),
                new google.maps.LatLng(pos.lat, pos.lng)
            );
        }
        const isStationaryDrift = movedMeters < 3.5 && (speedMps == null || isNaN(speedMps) || speedMps < 0.6);

        if (!isStationaryDrift) {
            lastDisplayedUserPos = pos;
            const nowTick = performance.now();
            const deltaMs = lastGpsAnimTickMs > 0 ? (nowTick - lastGpsAnimTickMs) : 950;
            lastGpsAnimTickMs = nowTick;
            const isMovingFast = (speedMps != null && !isNaN(speedMps) && speedMps >= 2.0) || movedMeters >= 6;
            const animDuration = isMovingFast
                ? Math.max(700, Math.min(1150, deltaMs * 0.98))
                : 600;

            let targetHeading = null;
            if (navFollowing && activeRouteDestination && activeTravelMode === "DRIVING" && navCompassRotate) {
                const roadInfo = getRouteRoadInfo(pos, 35);
                if (roadInfo && roadInfo.roadBearing != null) {
                    targetHeading = smoothAngle(currentRoadHeading, roadInfo.roadBearing, 0.35);
                    currentRoadHeading = targetHeading;
                } else {
                    targetHeading = currentRoadHeading;
                }
            }

            smoothMoveMarker(userMarker, pos, {
                duration: animDuration,
                linear: isMovingFast,
                followCamera: Boolean(navFollowing && activeRouteDestination),
                targetHeading,
                trimRoute: Boolean(activeRouteDestination && routePolyline),
            });
        }
    }

    // 5. GPS heading fallback (jiroskop hələ işləmirsə hərəkət istiqamətini götür)
    if (deviceHeading == null && typeof rawHeading === "number" && !isNaN(rawHeading)) {
        applyHeadingToUI(rawHeading);
    }

    // 6. Aktiv naviqasiyada növbəti dönüş məsafəsini canlı yenilə
    if (activeRouteDestination) {
        updateTurnByTurnUI(lastDisplayedUserPos || pos);
    }
}

// Android APK Foreground Service arxa planda yeni GPS aldıqda bura göndərir
window.onAndroidBackgroundLocation = function (lat, lng, accuracy, speed) {
    handleGpsFix(lat, lng, accuracy, speed, null, Date.now(), true);
};

function trackUserLocation(skipCenter = false) {
    if (!navigator.geolocation) return;

    navigator.geolocation.watchPosition(
        (position) => {
            handleGpsFix(
                position.coords.latitude,
                position.coords.longitude,
                position.coords.accuracy,
                position.coords.speed,
                position.coords.heading,
                position.timestamp,
                skipCenter
            );
        },
        (error) => console.error("Geolocation error:", error),
        { enableHighAccuracy: true, maximumAge: 1000, timeout: 20000 }
    );
}

function syncLiveLocation(pos) {
    const formData = new FormData();
    formData.append("lat", pos.lat);
    formData.append("lng", pos.lng);
    fetch("/locations/update-location/", {
        method: "POST",
        headers: { "X-CSRFToken": getCookie("csrftoken") },
        body: formData,
    }).catch(() => {});
}

function claimArrivalReward(userPos, destPos) {
    fetch("/locations/reward-arrival/", {
        method: "POST",
        headers: {
            "X-CSRFToken": getCookie("csrftoken"),
            "Content-Type": "application/json",
        },
        body: JSON.stringify({
            user_lat: userPos.lat,
            user_lng: userPos.lng,
            dest_lat: destPos.lat,
            dest_lng: destPos.lng,
        }),
    })
        .then(res => res.json())
        .then(data => {
            if (data.status === "success") {
                showTopNotification(data.message);
                updateWalletUI(data.new_balance, data.total_earned);
            } else if (data.message) {
                showTopNotification(data.message, "info");
            }
        })
        .catch(() => {});
}

// ================================
// LIVE LOCATION TOGGLE & FRIENDS ON MAP
// ================================
function toggleMyLiveLocation(btn) {
    fetch("/locations/toggle-live-location/", {
        method: "POST",
        headers: {
            "X-CSRFToken": getCookie("csrftoken"),
            "Content-Type": "application/json",
        },
    })
        .then(res => res.json())
        .then(data => {
            if (data.status === "ok") {
                shareLiveLocation = Boolean(data.enabled);
                btn.classList.toggle("active", shareLiveLocation);
                btn.title = shareLiveLocation
                    ? "Canlı konumunuz AÇIQDIR (Qapatmaq üçün klikləyin)"
                    : "Canlı konumunuz QAPALIDIR (Dostlarla paylaşmaq üçün klikləyin)";
                showTopNotification(data.message, shareLiveLocation ? "success" : "info");
                if (shareLiveLocation) {
                    const userPos = getMarkerLatLng(userMarker);
                    if (userPos) {
                        lastLocationSyncTime = Date.now();
                        syncLiveLocation(userPos);
                    }
                }
            }
        })
        .catch(() => showTopNotification("Xəta baş verdi!", "error"));
}

function fetchAndRenderFriends(silent = false) {
    fetch("/locations/nearby-players/")
        .then(res => res.json())
        .then(data => {
            clearPlayerMarkers();
            const players = data.players || [];
            if (players.length === 0) {
                if (!silent) {
                    showTopNotification("Hazırda canlı konumu açıq olan dostunuz yoxdur.", "info");
                }
                return;
            }
            players.forEach(p => {
                const wrapper = document.createElement("div");
                wrapper.className = "map-player-marker";
                wrapper.style.cursor = "pointer";

                const avatarWrap = document.createElement("div");
                avatarWrap.className = "map-user-marker";
                const img = document.createElement("img");
                img.className = "map-user-avatar";
                img.style.borderColor = "#10b981";
                img.src = p.avatar_url || defaultAvatarUrl;
                img.alt = p.display_name || p.username;
                avatarWrap.appendChild(img);

                if (p.frame_url) {
                    const frame = document.createElement("div");
                    frame.className = "map-user-frame";
                    frame.style.backgroundImage = `url('${p.frame_url}')`;
                    avatarWrap.appendChild(frame);
                }

                const tag = document.createElement("span");
                tag.className = "map-player-tag";
                tag.textContent = p.display_name || p.username;

                wrapper.appendChild(avatarWrap);
                wrapper.appendChild(tag);

                const pm = new google.maps.marker.AdvancedMarkerElement({
                    position: { lat: p.lat, lng: p.lng },
                    map: map,
                    title: p.display_name || p.username,
                    content: wrapper,
                    gmpClickable: true,
                });
                pm.addListener("gmp-click", (e) => {
                    if (e && e.domEvent && typeof e.domEvent.stopPropagation === "function") {
                        e.domEvent.stopPropagation();
                    }
                    suppressNextMapClick = true;
                    setTimeout(() => { suppressNextMapClick = false; }, 100);
                    if (p.profile_url) {
                        window.location.href = p.profile_url;
                    }
                });
                playerMarkers.push(pm);
            });
            if (!silent) {
                showTopNotification(`👥 Canlı konumu açıq ${players.length} dostunuz xəritədə göstərildi.`);
            }
        })
        .catch(() => {
            if (!silent) showTopNotification("Dostlar yüklənmədi.", "error");
        });
}

function toggleNearbyPlayers(btn) {
    showingNearbyPlayers = !showingNearbyPlayers;
    btn.classList.toggle("active", showingNearbyPlayers);

    if (nearbyRefreshTimer) {
        clearInterval(nearbyRefreshTimer);
        nearbyRefreshTimer = null;
    }

    if (!showingNearbyPlayers) {
        clearPlayerMarkers();
        showTopNotification("Dostlar xəritədən gizlədildi.", "info");
        return;
    }

    fetchAndRenderFriends(false);
    nearbyRefreshTimer = setInterval(() => fetchAndRenderFriends(true), 15000);
}

function clearPlayerMarkers() {
    playerMarkers.forEach(m => { m.map = null; });
    playerMarkers = [];
}

// ================================
// ROUTES (DRIVING + WALKING)
// ================================
async function computeSingleRoute(startPos, endPos, travelMode, waypoints = []) {
    // 1. DirectionsService — tam turn-by-turn dönüş addımları + çox-dayanacaqlı (A, B, C) dəstək
    const dirResult = await new Promise((resolve) => {
        try {
            const service = new google.maps.DirectionsService();
            const req = {
                origin: startPos,
                destination: endPos,
                travelMode: google.maps.TravelMode[travelMode],
            };
            if (waypoints && waypoints.length > 0) {
                req.waypoints = waypoints.map(w => ({
                    location: { lat: w.lat, lng: w.lng },
                    stopover: true,
                }));
                req.optimizeWaypoints = false;
            }
            service.route(
                req,
                (res, status) => {
                    if (status === "OK" && res.routes && res.routes[0]) {
                        const r = res.routes[0];
                        const legs = r.legs || [];
                        let totalDist = 0;
                        let totalDur = 0;
                        const steps = [];
                        legs.forEach(leg => {
                            if (leg.distance && leg.distance.value != null) totalDist += leg.distance.value;
                            if (leg.duration && leg.duration.value != null) totalDur += leg.duration.value;
                            (leg.steps || []).forEach(s => {
                                steps.push({
                                    maneuver: s.maneuver || "",
                                    instruction: stripHtmlTags(s.instructions || ""),
                                    distanceMeters: s.distance ? s.distance.value : null,
                                    startLat: s.start_location ? s.start_location.lat() : startPos.lat,
                                    startLng: s.start_location ? s.start_location.lng() : startPos.lng,
                                    endLat: s.end_location ? s.end_location.lat() : endPos.lat,
                                    endLng: s.end_location ? s.end_location.lng() : endPos.lng,
                                });
                            });
                        });
                        resolve({
                            path: r.overview_path,
                            distanceMeters: legs.length > 0 ? totalDist : null,
                            duration: legs.length > 0 ? totalDur : null,
                            steps,
                        });
                    } else {
                        resolve(null);
                    }
                }
            );
        } catch (err) {
            resolve(null);
        }
    });

    if (dirResult) return dirResult;

    // 2. Fallback: Yeni Routes API
    try {
        const { Route } = await google.maps.importLibrary("routes");
        const route = new Route({
            origin: startPos,
            destination: endPos,
            travelMode: travelMode,
        });
        const result = await route.computeRoutes();
        if (result && result.routes && result.routes.length > 0) {
            const first = result.routes[0];
            const leg = first.legs && first.legs[0];
            const rawSteps = (leg && leg.steps) ? leg.steps : [];
            const steps = rawSteps.map(s => {
                const nav = s.navigationInstruction || {};
                const sl = s.startLocation && s.startLocation.latLng;
                const el = s.endLocation && s.endLocation.latLng;
                return {
                    maneuver: String(nav.maneuver || "").toLowerCase().replace(/_/g, "-"),
                    instruction: nav.instructions || "",
                    distanceMeters: s.distanceMeters || null,
                    startLat: sl ? (typeof sl.lat === "function" ? sl.lat() : sl.lat) : startPos.lat,
                    startLng: sl ? (typeof sl.lng === "function" ? sl.lng() : sl.lng) : startPos.lng,
                    endLat: el ? (typeof el.lat === "function" ? el.lat() : el.lat) : endPos.lat,
                    endLng: el ? (typeof el.lng === "function" ? el.lng() : el.lng) : endPos.lng,
                };
            });
            return {
                path: first.path,
                distanceMeters: leg ? leg.distanceMeters : null,
                duration: leg ? leg.duration : null,
                steps,
            };
        }
    } catch (err) {
        console.warn(`Route API (${travelMode}) fallback:`, err);
    }
    return null;
}

async function showRoute(startPos, endPos, options = {}) {
    const routeInfoDiv = document.getElementById("route-info");
    const drivingInfo = document.getElementById("driving-info");
    const walkingInfo = document.getElementById("walking-info");
    const navHud = document.getElementById("nav-hud");
    const navDest = document.getElementById("nav-hud-dest");
    const navMeta = document.getElementById("nav-hud-meta");
    const navCheckinBtn = document.getElementById("nav-checkin-btn");

    if (options.name) activeRouteName = options.name;
    if (options.spot !== undefined) activeRouteSpot = options.spot;
    if (!options.keepWaypoints && !options.isReroute) {
        routeWaypoints = [];
    }
    dismissAddStopPrompt();
    // Köhnə qırmızı seçmə sancağını gizlət ki, yerinə təmiz boş dairə (və ya A, B, C) görünsün
    if (currentMarker) {
        removeMarker(currentMarker);
    }

    if (routeInfoDiv) routeInfoDiv.style.display = "block";
    if (drivingInfo) drivingInfo.textContent = "🚗 Avtomobil: hesablanır...";
    if (walkingInfo) walkingInfo.textContent = "🚶 Piyada: hesablanır...";

    activeRouteDestination = endPos;
    arrivalRewardClaimed = false;
    navFollowing = true;
    document.body.classList.add("nav-active");

    // Böyük alt-paneli gizlət ki, xəritə Google Maps kimi tam açıq görünsün
    const sidebar = document.getElementById("sidebar");
    if (sidebar) sidebar.style.display = "none";
    document.body.classList.remove("sidebar-open");

    if (navHud) {
        navHud.style.display = "block";
        if (navDest) navDest.textContent = activeRouteName || "Hədəf";
        if (navMeta) navMeta.textContent = "Marşrut hesablanır...";
        if (navCheckinBtn) {
            if (activeRouteSpot && !activeRouteSpot.visited_today) {
                navCheckinBtn.style.display = "inline-flex";
                navCheckinBtn.textContent = `🪙 +${activeRouteSpot.amount}`;
            } else {
                navCheckinBtn.style.display = "none";
            }
        }
        syncTravelModeUI(activeTravelMode);
        updateNavFollowBtnUI();
    }

    // Avtomobil modunda yola uyğun avtomatik 30° yönləndirmə, Piyada modunda isə yalnız tək səfərlik hizalanma
    if (!options.isReroute) {
        navCompassRotate = (activeTravelMode === "DRIVING");
        updateNavCompassBtnUI();
        lastSpokenStepIdx = -1;
    }
    if (map && startPos) {
        const initHeading = activeTravelMode === "DRIVING"
            ? currentRoadHeading
            : (deviceHeading ?? currentRoadHeading);
        applyNavCamera(startPos, 18, initHeading);
    }

    const [drivingRoute, walkingRoute] = await Promise.all([
        computeSingleRoute(startPos, endPos, "DRIVING", routeWaypoints),
        computeSingleRoute(startPos, endPos, "WALKING", routeWaypoints),
    ]);
    lastRouteResults = { driving: drivingRoute, walking: walkingRoute };
    renderRouteStopMarkersAndChips();

    if (drivingInfo) {
        if (drivingRoute && drivingRoute.distanceMeters != null) {
            drivingInfo.textContent = `🚗 Avtomobil: ${(drivingRoute.distanceMeters / 1000).toFixed(2)} km${formatDuration(drivingRoute.duration)}`;
        } else {
            drivingInfo.textContent = "🚗 Avtomobil: marşrut tapılmadı";
        }
    }

    if (walkingInfo) {
        if (walkingRoute && walkingRoute.distanceMeters != null) {
            walkingInfo.textContent = `🚶 Piyada: ${(walkingRoute.distanceMeters / 1000).toFixed(2)} km${formatDuration(walkingRoute.duration)}`;
        } else {
            walkingInfo.textContent = "🚶 Piyada: marşrut tapılmadı";
        }
    }

    const chosen = activeTravelMode === "WALKING" ? (walkingRoute || drivingRoute) : (drivingRoute || walkingRoute);
    if (routePolyline) {
        routePolyline.setMap(null);
    }
    if (chosen && chosen.path) {
        routePolyline = new google.maps.Polyline({
            path: chosen.path,
            geodesic: true,
            strokeColor: activeTravelMode === "WALKING" ? "#10b981" : "#2563eb",
            strokeOpacity: 0.95,
            strokeWeight: 6,
        });
        routePolyline.setMap(map);

        activeRouteSteps = chosen.steps || [];
        currentStepIndex = 0;
        const startRoadInfo = getRouteRoadInfo(startPos);
        if (startRoadInfo && startRoadInfo.roadBearing != null) {
            currentRoadHeading = startRoadInfo.roadBearing;
            if (navFollowing) {
                const targetH = activeTravelMode === "DRIVING"
                    ? currentRoadHeading
                    : (deviceHeading ?? currentRoadHeading);
                applyNavCamera(startPos, 18, targetH);
            }
        }
        requestCompassPermissionIfNeeded();
        updateTurnByTurnUI(startPos);

        if (navMeta && chosen.distanceMeters != null) {
            const distText = chosen.distanceMeters < 1000
                ? `${Math.round(chosen.distanceMeters)} m`
                : `${(chosen.distanceMeters / 1000).toFixed(1)} km`;
            navMeta.textContent = `${distText}${formatDuration(chosen.duration)} · +15 Coin`;
        }
    } else if (navMeta) {
        activeRouteSteps = [];
        currentStepIndex = 0;
        navMeta.textContent = "Marşrut tapılmadı";
    }

    addCancelRouteButton();
}

function cancelRoute() {
    if (routePolyline) {
        routePolyline.setMap(null);
        routePolyline = null;
    }
    activeRouteDestination = null;
    activeRouteSpot = null;
    activeRouteName = "";
    activeRouteSteps = [];
    routeWaypoints = [];
    clearRouteStopMarkers();
    dismissAddStopPrompt();
    const stopsRow = document.getElementById("nav-stops-row");
    if (stopsRow) { stopsRow.style.display = "none"; stopsRow.innerHTML = ""; }
    currentStepIndex = 0;
    navFollowing = false;
    navCompassRotate = false;
    arrivalRewardClaimed = false;
    stopAndroidNavNotification();
    updateNavCompassBtnUI();
    if (map && typeof map.setHeading === "function") map.setHeading(0);
    if (map && typeof map.setTilt === "function") map.setTilt(0);
    document.body.classList.remove("nav-active");
    const navHud = document.getElementById("nav-hud");
    if (navHud) navHud.style.display = "none";
    const turnBanner = document.getElementById("nav-turn-banner");
    if (turnBanner) turnBanner.style.display = "none";
    const routeInfo = document.getElementById("route-info");
    if (routeInfo) routeInfo.style.display = "none";
    removeCancelRouteButton();
}
window.cancelRoute = cancelRoute;

function addCancelRouteButton() {
    if (!document.getElementById("cancel-route-btn")) {
        const btn = document.createElement("button");
        btn.id = "cancel-route-btn";
        btn.type = "button";
        btn.className = "btn btn-danger";
        btn.style.marginTop = "10px";
        btn.textContent = "✕ Yol Tarifini Ləğv Et";
        btn.onclick = cancelRoute;
        document.getElementById("sidebar-content").appendChild(btn);
    }
}

function removeCancelRouteButton() {
    const btn = document.getElementById("cancel-route-btn");
    if (btn) btn.remove();
}

// ================================
// TOURIST SPOTS & COINS
// ================================
function loadCoinsFromBackend() {
    fetch("/locations/get_coins/")
        .then(res => res.json())
        .then(data => {
            coins.forEach(c => { if (c.marker) c.marker.map = null; });
            coins = [];
            data.forEach(c => addCoinMarker(c));
            applyCategoryFilter();
            if (typeof window.cacheXankendiSpots === "function") {
                window.cacheXankendiSpots(coins);
            }
            if (typeof window.GeoQuestAndroid !== "undefined" && window.GeoQuestAndroid.syncSpotsToAndroid) {
                try {
                    const slim = coins.map(c => ({
                        id: c.id,
                        name: c.name,
                        lat: c.lat,
                        lng: c.lng,
                        radius_meters: c.radius_meters || 50,
                        amount: c.amount || 15,
                        visited_today: Boolean(c.visited_today),
                    }));
                    window.GeoQuestAndroid.syncSpotsToAndroid(JSON.stringify(slim));
                } catch (_) {}
            }
        })
        .catch(err => console.error(err));
}

const SPOT_CATEGORY_SVG = {
    historical: `<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><line x1="3" y1="22" x2="21" y2="22"></line><line x1="6" y1="18" x2="6" y2="11"></line><line x1="10" y1="18" x2="10" y2="11"></line><line x1="14" y1="18" x2="14" y2="11"></line><line x1="18" y1="18" x2="18" y2="11"></line><polygon points="12 2 20 7 4 7"></polygon></svg>`,
    restaurant: `<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M18 8h1a4 4 0 0 1 0 8h-1"></path><path d="M2 8h16v9a4 4 0 0 1-4 4H6a4 4 0 0 1-4-4V8z"></path><line x1="6" y1="1" x2="6" y2="4"></line><line x1="10" y1="1" x2="10" y2="4"></line><line x1="14" y1="1" x2="14" y2="4"></line></svg>`,
    landmark: `<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="10"></circle><polygon points="16.24 7.76 14.12 14.12 7.76 16.24 9.88 9.88 16.24 7.76"></polygon></svg>`,
    park: `<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 22v-7"></path><path d="M17 15H7l5-11 5 11z"></path><path d="M19 19H5l3-4h8l3 4z"></path></svg>`,
    coin: `<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="9"></circle><path d="M12 7v10"></path></svg>`,
};

const SPOT_CHECK_SVG = `<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="20 6 9 17 4 12"></polyline></svg>`;
const SPOT_FLAME_SVG = `<svg width="10" height="10" viewBox="0 0 24 24" fill="currentColor" stroke="none" aria-hidden="true"><path d="M12.7 2.3c.3 2.5-.9 4.4-2.4 5.9-1.5 1.5-2.8 3.2-2.8 5.6 0 2.5 2 4.7 4.5 4.7s4.5-2.1 4.5-4.7c0-1.6-.7-3.1-1.7-4.3-.2 1.2-.9 2.1-1.8 2.5.4-2.2-.2-4.6-1.9-6.6.6-1.1 1.1-2.1 1.6-3.1zM12 22c-4.1 0-7.5-3.3-7.5-7.6 0-3.4 1.9-5.8 3.8-7.7 1.4-1.4 2.6-2.8 2.4-4.7 0-.5.5-.8.9-.5 3.6 2.5 5.4 5.6 5.2 8.7.6-.6 1-1.3 1.2-2.1.1-.4.7-.5.9-.1 1.1 1.7 1.6 3.8 1.6 6.4 0 4.3-3.4 7.6-8.5 7.6z"/></svg>`;

function createSpotMarkerElement(spot) {
    const cat = spot.category || "landmark";
    const iconSvg = SPOT_CATEGORY_SVG[cat] || SPOT_CATEGORY_SVG.landmark;
    const shortName = String(spot.name || "").trim();
    const el = document.createElement("div");
    const zoomNow = (typeof map !== "undefined" && map && typeof map.getZoom === "function") ? map.getZoom() : 16;
    const isCompact = zoomNow < 15;
    const streakDays = (cat === "restaurant") ? (Number(spot.restaurant_streak) || 0) : 0;
    const hasStreak = streakDays >= 3;
    el.className = `spot-marker cat-${cat}${spot.collected ? " is-collected" : ""}${isCompact ? " is-compact" : ""}${hasStreak ? " has-streak" : ""}`;
    const streakBadgeHtml = hasStreak
        ? `<span class="spot-streak-badge">${SPOT_FLAME_SVG}<span>${streakDays}</span></span>`
        : "";
    el.innerHTML = (spot.collected
        ? `<span class="spot-m-ico">${SPOT_CHECK_SVG}</span><span class="spot-m-name">${escapeHtml(shortName)}</span>`
        : `<span class="spot-m-ico">${iconSvg}</span><span class="spot-m-amt">+${spot.amount}</span><span class="spot-m-sep">·</span><span class="spot-m-name">${escapeHtml(shortName)}</span>`) + streakBadgeHtml;
    el.title = hasStreak
        ? `${shortName} (+${spot.amount} Coin · Seri: ${streakDays} gün)`
        : `${shortName} (+${spot.amount} Coin)`;
    return el;
}

function addCoinMarker(coinData) {
    const spot = {
        ...coinData,
        marker: null,
    };

    const markerOpts = {
        position: { lat: coinData.lat, lng: coinData.lng },
        map: map,
        title: coinData.name || "Turistik Məkan",
        content: createSpotMarkerElement(spot),
        gmpClickable: true,
    };
    if (google.maps.CollisionBehavior && google.maps.CollisionBehavior.REQUIRED_AND_HIDES_OPTIONAL) {
        markerOpts.collisionBehavior = google.maps.CollisionBehavior.REQUIRED_AND_HIDES_OPTIONAL;
    }
    const marker = new google.maps.marker.AdvancedMarkerElement(markerOpts);

    spot.marker = marker;
    coins.push(spot);

    marker.addListener("gmp-click", (e) => {
        if (e && e.domEvent && typeof e.domEvent.stopPropagation === "function") {
            e.domEvent.stopPropagation();
        }
        suppressNextMapClick = true;
        setTimeout(() => { suppressNextMapClick = false; }, 100);
        if (activeRouteDestination) {
            openAddStopPrompt({ lat: spot.lat, lng: spot.lng }, spot.name);
            return;
        }
        openSpotSidebar(spot);
    });
}

function openSpotSidebar(spot) {
    currentMarker = null;
    const sidebar = document.getElementById("sidebar");
    sidebar.style.display = "block";
    document.body.classList.add("sidebar-open");

    const meta = CATEGORY_META[spot.category] || CATEGORY_META.landmark;
    const photosDiv = document.getElementById("place-photos");
    const badgesDiv = document.getElementById("spot-badges");
    const descEl = document.getElementById("spot-description");
    const checkinBtn = document.getElementById("sidebar-checkin-btn");
    const removeMarkerBtn = document.getElementById("sidebar-remove-marker-btn");
    const adminAddBox = document.getElementById("admin-add-spot-box");
    const adminDeleteBtn = document.getElementById("admin-delete-spot-btn");
    const nameEl = document.getElementById("place-name");
    const addressEl = document.getElementById("place-address");
    const phoneEl = document.getElementById("place-phone");
    const coordsEl = document.getElementById("place-coords");
    const directionsBtn = document.getElementById("sidebar-directions-btn");
    const routeInfoDiv = document.getElementById("route-info");

    routeInfoDiv.style.display = "none";
    photosDiv.innerHTML = spot.photo_url
        ? `<img src="${escapeHtml(spot.photo_url)}" alt="${escapeHtml(spot.name)}" />`
        : "";

    if (badgesDiv) {
        badgesDiv.style.display = "flex";
        const stayBadge = (spot.min_stay_minutes && spot.min_stay_minutes > 0)
            ? `<span class="spot-pill">Min. qalma: ${spot.min_stay_minutes} dəq</span>`
            : "";
        const rStreak = (spot.category === "restaurant") ? (Number(spot.restaurant_streak) || 0) : 0;
        const streakPill = rStreak >= 3
            ? `<span class="spot-pill" style="background:rgba(245,158,11,0.16); color:#fbbf24; border-color:rgba(245,158,11,0.45); display:inline-flex; align-items:center; gap:4px;">${SPOT_FLAME_SVG} Seri: ${rStreak} gün (+15 Coin)</span>`
            : (rStreak > 0
                ? `<span class="spot-pill" style="color:#fbbf24; border-color:rgba(245,158,11,0.28);">Seri: ${rStreak}/3 gün</span>`
                : "");
        const cooldownBadge = (spot.collected && spot.next_reset_label)
            ? `<span class="spot-pill visited">Yenilənmə: ${escapeHtml(spot.next_reset_label)}</span>`
            : (spot.collected
                ? `<span class="spot-pill visited">Ziyarət edildi</span>`
                : `<span class="spot-pill reward">+${spot.amount} Coin Mükafat</span>`);
        badgesDiv.innerHTML = `
            <span class="spot-pill">${escapeHtml(spot.category_label || meta.label)}</span>
            ${cooldownBadge}
            ${streakPill}
            ${stayBadge}
        `;
    }

    nameEl.textContent = spot.name;
    if (descEl) {
        if (spot.description) {
            descEl.style.display = "block";
            descEl.textContent = spot.description;
        } else {
            descEl.style.display = "none";
        }
    }
    addressEl.textContent = spot.address ? spot.address : "";
    phoneEl.textContent = `Yığılma radiusu: ${spot.radius_meters || 45} metr`;
    coordsEl.textContent = `${spot.lat.toFixed(6)}, ${spot.lng.toFixed(6)}`;

    if (removeMarkerBtn) {
        removeMarkerBtn.style.display = "none";
    }
    if (adminAddBox) {
        adminAddBox.style.display = "none";
    }
    const adminStayBox = document.getElementById("admin-edit-stay-box");
    const adminStayInput = document.getElementById("admin-edit-stay-input");
    const adminStaySaveBtn = document.getElementById("admin-save-stay-btn");
    if (adminStayBox) {
        if (typeof isSuperuser !== "undefined" && isSuperuser) {
            adminStayBox.style.display = "flex";
            if (adminStayInput) adminStayInput.value = String(spot.min_stay_minutes || 0);
            if (adminStaySaveBtn) adminStaySaveBtn.onclick = () => adminUpdateSpotStay(spot);
        } else {
            adminStayBox.style.display = "none";
        }
    }
    if (adminDeleteBtn) {
        if (typeof isSuperuser !== "undefined" && isSuperuser) {
            adminDeleteBtn.style.display = "inline-flex";
            adminDeleteBtn.onclick = () => adminDeleteSpot(spot);
        } else {
            adminDeleteBtn.style.display = "none";
        }
    }

    if (checkinBtn) {
        checkinBtn.style.display = "inline-flex";
        if (spot.collected || spot.visited_today) {
            checkinBtn.disabled = true;
            const waitLabel = spot.next_reset_label ? ` (${spot.next_reset_label})` : "";
            const lang = (typeof currentAppLang !== "undefined") ? currentAppLang : "az";
            if (lang === "tr") {
                checkinBtn.textContent = spot.next_reset_label
                    ? `Alındı · Yenilenmesine ${spot.next_reset_label}`
                    : "Alındı · 00:00'da yenilenir";
            } else if (lang === "en") {
                checkinBtn.textContent = spot.next_reset_label
                    ? `Claimed · Resets in ${spot.next_reset_label}`
                    : "Claimed · Resets at 00:00";
            } else {
                checkinBtn.textContent = spot.next_reset_label
                    ? `Alındı · Yenilənməsinə ${spot.next_reset_label}`
                    : `Alındı · 00:00-da yenilənir${waitLabel}`;
            }
            checkinBtn.onclick = null;
        } else {
            checkinBtn.disabled = false;
            const lang = (typeof currentAppLang !== "undefined") ? currentAppLang : "az";
            if (lang === "tr") {
                checkinBtn.textContent = `Ziyaret Et & +${spot.amount} Coin Al`;
            } else if (lang === "en") {
                checkinBtn.textContent = `Visit & Claim +${spot.amount} Coin`;
            } else {
                checkinBtn.textContent = `Ziyarət Et & +${spot.amount} Coin Al`;
            }
            checkinBtn.onclick = () => {
                if (!isUserAuthenticated) {
                    showTopNotification("Coin qazanmaq üçün daxil olun!", "info");
                    window.location.href = "/login/";
                    return;
                }
                const userPos = getMarkerLatLng(userMarker);
                if (!userPos) {
                    showTopNotification("Ziyarəti təsdiqləmək üçün GPS konumunuz aktiv olmalıdır.", "error");
                    return;
                }
                collectCoin(spot, userPos, true);
            };
        }
    }

    const fakeMarker = {
        title: spot.name,
        position: { lat: spot.lat, lng: spot.lng },
    };
    checkIfFavorite(fakeMarker);

    directionsBtn.onclick = () => {
        const userPos = getMarkerLatLng(userMarker);
        if (!userPos) {
            showTopNotification("📍 Sənin mövqeyin hələ tapılmadı!", "error");
            return;
        }
        showRoute(userPos, { lat: spot.lat, lng: spot.lng }, { name: spot.name, spot });
        setURLParams({ lat: spot.lat, lng: spot.lng });
    };
}

function collectCoin(spot, userPos = null, manualAttempt = false) {
    if (typeof isUserAuthenticated !== "undefined" && !isUserAuthenticated) {
        collectingCoins.delete(spot.id);
        return;
    }

    fetch(`/locations/collect-coin/${spot.id}/`, {
        method: "POST",
        headers: {
            "X-CSRFToken": getCookie("csrftoken"),
            "Content-Type": "application/json",
        },
        body: userPos ? JSON.stringify({ lat: userPos.lat, lng: userPos.lng }) : null,
    })
        .then(async response => {
            const data = await response.json().catch(() => null);
            if (!response.ok) {
                collectingCoins.delete(spot.id);
                if (manualAttempt && data && data.message) {
                    showTopNotification(data.message, "error");
                }
                return null;
            }
            return data;
        })
        .then(data => {
            if (!data) return;
            if (data.status === "waiting") {
                collectingCoins.delete(spot.id);
                if (manualAttempt || !spot._stayNotified) {
                    spot._stayNotified = true;
                    if (data.message) showTopNotification(data.message, "info");
                }
                return;
            }
            if (data.status !== "ok") {
                collectingCoins.delete(spot.id);
                return;
            }
            spot.collected = true;
            spot.visited_today = true;
            if (data.cooldown_seconds !== undefined) spot.cooldown_seconds = data.cooldown_seconds;
            if (data.next_reset_label !== undefined) spot.next_reset_label = data.next_reset_label;
            if (data.claims_today !== undefined) spot.claims_today = data.claims_today;
            if (data.daily_cap !== undefined) spot.daily_cap = data.daily_cap;
            if (data.restaurant_streak !== undefined) spot.restaurant_streak = data.restaurant_streak;
            if (spot.marker) {
                spot.marker.content = createSpotMarkerElement(spot);
            }
            if (data.message) showTopNotification(data.message);
            updateWalletUI(data.new_balance, data.total_earned);
            refreshQuestBadge();
            const sidebar = document.getElementById("sidebar");
            if (sidebar && sidebar.style.display === "block" && document.getElementById("place-name")?.textContent === spot.name) {
                openSpotSidebar(spot);
            }
        })
        .catch(() => {
            collectingCoins.delete(spot.id);
        });
}

// ================================
// TOAST NOTIFICATION & UTILS
// ================================
function showTopNotification(message, type = "success") {
    const oldMsg = document.querySelector(".dynamic-django-message");
    if (oldMsg) oldMsg.remove();

    const borderColors = {
        success: "#10b981",
        info: "#3b82f6",
        error: "#ef4444",
    };

    const msgDiv = document.createElement("div");
    msgDiv.className = "dynamic-django-message";
    msgDiv.innerText = message;

    Object.assign(msgDiv.style, {
        position: "fixed",
        top: "74px",
        left: "50%",
        transform: "translateX(-50%)",
        zIndex: "2600",
        width: "90%",
        maxWidth: "420px",
        background: "rgba(15, 23, 42, 0.94)",
        color: "#ffffff",
        padding: "12px 18px",
        borderRadius: "12px",
        borderLeft: `4px solid ${borderColors[type] || borderColors.success}`,
        boxShadow: "0 14px 35px rgba(15, 23, 42, 0.28)",
        textAlign: "center",
        fontWeight: "600",
        fontSize: "14px",
        fontFamily: "Inter, -apple-system, sans-serif",
        transition: "opacity 0.35s ease",
    });

    document.body.appendChild(msgDiv);

    setTimeout(() => {
        msgDiv.style.opacity = "0";
        setTimeout(() => msgDiv.remove(), 350);
    }, 3200);
}

function setURLParams(position) {
    if (!position) return;
    const url = new URL(window.location);
    url.searchParams.set("lat", position.lat);
    url.searchParams.set("lng", position.lng);
    window.history.replaceState({}, "", url);
}

function clearURLParams() {
    const url = new URL(window.location);
    url.searchParams.delete("lat");
    url.searchParams.delete("lng");
    window.history.replaceState({}, "", url);
}

function getCookie(name) {
    let cookieValue = null;
    if (document.cookie && document.cookie !== "") {
        document.cookie.split(";").forEach(cookie => {
            cookie = cookie.trim();
            if (cookie.startsWith(name + "=")) {
                cookieValue = decodeURIComponent(cookie.substring(name.length + 1));
            }
        });
    }
    return cookieValue;
}

function smoothMoveMarker(marker, targetPos, opts = {}) {
    if (userMarkerRafId) {
        cancelAnimationFrame(userMarkerRafId);
        userMarkerRafId = null;
    }

    const startPos = getMarkerLatLng(marker);
    if (!startPos) {
        if (typeof marker.setPosition === "function") {
            marker.setPosition(targetPos);
        } else {
            marker.position = targetPos;
        }
        if (userAccuracyCircle) userAccuracyCircle.setCenter(targetPos);
        if (opts.trimRoute) trimPassedRoutePolyline(targetPos);
        if (opts.followCamera) applyNavCamera(targetPos, null, opts.targetHeading);
        return;
    }

    const startTime = performance.now();
    const duration = opts.duration || 900;
    const useLinear = Boolean(opts.linear);
    const startHeading = (typeof map !== "undefined" && map && typeof map.getHeading === "function")
        ? (map.getHeading() || 0)
        : (opts.targetHeading || 0);
    let headingDiff = 0;
    if (opts.targetHeading != null) {
        headingDiff = ((opts.targetHeading - startHeading + 540) % 360) - 180;
    }

    function animate(currentTime) {
        const progress = Math.min((currentTime - startTime) / duration, 1);
        const factor = useLinear ? progress : (1 - Math.pow(1 - progress, 3));

        const currentLat = startPos.lat + (targetPos.lat - startPos.lat) * factor;
        const currentLng = startPos.lng + (targetPos.lng - startPos.lng) * factor;
        const curPos = { lat: currentLat, lng: currentLng };

        if (typeof marker.setPosition === "function") {
            marker.setPosition(new google.maps.LatLng(currentLat, currentLng));
        } else {
            marker.position = curPos;
        }
        if (userAccuracyCircle) {
            userAccuracyCircle.setCenter(curPos);
        }
        if (opts.trimRoute) {
            trimPassedRoutePolyline(curPos);
        }
        if (opts.followCamera && navFollowing && activeRouteDestination) {
            const frameHeading = opts.targetHeading != null
                ? normalizeHeading(startHeading + headingDiff * factor)
                : null;
            applyNavCamera(curPos, null, frameHeading);
        }

        if (progress < 1) {
            userMarkerRafId = requestAnimationFrame(animate);
        } else {
            userMarkerRafId = null;
        }
    }

    userMarkerRafId = requestAnimationFrame(animate);
}

// ================================
// DAILY & WEEKLY QUESTS
// ================================
function updateQuestBadgeUI(count) {
    ["quests-badge-dot", "mobile-quests-badge-dot"].forEach(id => {
        const dot = document.getElementById(id);
        if (!dot) return;
        if (count > 0) {
            dot.textContent = count;
            dot.style.display = "inline-flex";
        } else {
            dot.style.display = "none";
        }
    });
}

function refreshQuestBadge() {
    if (typeof isUserAuthenticated === "undefined" || !isUserAuthenticated) return;
    fetch("/locations/quests/")
        .then(res => (res.ok ? res.json() : null))
        .then(data => {
            if (!data) return;
            cachedQuestsData = data;
            if (typeof window.cacheOfflineQuests === "function") window.cacheOfflineQuests(data);
            updateQuestBadgeUI(data.claimable_count || 0);
        })
        .catch(() => {});
}

window.openQuests = function () {
    toggleModal("questsModal", "questsOverlay");
    const listEl = document.getElementById("quests-list");
    if (listEl) {
        listEl.innerHTML = `<p style="text-align:center; color:#64748b; font-size:13px;">Yüklənir...</p>`;
    }
    fetch("/locations/quests/")
        .then(res => res.json())
        .then(data => {
            cachedQuestsData = data;
            if (typeof window.cacheOfflineQuests === "function") window.cacheOfflineQuests(data);
            updateQuestBadgeUI(data.claimable_count || 0);
            renderQuests();
        })
        .catch(() => {
            const cached = typeof window.getCachedOfflineQuests === "function" ? window.getCachedOfflineQuests() : null;
            if (cached) {
                cachedQuestsData = cached;
                renderQuests();
            } else if (listEl) {
                listEl.innerHTML = `<p style="text-align:center; color:#dc2626; font-size:13px;">Tapşırıqlar yüklənmədi.</p>`;
            }
        });
};

window.switchQuestTab = function (period) {
    activeQuestTab = period;
    document.getElementById("tab-daily-btn")?.classList.toggle("active", period === "daily");
    document.getElementById("tab-weekly-btn")?.classList.toggle("active", period === "weekly");
    renderQuests();
};

function renderQuests() {
    const listEl = document.getElementById("quests-list");
    if (!listEl) return;

    const items = cachedQuestsData[activeQuestTab] || [];
    if (items.length === 0) {
        listEl.innerHTML = `<p style="text-align:center; color:#64748b; font-size:13px;">Bu bölmədə aktiv tapşırıq yoxdur.</p>`;
        return;
    }

    listEl.innerHTML = items.map(q => {
        const pct = Math.min(100, Math.round((q.progress / q.target_count) * 100));
        const ready = q.completed && !q.claimed;
        const cardClass = ready ? "is-ready" : (q.claimed ? "is-claimed" : "");

        let actionHtml = "";
        if (ready) {
            actionHtml = `<button type="button" class="btn-claim-quest" onclick="claimQuest(${q.id})">🎁 Ödülü Al (+${q.reward_coins} 🪙)</button>`;
        } else if (q.claimed) {
            actionHtml = `<span class="quest-claimed-pill">✅ Mükafat Alındı</span>`;
        }

        return `
            <div class="quest-card ${cardClass}">
                <div class="quest-top">
                    <div class="quest-title">${escapeHtml(q.icon)} ${escapeHtml(q.title)}</div>
                    <span class="spot-pill reward">🪙 +${q.reward_coins}</span>
                </div>
                <div class="quest-desc">${escapeHtml(q.description)}</div>
                <div class="quest-progress-row">
                    <div class="quest-bar-track">
                        <div class="quest-bar-fill" style="width:${pct}%;"></div>
                    </div>
                    <div class="quest-count-text">${q.progress} / ${q.target_count}</div>
                </div>
                ${actionHtml}
            </div>
        `;
    }).join("");
}

window.claimQuest = function (questId) {
    fetch(`/locations/quests/${questId}/claim/`, {
        method: "POST",
        headers: { "X-CSRFToken": getCookie("csrftoken") },
    })
        .then(res => res.json())
        .then(data => {
            if (data.status === "ok") {
                showTopNotification(data.message);
                updateWalletUI(data.new_balance, data.total_earned);
                openQuests();
            } else if (data.message) {
                showTopNotification(data.message, "error");
            }
        })
        .catch(() => showTopNotification("Xəta baş verdi!", "error"));
};

// ================================
// ADMIN IN-APP MODERATION & MAP EDITOR
// ================================
function adminSaveSpotFromMarker(marker) {
    const pos = getMarkerLatLng(marker);
    if (!pos) return;

    const name = (document.getElementById("admin-spot-name")?.value || "").trim() || marker.title || "Yeni Məkan";
    const category = document.getElementById("admin-spot-category")?.value || "historical";
    const amount = parseInt(document.getElementById("admin-spot-amount")?.value || "20", 10);
    const radius_meters = parseInt(document.getElementById("admin-spot-radius")?.value || "50", 10);
    const min_stay_minutes = parseInt(document.getElementById("admin-spot-min-stay")?.value || (category === "restaurant" ? "5" : "0"), 10);
    const description = (document.getElementById("admin-spot-desc")?.value || "").trim();
    const address = (document.getElementById("place-address")?.textContent || "").trim();

    fetch("/locations/admin-api/add-spot/", {
        method: "POST",
        headers: {
            "X-CSRFToken": getCookie("csrftoken"),
            "Content-Type": "application/json",
        },
        body: JSON.stringify({
            name,
            category,
            amount,
            radius_meters,
            min_stay_minutes,
            description,
            address,
            lat: pos.lat,
            lng: pos.lng,
        }),
    })
        .then(res => res.json())
        .then(data => {
            if (data.status === "ok" && data.spot) {
                showTopNotification(data.message);
                removeMarker(marker);
                addCoinMarker(data.spot);
                applyCategoryFilter();
                openSpotSidebar(coins[coins.length - 1]);
            } else {
                showTopNotification(data.message || "Xəta baş verdi!", "error");
            }
        })
        .catch(() => showTopNotification("Xəta baş verdi!", "error"));
}

function adminDeleteSpot(spot) {
    if (!confirm(`'${spot.name}' məkanını xəritədən silmək istəyirsiniz?`)) return;

    fetch(`/locations/admin-api/delete-spot/${spot.id}/`, {
        method: "POST",
        headers: { "X-CSRFToken": getCookie("csrftoken") },
    })
        .then(res => res.json())
        .then(data => {
            if (data.status === "ok") {
                showTopNotification(data.message, "info");
                if (spot.marker) spot.marker.map = null;
                coins = coins.filter(c => c.id !== spot.id);
                hideSidebar();
            } else {
                showTopNotification(data.message || "Silinmədi!", "error");
            }
        })
        .catch(() => showTopNotification("Xəta baş verdi!", "error"));
}

function toggleAdminAllUsers(btn) {
    showingAdminAllUsers = !showingAdminAllUsers;
    btn.classList.toggle("active", showingAdminAllUsers);

    if (!showingAdminAllUsers) {
        clearPlayerMarkers();
        showTopNotification("🛡️ Admin görünüşü bağlandı.", "info");
        return;
    }

    showingNearbyPlayers = false;
    document.getElementById("nearby-players-btn")?.classList.remove("active");
    if (nearbyRefreshTimer) {
        clearInterval(nearbyRefreshTimer);
        nearbyRefreshTimer = null;
    }

    fetch("/locations/admin-api/all-locations/")
        .then(res => res.json())
        .then(data => {
            clearPlayerMarkers();
            const players = data.players || [];
            if (players.length === 0) {
                showTopNotification("Xəritədə göstəriləcək şübhəli (Anti-Hile) və ya izləmədə olan istifadəçi yoxdur.", "info");
                return;
            }
            let suspectCount = 0;
            let watchCount = 0;
            players.forEach(p => {
                if (p.is_suspect) suspectCount++;
                if (p.admin_watch_on_map) watchCount++;

                const wrapper = document.createElement("div");
                wrapper.className = "map-player-marker";
                wrapper.style.cursor = "pointer";

                const avatarWrap = document.createElement("div");
                avatarWrap.className = "map-user-marker";
                const img = document.createElement("img");
                img.className = "map-user-avatar";
                img.style.borderColor = (!p.is_active || p.is_suspect) ? "#ef4444" : "#d4a259";
                img.src = p.avatar_url || defaultAvatarUrl;
                img.alt = p.display_name || p.username;
                avatarWrap.appendChild(img);

                const tag = document.createElement("span");
                tag.className = "map-player-tag";
                const prefix = !p.is_active ? "[Ban] " : (p.is_suspect ? "[Şübhəli] " : "");
                tag.textContent = `${prefix}${p.display_name || p.username}`;

                wrapper.appendChild(avatarWrap);
                wrapper.appendChild(tag);

                const pm = new google.maps.marker.AdvancedMarkerElement({
                    position: { lat: p.lat, lng: p.lng },
                    map: map,
                    title: p.display_name || p.username,
                    content: wrapper,
                    gmpClickable: true,
                });
                pm.addListener("gmp-click", (e) => {
                    if (e && e.domEvent && typeof e.domEvent.stopPropagation === "function") {
                        e.domEvent.stopPropagation();
                    }
                    suppressNextMapClick = true;
                    setTimeout(() => { suppressNextMapClick = false; }, 100);
                    if (p.profile_url) window.location.href = p.profile_url;
                });
                playerMarkers.push(pm);
            });
            showTopNotification(`Admin Radar: ${players.length} istifadəçi (${suspectCount} şübhəli, ${watchCount} izləmədə).`);
        })
        .catch(() => showTopNotification("İstifadəçilər yüklənmədi.", "error"));
}

// ================================
// STEAM-STYLE MARKET & PURCHASE HISTORY
// ================================
const THEME_SWATCHES = {
    midnight: "linear-gradient(135deg, #0f172a, #4f46e5)",
    emerald: "linear-gradient(135deg, #065f46, #10b981)",
    royal: "linear-gradient(135deg, #78350f, #f59e0b)",
    rose: "linear-gradient(135deg, #881337, #f43f5e)",
};

window.openShop = function (tabName = null) {
    if (tabName) activeShopTab = tabName;
    toggleModal("shopModal", "shopOverlay");
    const contentEl = document.getElementById("shop-content");
    if (contentEl) {
        contentEl.innerHTML = `<p style="text-align:center; color:#64748b; font-size:13px;">Mağaza yüklənir...</p>`;
    }
    fetch("/locations/shop/")
        .then(res => res.json())
        .then(data => {
            cachedShopData = data;
            updateWalletUI(data.coins);
            switchShopTab(activeShopTab);
        })
        .catch(() => {
            if (contentEl) {
                contentEl.innerHTML = `<p style="text-align:center; color:#dc2626; font-size:13px;">Mağaza yüklənmədi.</p>`;
            }
        });
};

window.switchShopTab = function (tabName) {
    activeShopTab = tabName;
    document.querySelectorAll(".shop-tab-btn").forEach(btn => {
        btn.classList.toggle("active", btn.dataset.shopTab === tabName);
    });
    renderShopContent();
};

function renderShopContent() {
    const contentEl = document.getElementById("shop-content");
    if (!contentEl || !cachedShopData) return;

    if (activeShopTab === "purchases") {
        const purchases = cachedShopData.purchases || [];
        if (purchases.length === 0) {
            contentEl.innerHTML = `<p style="text-align:center; color:#64748b; font-size:13px; padding:24px 0;">Hələ heç bir alış-veriş etməmisiniz.</p>`;
            return;
        }
        contentEl.innerHTML = `
            <div class="purchase-history-list">
                ${purchases.map(p => `
                    <div class="purchase-row">
                        <div>
                            <div style="font-weight:700;">${escapeHtml(p.item_name)}</div>
                            <div style="font-size:11.5px; color:#64748b;">${escapeHtml(p.item_type)} · ${escapeHtml(p.purchased_at)}</div>
                        </div>
                        <span class="spot-pill reward">-🪙 ${p.price}</span>
                    </div>
                `).join("")}
            </div>
        `;
        return;
    }

    if (activeShopTab === "frames") {
        const frames = cachedShopData.frames || [];
        if (frames.length === 0) {
            contentEl.innerHTML = `<p style="text-align:center; color:#64748b; font-size:13px; padding:24px 0;">Admin paneldən çərçivə əlavə edildikdə burada görünəcək.</p>`;
            return;
        }
        contentEl.innerHTML = `
            <div class="shop-grid">
                ${frames.map(f => {
                    let btnHtml = "";
                    if (f.active) {
                        btnHtml = `<button type="button" class="shop-action-btn unequip" onclick="equipShopItem('frame', null)">✅ Aktiv (Çıxar)</button>`;
                    } else if (f.owned) {
                        btnHtml = `<button type="button" class="shop-action-btn equip" onclick="equipShopItem('frame', ${f.id})">✨ Tətbiq Et</button>`;
                    } else {
                        btnHtml = `
                            <form action="/locations/buy-frame/${f.id}/" method="POST" style="margin:0;">
                                <input type="hidden" name="csrfmiddlewaretoken" value="${escapeHtml(getCookie('csrftoken') || '')}">
                                <button type="submit" class="shop-action-btn buy">🪙 Satın Al</button>
                            </form>
                        `;
                    }
                    return `
                        <div class="shop-item-card ${f.active ? "is-active-item" : ""}">
                            <div class="shop-swatch" style="background:#e2e8f0;">
                                ${f.image_url ? `<img src="${escapeHtml(f.image_url)}" alt="${escapeHtml(f.name)}" style="width:54px; height:54px; border-radius:50%; object-fit:cover;">` : "🖼️"}
                            </div>
                            <div class="shop-item-title">${escapeHtml(f.name)}</div>
                            <div class="shop-item-footer">
                                <span class="shop-frame-price">🪙 ${f.price}</span>
                                ${btnHtml}
                            </div>
                        </div>
                    `;
                }).join("")}
            </div>
        `;
        return;
    }

    const items = cachedShopData[activeShopTab] || [];
    if (items.length === 0) {
        contentEl.innerHTML = `<p style="text-align:center; color:#64748b; font-size:13px;">Bu bölmədə məhsul yoxdur.</p>`;
        return;
    }

    contentEl.innerHTML = `
        <div class="shop-grid">
            ${items.map(it => {
                let swatchBg = it.css_value || "linear-gradient(135deg, #2563eb, #10b981)";
                if (it.item_type === "theme") {
                    swatchBg = THEME_SWATCHES[it.css_value] || swatchBg;
                } else if (it.item_type === "badge") {
                    swatchBg = `linear-gradient(135deg, ${it.css_value || '#2563eb'}, #0f172a)`;
                }

                let btnHtml = "";
                if (it.active) {
                    btnHtml = `<button type="button" class="shop-action-btn unequip" onclick="equipShopItem('${it.item_type}', null)">✅ Aktiv (Çıxar)</button>`;
                } else if (it.owned) {
                    btnHtml = `<button type="button" class="shop-action-btn equip" onclick="equipShopItem('${it.item_type}', ${it.id})">✨ Tətbiq Et</button>`;
                } else {
                    btnHtml = `<button type="button" class="shop-action-btn buy" onclick="buyShopItem(${it.id})">🪙 Satın Al</button>`;
                }

                return `
                    <div class="shop-item-card ${it.active ? "is-active-item" : ""}">
                        <div class="shop-swatch" style="background:${escapeHtml(swatchBg)};">${escapeHtml(it.preview_icon)}</div>
                        <div class="shop-item-title">${escapeHtml(it.name)}</div>
                        <div class="shop-item-desc">${escapeHtml(it.description)}</div>
                        <div class="shop-item-footer">
                            <span class="shop-frame-price">🪙 ${it.price}</span>
                            ${btnHtml}
                        </div>
                    </div>
                `;
            }).join("")}
        </div>
    `;
}

window.buyShopItem = function (itemId) {
    fetch(`/locations/shop/buy/${itemId}/`, {
        method: "POST",
        headers: { "X-CSRFToken": getCookie("csrftoken") },
    })
        .then(res => res.json())
        .then(data => {
            if (data.status === "ok") {
                showTopNotification(data.message);
                updateWalletUI(data.new_balance, data.total_earned);
                openShop(activeShopTab);
            } else if (data.message) {
                showTopNotification(data.message, "error");
            }
        })
        .catch(() => showTopNotification("Xəta baş verdi!", "error"));
};

// ================================
// ADMIN IN-APP MODERATION & MAP EDITOR
// ================================
function adminSaveSpotFromMarker(marker) {
    const pos = getMarkerLatLng(marker);
    if (!pos) return;

    const name = (document.getElementById("admin-spot-name")?.value || "").trim() || marker.title || "Yeni Məkan";
    const category = document.getElementById("admin-spot-category")?.value || "historical";
    const amount = parseInt(document.getElementById("admin-spot-amount")?.value || "20", 10);
    const radius_meters = parseInt(document.getElementById("admin-spot-radius")?.value || "50", 10);
    const min_stay_minutes = parseInt(document.getElementById("admin-spot-min-stay")?.value || (category === "restaurant" ? "5" : "0"), 10);
    const description = (document.getElementById("admin-spot-desc")?.value || "").trim();
    const address = (document.getElementById("place-address")?.textContent || "").trim();

    fetch("/locations/admin-api/add-spot/", {
        method: "POST",
        headers: {
            "X-CSRFToken": getCookie("csrftoken"),
            "Content-Type": "application/json",
        },
        body: JSON.stringify({
            name,
            category,
            amount,
            radius_meters,
            min_stay_minutes,
            description,
            address,
            lat: pos.lat,
            lng: pos.lng,
        }),
    })
        .then(res => res.json())
        .then(data => {
            if (data.status === "ok" && data.spot) {
                showTopNotification(data.message);
                removeMarker(marker);
                addCoinMarker(data.spot);
                applyCategoryFilter();
                openSpotSidebar(coins[coins.length - 1]);
            } else {
                showTopNotification(data.message || "Xəta baş verdi!", "error");
            }
        })
        .catch(() => showTopNotification("Xəta baş verdi!", "error"));
}

function adminDeleteSpot(spot) {
    if (!confirm(`'${spot.name}' məkanını xəritədən silmək istəyirsiniz?`)) return;

    fetch(`/locations/admin-api/delete-spot/${spot.id}/`, {
        method: "POST",
        headers: { "X-CSRFToken": getCookie("csrftoken") },
    })
        .then(res => res.json())
        .then(data => {
            if (data.status === "ok") {
                showTopNotification(data.message, "info");
                if (spot.marker) spot.marker.map = null;
                coins = coins.filter(c => c.id !== spot.id);
                hideSidebar();
            } else {
                showTopNotification(data.message || "Silinmədi!", "error");
            }
        })
        .catch(() => showTopNotification("Xəta baş verdi!", "error"));
}

function toggleAdminAllUsers(btn) {
    showingAdminAllUsers = !showingAdminAllUsers;
    btn.classList.toggle("active", showingAdminAllUsers);

    if (!showingAdminAllUsers) {
        clearPlayerMarkers();
        showTopNotification("🛡️ Admin görünüşü bağlandı.", "info");
        return;
    }

    showingNearbyPlayers = false;
    document.getElementById("nearby-players-btn")?.classList.remove("active");
    if (nearbyRefreshTimer) {
        clearInterval(nearbyRefreshTimer);
        nearbyRefreshTimer = null;
    }

    fetch("/locations/admin-api/all-locations/")
        .then(res => res.json())
        .then(data => {
            clearPlayerMarkers();
            const players = data.players || [];
            if (players.length === 0) {
                showTopNotification("Xəritədə göstəriləcək şübhəli (Anti-Hile) və ya izləmədə olan istifadəçi yoxdur.", "info");
                return;
            }
            let suspectCount = 0;
            let watchCount = 0;
            players.forEach(p => {
                if (p.is_suspect) suspectCount++;
                if (p.admin_watch_on_map) watchCount++;

                const wrapper = document.createElement("div");
                wrapper.className = "map-player-marker";
                wrapper.style.cursor = "pointer";

                const avatarWrap = document.createElement("div");
                avatarWrap.className = "map-user-marker";
                const img = document.createElement("img");
                img.className = "map-user-avatar";
                img.style.borderColor = (!p.is_active || p.is_suspect) ? "#ef4444" : "#d4a259";
                img.src = p.avatar_url || defaultAvatarUrl;
                img.alt = p.display_name || p.username;
                avatarWrap.appendChild(img);

                const tag = document.createElement("span");
                tag.className = "map-player-tag";
                const prefix = !p.is_active ? "[Ban] " : (p.is_suspect ? "[Şübhəli] " : "");
                tag.textContent = `${prefix}${p.display_name || p.username}`;

                wrapper.appendChild(avatarWrap);
                wrapper.appendChild(tag);

                const pm = new google.maps.marker.AdvancedMarkerElement({
                    position: { lat: p.lat, lng: p.lng },
                    map: map,
                    title: p.display_name || p.username,
                    content: wrapper,
                    gmpClickable: true,
                });
                pm.addListener("gmp-click", (e) => {
                    if (e && e.domEvent && typeof e.domEvent.stopPropagation === "function") {
                        e.domEvent.stopPropagation();
                    }
                    suppressNextMapClick = true;
                    setTimeout(() => { suppressNextMapClick = false; }, 100);
                    if (p.profile_url) window.location.href = p.profile_url;
                });
                playerMarkers.push(pm);
            });
            showTopNotification(`Admin Radar: ${players.length} istifadəçi (${suspectCount} şübhəli, ${watchCount} izləmədə).`);
        })
        .catch(() => showTopNotification("İstifadəçilər yüklənmədi.", "error"));
}

window.equipShopItem = function (itemType, itemId) {
    fetch("/locations/shop/equip/", {
        method: "POST",
        headers: {
            "X-CSRFToken": getCookie("csrftoken"),
            "Content-Type": "application/json",
        },
        body: JSON.stringify({ item_type: itemType, item_id: itemId }),
    })
        .then(res => res.json())
        .then(data => {
            if (data.status === "ok") {
                showTopNotification(data.message);
                if (itemType === "theme") {
                    document.body.setAttribute("data-theme", data.value || "default");
                } else if (itemType === "background") {
                    const banner = document.getElementById("profile-hero-banner");
                    if (banner) {
                        banner.style.background = data.value || "linear-gradient(135deg, #1e293b 0%, #334155 100%)";
                    }
                } else if (itemType === "badge") {
                    const badgeEl = document.getElementById("profile-hero-badge");
                    if (badgeEl) {
                        if (data.value) {
                            badgeEl.textContent = data.value;
                            badgeEl.style.display = "inline-block";
                        } else {
                            badgeEl.style.display = "none";
                        }
                    }
                }
                openShop(activeShopTab);
            } else if (data.message) {
                showTopNotification(data.message, "error");
            }
        })
        .catch(() => showTopNotification("Xəta baş verdi!", "error"));
};

// ================================
// ADMIN IN-APP MODERATION & MAP EDITOR
// ================================
function adminSaveSpotFromMarker(marker) {
    const pos = getMarkerLatLng(marker);
    if (!pos) return;

    const name = (document.getElementById("admin-spot-name")?.value || "").trim() || marker.title || "Yeni Məkan";
    const category = document.getElementById("admin-spot-category")?.value || "historical";
    const amount = parseInt(document.getElementById("admin-spot-amount")?.value || "20", 10);
    const radius_meters = parseInt(document.getElementById("admin-spot-radius")?.value || "50", 10);
    const min_stay_minutes = parseInt(document.getElementById("admin-spot-min-stay")?.value || (category === "restaurant" ? "5" : "0"), 10);
    const description = (document.getElementById("admin-spot-desc")?.value || "").trim();
    const address = (document.getElementById("place-address")?.textContent || "").trim();

    fetch("/locations/admin-api/add-spot/", {
        method: "POST",
        headers: {
            "X-CSRFToken": getCookie("csrftoken"),
            "Content-Type": "application/json",
        },
        body: JSON.stringify({
            name,
            category,
            amount,
            radius_meters,
            min_stay_minutes,
            description,
            address,
            lat: pos.lat,
            lng: pos.lng,
        }),
    })
        .then(res => res.json())
        .then(data => {
            if (data.status === "ok" && data.spot) {
                showTopNotification(data.message);
                removeMarker(marker);
                addCoinMarker(data.spot);
                applyCategoryFilter();
                openSpotSidebar(coins[coins.length - 1]);
            } else {
                showTopNotification(data.message || "Xəta baş verdi!", "error");
            }
        })
        .catch(() => showTopNotification("Xəta baş verdi!", "error"));
}

function adminDeleteSpot(spot) {
    if (!confirm(`'${spot.name}' məkanını xəritədən silmək istəyirsiniz?`)) return;

    fetch(`/locations/admin-api/delete-spot/${spot.id}/`, {
        method: "POST",
        headers: { "X-CSRFToken": getCookie("csrftoken") },
    })
        .then(res => res.json())
        .then(data => {
            if (data.status === "ok") {
                showTopNotification(data.message, "info");
                if (spot.marker) spot.marker.map = null;
                coins = coins.filter(c => c.id !== spot.id);
                hideSidebar();
            } else {
                showTopNotification(data.message || "Silinmədi!", "error");
            }
        })
        .catch(() => showTopNotification("Xəta baş verdi!", "error"));
}

function toggleAdminAllUsers(btn) {
    showingAdminAllUsers = !showingAdminAllUsers;
    btn.classList.toggle("active", showingAdminAllUsers);

    if (!showingAdminAllUsers) {
        clearPlayerMarkers();
        showTopNotification("🛡️ Admin görünüşü bağlandı.", "info");
        return;
    }

    showingNearbyPlayers = false;
    document.getElementById("nearby-players-btn")?.classList.remove("active");
    if (nearbyRefreshTimer) {
        clearInterval(nearbyRefreshTimer);
        nearbyRefreshTimer = null;
    }

    fetch("/locations/admin-api/all-locations/")
        .then(res => res.json())
        .then(data => {
            clearPlayerMarkers();
            const players = data.players || [];
            if (players.length === 0) {
                showTopNotification("Xəritədə göstəriləcək şübhəli (Anti-Hile) və ya izləmədə olan istifadəçi yoxdur.", "info");
                return;
            }
            let suspectCount = 0;
            let watchCount = 0;
            players.forEach(p => {
                if (p.is_suspect) suspectCount++;
                if (p.admin_watch_on_map) watchCount++;

                const wrapper = document.createElement("div");
                wrapper.className = "map-player-marker";
                wrapper.style.cursor = "pointer";

                const avatarWrap = document.createElement("div");
                avatarWrap.className = "map-user-marker";
                const img = document.createElement("img");
                img.className = "map-user-avatar";
                img.style.borderColor = (!p.is_active || p.is_suspect) ? "#ef4444" : "#d4a259";
                img.src = p.avatar_url || defaultAvatarUrl;
                img.alt = p.display_name || p.username;
                avatarWrap.appendChild(img);

                const tag = document.createElement("span");
                tag.className = "map-player-tag";
                const prefix = !p.is_active ? "[Ban] " : (p.is_suspect ? "[Şübhəli] " : "");
                tag.textContent = `${prefix}${p.display_name || p.username}`;

                wrapper.appendChild(avatarWrap);
                wrapper.appendChild(tag);

                const pm = new google.maps.marker.AdvancedMarkerElement({
                    position: { lat: p.lat, lng: p.lng },
                    map: map,
                    title: p.display_name || p.username,
                    content: wrapper,
                    gmpClickable: true,
                });
                pm.addListener("gmp-click", (e) => {
                    if (e && e.domEvent && typeof e.domEvent.stopPropagation === "function") {
                        e.domEvent.stopPropagation();
                    }
                    suppressNextMapClick = true;
                    setTimeout(() => { suppressNextMapClick = false; }, 100);
                    if (p.profile_url) window.location.href = p.profile_url;
                });
                playerMarkers.push(pm);
            });
            showTopNotification(`Admin Radar: ${players.length} istifadəçi (${suspectCount} şübhəli, ${watchCount} izləmədə).`);
        })
        .catch(() => showTopNotification("İstifadəçilər yüklənmədi.", "error"));
}


// ================================
// ADMIN BÖLGƏSƏL & AVTOMATİK BİLDİRİŞ MƏRKƏZİ
// ================================
let cachedAdminNotifData = { regions: [], spots: [], broadcasts: [], auto_rules: [] };

window.openAdminNotifications = function () {
    if (typeof isSuperuser === "undefined" || !isSuperuser) return;
    toggleModal("adminNotifModal", "adminNotifOverlay");
    loadAdminNotificationsData();
};

window.switchAdminNotifTab = function (tab) {
    const bPane = document.getElementById("admin-notif-broadcast-pane");
    const rPane = document.getElementById("admin-notif-autorules-pane");
    const gPane = document.getElementById("admin-notif-gift-pane");
    const repPane = document.getElementById("admin-notif-reports-pane");
    const acPane = document.getElementById("admin-notif-anticheat-pane");
    const bBtn = document.getElementById("admin-tab-broadcast");
    const rBtn = document.getElementById("admin-tab-autorules");
    const gBtn = document.getElementById("admin-tab-gift");
    const repBtn = document.getElementById("admin-tab-reports");
    const acBtn = document.getElementById("admin-tab-anticheat");
    if (!bPane || !rPane) return;

    bPane.style.display = tab === "broadcast" ? "block" : "none";
    rPane.style.display = tab === "autorules" ? "block" : "none";
    if (gPane) gPane.style.display = tab === "gift" ? "block" : "none";
    if (repPane) repPane.style.display = tab === "reports" ? "block" : "none";
    if (acPane) acPane.style.display = tab === "anticheat" ? "block" : "none";
    if (bBtn) bBtn.classList.toggle("active", tab === "broadcast");
    if (rBtn) rBtn.classList.toggle("active", tab === "autorules");
    if (gBtn) gBtn.classList.toggle("active", tab === "gift");
    if (repBtn) repBtn.classList.toggle("active", tab === "reports");
    if (acBtn) acBtn.classList.toggle("active", tab === "anticheat");

    if (tab === "reports") {
        loadAdminReportsList();
    } else if (tab === "anticheat") {
        loadAdminCheatAlerts();
    }
};

function loadAdminCheatAlerts() {
    const el = document.getElementById("admin-anticheat-list");
    if (!el) return;
    el.innerHTML = `<p style="text-align:center; color:var(--text-muted); font-size:12.5px;">Yüklənir...</p>`;
    fetch("/locations/admin-api/cheat-alerts/")
        .then(r => r.json())
        .then(data => {
            if (data.status !== "ok") return;
            const list = data.alerts || [];
            if (!list.length) {
                el.innerHTML = `<p style="text-align:center; color:var(--text-muted); font-size:12.5px;">Hələ şübhəli fəaliyyət qeydə alınmayıb.</p>`;
                return;
            }
            el.innerHTML = list.map(a => {
                const userLink = a.profile_url
                    ? `<a href="${a.profile_url}" style="color:var(--primary); text-decoration:none; font-weight:600;">${escapeHtml(a.display_name)} (@${escapeHtml(a.username)})</a>`
                    : `@${escapeHtml(a.username)}`;
                return `
                    <div class="admin-notif-item">
                        <div class="admin-notif-item-top">
                            <div class="admin-notif-item-title">${escapeHtml(a.reason_label)}</div>
                            <div style="display:flex; gap:4px;">
                                <button type="button" class="admin-mini-btn ${a.user_is_active ? "danger" : ""}" onclick="adminToggleBanFromCheat(${a.user_id})">${a.user_is_active ? "Blokla" : "Bloku qaldır"}</button>
                                <button type="button" class="admin-mini-btn" onclick="adminCheatAlertAction(${a.id}, 'delete')">Sil</button>
                            </div>
                        </div>
                        <div class="admin-notif-item-body">${escapeHtml(a.details)}</div>
                        <div class="admin-notif-item-meta">
                            <span>${userLink}</span>
                            <span class="admin-notif-pill ${a.user_is_active ? "" : "paused"}">${a.user_is_active ? "Aktiv" : "Bloklanıb"} · ${escapeHtml(a.created_at)}</span>
                        </div>
                    </div>
                `;
            }).join("");
        })
        .catch(() => {
            el.innerHTML = `<p style="text-align:center; color:#f87171; font-size:12.5px;">Yüklənmədi.</p>`;
        });
}

window.adminToggleBanFromCheat = function (userId) {
    fetch(`/locations/admin-api/toggle-ban/${userId}/`, {
        method: "POST",
        headers: { "X-CSRFToken": getCookie("csrftoken") },
    })
        .then(r => r.json())
        .then(data => {
            if (data.message) showTopNotification(data.message, "info");
            loadAdminCheatAlerts();
        });
};

window.adminCheatAlertAction = function (alertId, action) {
    fetch(`/locations/admin-api/cheat-alerts/${alertId}/action/`, {
        method: "POST",
        headers: {
            "X-CSRFToken": getCookie("csrftoken"),
            "Content-Type": "application/json",
        },
        body: JSON.stringify({ action }),
    })
        .then(r => r.json())
        .then(data => {
            if (data.message) showTopNotification(data.message, "info");
            loadAdminCheatAlerts();
        });
};

function loadAdminReportsList() {
    const el = document.getElementById("admin-reports-list");
    if (!el) return;
    el.innerHTML = `<p style="text-align:center; color:var(--text-muted); font-size:12.5px;">Yüklənir...</p>`;
    fetch("/locations/admin-api/reports/")
        .then(r => r.json())
        .then(data => {
            if (data.status !== "ok") return;
            const list = data.reports || [];
            if (!list.length) {
                el.innerHTML = `<p style="text-align:center; color:var(--text-muted); font-size:12.5px;">Hələ müraciət yoxdur.</p>`;
                return;
            }
            el.innerHTML = list.map(rep => {
                const reporterLink = rep.profile_url
                    ? `<a href="${rep.profile_url}" style="color:var(--primary); text-decoration:none; font-weight:600;">${escapeHtml(rep.display_name)} (@${escapeHtml(rep.username)})</a>`
                    : `@${escapeHtml(rep.username)}`;
                const againstPart = rep.reported_username
                    ? ` · Şikayət edilən: <a href="${rep.reported_profile_url}" style="color:#f87171; text-decoration:none;">@${escapeHtml(rep.reported_username)}</a>`
                    : "";
                const titleLine = rep.subject
                    ? `${escapeHtml(rep.category_label)} — ${escapeHtml(rep.subject)}`
                    : escapeHtml(rep.category_label);
                return `
                    <div class="admin-notif-item">
                        <div class="admin-notif-item-top">
                            <div class="admin-notif-item-title">${titleLine}</div>
                            <div style="display:flex; gap:4px;">
                                ${rep.status !== "resolved" ? `<button type="button" class="admin-mini-btn" onclick="updateAdminReportStatus(${rep.id}, 'resolved')">Həll edildi</button>` : ""}
                                <button type="button" class="admin-mini-btn danger" onclick="updateAdminReportStatus(${rep.id}, 'delete')">Sil</button>
                            </div>
                        </div>
                        <div class="admin-notif-item-body">${escapeHtml(rep.message)}</div>
                        <div class="admin-notif-item-meta">
                            <span>${reporterLink}${againstPart}</span>
                            <span class="admin-notif-pill ${rep.status === "resolved" ? "paused" : ""}">${escapeHtml(rep.status_label)} · ${escapeHtml(rep.created_at)}</span>
                        </div>
                    </div>
                `;
            }).join("");
        })
        .catch(() => {
            el.innerHTML = `<p style="text-align:center; color:#f87171; font-size:12.5px;">Yüklənmədi.</p>`;
        });
}

window.updateAdminReportStatus = function (reportId, action) {
    fetch(`/locations/admin-api/reports/${reportId}/status/`, {
        method: "POST",
        headers: {
            "X-CSRFToken": getCookie("csrftoken"),
            "Content-Type": "application/json",
        },
        body: JSON.stringify({ action }),
    })
        .then(r => r.json())
        .then(data => {
            if (data.status === "ok") {
                showTopNotification(data.message, "info");
                loadAdminReportsList();
            }
        });
};

let adminGiftSearchTimer = null;
window.adminSearchGiftUsers = function (query) {
    const resEl = document.getElementById("admin-gift-search-results");
    if (!resEl) return;
    const q = (query || "").trim();
    if (adminGiftSearchTimer) clearTimeout(adminGiftSearchTimer);
    if (q.length < 1) {
        resEl.innerHTML = "";
        return;
    }
    adminGiftSearchTimer = setTimeout(() => {
        fetch(`/locations/search-users/?q=${encodeURIComponent(q)}`)
            .then(r => r.json())
            .then(data => {
                const users = data.users || [];
                if (!users.length) {
                    resEl.innerHTML = `<div style="font-size:12px; color:var(--text-muted); padding:4px 2px;">İstifadəçi tapılmadı</div>`;
                    return;
                }
                resEl.innerHTML = users.map(u => `
                    <div class="admin-notif-item" style="cursor:pointer; display:flex; align-items:center; justify-content:space-between; gap:8px; padding:7px 10px;"
                         onclick="selectAdminGiftUser(${u.user_id}, '${escapeHtml(u.display_name || u.username)}', '${escapeHtml(u.username)}', ${u.coins || 0})">
                        <div>
                            <div style="font-size:12.5px; font-weight:600;">${escapeHtml(u.display_name || u.username)}</div>
                            <div style="font-size:11px; color:var(--text-muted);">@${escapeHtml(u.username)} · #${escapeHtml(u.public_id)}</div>
                        </div>
                        <span class="admin-notif-pill">🪙 ${u.coins || 0}</span>
                    </div>
                `).join("");
            })
            .catch(() => {});
    }, 220);
};

window.selectAdminGiftUser = function (userId, displayName, username, coinsNow) {
    const uidEl = document.getElementById("admin-gift-selected-uid");
    const badgeEl = document.getElementById("admin-gift-selected-badge");
    const resEl = document.getElementById("admin-gift-search-results");
    if (uidEl) uidEl.value = String(userId);
    if (badgeEl) {
        badgeEl.style.display = "block";
        badgeEl.textContent = `✅ Seçildi: ${displayName} (@${username}) — Hazırkı balans: ${coinsNow} Coin`;
    }
    if (resEl) resEl.innerHTML = "";
};

window.sendAdminGiftFromMap = function () {
    const uid = parseInt(document.getElementById("admin-gift-selected-uid")?.value || "0", 10);
    const identifier = (document.getElementById("admin-gift-user-search")?.value || "").trim();
    const amount = parseInt(document.getElementById("admin-map-gift-amount")?.value || "0", 10);
    const note = (document.getElementById("admin-map-gift-note")?.value || "").trim();

    if (!uid && !identifier) {
        showTopNotification("Əvvəlcə istifadəçi seçin və ya adını yazın.", "error");
        return;
    }
    if (!amount || amount < 1) {
        showTopNotification("Düzgün coin miqdarı daxil edin.", "error");
        return;
    }

    fetch("/locations/admin-api/gift-coins/", {
        method: "POST",
        headers: {
            "X-CSRFToken": getCookie("csrftoken"),
            "Content-Type": "application/json",
        },
        body: JSON.stringify({
            user_id: uid || null,
            identifier: uid ? "" : identifier,
            amount,
            note,
        }),
    })
        .then(r => r.json())
        .then(data => {
            if (data.status === "ok") {
                showTopNotification(data.message);
                const noteEl = document.getElementById("admin-map-gift-note");
                if (noteEl) noteEl.value = "";
                const badgeEl = document.getElementById("admin-gift-selected-badge");
                if (badgeEl && data.recipient) {
                    badgeEl.style.display = "block";
                    badgeEl.textContent = `✅ ${data.recipient.display_name} (@${data.recipient.username}) — Yeni balans: ${data.new_balance} Coin`;
                }
            } else {
                showTopNotification(data.message || "Göndərilmədi!", "error");
            }
        })
        .catch(() => showTopNotification("Server xətası!", "error"));
};

window.onAdminNotifTargetChange = function () {
    const mode = document.getElementById("admin-notif-target-mode")?.value || "region:xankendi";
    const spotWrap = document.getElementById("admin-notif-spot-wrap");
    const radiusRow = document.getElementById("admin-notif-radius-row");
    const radiusInput = document.getElementById("admin-notif-radius-km");

    if (spotWrap) spotWrap.style.display = mode === "spot" ? "block" : "none";
    if (radiusRow) {
        const radiusCol = radiusRow.children[0];
        if (radiusCol) radiusCol.style.visibility = mode === "all" ? "hidden" : "visible";
    }
    if (radiusInput) {
        if (mode === "spot") {
            radiusInput.value = "1";
        } else if (mode.startsWith("region:")) {
            const key = mode.split(":")[1];
            const found = (cachedAdminNotifData.regions || []).find(r => r.key === key);
            if (found) radiusInput.value = String(found.radius_km);
        }
    }
};

window.applyAdminNotifTemplate = function (tpl) {
    const titleEl = document.getElementById("admin-notif-title");
    const bodyEl = document.getElementById("admin-notif-body");
    if (!titleEl || !bodyEl) return;

    if (tpl === "weather") {
        titleEl.value = "☀️ Bu gün gəzmək üçün gözəl hava var!";
        bodyEl.value = "Şəhərə çıx, yaxınlıqdakı məkanları kəşf et və ekstra coin qazan!";
    } else if (tpl === "restaurant") {
        const modeEl = document.getElementById("admin-notif-target-mode");
        if (modeEl) {
            modeEl.value = "spot";
            onAdminNotifTargetChange();
        }
        titleEl.value = "🍽️ Yaxınlıqda {mekan} səni gözləyir!";
        bodyEl.value = "Səndən cəmi {mesafe} məsafədə {mekan} yerləşir — ziyarət et və coin qazan!";
    } else if (tpl === "event") {
        titleEl.value = "🎉 Xüsusi Bonus Coin Kampaniyası!";
        bodyEl.value = "Bu gün bölgəndəki məkanları ziyarət et, əlavə coin və tapşırıq mükafatları qazan!";
    }
};

window.insertNotifVar = function (textareaId, token) {
    const el = document.getElementById(textareaId);
    if (!el) return;
    const start = el.selectionStart || el.value.length;
    const end = el.selectionEnd || el.value.length;
    el.value = el.value.slice(0, start) + token + el.value.slice(end);
    el.focus();
    el.selectionStart = el.selectionEnd = start + token.length;
};

function loadAdminNotificationsData() {
    fetch("/locations/admin-api/notifications/")
        .then(res => res.json())
        .then(data => {
            if (data.status !== "ok") return;
            cachedAdminNotifData = data;

            const spotSelect = document.getElementById("admin-notif-spot-select");
            const ruleSpotSelect = document.getElementById("admin-rule-spot-select");
            const spots = data.spots || [];
            if (spotSelect) {
                spotSelect.innerHTML = spots.length
                    ? spots.map(s => `<option value="${s.id}">${escapeHtml(s.name)} (+${s.amount} Coin)</option>`).join("")
                    : `<option value="">Məkan tapılmadı</option>`;
            }
            if (ruleSpotSelect) {
                const regionOpts = (data.regions || []).map(
                    r => `<option value="region:${r.key}">📍 Bölgə: ${escapeHtml(r.name)}</option>`
                ).join("");
                const spotOpts = spots.map(
                    s => `<option value="spot:${s.id}">🍽️ Məkan: ${escapeHtml(s.name)} (+${s.amount} Coin)</option>`
                ).join("");
                ruleSpotSelect.innerHTML = `<option value="map_center">🎯 Xəritənin Hazırkı Mərkəzi</option>${spotOpts}${regionOpts}`;
            }

            renderAdminBroadcastsList(data.broadcasts || []);
            renderAdminAutoRulesList(data.auto_rules || []);
            onAdminNotifTargetChange();
        })
        .catch(() => showTopNotification("Bildiriş məlumatları yüklənmədi.", "error"));
}

window.onAdminRuleSpotChange = function () {
    const val = document.getElementById("admin-rule-spot-select")?.value || "";
    const radEl = document.getElementById("admin-rule-radius-m");
    if (!radEl) return;
    if (val.startsWith("region:")) {
        radEl.value = "5000";
    } else if (val.startsWith("spot:")) {
        radEl.value = "300";
    }
};

function renderAdminBroadcastsList(list) {
    const el = document.getElementById("admin-broadcasts-list");
    if (!el) return;
    if (!list.length) {
        el.innerHTML = `<p style="text-align:center; color:var(--text-muted); font-size:12.5px;">Hələ bildiriş göndərilməyib.</p>`;
        return;
    }
    el.innerHTML = list.map(n => {
        const targetTxt = n.target_type === "all"
            ? "🌍 Hamısı"
            : `📍 ${escapeHtml(n.spot_name || n.region_name || n.target_label)} (${n.radius_km} km)`;
        return `
            <div class="admin-notif-item">
                <div class="admin-notif-item-top">
                    <div class="admin-notif-item-title">${escapeHtml(n.title)}</div>
                    <button type="button" class="admin-mini-btn danger" onclick="deleteAdminNotification(${n.id})">Sil</button>
                </div>
                <div class="admin-notif-item-body">${escapeHtml(n.body)}</div>
                <div class="admin-notif-item-meta">
                    <span class="admin-notif-pill">${targetTxt}</span>
                    <span>👁️ ${n.delivered_count} · ${escapeHtml(n.created_at)}</span>
                </div>
            </div>
        `;
    }).join("");
}

function renderAdminAutoRulesList(list) {
    const el = document.getElementById("admin-autorules-list");
    if (!el) return;
    if (!list.length) {
        el.innerHTML = `<p style="text-align:center; color:var(--text-muted); font-size:12.5px;">Hələ avtomatik qayda əlavə olunmayıb.</p>`;
        return;
    }
    el.innerHTML = list.map(r => {
        const radTxt = r.trigger_radius_meters >= 1000
            ? `${(r.trigger_radius_meters / 1000).toFixed(1)} km`
            : `${r.trigger_radius_meters} m`;
        return `
            <div class="admin-notif-item">
                <div class="admin-notif-item-top">
                    <div class="admin-notif-item-title">${escapeHtml(r.title)}</div>
                    <div style="display:flex; gap:4px;">
                        <button type="button" class="admin-mini-btn" onclick="toggleAdminAutoRule(${r.id})">${r.is_active ? "⏸️ Dayandır" : "▶️ Aktiv et"}</button>
                        <button type="button" class="admin-mini-btn danger" onclick="deleteAdminAutoRule(${r.id})">Sil</button>
                    </div>
                </div>
                <div class="admin-notif-item-body">${escapeHtml(r.body)}</div>
                <div class="admin-notif-item-meta">
                    <span class="admin-notif-pill ${r.is_active ? "" : "paused"}">${r.is_active ? "✅ Aktiv" : "⏸️ Passiv"} · ${escapeHtml(r.spot_name || r.name)} (${radTxt})</span>
                    <span>⏱️ ${r.cooldown_hours} saat</span>
                </div>
            </div>
        `;
    }).join("");
}

window.sendAdminNotification = function () {
    const mode = document.getElementById("admin-notif-target-mode")?.value || "region:xankendi";
    const title = (document.getElementById("admin-notif-title")?.value || "").trim();
    const body = (document.getElementById("admin-notif-body")?.value || "").trim();
    const radius_km = parseFloat(document.getElementById("admin-notif-radius-km")?.value || "15");
    const expires_hours = parseInt(document.getElementById("admin-notif-expires")?.value || "24", 10);

    if (!title || !body) {
        showTopNotification("Başlıq və mesajı doldurun.", "error");
        return;
    }

    const payload = { title, body, radius_km, expires_hours };

    if (mode === "all") {
        payload.target_type = "all";
        payload.region_name = "Hamısı";
    } else if (mode === "spot") {
        payload.target_type = "spot";
        payload.spot_id = parseInt(document.getElementById("admin-notif-spot-select")?.value || "0", 10);
        if (!payload.spot_id) {
            showTopNotification("Məkan seçin.", "error");
            return;
        }
    } else if (mode === "map_center") {
        const c = map ? map.getCenter() : null;
        if (!c) {
            showTopNotification("Xəritə mərkəzi tapılmadı.", "error");
            return;
        }
        payload.target_type = "region";
        payload.region_name = "Xəritə Mərkəzi";
        payload.lat = c.lat();
        payload.lng = c.lng();
    } else if (mode.startsWith("region:")) {
        const key = mode.split(":")[1];
        const reg = (cachedAdminNotifData.regions || []).find(r => r.key === key);
        if (!reg) {
            showTopNotification("Bölgə tapılmadı.", "error");
            return;
        }
        payload.target_type = "region";
        payload.region_name = reg.name;
        payload.lat = reg.lat;
        payload.lng = reg.lng;
    }

    fetch("/locations/admin-api/notifications/send/", {
        method: "POST",
        headers: {
            "X-CSRFToken": getCookie("csrftoken"),
            "Content-Type": "application/json",
        },
        body: JSON.stringify(payload),
    })
        .then(res => res.json())
        .then(data => {
            if (data.status === "ok") {
                showTopNotification(data.message);
                document.getElementById("admin-notif-title").value = "";
                document.getElementById("admin-notif-body").value = "";
                loadAdminNotificationsData();
                pollGeoNotifications();
            } else {
                showTopNotification(data.message || "Göndərilmədi!", "error");
            }
        })
        .catch(() => showTopNotification("Xəta baş verdi!", "error"));
};

window.deleteAdminNotification = function (notifId) {
    fetch(`/locations/admin-api/notifications/${notifId}/delete/`, {
        method: "POST",
        headers: { "X-CSRFToken": getCookie("csrftoken") },
    })
        .then(res => res.json())
        .then(data => {
            if (data.status === "ok") {
                showTopNotification(data.message, "info");
                loadAdminNotificationsData();
            }
        });
};

window.createAdminAutoRule = function () {
    const sel = document.getElementById("admin-rule-spot-select")?.value || "map_center";
    const title = (document.getElementById("admin-rule-title")?.value || "").trim();
    const body = (document.getElementById("admin-rule-body")?.value || "").trim();
    const trigger_radius_meters = parseInt(document.getElementById("admin-rule-radius-m")?.value || "300", 10);
    const cooldown_hours = parseInt(document.getElementById("admin-rule-cooldown-h")?.value || "24", 10);

    if (!title || !body) {
        showTopNotification("Başlıq və mesajı doldurun.", "error");
        return;
    }

    const payload = { title, body, trigger_radius_meters, cooldown_hours };
    if (sel.startsWith("spot:")) {
        payload.spot_id = parseInt(sel.split(":")[1], 10);
    } else if (sel.startsWith("region:")) {
        const key = sel.split(":")[1];
        const reg = (cachedAdminNotifData.regions || []).find(r => r.key === key);
        if (reg) {
            payload.name = reg.name;
            payload.lat = reg.lat;
            payload.lng = reg.lng;
        }
    } else {
        const c = map ? map.getCenter() : null;
        if (!c) {
            showTopNotification("Xəritə mərkəzi tapılmadı.", "error");
            return;
        }
        payload.name = title;
        payload.lat = c.lat();
        payload.lng = c.lng();
    }

    fetch("/locations/admin-api/auto-rules/create/", {
        method: "POST",
        headers: {
            "X-CSRFToken": getCookie("csrftoken"),
            "Content-Type": "application/json",
        },
        body: JSON.stringify(payload),
    })
        .then(res => res.json())
        .then(data => {
            if (data.status === "ok") {
                showTopNotification(data.message);
                document.getElementById("admin-rule-title").value = "";
                document.getElementById("admin-rule-body").value = "";
                loadAdminNotificationsData();
                pollGeoNotifications();
            } else {
                showTopNotification(data.message || "Yaradılmadı!", "error");
            }
        })
        .catch(() => showTopNotification("Xəta baş verdi!", "error"));
};

window.toggleAdminAutoRule = function (ruleId) {
    fetch(`/locations/admin-api/auto-rules/${ruleId}/toggle/`, {
        method: "POST",
        headers: { "X-CSRFToken": getCookie("csrftoken") },
    })
        .then(res => res.json())
        .then(data => {
            if (data.status === "ok") {
                showTopNotification(data.message, "info");
                loadAdminNotificationsData();
                pollGeoNotifications();
            }
        });
};

window.deleteAdminAutoRule = function (ruleId) {
    fetch(`/locations/admin-api/auto-rules/${ruleId}/delete/`, {
        method: "POST",
        headers: { "X-CSRFToken": getCookie("csrftoken") },
    })
        .then(res => res.json())
        .then(data => {
            if (data.status === "ok") {
                showTopNotification(data.message, "info");
                loadAdminNotificationsData();
                pollGeoNotifications();
            }
        });
};

// ================================
// İSTİFADƏÇİ BÖLGƏSƏL BİLDİRİŞ POLL + XƏRİTƏYƏ FOKUS
// ================================
let geoPushHideTimer = null;

window.dismissGeoPushBanner = function () {
    const el = document.getElementById("geo-push-banner");
    if (el) el.style.display = "none";
    if (geoPushHideTimer) {
        clearTimeout(geoPushHideTimer);
        geoPushHideTimer = null;
    }
};

window.focusMapFromNotification = function (lat, lng, spotId) {
    dismissGeoPushBanner();
    closeAllModals();
    if (spotId && Array.isArray(coins)) {
        const found = coins.find(c => c.id === Number(spotId));
        if (found && map) {
            map.panTo({ lat: found.lat, lng: found.lng });
            map.setZoom(16);
            openSpotSidebar(found);
            return;
        }
    }
    if (typeof lat === "number" && typeof lng === "number" && !isNaN(lat) && !isNaN(lng) && map) {
        map.panTo({ lat, lng });
        map.setZoom(15);
    }
};

function showWebGeoPushBanner(notif) {
    const banner = document.getElementById("geo-push-banner");
    const titleEl = document.getElementById("geo-push-title");
    const bodyEl = document.getElementById("geo-push-body");
    const focusBtn = document.getElementById("geo-push-focus-btn");
    if (!banner || !titleEl || !bodyEl) return;

    titleEl.textContent = notif.title || "GeoQuest Bildiriş";
    bodyEl.textContent = notif.body || "";

    if (focusBtn) {
        if (notif.focus_lat != null && notif.focus_lng != null) {
            focusBtn.style.display = "inline-flex";
            focusBtn.onclick = () => focusMapFromNotification(
                Number(notif.focus_lat),
                Number(notif.focus_lng),
                notif.spot_id
            );
        } else {
            focusBtn.style.display = "none";
        }
    }

    banner.style.display = "flex";
    if (geoPushHideTimer) clearTimeout(geoPushHideTimer);
    geoPushHideTimer = setTimeout(() => {
        banner.style.display = "none";
    }, 12000);
}

function pollGeoNotifications() {
    if (!navigator.onLine) return;
    const pos = typeof userMarker !== "undefined" && userMarker ? getMarkerLatLng(userMarker) : null;
    const seenIds = new Set(JSON.parse(localStorage.getItem("gq_seen_push_ids") || "[]"));
    const params = new URLSearchParams();
    params.set("source", "web");
    if (pos) {
        params.set("lat", pos.lat.toFixed(6));
        params.set("lng", pos.lng.toFixed(6));
    }

    fetch(`/locations/notifications/poll/?${params.toString()}`)
        .then(res => res.ok ? res.json() : null)
        .then(data => {
            if (!data) return;
            if (Array.isArray(data.auto_rules) && window.GeoQuestAndroid && typeof window.GeoQuestAndroid.syncAutoRulesToAndroid === "function") {
                try {
                    window.GeoQuestAndroid.syncAutoRulesToAndroid(JSON.stringify(data.auto_rules));
                } catch (_) {}
            }
            const list = (data.notifications || []).filter(n => !seenIds.has(n.id));
            if (list.length > 0) {
                list.forEach(n => seenIds.add(n.id));
                const trimmed = Array.from(seenIds).slice(-80);
                localStorage.setItem("gq_seen_push_ids", JSON.stringify(trimmed));
                showWebGeoPushBanner(list[list.length - 1]);
            }
        })
        .catch(() => {});
}

setTimeout(pollGeoNotifications, 3500);
setInterval(pollGeoNotifications, 45000);


// ================================
// ÇOXDİLLİ İNTERFEYS (AZ / TR / EN)
// ================================
const UI_I18N = {
    az: {
        search_ph: "Məkan axtar",
        cat_all: "Hamısı",
        cat_historical: "Tarixi",
        cat_restaurant: "Restoranlar",
        cat_landmark: "Görməli yerlər",
        cat_park: "Parklar",
        cat_none: "Gizlət",
        explore: "Kəşf et",
        download_app: "Tətbiqi yüklə",
        logout: "Çıxış",
        login: "Daxil ol",
        register: "Qeydiyyat",
        drive: "Avtomobil",
        walk: "Piyada",
        directions: "Yol tarifi al",
        add_fav: "Favoritə əlavə et",
        remove_pin: "Sancağı sil",
        arrival_hint: "Hədəfə çatdıqda +15 Coin əlavə olunur",
        wallet_title: "İstifadəçi cüzdanı",
        cur_balance: "Cari balans",
        total_earned: "Ümumi qazanılan",
        leaderboard_title: "Liderlik cədvəli · Top 10",
        explorer_title: "Şəhəri kəşf et",
        quests_title: "Tapşırıqlar",
        daily: "Günlük",
        weekly: "Həftəlik",
        nav_map: "Xəritə",
        nav_explore: "Kəşf et",
        nav_quests: "Tapşırıq",
        nav_shop: "Mağaza",
        nav_profile: "Profil",
        nav_end: "Bitir",
        lang_label: "Dil",
    },
    tr: {
        search_ph: "Mekan ara",
        cat_all: "Tümü",
        cat_historical: "Tarihi",
        cat_restaurant: "Restoranlar",
        cat_landmark: "Gezilecek yerler",
        cat_park: "Parklar",
        cat_none: "Gizle",
        explore: "Keşfet",
        download_app: "Uygulamayı indir",
        logout: "Çıkış",
        login: "Giriş yap",
        register: "Kayıt ol",
        drive: "Araba",
        walk: "Yaya",
        directions: "Yol tarifi al",
        add_fav: "Favorilere ekle",
        remove_pin: "İşareti kaldır",
        arrival_hint: "Hedefe ulaştığınızda +15 Coin eklenir",
        wallet_title: "Kullanıcı cüzdanı",
        cur_balance: "Mevcut bakiye",
        total_earned: "Toplam kazanılan",
        leaderboard_title: "Liderlik tablosu · İlk 10",
        explorer_title: "Şehri keşfet",
        quests_title: "Görevler",
        daily: "Günlük",
        weekly: "Haftalık",
        nav_map: "Harita",
        nav_explore: "Keşfet",
        nav_quests: "Görevler",
        nav_shop: "Mağaza",
        nav_profile: "Profil",
        nav_end: "Bitir",
        lang_label: "Dil",
    },
    en: {
        search_ph: "Search places",
        cat_all: "All",
        cat_historical: "Historical",
        cat_restaurant: "Restaurants",
        cat_landmark: "Landmarks",
        cat_park: "Parks",
        cat_none: "Hide",
        explore: "Explore",
        download_app: "Download app",
        logout: "Logout",
        login: "Sign in",
        register: "Sign up",
        drive: "Drive",
        walk: "Walk",
        directions: "Directions",
        add_fav: "Add to favorites",
        remove_pin: "Remove pin",
        arrival_hint: "+15 Coins rewarded on arrival",
        wallet_title: "User wallet",
        cur_balance: "Current balance",
        total_earned: "Total earned",
        leaderboard_title: "Leaderboard · Top 10",
        explorer_title: "Explore city",
        quests_title: "Quests",
        daily: "Daily",
        weekly: "Weekly",
        nav_map: "Map",
        nav_explore: "Explore",
        nav_quests: "Quests",
        nav_shop: "Shop",
        nav_profile: "Profile",
        nav_end: "End",
        lang_label: "Language",
    },
};

function applyUiLanguage(lang) {
    const code = UI_I18N[lang] ? lang : "az";
    currentAppLang = code;
    const t = UI_I18N[code];
    document.documentElement.lang = code;

    const searchInput = document.getElementById("place-search-input");
    if (searchInput) searchInput.placeholder = t.search_ph;

    const catMap = {
        all: t.cat_all,
        historical: t.cat_historical,
        restaurant: t.cat_restaurant,
        landmark: t.cat_landmark,
        park: t.cat_park,
        none: t.cat_none,
    };
    document.querySelectorAll(".cat-chip").forEach(btn => {
        const k = btn.getAttribute("data-category");
        if (k && catMap[k]) btn.textContent = catMap[k];
    });

    const exploreSpan = document.querySelector(".navbar .nav-pill-primary span");
    if (exploreSpan) exploreSpan.textContent = t.explore;
    const dlSpan = document.querySelector("#desktop-download-apk-btn span");
    if (dlSpan) dlSpan.textContent = t.download_app;
    const logoutBtn = document.querySelector(".navbar .nav-pill-danger");
    if (logoutBtn) logoutBtn.textContent = t.logout;

    const driveBtn = document.querySelector('.route-mode-btn[data-mode="DRIVING"]');
    if (driveBtn) driveBtn.textContent = t.drive;
    const walkBtn = document.querySelector('.route-mode-btn[data-mode="WALKING"]');
    if (walkBtn) walkBtn.textContent = t.walk;
    const dirBtn = document.getElementById("sidebar-directions-btn");
    if (dirBtn) dirBtn.textContent = t.directions;
    const favBtn = document.getElementById("sidebar-favorite-btn");
    if (favBtn && !favBtn.classList.contains("is-fav")) favBtn.textContent = t.add_fav;
    const remBtn = document.getElementById("sidebar-remove-marker-btn");
    if (remBtn) remBtn.textContent = t.remove_pin;
    const arrHint = document.querySelector(".arrival-hint");
    if (arrHint) arrHint.textContent = t.arrival_hint;

    const walletH3 = document.querySelector("#walletModal .modal-header h3");
    if (walletH3) walletH3.textContent = t.wallet_title;
    const lbH3 = document.querySelector("#leaderboardModal .modal-header h3");
    if (lbH3) lbH3.textContent = t.leaderboard_title;
    const expH3 = document.querySelector("#explorerModal .modal-header h3");
    if (expH3) expH3.textContent = t.explorer_title;
    const qH3 = document.querySelector("#questsModal .modal-header h3");
    if (qH3) qH3.textContent = t.quests_title;
    const dBtn = document.getElementById("tab-daily-btn");
    if (dBtn) dBtn.textContent = t.daily;
    const wBtn = document.getElementById("tab-weekly-btn");
    if (wBtn) wBtn.textContent = t.weekly;
    const stopNavBtn = document.getElementById("nav-stop-btn");
    if (stopNavBtn) stopNavBtn.textContent = t.nav_end;

    const mbnLabels = document.querySelectorAll(".mobile-bottom-nav .mbn-label");
    if (mbnLabels.length >= 5) {
        mbnLabels[0].textContent = t.nav_map;
        mbnLabels[1].textContent = t.nav_explore;
        mbnLabels[2].textContent = t.nav_quests;
        mbnLabels[3].textContent = t.nav_shop;
        mbnLabels[4].textContent = t.nav_profile;
    }

    document.querySelectorAll("[data-i18n='lang_label']").forEach(el => {
        el.textContent = t.lang_label;
    });
    document.querySelectorAll(".lang-opt-btn").forEach(btn => {
        btn.classList.toggle("active", btn.getAttribute("data-lang") === code);
    });

    if (window.GeoQuestAndroid && typeof window.GeoQuestAndroid.setAppLanguage === "function") {
        try {
            window.GeoQuestAndroid.setAppLanguage(code);
        } catch (_) {}
    }
}

window.setAppLanguage = function (lang) {
    applyUiLanguage(lang);
    localStorage.setItem("gq_lang", lang);
    fetch("/locations/set-language/", {
        method: "POST",
        headers: {
            "X-CSRFToken": getCookie("csrftoken"),
            "Content-Type": "application/json",
        },
        body: JSON.stringify({ language: lang }),
    })
        .then(r => r.json())
        .then(data => {
            if (data && data.message) {
                showTopNotification(data.message, "info");
            }
        })
        .catch(() => {});
};

document.addEventListener("DOMContentLoaded", () => {
    const initialLang = (typeof currentAppLang !== "undefined" && currentAppLang)
        ? currentAppLang
        : (localStorage.getItem("gq_lang") || "az");
    applyUiLanguage(initialLang);
});


// ================================
// HAZIR TURİST ROTALARI (ÇOXLU DURAKLI TURLAR)
// ================================
let cachedToursList = [];

window.switchExplorerTab = function (tab) {
    const spotsPane = document.getElementById("explorer-spots-pane");
    const toursPane = document.getElementById("explorer-tours-pane");
    const sBtn = document.getElementById("exp-tab-spots");
    const tBtn = document.getElementById("exp-tab-tours");
    if (!spotsPane || !toursPane) return;

    const isTours = tab === "tours";
    spotsPane.style.display = isTours ? "none" : "block";
    toursPane.style.display = isTours ? "block" : "none";
    if (sBtn) sBtn.classList.toggle("active", !isTours);
    if (tBtn) tBtn.classList.toggle("active", isTours);
    if (isTours) loadGuidedTours();
};

function loadGuidedTours() {
    const listEl = document.getElementById("explorer-tours-list");
    if (!listEl) return;
    listEl.innerHTML = `<p style="text-align:center; color:var(--text-muted); font-size:13px;">Yüklənir...</p>`;
    fetch("/locations/tours/")
        .then(r => r.json())
        .then(data => {
            cachedToursList = data.tours || [];
            const refPos = getExplorerReferencePos();
            const visibleTours = (explorerScope === "local" && refPos)
                ? cachedToursList.filter(t => (t.stops || []).some(st => haversineMetersJS(refPos.lat, refPos.lng, st.lat, st.lng) <= EXPLORER_REGION_RADIUS_M))
                : cachedToursList;
            if (!visibleTours.length) {
                listEl.innerHTML = explorerScope === "local"
                    ? `<p style="text-align:center; color:var(--text-muted); font-size:13px;">Bu bölgədə hazır tur yoxdur. <button type="button" class="admin-mini-btn" style="margin-left:6px;" onclick="setExplorerScope('all')">Bütün şəhərlər</button></p>`
                    : `<p style="text-align:center; color:var(--text-muted); font-size:13px;">Hazır tur yoxdur.</p>`;
                return;
            }
            listEl.innerHTML = visibleTours.map(tour => {
                const pct = tour.total_count > 0 ? Math.round((tour.done_count / tour.total_count) * 100) : 0;
                const stopsHtml = (tour.stops || []).map((st, idx) =>
                    `<span style="font-size:11px; padding:2px 7px; border-radius:6px; background:${st.visited ? "rgba(76,195,138,0.16)" : "rgba(255,255,255,0.06)"}; color:${st.visited ? "#4cc38a" : "var(--text-secondary)"};">${idx + 1}. ${escapeHtml(st.name)}</span>`
                ).join("");
                let actionBtn = `<button type="button" class="btn btn-primary" style="height:34px; font-size:12.5px; background:var(--primary); color:#141415;" onclick="startGuidedTour(${tour.id})">Turu başlat</button>`;
                if (tour.can_claim) {
                    actionBtn = `<button type="button" class="btn btn-primary" style="height:34px; font-size:12.5px; background:#10b981; color:#0b1210;" onclick="claimGuidedTour(${tour.id})">+${tour.bonus_coins} Bonusu al</button>`;
                } else if (tour.claimed) {
                    actionBtn = `<span class="admin-notif-pill paused">Tamamlandı</span>`;
                }
                return `
                    <div class="admin-notif-item" style="padding:12px;">
                        <div class="admin-notif-item-top">
                            <div>
                                <div class="admin-notif-item-title">${escapeHtml(tour.name)}</div>
                                <div style="font-size:11px; color:var(--text-muted);">${escapeHtml(tour.city_label)} · ${tour.done_count}/${tour.total_count} durak</div>
                            </div>
                            <span class="admin-notif-pill">+${tour.bonus_coins} Coin</span>
                        </div>
                        <div class="admin-notif-item-body">${escapeHtml(tour.description)}</div>
                        <div style="display:flex; flex-wrap:wrap; gap:5px; margin-bottom:10px;">${stopsHtml}</div>
                        <div class="explorer-bar-track" style="margin-bottom:10px;">
                            <div class="explorer-bar-fill" style="width:${pct}%;"></div>
                        </div>
                        <div style="display:flex; justify-content:flex-end;">${actionBtn}</div>
                    </div>
                `;
            }).join("");
        })
        .catch(() => {
            listEl.innerHTML = `<p style="text-align:center; color:#f87171; font-size:13px;">Yüklənmədi.</p>`;
        });
}

window.startGuidedTour = function (tourId) {
    const tour = cachedToursList.find(t => t.id === tourId);
    if (!tour || !tour.stops || !tour.stops.length) return;
    closeAllModals();

    const stops = tour.stops;
    const finalStop = stops[stops.length - 1];
    const intermediate = stops.slice(0, -1).map(s => ({ lat: s.lat, lng: s.lng, name: s.name }));

    const userPos = (typeof userMarker !== "undefined" && userMarker) ? getMarkerLatLng(userMarker) : null;
    if (userPos && typeof showRoute === "function") {
        if (typeof routeWaypoints !== "undefined") {
            routeWaypoints = intermediate;
        }
        showRoute(userPos, { lat: finalStop.lat, lng: finalStop.lng }, { name: `${tour.name} — ${finalStop.name}` });
    } else if (map) {
        map.panTo({ lat: stops[0].lat, lng: stops[0].lng });
        map.setZoom(14);
        showTopNotification(`${tour.name}: ${stops.length} durak xəritədə göstərildi.`, "info");
    }
};

window.claimGuidedTour = function (tourId) {
    fetch(`/locations/tours/${tourId}/claim/`, {
        method: "POST",
        headers: { "X-CSRFToken": getCookie("csrftoken") },
    })
        .then(r => r.json())
        .then(data => {
            if (data.status === "ok") {
                showTopNotification(data.message);
                updateWalletUI(data.new_balance, data.total_earned);
                loadGuidedTours();
            } else {
                showTopNotification(data.message || "Xəta baş verdi.", "error");
            }
        })
        .catch(() => showTopNotification("Server xətası.", "error"));
};


window.onAdminSpotCategoryChange = function (cat) {
    const stayEl = document.getElementById("admin-spot-min-stay");
    if (!stayEl) return;
    stayEl.value = cat === "restaurant" ? "5" : "0";
};

function adminUpdateSpotStay(spot) {
    const stayEl = document.getElementById("admin-edit-stay-input");
    const mins = parseInt(stayEl ? stayEl.value : "0", 10);
    if (isNaN(mins) || mins < 0 || mins > 180) {
        showTopNotification("0 ilə 180 arasında dəqiqə daxil edin.", "error");
        return;
    }
    fetch(`/locations/admin-api/update-spot-stay/${spot.id}/`, {
        method: "POST",
        headers: {
            "X-CSRFToken": getCookie("csrftoken"),
            "Content-Type": "application/json",
        },
        body: JSON.stringify({ min_stay_minutes: mins }),
    })
        .then(r => r.json())
        .then(data => {
            if (data.status === "ok") {
                spot.min_stay_minutes = data.min_stay_minutes;
                showTopNotification(data.message);
                openSpotSidebar(spot);
            } else {
                showTopNotification(data.message || "Yenilənmədi.", "error");
            }
        })
        .catch(() => showTopNotification("Server xətası.", "error"));
}


// ================================
// GÜNLÜK PARK GİZLİ QUTUSU & PİYADA MƏSAFƏ İZLƏMƏ
// ================================
let mysteryBoxMarker = null;
let mysteryBoxData = null;

function loadDailyMysteryBox() {
    if (typeof isUserAuthenticated === "undefined" || !isUserAuthenticated) return;
    if (typeof map === "undefined" || !map || !navigator.onLine) return;

    const pos = (typeof userMarker !== "undefined" && userMarker) ? getMarkerLatLng(userMarker) : null;
    const qs = pos ? `?lat=${pos.lat.toFixed(6)}&lng=${pos.lng.toFixed(6)}` : "";
    fetch(`/locations/mystery-box/${qs}`)
        .then(r => r.ok ? r.json() : null)
        .then(data => {
            if (!data || !data.box || data.box.is_opened) {
                if (mysteryBoxMarker) {
                    mysteryBoxMarker.map = null;
                    mysteryBoxMarker = null;
                }
                return;
            }
            mysteryBoxData = data.box;
            renderMysteryBoxMarker(data.box);
        })
        .catch(() => {});
}

function renderMysteryBoxMarker(box) {
    if (mysteryBoxMarker) {
        mysteryBoxMarker.map = null;
        mysteryBoxMarker = null;
    }
    const el = document.createElement("div");
    el.className = `mystery-box-marker${box.has_spot_below ? " has-spot-below" : ""}`;
    const boxLabel = (window.GeoQuestI18n && typeof window.GeoQuestI18n.t === "function")
        ? window.GeoQuestI18n.t("Gizli Qutu")
        : "Gizli Qutu";
    el.innerHTML = `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="20 12 20 22 4 22 4 12"></polyline><rect x="2" y="7" width="20" height="5"></rect><line x1="12" y1="22" x2="12" y2="7"></line><path d="M12 7H7.5a2.5 2.5 0 0 1 0-5C11 2 12 7 12 7z"></path><path d="M12 7h4.5a2.5 2.5 0 0 0 0-5C13 2 12 7 12 7z"></path></svg>`;
    el.title = `${boxLabel} — ${box.place_name}`;

    const opts = {
        position: { lat: box.lat, lng: box.lng },
        map: map,
        title: `${boxLabel} — ${box.place_name}`,
        content: el,
        zIndex: 500,
        gmpClickable: true,
    };
    if (google.maps.CollisionBehavior && google.maps.CollisionBehavior.REQUIRED_AND_HIDES_OPTIONAL) {
        opts.collisionBehavior = google.maps.CollisionBehavior.REQUIRED_AND_HIDES_OPTIONAL;
    }
    mysteryBoxMarker = new google.maps.marker.AdvancedMarkerElement(opts);
    mysteryBoxMarker.addListener("gmp-click", (e) => {
        if (e && e.domEvent && typeof e.domEvent.stopPropagation === "function") {
            e.domEvent.stopPropagation();
        }
        suppressNextMapClick = true;
        setTimeout(() => { suppressNextMapClick = false; }, 120);
        tryOpenMysteryBox();
    });
    applyCategoryFilter();
}

function tryOpenMysteryBox() {
    if (!mysteryBoxData || mysteryBoxData.is_opened) return;
    const pos = (typeof userMarker !== "undefined" && userMarker) ? getMarkerLatLng(userMarker) : null;
    if (!pos) {
        showTopNotification("Gizli Qutunu açmaq üçün GPS konumunuz aktiv olmalıdır.", "info");
        return;
    }
    const dist = haversineMetersJS(pos.lat, pos.lng, mysteryBoxData.lat, mysteryBoxData.lng);
    if (dist > 20) {
        showTopNotification(`Gizli Qutu (${mysteryBoxData.place_name}) ~${Math.round(dist)}m uzaqdadır — yol tarifi başladılır.`, "info");
        if (typeof showRoute === "function") {
            showRoute(pos, { lat: mysteryBoxData.lat, lng: mysteryBoxData.lng }, { name: `Gizli Qutu · ${mysteryBoxData.place_name}` });
        }
        return;
    }

    fetch("/locations/mystery-box/open/", {
        method: "POST",
        headers: {
            "X-CSRFToken": getCookie("csrftoken"),
            "Content-Type": "application/json",
        },
        body: JSON.stringify({ lat: pos.lat, lng: pos.lng }),
    })
        .then(r => r.json())
        .then(data => {
            if (data.status === "ok") {
                mysteryBoxData.is_opened = true;
                if (mysteryBoxMarker) {
                    mysteryBoxMarker.map = null;
                    mysteryBoxMarker = null;
                }
                showTopNotification(data.message);
                updateWalletUI(data.new_balance, data.total_earned);
                refreshQuestBadge();
            } else if (data.message) {
                showTopNotification(data.message, "info");
            }
        })
        .catch(() => {});
}

// Piyada yürüş məsafəsi ölçümü (hər 60 metr yeridikdə serverə yazır)
let lastWalkPos = null;
let lastWalkTs = 0;
let pendingWalkMeters = 0;

function trackWalkingDistanceTick() {
    if (typeof isUserAuthenticated === "undefined" || !isUserAuthenticated) return;
    if (typeof userMarker === "undefined" || !userMarker) return;
    const pos = getMarkerLatLng(userMarker);
    if (!pos) return;
    const now = Date.now();

    if (lastWalkPos && lastWalkTs) {
        const dtSec = Math.max(1, (now - lastWalkTs) / 1000);
        const dist = haversineMetersJS(lastWalkPos.lat, lastWalkPos.lng, pos.lat, pos.lng);
        const speedMs = dist / dtSec;
        // Yalnız real piyada hərəkəti (8m..180m və sürət <= 3.6 m/s ~ 13 km/saat)
        if (dist >= 8 && dist <= 180 && speedMs <= 3.6) {
            pendingWalkMeters += dist;
            lastWalkPos = pos;
            lastWalkTs = now;
            if (pendingWalkMeters >= 60 && navigator.onLine) {
                const toSend = Math.round(pendingWalkMeters);
                pendingWalkMeters = 0;
                fetch("/locations/quests/log-walk/", {
                    method: "POST",
                    headers: {
                        "X-CSRFToken": getCookie("csrftoken"),
                        "Content-Type": "application/json",
                    },
                    body: JSON.stringify({ meters: toSend }),
                }).catch(() => {});
            }
        } else if (dist > 180) {
            // Avtomobil və ya GPS sıçrayışı — yeni baza nöqtəsi götür
            lastWalkPos = pos;
            lastWalkTs = now;
        }
    } else {
        lastWalkPos = pos;
        lastWalkTs = now;
    }

    // Gizli qutuya 20m yaxınlaşdıqda avtomatik aç
    if (mysteryBoxData && !mysteryBoxData.is_opened) {
        const dBox = haversineMetersJS(pos.lat, pos.lng, mysteryBoxData.lat, mysteryBoxData.lng);
        if (dBox <= 20) {
            tryOpenMysteryBox();
        }
    }
}

setTimeout(loadDailyMysteryBox, 4500);
setInterval(trackWalkingDistanceTick, 8000);


// ================================
// ADMIN GİZLİ QUTU NÖQTƏLƏRİ (YALNIZ ADMİN GÖRÜR — SARI KİÇİK DAİRƏ)
// ================================
let adminMysterySpawnMarkers = [];

function loadAdminMysterySpawns() {
    if (typeof isSuperuser === "undefined" || !isSuperuser) return;
    if (typeof map === "undefined" || !map || !navigator.onLine) return;

    fetch("/locations/admin-api/mystery-spawns/")
        .then(r => r.ok ? r.json() : null)
        .then(data => {
            if (!data || data.status !== "ok") return;
            adminMysterySpawnMarkers.forEach(m => { m.map = null; });
            adminMysterySpawnMarkers = [];
            (data.spawns || []).forEach(sp => renderAdminMysterySpawnDot(sp));
            applyCategoryFilter();
        })
        .catch(() => {});
}

function renderAdminMysterySpawnDot(sp) {
    const dot = document.createElement("div");
    dot.className = "admin-mystery-spawn-dot";
    dot.title = `Gizli Qutu Nöqtəsi: ${sp.name} (${sp.min_reward}-${sp.max_reward} Coin) — silmək üçün kliklə`;

    const pm = new google.maps.marker.AdvancedMarkerElement({
        position: { lat: sp.lat, lng: sp.lng },
        map: map,
        title: `Gizli Qutu Nöqtəsi: ${sp.name}`,
        content: dot,
        zIndex: 420,
        gmpClickable: true,
    });
    pm.addListener("gmp-click", (e) => {
        if (e && e.domEvent && typeof e.domEvent.stopPropagation === "function") {
            e.domEvent.stopPropagation();
        }
        suppressNextMapClick = true;
        setTimeout(() => { suppressNextMapClick = false; }, 120);
        if (confirm(`Gizli Qutu nöqtəsi: '${sp.name}' (${sp.lat.toFixed(5)}, ${sp.lng.toFixed(5)})\n\nBu nöqtəni silmək istəyirsiniz?`)) {
            fetch(`/locations/admin-api/mystery-spawns/${sp.id}/delete/`, {
                method: "POST",
                headers: { "X-CSRFToken": getCookie("csrftoken") },
            })
                .then(r => r.json())
                .then(data => {
                    if (data.status === "ok") {
                        pm.map = null;
                        adminMysterySpawnMarkers = adminMysterySpawnMarkers.filter(m => m !== pm);
                        showTopNotification(data.message, "info");
                    }
                })
                .catch(() => {});
        }
    });
    adminMysterySpawnMarkers.push(pm);
}

function adminSaveMysterySpawnFromMarker(marker) {
    const pos = getMarkerLatLng(marker);
    if (!pos) return;
    const name = (document.getElementById("admin-spot-name")?.value || "").trim()
        || marker.title
        || "Gizli Qutu Nöqtəsi";

    fetch("/locations/admin-api/mystery-spawns/add/", {
        method: "POST",
        headers: {
            "X-CSRFToken": getCookie("csrftoken"),
            "Content-Type": "application/json",
        },
        body: JSON.stringify({
            name,
            lat: pos.lat,
            lng: pos.lng,
            min_reward: 20,
            max_reward: 80,
        }),
    })
        .then(r => r.json())
        .then(data => {
            if (data.status === "ok" && data.spawn) {
                showTopNotification(data.message);
                removeMarker(marker);
                hideSidebar();
                renderAdminMysterySpawnDot(data.spawn);
            } else {
                showTopNotification(data.message || "Əlavə olunmadı.", "error");
            }
        })
        .catch(() => showTopNotification("Server xətası.", "error"));
}

setTimeout(loadAdminMysterySpawns, 3000);


// ================================
// iOS 26 LIQUID GLASS MAGNIFYING DROPLET DOCK (PARMAKLA KAYDIRMALI BÜYÜTEÇ)
// ================================
(function initIos26LiquidGlassDock() {
    function setup() {
        const nav = document.querySelector(".mobile-bottom-nav");
        if (!nav || nav.dataset.liquidReady === "1") return;
        const items = Array.from(nav.querySelectorAll(":scope > .mbn-item"));
        if (items.length < 2) return;
        nav.dataset.liquidReady = "1";

        // Şüşə damcı + içindəki 1.28x optik böyüdücü güzgü qatı yarat
        const lens = document.createElement("div");
        lens.className = "mbn-liquid-lens";
        const mirror = document.createElement("div");
        mirror.className = "mbn-lens-mirror";
        lens.appendChild(mirror);
        nav.appendChild(lens);

        let activeIndex = Math.max(0, items.findIndex(el => el.classList.contains("active")));
        let hoveredIndex = activeIndex;
        let isPointerDown = false;
        let isDragging = false;
        let startX = 0;
        let startY = 0;
        let lastX = 0;
        let lastTime = 0;
        let holdTimer = null;
        let suppressNextClick = false;
        const MAG = 1.28;

        function rebuildMirror() {
            mirror.innerHTML = "";
            items.forEach((it, idx) => {
                const clone = it.cloneNode(true);
                clone.removeAttribute("onclick");
                clone.removeAttribute("href");
                clone.removeAttribute("id");
                clone.querySelectorAll("[id]").forEach(n => n.removeAttribute("id"));
                clone.classList.toggle("is-hovered", idx === hoveredIndex);
                mirror.appendChild(clone);
            });
        }

        function getNavMetrics() {
            const rect = nav.getBoundingClientRect();
            const pad = 6;
            const innerW = Math.max(1, rect.width - pad * 2);
            const itemW = innerW / items.length;
            return { rect, pad, innerW, itemW };
        }

        function snapToResting(index) {
            activeIndex = Math.max(0, Math.min(items.length - 1, index));
            hoveredIndex = activeIndex;
            const { rect, pad, itemW } = getNavMetrics();
            if (rect.width < 10) return;
            lens.classList.remove("is-dragging");
            lens.style.width = `${itemW}px`;
            lens.style.left = `${pad + activeIndex * itemW}px`;
            lens.style.transform = "scaleX(1) scaleY(1)";
            items.forEach((el, idx) => el.classList.toggle("active", idx === activeIndex));
        }

        function updateLensAtClientX(clientX, velocityX = 0) {
            const { rect, pad, itemW } = getNavMetrics();
            if (rect.width < 10) return;

            const lensW = itemW * 1.34;
            const lensH = rect.height + 16;
            const relX = clientX - rect.left;
            const rawLeft = relX - lensW / 2;
            const minLeft = -4;
            const maxLeft = rect.width - lensW + 4;
            const clampedLeft = Math.max(minLeft, Math.min(maxLeft, rawLeft));
            const centerX = clampedLeft + lensW / 2;

            // Sürətə görə maye şüşə dartılması (jelly stretch)
            const speed = Math.min(Math.abs(velocityX), 18);
            const stretchX = 1 + speed * 0.011;
            const stretchY = 1 / Math.sqrt(stretchX);

            lens.style.width = `${lensW}px`;
            lens.style.left = `${clampedLeft}px`;
            lens.style.transform = `scaleX(${stretchX.toFixed(3)}) scaleY(${stretchY.toFixed(3)})`;

            // 1.28x optik böyütmə güzgüsünü tam damcının mərkəzinə hizala
            mirror.style.width = `${rect.width - pad * 2}px`;
            mirror.style.height = `${rect.height}px`;
            mirror.style.top = `${(lensH - rect.height) / 2}px`;
            const centerInInner = centerX - pad;
            const mirrorTx = (lensW / 2) - centerInInner * MAG;
            mirror.style.transform = `translate3d(${mirrorTx.toFixed(1)}px, 0, 0) scale(${MAG})`;

            // Hansı bölmənin üstündə olduğunu tap
            const nextHover = Math.max(0, Math.min(items.length - 1, Math.floor(centerInInner / itemW)));
            if (nextHover !== hoveredIndex) {
                hoveredIndex = nextHover;
                const clones = mirror.querySelectorAll(".mbn-item");
                clones.forEach((c, i) => c.classList.toggle("is-hovered", i === hoveredIndex));
                if (navigator.vibrate) {
                    try { navigator.vibrate(8); } catch (_) {}
                }
            }
        }

        function enterDragMode(clientX) {
            if (isDragging) return;
            isDragging = true;
            rebuildMirror();
            lens.classList.add("is-dragging");
            updateLensAtClientX(clientX, 0);
            if (navigator.vibrate) {
                try { navigator.vibrate(10); } catch (_) {}
            }
        }

        function onStart(clientX, clientY) {
            isPointerDown = true;
            isDragging = false;
            startX = clientX;
            startY = clientY;
            lastX = clientX;
            lastTime = performance.now();
            if (holdTimer) clearTimeout(holdTimer);
            // 130ms basılı tutduqda Liquid Glass damcısı şişib açılsın (iOS 26 kimi!)
            holdTimer = setTimeout(() => {
                if (isPointerDown) enterDragMode(lastX);
            }, 130);
        }

        function onMove(clientX, clientY, ev) {
            if (!isPointerDown) return;
            const dx = Math.abs(clientX - startX);
            const dy = Math.abs(clientY - startY);
            if (!isDragging && dx > 8 && dx >= dy * 0.7) {
                if (holdTimer) clearTimeout(holdTimer);
                enterDragMode(clientX);
            }
            if (isDragging) {
                if (ev && ev.cancelable) ev.preventDefault();
                const now = performance.now();
                const dt = Math.max(8, now - lastTime);
                const vx = ((clientX - lastX) / dt) * 16;
                lastX = clientX;
                lastTime = now;
                updateLensAtClientX(clientX, vx);
            }
        }

        function onEnd() {
            if (!isPointerDown) return;
            isPointerDown = false;
            if (holdTimer) {
                clearTimeout(holdTimer);
                holdTimer = null;
            }
            if (isDragging) {
                isDragging = false;
                suppressNextClick = true;
                setTimeout(() => { suppressNextClick = false; }, 220);
                const chosenIdx = hoveredIndex;
                snapToResting(chosenIdx);
                // Seçilən bölməni dərhal aktivləşdir
                const targetEl = items[chosenIdx];
                if (targetEl) {
                    setTimeout(() => {
                        if (targetEl.tagName === "A" && targetEl.href) {
                            window.location.href = targetEl.href;
                        } else if (typeof targetEl.click === "function") {
                            suppressNextClick = false;
                            targetEl.click();
                        }
                    }, 90);
                }
            }
        }

        nav.addEventListener("touchstart", (e) => {
            if (!e.touches || !e.touches.length) return;
            onStart(e.touches[0].clientX, e.touches[0].clientY);
        }, { passive: true });

        nav.addEventListener("touchmove", (e) => {
            if (!e.touches || !e.touches.length) return;
            onMove(e.touches[0].clientX, e.touches[0].clientY, e);
        }, { passive: false });

        nav.addEventListener("touchend", onEnd, { passive: true });
        nav.addEventListener("touchcancel", onEnd, { passive: true });

        // Masaüstü mobil simulyatoru üçün mouse dəstəyi
        nav.addEventListener("mousedown", (e) => onStart(e.clientX, e.clientY));
        window.addEventListener("mousemove", (e) => onMove(e.clientX, e.clientY, e));
        window.addEventListener("mouseup", onEnd);

        // Normal klikdə də şüşə hap həmin tab-a axıcı sürüşsün
        items.forEach((it, idx) => {
            it.addEventListener("click", (e) => {
                if (suppressNextClick) {
                    e.preventDefault();
                    e.stopPropagation();
                    return;
                }
                snapToResting(idx);
            }, true);
        });

        window.addEventListener("resize", () => snapToResting(activeIndex));
        setTimeout(() => snapToResting(activeIndex), 120);
    }

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", setup);
    } else {
        setup();
    }
})();
