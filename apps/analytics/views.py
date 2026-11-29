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
from apps.incidents.views.utils import apply_incident_filters
from apps.notifications.models import SearchLog


def analytics_dashboard_view(request: HttpRequest) -> HttpResponse:
    """Renderiza o painel de estatísticas com KPIs agregados via Pandas.

    Executa os pipelines analíticos de ``analytics.services`` e envia os
    resultados para ``analytics/dashboard.html``. Não exige autenticação para
    permitir visualização por gestores e avaliadores.

    Args:
        request (HttpRequest): Qualquer requisição HTTP GET.

    Returns:
        HttpResponse: Página ``analytics/dashboard.html`` renderizada com as
            chaves de contexto ``stats``, ``temporal``, ``active_users``,
            ``top_queries`` e ``heatmap_url``.
            Postcondition: HTTP 200 e template ``analytics/dashboard.html``
            renderizado.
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
    """Retorna triplas de coordenadas do mapa de calor em JSON para o Leaflet.heat.

    Aceita os parâmetros opcionais ``category`` (str) e ``status`` (str) para
    pré-filtrar ocorrências antes de gerar os pontos de intensidade.

    Args:
        request (HttpRequest): Requisição HTTP GET com parâmetros opcionais
            ``category`` (str) e ``status`` (str).

    Returns:
        JsonResponse: ``{"points": [[lat, lng, intensity], ...]}`` em que cada
            tripla contém três valores ``float``.
            Postcondition: a chave ``"points"`` está sempre presente na resposta.
    """
    qs = Incident.objects.all()

    category_filter = request.GET.get("category", "").strip()
    status_filter = request.GET.get("status", "").strip()
    qs = apply_incident_filters(qs, category_filter, status_filter)

    points = generate_heatmap_coordinates(qs)
    assert isinstance(points, list), "points deve ser uma lista."
    return JsonResponse({"points": points})
