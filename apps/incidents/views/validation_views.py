"""Views AJAX/JSON de validação comunitária de ocorrências.

Responsável pelo Módulo 3: Luan Vinicius do Nascimento Alves.
"""

from django.db import IntegrityError, transaction
from django.http import HttpRequest, JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.http import require_POST

from apps.incidents.models import Incident, IncidentValidation, SystemConfiguration


def get_confirm_threshold() -> int:
    """Returns the confirmation vote threshold from the active SystemConfiguration.

    Reads ``confirm_threshold`` from the active ``SystemConfiguration`` instance.
    Falls back to 3 when no active configuration exists.

    Returns:
        int: Minimum number of ``CONFIRM`` votes needed to transition an incident
            to ``CONFIRMADA``.
            Postcondition: ``result >= 1``.
    """
    config = SystemConfiguration.get_active()
    threshold = config.confirm_threshold if config is not None else 3
    assert threshold >= 1, "Limiar de confirmação deve ser ao menos 1."
    return threshold


def get_resolve_threshold() -> int:
    """Returns the resolution vote threshold from the active SystemConfiguration.

    Reads ``resolve_threshold`` from the active ``SystemConfiguration`` instance.
    Falls back to 3 when no active configuration exists.

    Returns:
        int: Minimum number of ``RESOLVE`` votes needed to transition an incident
            to ``RESOLVIDA``.
            Postcondition: ``result >= 1``.
    """
    config = SystemConfiguration.get_active()
    threshold = config.resolve_threshold if config is not None else 3
    assert threshold >= 1, "Limiar de resolução deve ser ao menos 1."
    return threshold


@require_POST
def confirm_incident_view(request: HttpRequest, incident_id: int) -> JsonResponse:
    """Registers an 'Ainda está lá' vote and transitions status when threshold is met.

    Creates an ``IncidentValidation`` record of type ``CONFIRM`` for the
    authenticated user. If the total number of ``CONFIRM`` votes reaches the
    active ``SystemConfiguration.confirm_threshold``, transitions the incident
    status to ``CONFIRMADA`` and triggers status-change notifications.

    Args:
        request (HttpRequest): Authenticated HTTP POST request.
            Precondition: ``request.user.is_authenticated`` (returns HTTP 401
            otherwise).
        incident_id (int): Primary key of the incident being confirmed.
            Precondition: ``incident_id > 0`` and incident must exist (returns
            HTTP 404 otherwise).

    Returns:
        JsonResponse: ``{"confirmacoes": <int>}`` (HTTP 200) on success, or
            ``{"error": "VOTO JA REGISTRADO"}`` (HTTP 409) on duplicate vote,
            or ``{"error": "AUTENTICACAO NECESSARIA"}`` (HTTP 401) for
            unauthenticated users.
            Postcondition: Exactly one ``IncidentValidation`` per ``(user,
            incident)`` pair is enforced by the unique constraint.
    """
    if not request.user.is_authenticated:
        return JsonResponse({"error": "AUTENTICACAO NECESSARIA"}, status=401)

    incident = get_object_or_404(Incident, pk=incident_id)

    try:
        with transaction.atomic():
            IncidentValidation.objects.create(
                incident=incident,
                user=request.user,
                vote_type=IncidentValidation.VoteType.CONFIRM,
            )
    except IntegrityError:
        return JsonResponse({"error": "VOTO JA REGISTRADO"}, status=409)

    total = incident.validations.filter(vote_type=IncidentValidation.VoteType.CONFIRM).count()
    if total >= get_confirm_threshold() and incident.status != Incident.Status.CONFIRMADA:
        incident.status = Incident.Status.CONFIRMADA
        incident.save(update_fields=["status"])
        try:
            from apps.notifications.services import notify_incident_status_change
            notify_incident_status_change(incident, Incident.Status.CONFIRMADA.label)
        except Exception:  # noqa: BLE001
            pass

    return JsonResponse({"confirmacoes": total})


@require_POST
def resolve_incident_view(request: HttpRequest, incident_id: int) -> JsonResponse:
    """Registers a 'Já foi resolvido' vote and transitions status when threshold is met.

    Creates an ``IncidentValidation`` record of type ``RESOLVE`` for the
    authenticated user. If the total number of ``RESOLVE`` votes reaches the
    active ``SystemConfiguration.resolve_threshold``, transitions the incident
    status to ``RESOLVIDA`` and triggers status-change notifications.

    Args:
        request (HttpRequest): Authenticated HTTP POST request.
            Precondition: ``request.user.is_authenticated`` (returns HTTP 401
            otherwise).
        incident_id (int): Primary key of the incident being resolved.
            Precondition: ``incident_id > 0`` and incident must exist (returns
            HTTP 404 otherwise).

    Returns:
        JsonResponse: ``{"resolucoes": <int>}`` (HTTP 200) on success, or
            ``{"error": "VOTO JA REGISTRADO"}`` (HTTP 409) on duplicate vote,
            or ``{"error": "AUTENTICACAO NECESSARIA"}`` (HTTP 401) for
            unauthenticated users.
            Postcondition: Exactly one ``IncidentValidation`` per ``(user,
            incident)`` pair is enforced by the unique constraint.
    """
    if not request.user.is_authenticated:
        return JsonResponse({"error": "AUTENTICACAO NECESSARIA"}, status=401)

    incident = get_object_or_404(Incident, pk=incident_id)

    try:
        with transaction.atomic():
            IncidentValidation.objects.create(
                incident=incident,
                user=request.user,
                vote_type=IncidentValidation.VoteType.RESOLVE,
            )
    except IntegrityError:
        return JsonResponse({"error": "VOTO JA REGISTRADO"}, status=409)

    total = incident.validations.filter(vote_type=IncidentValidation.VoteType.RESOLVE).count()
    if total >= get_resolve_threshold() and incident.status != Incident.Status.RESOLVIDA:
        incident.status = Incident.Status.RESOLVIDA
        incident.save(update_fields=["status"])
        try:
            from apps.notifications.services import notify_incident_status_change
            notify_incident_status_change(incident, Incident.Status.RESOLVIDA.label)
        except Exception:  # noqa: BLE001
            pass

    return JsonResponse({"resolucoes": total})
