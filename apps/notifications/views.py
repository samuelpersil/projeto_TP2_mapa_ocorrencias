"""Views de caixa de entrada e inscrições de acompanhamento.

Responsável pelo Módulo 4: Renato Gabriel Lima da Silva.
"""

from django.contrib.auth.decorators import login_required
from django.db import IntegrityError
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_POST

from apps.incidents.models import Incident
from apps.notifications.models import AreaSubscription, IncidentSubscription, Notification


@login_required
def inbox_view(request: HttpRequest) -> HttpResponse:
    """Displays the authenticated user's notification inbox.

    Retrieves all ``Notification`` objects for ``request.user``, ordered newest
    first, and renders them in ``notifications/inbox.html``.

    Args:
        request (HttpRequest): Authenticated HTTP GET request.
            Precondition: ``request.user.is_authenticated``.

    Returns:
        HttpResponse: Rendered inbox page (HTTP 200).
            Postcondition: Template ``notifications/inbox.html`` is rendered with
            context key ``notifications`` containing the user's notifications.
    """
    assert request.user.is_authenticated, "Usuário deve estar autenticado."

    notificacoes = Notification.objects.filter(user=request.user).order_by("-created_at")
    # Mark all as read
    notificacoes.filter(is_read=False).update(is_read=True)
    return render(
        request,
        "notifications/inbox.html",
        {"notifications": notificacoes},
    )


@login_required
@require_POST
def subscribe_incident_view(request: HttpRequest, incident_id: int) -> JsonResponse:
    """Toggles subscription (follow/unfollow) for a specific incident.

    If the user is not yet subscribed, creates an ``IncidentSubscription``.
    If already subscribed, removes it. Returns the new subscription state.

    Args:
        request (HttpRequest): Authenticated HTTP POST request.
            Precondition: ``request.user.is_authenticated``.
        incident_id (int): Primary key of the ``Incident`` to follow/unfollow.
            Precondition: ``incident_id > 0`` and incident must exist.

    Returns:
        JsonResponse: JSON object ``{"subscribed": <bool>}`` reflecting the new
            state (HTTP 200).
            Postcondition: Exactly one ``IncidentSubscription`` exists or none
            for the ``(user, incident)`` pair after the call.
    """
    assert request.user.is_authenticated, "Usuário deve estar autenticado."
    assert incident_id > 0, "incident_id deve ser positivo."

    incident = get_object_or_404(Incident, pk=incident_id)
    try:
        sub, created = IncidentSubscription.objects.get_or_create(
            user=request.user,
            incident=incident,
        )
        if not created:
            sub.delete()
            return JsonResponse({"subscribed": False})
        return JsonResponse({"subscribed": True})
    except IntegrityError:
        return JsonResponse({"subscribed": True})


def _validate_area_params(
    label: str,
    center_lat: float,
    center_lng: float,
    radius_km: float,
) -> str:
    """Validates area subscription parameters and returns an error message or empty string.

    Args:
        label (str): Non-empty area label. Precondition: ``isinstance(label, str)``.
        center_lat (float): Latitude of area centre. Precondition: ``-90 <= center_lat <= 90``.
        center_lng (float): Longitude of area centre. Precondition: ``-180 <= center_lng <= 180``.
        radius_km (float): Coverage radius in kilometres. Precondition: ``radius_km > 0``.

    Returns:
        str: Empty string when all parameters are valid; human-readable error message otherwise.
    """
    if not label:
        return "O campo label é obrigatório."
    if not -90 <= center_lat <= 90:
        return "Latitude fora do intervalo [-90, 90]."
    if not -180 <= center_lng <= 180:
        return "Longitude fora do intervalo [-180, 180]."
    if radius_km <= 0:
        return "O raio deve ser maior que zero."
    return ""


@login_required
@require_POST
def subscribe_area_view(request: HttpRequest) -> JsonResponse:
    """Creates a geographic area subscription for the authenticated user.

    Expects POST body fields ``center_lat``, ``center_lng``, ``radius_km``,
    and ``label``. Validates that coordinates and radius are within legal
    bounds before persisting.

    Args:
        request (HttpRequest): Authenticated HTTP POST request with form fields:
            ``center_lat`` (float), ``center_lng`` (float),
            ``radius_km`` (float > 0), ``label`` (str, non-empty).
            Precondition: ``request.user.is_authenticated``.

    Returns:
        JsonResponse: ``{"id": <int>, "label": <str>}`` on success (HTTP 201),
            or ``{"error": <str>}`` on validation failure (HTTP 400).
            Postcondition: A new ``AreaSubscription`` record is persisted on
            success.
    """
    assert request.user.is_authenticated, "Usuário deve estar autenticado."

    try:
        center_lat = float(request.POST.get("center_lat", ""))
        center_lng = float(request.POST.get("center_lng", ""))
        radius_km = float(request.POST.get("radius_km", ""))
        label = request.POST.get("label", "").strip()
    except (ValueError, TypeError):
        return JsonResponse({"error": "Parâmetros numéricos inválidos."}, status=400)

    error = _validate_area_params(label, center_lat, center_lng, radius_km)
    if error:
        return JsonResponse({"error": error}, status=400)

    try:
        sub = AreaSubscription.objects.create(
            user=request.user,
            label=label,
            center_lat=center_lat,
            center_lng=center_lng,
            radius_km=radius_km,
        )
    except IntegrityError:
        return JsonResponse({"error": "Já existe uma inscrição com esse rótulo."}, status=409)

    assert sub.pk is not None, "AreaSubscription deve ter PK após criação."
    return JsonResponse({"id": sub.pk, "label": sub.label}, status=201)
