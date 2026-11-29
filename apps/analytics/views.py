"""Views do painel de estatísticas e API do mapa de calor.

Responsável pelo Módulo 5: Samuel Pereira da Silveira (Product Owner).
"""

from django.contrib.admin.views.decorators import staff_member_required
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import render

from apps.analytics import services
from apps.incidents.models import Incident
from apps.notifications.models import SearchLog

# Frequências aceitas em ?freq= (diária ou semanal); qualquer outra vira "D".
_FREQUENCIAS_VALIDAS = {"D", "W"}
_FREQUENCIA_PADRAO = "D"


@staff_member_required
def analytics_dashboard_view(request: HttpRequest) -> HttpResponse:
    """Renderiza o painel administrativo de estatísticas com Pandas.

    Só administradores (is_staff) acessam; os demais vão para o login do admin.
    O parâmetro ?freq=W troca a evolução temporal de diária para semanal.
    """
    freq = request.GET.get("freq", _FREQUENCIA_PADRAO)
    if freq not in _FREQUENCIAS_VALIDAS:
        freq = _FREQUENCIA_PADRAO

    incidentes = Incident.objects.all()
    contexto = {
        "summary": services.compute_incidents_by_category_and_region(incidentes),
        "temporal_evolution": services.compute_temporal_evolution(
            incidentes, freq=freq
        ),
        "active_users": services.compute_active_users_per_day(incidentes),
        "top_queries": services.compute_top_search_queries(SearchLog.objects.all()),
        "freq": freq,
    }
    return render(request, "analytics/dashboard.html", contexto)


def heatmap_data_api(request: HttpRequest) -> JsonResponse:
    """Retorna coordenadas [lat, lng, intensity] em JSON para o Leaflet.heat."""
    # --------------------------------------------------------------------------
    # SPRINT 3 - PASSO 7 (Historieta 5): Endpoint JSON do Mapa de Calor
    # ORIENTAÇÃO TDD: Testar retorno JSON com chave 'points' contendo lista de
    # triplas numéricas [lat, lng, intensity].
    # NOTAS DE IMPLEMENTAÇÃO: Filtrar ocorrências por período/categoria opcionais
    # e delegar a generate_heatmap_coordinates().
    # --------------------------------------------------------------------------
    raise NotImplementedError("TODO: Implementar seguindo TDD")
