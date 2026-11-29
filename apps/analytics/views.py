"""Views do painel de estatísticas e API do mapa de calor.

Responsável pelo Módulo 5: Samuel Pereira da Silveira (Product Owner).
"""

from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import render

from apps.analytics.services import (
    compute_active_users_per_day,
    compute_incidents_by_category_and_region,
    compute_temporal_evolution,
    compute_top_search_queries,
    generate_heatmap_coordinates,
)
from apps.incidents.models import Incident
from apps.notifications.models import SearchLog


def analytics_dashboard_view(request: HttpRequest) -> HttpResponse:
    """Renders the analytics dashboard with aggregated KPIs computed by Pandas.

    Calls all five analytics pipeline functions from ``analytics.services`` and
    passes their results to ``analytics/dashboard.html``. No authentication is
    required so that administrators and educators can view statistics.

    Args:
        request (HttpRequest): Any HTTP GET request.

    Returns:
        HttpResponse: Rendered ``analytics/dashboard.html`` with context keys
            ``stats`` (category/region breakdown), ``temporal`` (daily series),
            ``active_users`` (daily unique reporters), ``top_queries`` (top-10
            search terms), and ``heatmap_url`` (URL of the heatmap JSON API).
            Postcondition: HTTP 200 and template ``analytics/dashboard.html``
            is rendered.
    """
    incidents_qs = Incident.objects.select_related("category").all()
    search_qs = SearchLog.objects.all()

    stats = compute_incidents_by_category_and_region(incidents_qs)
    temporal = compute_temporal_evolution(incidents_qs)
    active_users = compute_active_users_per_day(incidents_qs)
    top_queries = compute_top_search_queries(search_qs)

    return render(
        request,
        "analytics/dashboard.html",
        {
            "stats": stats,
            "temporal": temporal,
            "active_users": active_users,
            "top_queries": top_queries,
            "heatmap_url": "/analytics/api/heatmap/",
        },
    )


def heatmap_data_api(request: HttpRequest) -> JsonResponse:
    """Returns heatmap coordinate triplets as JSON for Leaflet.heat rendering.

    Accepts optional query parameters ``category`` (str) and ``status`` (str)
    to pre-filter incidents before generating the heatmap coordinates.

    Args:
        request (HttpRequest): HTTP GET request with optional query parameters
            ``category`` (str) and ``status`` (str).

    Returns:
        JsonResponse: ``{"points": [[lat, lng, intensity], ...]}`` where each
            triplet is a list of three ``float`` values.
            Postcondition: ``"points"`` key is always present in the response.
    """
    qs = Incident.objects.all()

    category_filter = request.GET.get("category", "").strip()
    status_filter = request.GET.get("status", "").strip()
    if category_filter:
        qs = qs.filter(category__name__iexact=category_filter)
    if status_filter:
        qs = qs.filter(status__iexact=status_filter)

    points = generate_heatmap_coordinates(qs)
    assert isinstance(points, list), "points deve ser uma lista."
    return JsonResponse({"points": points})
