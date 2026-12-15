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

    const li = document.createElement("li");

    li.innerHTML = `
        <div class="info">
            <strong>${name}</strong>
            <div class="coords">Lat: ${lat}, Lng: ${lng}</div>
            ${description ? `<div class="description">${description}</div>` : ""}
            ${photo_url ? `<img src="${photo_url}" class="photo"/>` : ""}
        </div>
        <div class="actions">
            <button class="delete-btn" data-id="">❌</button>
            <button class="go-map-btn" data-lat="${lat}" data-lng="${lng}">🗺️ Xəritədə göstər</button>
        </div>
    `;

    // Yeni düymələri event ilə bağla
    li.querySelector(".delete-btn").addEventListener("click", (e) => {
        alert("Favorit silmək üçün əvvəlcə backenddə id olmalıdır!");
    });

    li.querySelector(".go-map-btn").addEventListener("click", () => {
        window.location.href = `/locations/map/?lat=${lat}&lng=${lng}`;
    });

    ul.appendChild(li);
}
