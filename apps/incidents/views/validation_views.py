"""Views AJAX/JSON de validação comunitária de ocorrências.

Responsável pelo Módulo 3: Luan Vinicius do Nascimento Alves.
"""

from django.http import HttpRequest, JsonResponse
from django.views.decorators.http import require_POST
from django.shortcuts import get_object_or_404
from django.db import IntegrityError, transaction

from apps.incidents.models import Incident, IncidentValidation, SystemConfiguration

DEFAULT_CONFIRM_THRESHOLD = 3

def get_confirm_threshold() -> int:
    """Le o limiar global de confirmacao"""
    # TODO(merge Modlo 1): ler SystemConfiguration.confirm_threshold direto,
    #sem getattr com valor padrao
    config = SystemConfiguration.objects.first()
    return getattr(config, "confirm_threshold", DEFAULT_CONFIRM_THRESHOLD)#slk gripei

@require_POST
def confirm_incident_view(request: HttpRequest, incident_id: int) -> JsonResponse:
    """Registra voto 'Ainda está lá' e atualiza status se atingir o limiar."""
    # --------------------------------------------------------------------------
    # SPRINT 2 - PASSO 2 (Historieta 3): Endpoint 'Ainda está lá'
    # ORIENTAÇÃO TDD: Testar POST autenticado incrementando confirmações e
    # bloqueando voto duplicado do mesmo usuário; verificar transição de status.
    # NOTAS DE IMPLEMENTAÇÃO: Usar transaction.atomic() e consultar o limiar
    # global em SystemConfiguration antes de alterar o status do Incident.
    # --------------------------------------------------------------------------
    if not request.user.is_authenticated:
        return JsonResponse({"error": "AUTENTICACAO NECESSARIA"}, status=401)

    incident = get_object_or_404(Incident, pk=incident_id)

    try:
        # TODO(merge Módulo 1): trocar os mocks por SystemConfiguration real
        with transaction.atomic():
            IncidentValidation.objects.create(
                incident=incident,
                user=request.user,
                vote_type=IncidentValidation.VoteType.CONFIRM,
            )
    except IntegrityError:
        return JsonResponse({"error": "VOTO JA REGISTRADO"}, status=409)

    total = incident.validations.filter(
        vote_type=IncidentValidation.VoteType.CONFIRM
    ).count()
    if total >= get_confirm_threshold():
        incident.status = "CONFIRMADA"
        # TODO(merge Modulo 1): trocar por save(update_fields=["status"])
        incident.save()

    return JsonResponse({"confirmacoes": total})


def resolve_incident_view(request: HttpRequest, incident_id: int) -> JsonResponse:
    """Registra voto 'Já foi resolvido' e atualiza status se atingir o limiar."""
    # --------------------------------------------------------------------------
    # SPRINT 2 - PASSO 3 (Historieta 3): Endpoint 'Já foi resolvido'
    # ORIENTAÇÃO TDD: Testar POST autenticado registrando resolução e transição
    # automática do status para RESOLVIDA ao atingir o limiar configurado.
    # NOTAS DE IMPLEMENTAÇÃO: Reutilizar lógica compartilhada de validação e
    # disparar notificação de mudança de status para inscritos.
    # --------------------------------------------------------------------------
    raise NotImplementedError("TODO: Implementar seguindo TDD")
