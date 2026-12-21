/* ==========================================================================
   Xankəndi — Rəsmi Azərbaycan Adları Xəritə Qatı & Mətn Normallaşdırması
   ========================================================================== */

const KHANKENDI_PLACES_AZ = [
    {
        name: "Zəfər meydanı",
        kind: "square",
        address: "Zəfər meydanı, Xankəndi, Azərbaycan",
        lat: 39.81613,
        lng: 46.74784,
        minZoom: 12,
    },
    {
        name: "Qarabağ Universiteti",
        kind: "landmark",
        address: "Qarabağ Universiteti, Xankəndi, Azərbaycan",
        lat: 39.82496,
        lng: 46.76205,
        minZoom: 13,
    },
    {
        name: "Xankəndi şəhər stadionu",
        kind: "landmark",
        address: "Xankəndi şəhər stadionu, Xankəndi, Azərbaycan",
        lat: 39.82112,
        lng: 46.75315,
        minZoom: 13,
    },
    {
        name: "Xankəndi Konqres Mərkəzi",
        kind: "landmark",
        address: "Abbasqulu Ağa Bakıxanov küç., Xankəndi",
        lat: 39.81836,
        lng: 46.75011,
        minZoom: 14,
    },
    {
        name: "Qarabağ Hotel",
        kind: "landmark",
        address: "Abbasqulu Ağa Bakıxanov küç., Xankəndi",
        lat: 39.81770,
        lng: 46.74990,
        minZoom: 14,
    },
    {
        name: "Azərbaycan prospekti",
        kind: "street",
        address: "Azərbaycan prospekti, Xankəndi",
        lat: 39.81650,
        lng: 46.75060,
        minZoom: 14,
    },
    {
        name: "Heydər Əliyev prospekti",
        kind: "street",
        address: "Heydər Əliyev prospekti, Xankəndi",
        lat: 39.81420,
        lng: 46.75240,
        minZoom: 14,
    },
    {
        name: "M. Ə. Rəsulzadə küçəsi",
        kind: "street",
        address: "Məhəmməd Əmin Rəsulzadə küçəsi, Xankəndi",
        lat: 39.81520,
        lng: 46.74840,
        minZoom: 15,
    },
    {
        name: "A. A. Bakıxanov küçəsi",
        kind: "street",
        address: "Abbasqulu Ağa Bakıxanov küçəsi, Xankəndi",
        lat: 39.81800,
        lng: 46.74950,
        minZoom: 15,
    },
    {
        name: "Nizami Gəncəvi küçəsi",
        kind: "street",
        address: "Nizami Gəncəvi küçəsi, Xankəndi",
        lat: 39.81950,
        lng: 46.75180,
        minZoom: 15,
    },
    {
        name: "Üzeyir Hacıbəyli küçəsi",
        kind: "street",
        address: "Üzeyir Hacıbəyli küçəsi, Xankəndi",
        lat: 39.82180,
        lng: 46.75550,
        minZoom: 15,
    },
    {
        name: "Zərifə Əliyeva küçəsi",
        kind: "street",
        address: "Zərifə Əliyeva küçəsi, Xankəndi",
        lat: 39.81720,
        lng: 46.74620,
        minZoom: 15,
    },
    {
        name: "Həsən Əliyev küçəsi",
        kind: "street",
        address: "Həsən Əliyev küçəsi, Xankəndi",
        lat: 39.82040,
        lng: 46.74900,
        minZoom: 15,
    },
    {
        name: "Şirin Mirzəyev küçəsi",
        kind: "street",
        address: "Şirin Mirzəyev küçəsi, Xankəndi",
        lat: 39.82320,
        lng: 46.75750,
        minZoom: 15,
    },
];

const KHANKENDI_NAME_REPLACEMENTS = [
    [/Stepanakert Republican Stadium/gi, "Xankəndi şəhər stadionu"],
    [/Artsakh State University/gi, "Qarabağ Universiteti"],
    [/Renaissance Square|Revival Square|Veratsnund Square/gi, "Zəfər meydanı"],
    [/Stepanakert|Степанакерт|Ստեփանակերտ/gi, "Xankəndi"],
    [/Khankendi/gi, "Xankəndi"],
    [/Nagorno-Karabakh|Artsakh|Нагорный Карабах|Арцах/gi, "Qarabağ, Azərbaycan"],
    [/Shushi|Шуши|Շուշի/gi, "Şuşa"],
    [/Askeran|Аскеран|Ասկերան/gi, "Əsgəran"],
    [/Khojaly|Ходжалы|Ivanyan/gi, "Xocalı"],
    [/Martakert|Мартакерт|Մարտակերտ/gi, "Ağdərə"],
    [/Martuni|Мартуни|Մարտունի/gi, "Xocavənd"],
    [/Berdzor|Бердзор|Բերձոր/gi, "Laçın"],
    [/Karvachar|Карвачар|Քարվաճառ/gi, "Kəlbəcər"],
];

window.normalizeAzerbaijaniPlaceText = function (text) {
    if (!text) return text;
    let out = String(text);
    for (const [pattern, replacement] of KHANKENDI_NAME_REPLACEMENTS) {
        out = out.replace(pattern, replacement);
    }
    return out;
};

window.initKhankendiAzLabels = function (mapInstance) {
    if (!mapInstance || !google?.maps?.marker?.AdvancedMarkerElement) return;

    const labelEntries = KHANKENDI_PLACES_AZ.map((item) => {
        const el = document.createElement("div");
        el.className = `khankendi-az-label kind-${item.kind}`;
        el.innerHTML = `<span class="kaz-dot"></span><span class="kaz-text">${item.name}</span>`;

        const marker = new google.maps.marker.AdvancedMarkerElement({
            map: null,
            position: { lat: item.lat, lng: item.lng },
            content: el,
            title: item.name,
            zIndex: item.kind === "street" ? 20 : 40,
        });

        el.addEventListener("click", (ev) => {
            ev.stopPropagation();
            if (typeof suppressNextMapClick !== "undefined") {
                suppressNextMapClick = true;
            }
            mapInstance.panTo({ lat: item.lat, lng: item.lng });
            if (mapInstance.getZoom() < 15) {
                mapInstance.setZoom(15);
            }
            const sidebar = document.getElementById("sidebar");
            const nameEl = document.getElementById("place-name");
            const addressEl = document.getElementById("place-address");
            const coordsEl = document.getElementById("place-coords");
            const phoneEl = document.getElementById("place-phone");
            const photosDiv = document.getElementById("place-photos");
            const badgesDiv = document.getElementById("spot-badges");
            const descEl = document.getElementById("spot-description");
            const checkinBtn = document.getElementById("sidebar-checkin-btn");
            if (sidebar && nameEl && addressEl && coordsEl) {
                sidebar.style.display = "block";
                if (photosDiv) photosDiv.innerHTML = "";
                if (badgesDiv) {
                    badgesDiv.style.display = "flex";
                    badgesDiv.innerHTML = `<span class="spot-pill">Xankəndi · Rəsmi ad</span>`;
                }
                if (descEl) descEl.style.display = "none";
                if (checkinBtn) checkinBtn.style.display = "none";
                if (phoneEl) phoneEl.textContent = "";
                nameEl.textContent = item.name;
                addressEl.textContent = item.address;
                coordsEl.textContent = `${item.lat.toFixed(6)}, ${item.lng.toFixed(6)}`;
            }
        });

        return { marker, item };
    });

    function syncVisibility() {
        const z = mapInstance.getZoom() || 0;
        for (const entry of labelEntries) {
            const shouldShow = z >= entry.item.minZoom;
            entry.marker.map = shouldShow ? mapInstance : null;
        }
    }

    mapInstance.addListener("zoom_changed", syncVisibility);
    syncVisibility();
};
