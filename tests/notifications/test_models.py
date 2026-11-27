"""Testes dos modelos de acompanhamento, notificações e SearchLog."""

import pytest
from django.contrib.auth import get_user_model

from apps.notifications.models import SearchLog


def test_incident_and_area_subscriptions() -> None:
    """Valida criação de inscrições em ocorrência e área geográfica."""
    # --------------------------------------------------------------------------
    # SPRINT 2 - PASSO 1 (Historieta 4): Teste de Modelos de Inscrição
    # ORIENTAÇÃO TDD: Criar IncidentSubscription e AreaSubscription e validar
    # campos obrigatórios e unicidade.
    # NOTAS DE IMPLEMENTAÇÃO: Marcar com @pytest.mark.django_db após implementar.
    # --------------------------------------------------------------------------
    raise NotImplementedError("TODO: Implementar seguindo TDD")

@pytest.mark.django_db
def test_search_log_model() -> None:
    """Valida criação de registros de busca no SearchLog."""
    # --------------------------------------------------------------------------
    # SPRINT 2 - PASSO 7 (Historieta 4 e 5): Teste de Modelo SearchLog
    # ORIENTAÇÃO TDD: Criar SearchLog com query_text válido e vazio, validando
    # que apenas o válido é persistido.
    # NOTAS DE IMPLEMENTAÇÃO: Marcar com @pytest.mark.django_db após implementar.
    # --------------------------------------------------------------------------

    user = get_user_model().objects.create_user(username="usuario_teste")

    registro = SearchLog.objects.create(
        user=user,
        query_text = 'teste_pesquisa',
        category_name = 'categoria_teste'
    )

    log = SearchLog.objects.get(id=registro.pk)

    assert log.user == user
    assert log.query_text == 'teste_pesquisa'
    assert log.category_name == 'categoria_teste'
    assert log.created_at is not None
