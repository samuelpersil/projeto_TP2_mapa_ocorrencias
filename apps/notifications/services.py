"""Serviços de disparo de notificações e registro de buscas.

Responsável pelo Módulo 4: Renato Gabriel Lima da Silva.
"""

import math
from typing import Any

from apps.notifications.models import AreaSubscription, IncidentSubscription, Notification, SearchLog

_EARTH_RADIUS_KM = 6371.0


def _haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Calculates the great-circle distance between two GPS points using the Haversine formula.

    Args:
        lat1 (float): Latitude of point 1 in decimal degrees.
            Precondition: ``-90 <= lat1 <= 90``.
        lng1 (float): Longitude of point 1 in decimal degrees.
            Precondition: ``-180 <= lng1 <= 180``.
        lat2 (float): Latitude of point 2 in decimal degrees.
            Precondition: ``-90 <= lat2 <= 90``.
        lng2 (float): Longitude of point 2 in decimal degrees.
            Precondition: ``-180 <= lng2 <= 180``.

    Returns:
        float: Distance in kilometres. Postcondition: ``result >= 0``.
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
    """Creates inbox notifications for all subscribers when an incident status changes.

    Queries all ``IncidentSubscription`` records for the given incident and
    bulk-creates one ``Notification`` per subscribed user. The incident itself is
    not modified by this function.

    Args:
        incident (Any): Persisted ``Incident`` instance whose status changed.
            Precondition: ``incident is not None and incident.pk is not None``.
        new_status (str): Human-readable new status label to embed in messages.
            Precondition: ``isinstance(new_status, str) and new_status``.

    Returns:
        int: Number of ``Notification`` objects created.
            Postcondition: ``result >= 0``.

    Raises:
        AssertionError: If preconditions on ``incident`` or ``new_status`` fail.
    """
    assert incident is not None and incident.pk is not None, "Incident deve estar persistido."
    assert isinstance(new_status, str) and new_status, "new_status deve ser string não vazia."

    subscriptions = IncidentSubscription.objects.filter(incident=incident).select_related("user")
    mensagem = f"A ocorrência '{incident.title}' mudou para o status: {new_status}."
    notificacoes = [
        Notification(user=sub.user, message=mensagem)
        for sub in subscriptions
    ]
    Notification.objects.bulk_create(notificacoes)
    created = len(notificacoes)
    assert created >= 0, "Número de notificações criadas deve ser não-negativo."
    return created


def notify_area_subscribers(incident: Any) -> int:
    """Notifies users monitoring a geographic area where a new incident was created.

    Uses the Haversine formula to calculate the distance between the incident
    coordinates and each ``AreaSubscription`` centre. Users whose subscribed
    radius covers the incident receive a ``Notification``.

    Args:
        incident (Any): Newly created ``Incident`` instance with valid ``latitude``
            and ``longitude``.
            Precondition: ``incident is not None and incident.pk is not None``.
            Precondition: ``incident.latitude`` and ``incident.longitude`` are
            valid WGS-84 coordinates.

    Returns:
        int: Number of ``Notification`` objects created.
            Postcondition: ``result >= 0``.

    Raises:
        AssertionError: If the preconditions on the incident are not met.
    """
    assert incident is not None and incident.pk is not None, "Incident deve estar persistido."
    assert incident.latitude is not None and incident.longitude is not None, (
        "Incident deve ter coordenadas válidas."
    )

    area_subs = AreaSubscription.objects.select_related("user").all()
    notificacoes = []
    for sub in area_subs:
        distancia = _haversine_km(
            sub.center_lat, sub.center_lng, incident.latitude, incident.longitude
        )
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
    """Logs a map search query to the SearchLog table.

    Normalises the query text (strips whitespace, lowercases) before persisting.
    Empty queries after normalisation are silently ignored.

    Args:
        user (Any): Authenticated or anonymous user performing the search.
            May be ``None`` for anonymous sessions.
        query_text (str): Raw search string entered by the user.
            Precondition: ``isinstance(query_text, str)``.
        category_name (str): Optional category filter applied alongside the text
            query. Defaults to ``""``.

    Returns:
        None: The function persists the log entry and returns nothing.
    """
    assert isinstance(query_text, str), "query_text deve ser string."
    query_normalizada = query_text.strip().lower()
    if not query_normalizada:
        return

    SearchLog.objects.create(user=user, query_text=query_normalizada, category_name=category_name)
