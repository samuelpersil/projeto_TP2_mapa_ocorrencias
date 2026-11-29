/**
 * Inicialização do mapa comunitário Leaflet.js + OpenStreetMap
 * e carregamento dinâmico de ocorrências via /api/incidents/.
 */

function getCookie(name) {
    const value = `; ${document.cookie}`;
    const parts = value.split(`; ${name}=`);
    if (parts.length === 2) {
        return parts.pop().split(";").shift();
    }
    return "";
}

function escapeHtml(text) {
    const div = document.createElement("div");
    div.textContent = text ?? "";
    return div.innerHTML;
}

function buildPopupContent(props) {
    const title = escapeHtml(props.title);
    const category = escapeHtml(props.category);
    const status = escapeHtml(props.status);
    const csrfToken = escapeHtml(getCookie("csrftoken"));
    const photoHtml = props.photo_url
        ? `<img src="${escapeHtml(props.photo_url)}" alt="${title}" class="img-fluid rounded mb-2" style="max-height:120px;">`
        : "";

    return `
        <div class="incident-popup" style="min-width:200px;">
            <h6 class="mb-1 fw-bold">${title}</h6>
            <div class="small text-muted mb-2">${category} · <span class="badge bg-secondary">${status}</span></div>
            ${photoHtml}
            <div class="d-flex gap-1 mt-2">
                <form method="post" action="/${props.id}/confirmar/" class="d-inline">
                    <input type="hidden" name="csrfmiddlewaretoken" value="${csrfToken}">
                    <button type="submit" class="btn btn-outline-warning btn-sm">Ainda está lá</button>
                </form>
                <form method="post" action="/${props.id}/resolver/" class="d-inline">
                    <input type="hidden" name="csrfmiddlewaretoken" value="${csrfToken}">
                    <button type="submit" class="btn btn-outline-success btn-sm">Já foi resolvido</button>
                </form>
            </div>
        </div>
    `;
}

function initCommunityMap() {
    const mapElement = document.getElementById("map");
    if (!mapElement || typeof L === "undefined") {
        return;
    }

    // Coordenadas iniciais centradas no Distrito Federal
    const map = L.map("map").setView([-15.7942, -47.8822], 12);

    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
        maxZoom: 19,
        attribution: "&copy; OpenStreetMap contributors",
    }).addTo(map);

    const markersLayer = L.layerGroup().addTo(map);

    async function loadIncidents(useBounds = false) {
        let url = "/api/incidents/";
        if (useBounds) {
            const bounds = map.getBounds();
            const params = new URLSearchParams({
                min_lat: bounds.getSouth().toFixed(6),
                max_lat: bounds.getNorth().toFixed(6),
                min_lng: bounds.getWest().toFixed(6),
                max_lng: bounds.getEast().toFixed(6),
            });
            url = `${url}?${params.toString()}`;
        }

        try {
            const response = await fetch(url);
            if (!response.ok) {
                return;
            }
            const data = await response.json();
            markersLayer.clearLayers();

            (data.features || []).forEach((feature) => {
                const coords = feature.geometry && feature.geometry.coordinates;
                if (!Array.isArray(coords) || coords.length < 2) {
                    return;
                }
                const [lng, lat] = coords;
                const props = feature.properties || {};
                const marker = L.circleMarker([lat, lng], {
                    radius: 9,
                    color: "#ffffff",
                    weight: 2,
                    fillColor: props.color || "#0d6efd",
                    fillOpacity: 0.9,
                });
                marker.bindPopup(buildPopupContent(props));
                marker.addTo(markersLayer);
            });
        } catch (error) {
            console.error("Erro ao carregar ocorrências:", error);
        }
    }

    loadIncidents(false);
    map.on("moveend", () => loadIncidents(true));
}

if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initCommunityMap);
} else {
    initCommunityMap();
}
