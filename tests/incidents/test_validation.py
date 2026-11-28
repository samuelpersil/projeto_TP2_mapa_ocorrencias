"""Testes unitários e de integração para validação comunitária."""

from django.test import Client

import pytest
from django.contrib.auth import get_user_model
from django.db import IntegrityError

from apps.incidents.models import Category, Incident, IncidentValidation

User = get_user_model()

@pytest.mark.django_db
def test_unique_validation_per_user_and_incident() -> None:
    """Valida que um usuário não pode votar duas vezes na mesma ocorrência."""
    # --------------------------------------------------------------------------
    # SPRINT 2 - PASSO 1 (Historieta 3): Teste de Unicidade de Voto
    # ORIENTAÇÃO TDD: Tentar criar dois IncidentValidation para o mesmo par
    # (user, incident) e esperar IntegrityError.
    # NOTAS DE IMPLEMENTAÇÃO: Usar pytest.raises(IntegrityError).
    # --------------------------------------------------------------------------

    user = User.objects.create_user(username="0usuario", password="q1w2e3")
    category = Category.objects.create()
    incident = Incident.objects.create()
    #campos do modelo Incident ainda nao tao no projeto, por isso ta vazio

    IncidentValidation.objects.create(
        incident=incident,
        user=user,
        vote_type=IncidentValidation.VoteType.CONFIRM,
    )
    with pytest.raises(IntegrityError):
        IncidentValidation.objetics.create(
            incident=incident,
            user=user,
            vote_type=IncidentValidation.VoteType.RESOLVE,
        )


def test_confirm_and_resolve_status_transition(client: Client) -> None:
    """Valida transição automática de status ao atingir limiares."""
    # --------------------------------------------------------------------------
    # SPRINT 2 - PASSO 2 (Historieta 3): Teste de Transição de Status
    # ORIENTAÇÃO TDD: Simular votos até atingir o limiar de SystemConfiguration
    # e verificar atualização automática do status do Incident.
    # NOTAS DE IMPLEMENTAÇÃO: Testar endpoints confirmar/ e resolver/.
    # --------------------------------------------------------------------------
    raise NotImplementedError("TODO: Implementar seguindo TDD")
