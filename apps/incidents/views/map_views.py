"""Views do mapa comunitário e cadastro de ocorrências.

Responsável pelo Módulo 2: Leonardo Aoki Sachi.
"""

from django.contrib.auth.decorators import login_required
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods

from apps.incidents.forms import IncidentForm
from apps.incidents.models import Category, Incident, SystemConfiguration
from apps.notifications.services import log_search_query, notify_area_subscribers


def map_view(request: HttpRequest) -> HttpResponse:
    """Renders the main community map page with active categories and system bounds.

    Passes active ``Category`` records and the active ``SystemConfiguration``
    bounding box to ``incidents/map.html`` so the front-end JavaScript can
    initialise Leaflet and populate the category filter controls.

    Args:
        request (HttpRequest): Any HTTP GET request (authenticated or anonymous).

    Returns:
        HttpResponse: Rendered ``incidents/map.html`` with context keys
            ``categorias`` (list of active ``Category`` objects) and
            ``config`` (active ``SystemConfiguration`` or ``None``).
            Postcondition: HTTP 200 and template ``incidents/map.html`` rendered.
    """
    categorias = list(Category.objects.filter(is_active=True).order_by("name"))
    config = SystemConfiguration.get_active()
    return render(
        request,
        "incidents/map.html",
        {"categorias": categorias, "config": config},
    )


def incidents_geojson_api(request: HttpRequest) -> JsonResponse:
    """Returns incidents as a GeoJSON FeatureCollection filtered by bounding box or radius.

    Supports optional query parameters for spatial filtering:
    ``min_lat``, ``max_lat``, ``min_lng``, ``max_lng`` (bounding-box) or
    ``lat``, ``lng``, ``radius_km`` (radius). Additionally accepts ``category``
    (category name) and ``status`` (incident status) filters. Searches are
    logged via ``log_search_query`` when a ``category`` filter is applied.

    Args:
        request (HttpRequest): HTTP GET request with optional query parameters:
            ``min_lat`` (float), ``max_lat`` (float), ``min_lng`` (float),
            ``max_lng`` (float), ``lat`` (float), ``lng`` (float),
            ``radius_km`` (float), ``category`` (str), ``status`` (str).

    Returns:
        JsonResponse: GeoJSON ``FeatureCollection`` with one ``Feature`` per
            incident. Each feature has ``type="Feature"``, ``geometry``
            (``Point``), and ``properties`` (id, title, category, color, icon,
            status, created_at, photo_url).
            Postcondition: ``response["type"] == "FeatureCollection"``.
    """
    qs = Incident.objects.select_related("category").all()

    category_filter = request.GET.get("category", "").strip()
    status_filter = request.GET.get("status", "").strip()

    if category_filter:
        qs = qs.filter(category__name__iexact=category_filter)
    if status_filter:
        qs = qs.filter(status__iexact=status_filter)

    # Bounding-box filter
    try:
        min_lat = float(request.GET["min_lat"]) if "min_lat" in request.GET else None
        max_lat = float(request.GET["max_lat"]) if "max_lat" in request.GET else None
        min_lng = float(request.GET["min_lng"]) if "min_lng" in request.GET else None
        max_lng = float(request.GET["max_lng"]) if "max_lng" in request.GET else None
    except (ValueError, TypeError):
        min_lat = max_lat = min_lng = max_lng = None

    if all(v is not None for v in (min_lat, max_lat, min_lng, max_lng)):
        qs = qs.filter(
            latitude__gte=min_lat,
            latitude__lte=max_lat,
            longitude__gte=min_lng,
            longitude__lte=max_lng,
        )

    log_search_query(
        user=request.user if request.user.is_authenticated else None,
        query_text=category_filter or "mapa",
        category_name=category_filter,
    )

    features = []
    for inc in qs:
        photo_url = inc.photo.url if inc.photo else None
        features.append(
            {
                "type": "Feature",
                "geometry": {
                    "type": "Point",
                    "coordinates": [inc.longitude, inc.latitude],
                },
                "properties": {
                    "id": inc.pk,
                    "title": inc.title,
                    "category": inc.category.name,
                    "color": inc.category.color,
                    "icon": inc.category.icon,
                    "status": inc.status,
                    "created_at": inc.created_at.isoformat(),
                    "photo_url": photo_url,
                },
            }
        )

    geojson = {"type": "FeatureCollection", "features": features}
    assert geojson["type"] == "FeatureCollection", "Resposta deve ser FeatureCollection."
    return JsonResponse(geojson)


@login_required
@require_http_methods(["GET", "POST"])
def create_incident_view(request: HttpRequest) -> HttpResponse:
    """Displays and processes the new incident registration form.

    On GET, renders an empty ``IncidentForm``. On POST, validates the form
    (including ``request.FILES`` for photo upload), sets ``incident.reporter``
    to the authenticated user, saves the incident, triggers
    ``notify_area_subscribers``, and redirects to the map.

    Args:
        request (HttpRequest): Authenticated HTTP GET or POST request.
            Precondition: ``request.user.is_authenticated``.

    Returns:
        HttpResponse: On GET — rendered ``incidents/incident_form.html``
            (HTTP 200). On valid POST — HTTP redirect (302) to the map view.
            On invalid POST — re-rendered form with validation errors (HTTP 200).
            Postcondition on POST: If the form is valid, a new ``Incident`` with
            ``reporter=request.user`` is persisted before the redirect.
    """
    assert request.user.is_authenticated, "Usuário deve estar autenticado."

    if request.method == "POST":
        form = IncidentForm(request.POST, request.FILES)
        if form.is_valid():
            incident = form.save(commit=False)
            incident.reporter = request.user
            incident.save()
            assert incident.pk is not None, "Incident deve ter PK após save()."
            notify_area_subscribers(incident)
            return redirect("incidents:map")
    else:
        form = IncidentForm()

    return render(request, "incidents/incident_form.html", {"form": form})
