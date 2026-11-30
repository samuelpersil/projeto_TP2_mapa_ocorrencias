"""Serviços de disparo de notificações e registro de buscas.

Responsável pelo Módulo 4: Renato Gabriel Lima da Silva.
"""

import math
from typing import Any

from apps.notifications.models import AreaSubscription, IncidentSubscription, Notification, SearchLog

_EARTH_RADIUS_KM = 6371.0


def _haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Calcula a distância ortodrômica entre dois pontos GPS usando a fórmula de Haversine.

    Args:
        lat1 (float): Latitude do ponto 1 em graus decimais.
            Precondition: ``-90 <= lat1 <= 90``.
        lng1 (float): Longitude do ponto 1 em graus decimais.
            Precondition: ``-180 <= lng1 <= 180``.
        lat2 (float): Latitude do ponto 2 em graus decimais.
            Precondition: ``-90 <= lat2 <= 90``.
        lng2 (float): Longitude do ponto 2 em graus decimais.
            Precondition: ``-180 <= lng2 <= 180``.

    Returns:
        float: Distância em quilômetros. Postcondition: ``result >= 0``.
    """
    assert -90 <= lat1 <= 90, f"lat1 fora do intervalo: {lat1}"
    assert -90 <= lat2 <= 90, f"lat2 fora do intervalo: {lat2}"
    assert -180 <= lng1 <= 180, f"lng1 fora do intervalo: {lng1}"
    assert -180 <= lng2 <= 180, f"lng2 fora do intervalo: {lng2}"

    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lng2 - lng1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    distance = 2 * _EARTH_RADIUS_KM * math.asin(math.sqrt(a))

    assert distance >= 0, "Distância Haversine deve ser não-negativa."
    return distance


def notify_incident_status_change(incident: Any, new_status: str) -> int:
    """Cria notificações na caixa de entrada dos inscritos quando o status muda.

    Consulta todas as inscrições em ``IncidentSubscription`` para a ocorrência
    informada e cria em lote uma ``Notification`` por usuário inscrito. A
    ocorrência em si não é alterada por esta função.

    Args:
        incident (Any): Instância persistida de ``Incident`` cujo status mudou.
            Precondition: ``incident is not None and incident.pk is not None``.
        new_status (str): Rótulo legível do novo status para incluir na mensagem.
            Precondition: ``isinstance(new_status, str) and new_status``.

    Returns:
        int: Quantidade de instâncias ``Notification`` criadas.
            Postcondition: ``result >= 0``.

    Raises:
        AssertionError: Se as pré-condições sobre ``incident`` ou ``new_status``
            falharem.
    """
    assert incident is not None and incident.pk is not None, "Incident deve estar persistido."
    assert isinstance(new_status, str) and new_status, "new_status deve ser string não vazia."

    subscriptions = IncidentSubscription.objects.filter(incident=incident).select_related("user")
    mensagem = f"A ocorrência '{incident.title}' mudou para o status: {new_status}."
    existing_user_ids = set(
        Notification.objects.filter(
            user_id__in=[sub.user_id for sub in subscriptions],
            message=mensagem,
        ).values_list("user_id", flat=True)
    )
    notificacoes = [
        Notification(user=sub.user, message=mensagem)
        for sub in subscriptions
        if sub.user_id not in existing_user_ids
    ]
    Notification.objects.bulk_create(notificacoes)
    created = len(notificacoes)
    assert created >= 0, "Número de notificações criadas deve ser não-negativo."
    return created


def notify_area_subscribers(incident: Any) -> int:
    """Notifica usuários que monitoram uma área geográfica onde surgiu nova ocorrência.

    Usa a fórmula de Haversine para calcular a distância entre as coordenadas da
    ocorrência e o centro de cada ``AreaSubscription``. Usuários cujo raio
    cobre a ocorrência recebem uma ``Notification``.

    Args:
        incident (Any): Instância recém-criada de ``Incident`` com ``latitude``
            e ``longitude`` válidas.
            Precondition: ``incident is not None and incident.pk is not None``.
            Precondition: ``incident.latitude`` e ``incident.longitude`` são
            coordenadas WGS-84 válidas.

    Returns:
        int: Quantidade de instâncias ``Notification`` criadas.
            Postcondition: ``result >= 0``.

    Raises:
        AssertionError: Se as pré-condições da ocorrência não forem satisfeitas.
    """
    assert incident is not None and incident.pk is not None, "Incident deve estar persistido."
    assert incident.latitude is not None and incident.longitude is not None, (
        "Incident deve ter coordenadas válidas."
    )

    area_subs = AreaSubscription.objects.select_related("user").all()
    notificacoes = []
    for sub in area_subs:
        distancia = _haversine_km(sub.center_lat, sub.center_lng, incident.latitude, incident.longitude)
        if distancia <= sub.radius_km:
            mensagem = (
                f"Nova ocorrência '{incident.title}' registrada na sua área monitorada "
                f"'{sub.label}' (a {distancia:.1f} km)."
            )
            notificacoes.append(Notification(user=sub.user, message=mensagem))

    Notification.objects.bulk_create(notificacoes)
    created = len(notificacoes)
    assert created >= 0, "Número de notificações criadas deve ser não-negativo."
    return created


def log_search_query(
    user: Any,
    query_text: str,
    category_name: str = "",
) -> None:
    """Registra uma consulta de busca no mapa na tabela ``SearchLog``.

    Normaliza o texto da busca (remove espaços nas extremidades e converte para
    minúsculas) antes de persistir. Consultas vazias após normalização são
    ignoradas silenciosamente.

    Args:
        user (Any): Usuário autenticado ou anônimo que realizou a busca.
            Pode ser ``None`` para sessões anônimas.
        query_text (str): Texto bruto digitado ou filtro aplicado pelo usuário.
            Precondition: ``isinstance(query_text, str)``.
        category_name (str): Filtro de categoria opcional aplicado junto à
            busca. Padrão ``""``.

    Returns:
        None: A função apenas persiste o registro de busca.
    """
    assert isinstance(query_text, str), "query_text deve ser string."
    query_normalizada = query_text.strip().lower()
    if not query_normalizada:
        return

    SearchLog.objects.create(user=user, query_text=query_normalizada, category_name=category_name)
