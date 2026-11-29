"""Views AJAX/JSON de validação comunitária de ocorrências.

Responsável pelo Módulo 3: Luan Vinicius do Nascimento Alves.
"""

import math
from datetime import timedelta

from django.db import IntegrityError, transaction
from django.http import HttpRequest, JsonResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.incidents.models import Incident, IncidentValidation, SystemConfiguration
from apps.notifications.services import notify_incident_status_change


def get_confirm_threshold() -> int:
    """Obtém o limiar de votos de confirmação na configuração ativa do sistema.

    Lê ``confirm_threshold`` da instância ativa de ``SystemConfiguration``.
    Retorna 3 como padrão quando não há configuração ativa.

    Returns:
        int: Quantidade mínima de votos ``CONFIRM`` para transição do status
            para ``CONFIRMADA``.
            Postcondition: ``result >= 1``.
    """
    config = SystemConfiguration.get_active()
    threshold = config.confirm_threshold if config is not None else 3
    assert threshold >= 1, "Limiar de confirmação deve ser ao menos 1."
    return threshold


def get_resolve_threshold() -> int:
    """Obtém o limiar de votos de resolução na configuração ativa do sistema.

    Lê ``resolve_threshold`` da instância ativa de ``SystemConfiguration``.
    Retorna 3 como padrão quando não há configuração ativa.

    Returns:
        int: Quantidade mínima de votos ``RESOLVE`` para transição do status
            para ``RESOLVIDA``.
            Postcondition: ``result >= 1``.
    """
    config = SystemConfiguration.get_active()
    threshold = config.resolve_threshold if config is not None else 3
    assert threshold >= 1, "Limiar de resolução deve ser ao menos 1."
    return threshold


def get_vote_cooldown_minutes() -> int:
    """Obtém o intervalo de cooldown entre votos na configuração ativa.

    Lê ``vote_cooldown_minutes`` da instância ativa de ``SystemConfiguration``.
    Retorna 0 quando não há configuração ativa (bloqueio definitivo de voto
    duplicado).

    Returns:
        int: Tempo de cooldown em minutos.
            Postcondition: ``result >= 0``.
    """
    config = SystemConfiguration.get_active()
    cooldown = config.vote_cooldown_minutes if config is not None else 0
    assert cooldown >= 0, "Cooldown de votos deve ser não-negativo."
    return cooldown


def _vote_type_to_api_label(vote_type: str) -> str:
    """Converte o valor interno de ``VoteType`` para o rótulo público da API.

    Args:
        vote_type (str): Valor do enum ``IncidentValidation.VoteType``.
            Precondition: ``vote_type in IncidentValidation.VoteType.values``.

    Returns:
        str: ``"AINDA_ESTA_LA"`` ou ``"JA_FOI_RESOLVIDO"``.
            Postcondition: Rótulo não vazio.
    """
    assert vote_type in IncidentValidation.VoteType.values, f"Tipo de voto inválido: {vote_type!r}"
    if vote_type == IncidentValidation.VoteType.CONFIRM:
        return "AINDA_ESTA_LA"
    return "JA_FOI_RESOLVIDO"


def _build_cooldown_conflict_response(
    incident: Incident,
    last_vote: IncidentValidation,
    cooldown_minutes: int,
    elapsed: timedelta,
) -> JsonResponse:
    """Constrói a resposta JSON HTTP 409 para voto duplicado ou em cooldown ativo.

    Args:
        incident (Incident): Ocorrência alvo do voto.
            Precondition: ``incident is not None``.
        last_vote (IncidentValidation): Último voto registrado pelo usuário.
            Precondition: ``last_vote is not None``.
        cooldown_minutes (int): Duração configurada do cooldown em minutos.
            Precondition: ``cooldown_minutes >= 0``.
        elapsed (timedelta): Tempo decorrido desde ``last_vote.created_at``.

    Returns:
        JsonResponse: Resposta HTTP 409 com ``cooldown_remaining_minutes``,
            contadores atualizados e ``user_vote``.
            Postcondition: ``response.status_code == 409``.
    """
    assert incident is not None, "Incident é obrigatório."
    assert last_vote is not None, "last_vote é obrigatório."
    assert cooldown_minutes >= 0, "cooldown_minutes deve ser não-negativo."

    cooldown_delta = timedelta(minutes=cooldown_minutes)
    remaining_minutes = (
        0
        if cooldown_minutes == 0
        else max(1, math.ceil((cooldown_delta - elapsed).total_seconds() / 60))
    )
    confirm_count = incident.validations.filter(vote_type=IncidentValidation.VoteType.CONFIRM).count()
    resolve_count = incident.validations.filter(vote_type=IncidentValidation.VoteType.RESOLVE).count()
    msg = (
        "Voto já registrado (aguarde o período de cooldown)."
        if cooldown_minutes > 0
        else "Voto já registrado."
    )
    return JsonResponse(
        {
            "error": "VOTO JA REGISTRADO",
            "message": msg,
            "status": incident.status,
            "confirm_count": confirm_count,
            "resolve_count": resolve_count,
            "user_vote": _vote_type_to_api_label(last_vote.vote_type),
            "cooldown_remaining_minutes": remaining_minutes,
        },
        status=409,
    )


def _process_validation_vote(
    request: HttpRequest,
    incident_id: int,
    vote_type: str,
) -> JsonResponse:
    """Processa o registro ou renovação de voto comunitário respeitando o cooldown.

    Verifica autenticação, avalia se já existe voto do usuário dentro do período
    de cooldown ativo, persiste ou renova o voto e verifica transição automática
    de status da ocorrência.

    Args:
        request (HttpRequest): Requisição HTTP POST.
            Precondition: ``request is not None``.
        incident_id (int): Chave primária da ocorrência votada.
            Precondition: ``incident_id > 0``.
        vote_type (str): Tipo de voto (``CONFIRM`` ou ``RESOLVE``).
            Precondition: ``vote_type in IncidentValidation.VoteType.values``.

    Returns:
        JsonResponse: JSON com contadores atualizados, ``status``, ``user_vote``
            e ``message`` (HTTP 200), erro de cooldown/duplicidade (HTTP 409) ou
            erro de autenticação (HTTP 401).
            Postcondition: Resposta JSON válida retornada ao cliente.
    """
    assert request is not None, "HttpRequest é obrigatório."
    assert incident_id > 0, "incident_id deve ser positivo."
    assert vote_type in IncidentValidation.VoteType.values, f"Tipo de voto inválido: {vote_type!r}"

    if not request.user.is_authenticated:
        return JsonResponse({"error": "AUTENTICACAO NECESSARIA"}, status=401)

    incident = get_object_or_404(Incident, pk=incident_id)
    cooldown_minutes = get_vote_cooldown_minutes()
    last_vote = IncidentValidation.objects.filter(incident=incident, user=request.user).first()

    if last_vote is not None:
        elapsed = timezone.now() - last_vote.created_at
        if cooldown_minutes == 0 or elapsed < timedelta(minutes=cooldown_minutes):
            return _build_cooldown_conflict_response(
                incident, last_vote, cooldown_minutes, elapsed
            )

        with transaction.atomic():
            last_vote.vote_type = vote_type
            last_vote.created_at = timezone.now()
            last_vote.save(update_fields=["vote_type", "created_at"])
    else:
        try:
            with transaction.atomic():
                IncidentValidation.objects.create(
                    incident=incident,
                    user=request.user,
                    vote_type=vote_type,
                )
        except IntegrityError:
            return JsonResponse({"error": "VOTO JA REGISTRADO"}, status=409)

    confirm_count = incident.validations.filter(vote_type=IncidentValidation.VoteType.CONFIRM).count()
    resolve_count = incident.validations.filter(vote_type=IncidentValidation.VoteType.RESOLVE).count()

    if vote_type == IncidentValidation.VoteType.CONFIRM:
        total = confirm_count
        threshold = get_confirm_threshold()
        target_status = Incident.Status.CONFIRMADA
        count_key = "confirmacoes"
    else:
        total = resolve_count
        threshold = get_resolve_threshold()
        target_status = Incident.Status.RESOLVIDA
        count_key = "resolucoes"

    if total >= threshold and incident.status != target_status:
        incident.status = target_status
        incident.save(update_fields=["status"])
        notify_incident_status_change(incident, target_status.label)

    return JsonResponse(
        {
            count_key: total,
            "status": incident.status,
            "confirm_count": confirm_count,
            "resolve_count": resolve_count,
            "user_vote": _vote_type_to_api_label(vote_type),
            "message": "Voto registrado com sucesso.",
        }
    )


@require_POST
def confirm_incident_view(request: HttpRequest, incident_id: int) -> JsonResponse:
    """Registra voto 'Ainda está lá' e atualiza o status ao atingir o limiar.

    Delega o processamento para ``_process_validation_vote`` com o tipo
    ``IncidentValidation.VoteType.CONFIRM``.

    Args:
        request (HttpRequest): Requisição HTTP POST autenticada.
            Precondition: ``request.user.is_authenticated`` (caso contrário
            retorna HTTP 401).
        incident_id (int): Chave primária da ocorrência confirmada.
            Precondition: ``incident_id > 0`` e a ocorrência deve existir (caso
            contrário retorna HTTP 404).

    Returns:
        JsonResponse: ``{"confirmacoes": <int>, ...}`` (HTTP 200) em sucesso,
            HTTP 409 em voto duplicado/cooldown ativo, ou HTTP 401 se anônimo.
            Postcondition: Apenas um registro de voto ativo por par
            ``(user, incident)`` é mantido no banco.
    """
    return _process_validation_vote(request, incident_id, IncidentValidation.VoteType.CONFIRM)


@require_POST
def resolve_incident_view(request: HttpRequest, incident_id: int) -> JsonResponse:
    """Registra voto 'Já foi resolvido' e atualiza o status ao atingir o limiar.

    Delega o processamento para ``_process_validation_vote`` com o tipo
    ``IncidentValidation.VoteType.RESOLVE``.

    Args:
        request (HttpRequest): Requisição HTTP POST autenticada.
            Precondition: ``request.user.is_authenticated`` (caso contrário
            retorna HTTP 401).
        incident_id (int): Chave primária da ocorrência resolvida.
            Precondition: ``incident_id > 0`` e a ocorrência deve existir (caso
            contrário retorna HTTP 404).

    Returns:
        JsonResponse: ``{"resolucoes": <int>, ...}`` (HTTP 200) em sucesso,
            HTTP 409 em voto duplicado/cooldown ativo, ou HTTP 401 se anônimo.
            Postcondition: Apenas um registro de voto ativo por par
            ``(user, incident)`` é mantido no banco.
    """
    return _process_validation_vote(request, incident_id, IncidentValidation.VoteType.RESOLVE)
