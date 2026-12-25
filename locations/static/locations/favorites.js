document.addEventListener("DOMContentLoaded", () => {

    // Sil düyməsi
    document.querySelectorAll(".delete-btn").forEach(btn => {
        btn.addEventListener("click", (e) => {
            const favId = btn.dataset.id;
            fetch(`/locations/remove-favorite/${favId}/`, {
                method: "DELETE",
                headers: {
                    "X-CSRFToken": getCookie("csrftoken")
                }
            })
            .then(response => response.json())
            .then(data => {
                if (data.status === "ok") {
                    const li = btn.closest("li");
                    li.remove();

                    if (document.querySelectorAll("ul li").length === 0) {
                        const ul = document.querySelector("ul");
                        const empty = document.createElement("li");
                        empty.id = "empty-message";
                        empty.textContent = "Hələ favorit yoxdur.";
                        ul.appendChild(empty);
                    }
                } else {
                    alert("Xəta baş verdi, silmək mümkün olmadı.");
                }
            })
            .catch(err => {
                console.error(err);
                alert("Xəta baş verdi, silmək mümkün olmadı.");
            });
        });
    });

    // Xəritədə göstər düyməsi
    document.querySelectorAll(".go-map-btn").forEach(btn => {
        btn.addEventListener("click", () => {
            const lat = btn.dataset.lat;
            const lng = btn.dataset.lng;
            if (lat && lng) {
                window.location.href = `/locations/map/?lat=${lat}&lng=${lng}`;
            }
        });
    });

});

// CSRF cookie funksiyası
function getCookie(name) {
    let cookieValue = null;
    if (document.cookie && document.cookie !== "") {
        const cookies = document.cookie.split(";"); 
        for (let i = 0; i < cookies.length; i++) {
            const cookie = cookies[i].trim(); 
            if (cookie.substring(0, name.length + 1) === (name + "=")) {
                cookieValue = decodeURIComponent(cookie.substring(name.length + 1));
                break;
            }
        }
    }
    return cookieValue;
}

// Dinamik favoriti əlavə etmək üçün funksiya (Sidebar map.js ilə inteqrasiya üçün)
function addFavoriteDynamic(name, lat, lng, description = "", photo_url = "") {
    const ul = document.querySelector("ul");
    const empty = document.getElementById("empty-message");
    if (empty) empty.remove();

    const safeLat = Number.isFinite(Number(lat)) ? String(Number(lat)) : "";
    const safeLng = Number.isFinite(Number(lng)) ? String(Number(lng)) : "";

    const li = document.createElement("li");

    const infoDiv = document.createElement("div");
    infoDiv.className = "info";

    const strong = document.createElement("strong");
    strong.textContent = name || "";
    infoDiv.appendChild(strong);

    const coordsDiv = document.createElement("div");
    coordsDiv.className = "coords";
    coordsDiv.textContent = `Lat: ${safeLat}, Lng: ${safeLng}`;
    infoDiv.appendChild(coordsDiv);

    if (description) {
        const descDiv = document.createElement("div");
        descDiv.className = "description";
        descDiv.textContent = description;
        infoDiv.appendChild(descDiv);
    }

    if (photo_url && /^(https?:\/\/|\/)/i.test(String(photo_url).trim())) {
        const img = document.createElement("img");
        img.src = String(photo_url).trim();
        img.className = "photo";
        img.alt = "";
        infoDiv.appendChild(img);
    }

    const actionsDiv = document.createElement("div");
    actionsDiv.className = "actions";

    const delBtn = document.createElement("button");
    delBtn.className = "delete-btn";
    delBtn.dataset.id = "";
    delBtn.textContent = "Sil";
    delBtn.addEventListener("click", () => {
        alert("Favorit silmək üçün əvvəlcə backenddə id olmalıdır!");
    });

    const goBtn = document.createElement("button");
    goBtn.className = "go-map-btn";
    goBtn.dataset.lat = safeLat;
    goBtn.dataset.lng = safeLng;
    goBtn.textContent = "Xəritədə göstər";
    goBtn.addEventListener("click", () => {
        window.location.href = `/locations/map/?lat=${encodeURIComponent(safeLat)}&lng=${encodeURIComponent(safeLng)}`;
    });

    actionsDiv.appendChild(delBtn);
    actionsDiv.appendChild(goBtn);

    li.appendChild(infoDiv);
    li.appendChild(actionsDiv);
    ul.appendChild(li);
}
