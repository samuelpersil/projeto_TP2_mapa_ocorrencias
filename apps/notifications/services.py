"""Serviços de disparo de notificações e registro de buscas.

Responsável pelo Módulo 4: Renato Gabriel Lima da Silva.
"""

from typing import Any

from apps.notifications.models import SearchLog


def notify_incident_status_change(incident: Any, new_status: str) -> int:
    """Cria notificações para todos os inscritos quando o status muda."""
    # --------------------------------------------------------------------------
    # SPRINT 2 - PASSO 5 (Historieta 4): Disparo por Mudança de Status
    # ORIENTAÇÃO TDD: Testar em tests/notifications/test_services.py que todos
    # os usuários inscritos recebem exatamente uma Notification ao mudar status.
    # NOTAS DE IMPLEMENTAÇÃO: Consultar IncidentSubscription e usar bulk_create
    # em Notification para eficiência. Retornar quantidade criada.
    # --------------------------------------------------------------------------
    raise NotImplementedError("TODO: Implementar seguindo TDD")


def notify_area_subscribers(incident: Any) -> int:
    """Notifica usuários que monitoram a área onde a ocorrência foi criada."""
    # --------------------------------------------------------------------------
    # SPRINT 2 - PASSO 6 (Historieta 4): Disparo por Proximidade Geográfica
    # ORIENTAÇÃO TDD: Testar cálculo de distância (Haversine) entre incident e
    # AreaSubscription, notificando apenas inscritos dentro de radius_km.
    # NOTAS DE IMPLEMENTAÇÃO: Implementar helper puro de distância Haversine em
    # quilômetros e criar Notification para os usuários elegíveis.
    # --------------------------------------------------------------------------
    raise NotImplementedError("TODO: Implementar seguindo TDD")


def log_search_query(
    user: Any,
    query_text: str,
    category_name: str = "",
) -> None:
    """Registra uma consulta realizada no mapa na tabela SearchLog."""

    query_normalizada = query_text.strip().lower()
    if not query_normalizada:
        return

    SearchLog.objects.create(
        user=user,
        query_text=query_normalizada,
        category_name=category_name
    )
