/**
 * Inicialização do mapa comunitário Leaflet.js + OpenStreetMap,
 * agrupamento em bolhas (MarkerCluster), popups expansíveis e ações AJAX.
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

function buildPopupElement(props, getPopup) {
    const container = document.createElement("div");
    container.className = "incident-popup";

    let detailsOpen = false;

    function render() {
        const title = escapeHtml(props.title);
        const category = escapeHtml(props.category);
        const status = escapeHtml(props.status);
        const description = props.description && props.description.trim()
            ? escapeHtml(props.description)
            : "Sem descrição adicional";
        const createdAt = escapeHtml(props.created_at || "-");
        const confirmCount = Number(props.confirm_count ?? 0);
        const resolveCount = Number(props.resolve_count ?? 0);
        const isConfirmActive = props.user_vote === "AINDA_ESTA_LA";
        const isResolveActive = props.user_vote === "JA_FOI_RESOLVIDO";
        const isSubscribed = Boolean(props.is_subscribed);

        const confirmBtnClass = isConfirmActive
            ? "btn btn-warning text-dark fw-semibold btn-sm flex-fill"
            : "btn btn-outline-warning btn-sm flex-fill";
        const resolveBtnClass = isResolveActive
            ? "btn btn-success fw-semibold btn-sm flex-fill"
            : "btn btn-outline-success btn-sm flex-fill";
        const subscribeBtnClass = isSubscribed
            ? "btn btn-primary btn-sm w-100 mt-2 fw-semibold"
            : "btn btn-outline-primary btn-sm w-100 mt-2";

        const photoHtml = props.photo_url
            ? `<img src="${escapeHtml(props.photo_url)}" alt="${title}" class="img-fluid" style="width: 100%; max-height: 140px; object-fit: cover; border-radius: 6px; margin-bottom: 8px;">`
            : "";

        container.innerHTML = `
            <h6 class="mb-1 fw-bold">${title}</h6>
            <div class="small text-muted mb-2">
                <span class="badge bg-light text-dark border">${category}</span>
                <span class="badge bg-secondary js-status-badge">${status}</span>
            </div>
            ${photoHtml}
            <div class="d-flex gap-1 mt-2">
                <button type="button" class="${confirmBtnClass} js-vote-confirm">
                    ${isConfirmActive ? "&#10003; " : ""}Ainda está lá
                </button>
                <button type="button" class="${resolveBtnClass} js-vote-resolve">
                    ${isResolveActive ? "&#10003; " : ""}Já foi resolvido
                </button>
            </div>
            <div class="js-feedback-msg small mt-1"></div>
            <button type="button" class="btn btn-outline-secondary btn-sm w-100 mt-2 js-toggle-details">
                ${detailsOpen ? "Ocultar detalhes" : "Mais detalhes"}
            </button>
            <div class="js-details-panel ${detailsOpen ? "" : "d-none"} mt-2 pt-2 border-top small">
                <p class="mb-1"><strong>Descrição:</strong> ${description}</p>
                <p class="mb-1"><strong>Data de registro:</strong> ${createdAt}</p>
                <p class="mb-1">
                    <strong>Total de feedbacks:</strong>
                    <span class="badge bg-warning text-dark">Ainda está lá: ${confirmCount}</span>
                    <span class="badge bg-success">Resolvido: ${resolveCount}</span>
                </p>
                <button type="button" class="${subscribeBtnClass} js-toggle-subscribe">
                    ${isSubscribed ? "&#10003; Acompanhando" : "Acompanhar ocorrência"}
                </button>
            </div>
        `;

        const feedbackEl = container.querySelector(".js-feedback-msg");

        function setFeedback(message, variant = "secondary") {
            if (!feedbackEl || !message) {
                return;
            }
            feedbackEl.innerHTML = `<span class="badge bg-${variant} text-wrap">${escapeHtml(message)}</span>`;
            const popup = getPopup();
            if (popup) {
                popup.update();
            }
        }

        async function submitVote(endpoint) {
            try {
                const response = await fetch(endpoint, {
                    method: "POST",
                    headers: {
                        "X-CSRFToken": getCookie("csrftoken"),
                        "Accept": "application/json",
                        "X-Requested-With": "XMLHttpRequest",
                    },
                });
                if (response.status === 401) {
                    setFeedback("Faça login para registrar seu voto.", "danger");
                    return;
                }
                const data = await response.json();
                if (data.status) {
                    props.status = data.status;
                }
                if (typeof data.confirm_count === "number") {
                    props.confirm_count = data.confirm_count;
                }
                if (typeof data.resolve_count === "number") {
                    props.resolve_count = data.resolve_count;
                }
                if (data.user_vote !== undefined) {
                    props.user_vote = data.user_vote;
                }

                render();
                if (response.ok) {
                    setFeedback(data.message || "Voto registrado com sucesso.", "success");
                } else if (response.status === 409) {
                    const cooldownSuffix = data.cooldown_remaining_minutes > 0
                        ? ` (aguarde ${data.cooldown_remaining_minutes} min)`
                        : "";
                    setFeedback(
                        (data.message || "Voto já registrado.") + cooldownSuffix,
                        "info",
                    );
                } else {
                    setFeedback(data.error || "Não foi possível registrar o voto.", "danger");
                }
            } catch (error) {
                console.error("Erro ao enviar voto:", error);
                setFeedback("Erro de comunicação com o servidor.", "danger");
            }
        }

        const confirmBtn = container.querySelector(".js-vote-confirm");
        const resolveBtn = container.querySelector(".js-vote-resolve");
        const detailsBtn = container.querySelector(".js-toggle-details");
        const subscribeBtn = container.querySelector(".js-toggle-subscribe");

        if (confirmBtn) {
            confirmBtn.addEventListener("click", (e) => {
                e.preventDefault();
                e.stopPropagation();
                submitVote(`/${props.id}/confirmar/`);
            });
        }
        if (resolveBtn) {
            resolveBtn.addEventListener("click", (e) => {
                e.preventDefault();
                e.stopPropagation();
                submitVote(`/${props.id}/resolver/`);
            });
        }
        if (detailsBtn) {
            detailsBtn.addEventListener("click", (e) => {
                e.preventDefault();
                e.stopPropagation();
                detailsOpen = !detailsOpen;
                render();
                const popup = getPopup();
                if (popup) {
                    popup.update();
                }
            });
        }
        if (subscribeBtn) {
            subscribeBtn.addEventListener("click", async (e) => {
                e.preventDefault();
                e.stopPropagation();
                try {
                    const response = await fetch(`/notifications/seguir/ocorrencia/${props.id}/`, {
                        method: "POST",
                        headers: {
                            "X-CSRFToken": getCookie("csrftoken"),
                            "Accept": "application/json",
                            "X-Requested-With": "XMLHttpRequest",
                        },
                    });
                    if (response.status === 401 || response.redirected) {
                        setFeedback("Faça login para acompanhar esta ocorrência.", "danger");
                        return;
                    }
                    if (!response.ok) {
                        setFeedback("Não foi possível atualizar o acompanhamento.", "danger");
                        return;
                    }
                    const data = await response.json();
                    props.is_subscribed = Boolean(data.subscribed);
                    render();
                    setFeedback(
                        props.is_subscribed
                            ? "Você está acompanhando esta ocorrência."
                            : "Acompanhamento removido.",
                        props.is_subscribed ? "primary" : "secondary",
                    );
                } catch (error) {
                    console.error("Erro ao acompanhar ocorrência:", error);
                    setFeedback("Erro de comunicação com o servidor.", "danger");
                }
            });
        }
    }

    render();
    return container;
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

    let markersLayer;
    if (typeof L.markerClusterGroup === "function") {
        markersLayer = L.markerClusterGroup({
            disableClusteringAtZoom: 16,
            spiderfyOnMaxZoom: true,
            maxClusterRadius: 45,
            showCoverageOnHover: false,
            zoomToBoundsOnClick: false,
            iconCreateFunction: (cluster) => {
                const count = cluster.getChildCount();
                const size = count >= 100 ? 48 : count >= 10 ? 40 : 34;
                return L.divIcon({
                    html: `<span>${count}</span>`,
                    className: "custom-cluster-bubble",
                    iconSize: L.point(size, size),
                });
            },
        });
        markersLayer.on("clusterclick", (event) => {
            const cluster = event.layer;
            const targetZoom = Math.min(Math.max(map.getZoom() + 2, 16), 18);
            map.setView(cluster.getLatLng(), targetZoom, { animate: true });
        });
        markersLayer.addTo(map);
    } else {
        markersLayer = L.layerGroup().addTo(map);
    }

    async function loadIncidents(useBounds = false) {
        if (useBounds && map._popup && map._popup.isOpen()) {
            return;
        }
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
                    radius: 12,
                    color: "#ffffff",
                    weight: 2,
                    fillColor: props.color || "#0d6efd",
                    fillOpacity: 0.9,
                    bubblingMouseEvents: false,
                });
                const popupEl = buildPopupElement(props, () => marker.getPopup());
                marker.bindPopup(popupEl);
                marker.on("popupopen", () => {
                    L.DomEvent.disableClickPropagation(popupEl);
                    L.DomEvent.disableScrollPropagation(popupEl);
                });
                marker.on("click", (e) => {
                    L.DomEvent.stopPropagation(e);
                    marker.openPopup();
                });
                marker.addTo(markersLayer);
            });
        } catch (error) {
            console.error("Erro ao carregar ocorrências:", error);
        }
    }

    loadIncidents(false);
    map.on("moveend", () => loadIncidents(true));
    initAreaSelectionMode(map, mapElement);
}

function initAreaSelectionMode(map, mapElement) {
    const createBtn = document.getElementById("btn-create-area");
    const overlay = document.getElementById("area-selection-overlay");
    const circleEl = document.getElementById("area-selection-circle");
    const actionBar = document.getElementById("area-selection-bar");
    const radiusBadge = document.getElementById("area-radius-badge");
    const labelInput = document.getElementById("area-label-input");
    const saveBtn = document.getElementById("btn-save-area");
    const cancelBtn = document.getElementById("btn-cancel-area");
    const errorEl = document.getElementById("area-selection-error");
    const toastEl = document.getElementById("area-toast");

    if (!createBtn || !overlay || !circleEl || !actionBar) {
        return;
    }

    const isAuthenticated = mapElement.dataset.authenticated === "true";
    const loginUrl = mapElement.dataset.loginUrl || "/accounts/login/";
    const subscribeAreaUrl = mapElement.dataset.subscribeAreaUrl || "/notifications/seguir/area/";
    let isSelectionActive = false;

    function calculateRadiusKm() {
        const centerLatLng = map.getCenter();
        const centerPoint = map.latLngToContainerPoint(centerLatLng);
        const radiusPx = (circleEl.offsetWidth || 220) / 2;
        const edgeLatLng = map.containerPointToLatLng(
            L.point(centerPoint.x + radiusPx, centerPoint.y),
        );
        return Math.max(0.1, map.distance(centerLatLng, edgeLatLng) / 1000);
    }

    function updateRadiusBadge() {
        if (!radiusBadge) {
            return;
        }
        const radiusKm = calculateRadiusKm();
        radiusBadge.textContent = `Raio: ${radiusKm.toFixed(1)} km`;
    }

    function showError(message) {
        if (!errorEl) {
            return;
        }
        errorEl.textContent = message;
        errorEl.classList.remove("d-none");
    }

    function clearError() {
        if (!errorEl) {
            return;
        }
        errorEl.textContent = "";
        errorEl.classList.add("d-none");
    }

    function showToast(message) {
        if (!toastEl) {
            return;
        }
        toastEl.textContent = message;
        toastEl.classList.remove("d-none");
        window.setTimeout(() => {
            toastEl.classList.add("d-none");
        }, 4000);
    }

    function enterSelectionMode() {
        if (!isAuthenticated) {
            window.location.href = `${loginUrl}?next=/`;
            return;
        }
        isSelectionActive = true;
        createBtn.classList.add("d-none");
        overlay.classList.remove("d-none");
        actionBar.classList.remove("d-none");
        clearError();
        updateRadiusBadge();
    }

    function exitSelectionMode() {
        isSelectionActive = false;
        overlay.classList.add("d-none");
        actionBar.classList.add("d-none");
        createBtn.classList.remove("d-none");
        if (labelInput) {
            labelInput.value = "";
        }
        clearError();
    }

    createBtn.addEventListener("click", enterSelectionMode);
    if (cancelBtn) {
        cancelBtn.addEventListener("click", exitSelectionMode);
    }

    map.on("move zoom moveend zoomend", () => {
        if (isSelectionActive) {
            updateRadiusBadge();
        }
    });

    if (saveBtn) {
        saveBtn.addEventListener("click", async () => {
            clearError();
            const center = map.getCenter();
            const radiusKm = Number(calculateRadiusKm().toFixed(2));
            const label = (labelInput ? labelInput.value.trim() : "") || "Área monitorada";

            saveBtn.disabled = true;
            try {
                const response = await fetch(subscribeAreaUrl, {
                    method: "POST",
                    headers: {
                        "Content-Type": "application/json",
                        "X-CSRFToken": getCookie("csrftoken"),
                        "Accept": "application/json",
                        "X-Requested-With": "XMLHttpRequest",
                    },
                    body: JSON.stringify({
                        center_lat: Number(center.lat.toFixed(6)),
                        center_lng: Number(center.lng.toFixed(6)),
                        radius_km: radiusKm,
                        label,
                    }),
                });
                const data = await response.json();
                if (!response.ok) {
                    showError(data.error || "Não foi possível salvar a área de interesse.");
                    return;
                }
                exitSelectionMode();
                L.circle([data.center_lat, data.center_lng], {
                    radius: data.radius_km * 1000,
                    color: "#dc3545",
                    weight: 1.5,
                    fillColor: "#dc3545",
                    fillOpacity: 0.08,
                }).addTo(map);
                showToast(data.message || "Área de interesse salva com sucesso!");
            } catch (error) {
                console.error("Erro ao salvar área de interesse:", error);
                showError("Erro de comunicação com o servidor.");
            } finally {
                saveBtn.disabled = false;
            }
        });
    }
}

if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initCommunityMap);
} else {
    initCommunityMap();
}
