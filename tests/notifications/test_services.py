"""Testes dos serviços de notificação e registro de buscas."""

import pytest
from django.contrib.auth import get_user_model

from apps.notifications.models import SearchLog
from apps.notifications.services import log_search_query


def test_notify_incident_status_change() -> None:
    """Valida envio de notificação aos inscritos quando o status muda."""
    # --------------------------------------------------------------------------
    # SPRINT 2 - PASSO 5 (Historieta 4): Teste de Disparo de Notificações
    # ORIENTAÇÃO TDD: Chamar notify_incident_status_change e verificar que o
    # número de Notification criadas corresponde aos inscritos.
    # NOTAS DE IMPLEMENTAÇÃO: Validar conteúdo da mensagem e is_read=False.
    # --------------------------------------------------------------------------
    raise NotImplementedError("TODO: Implementar seguindo TDD")


@pytest.mark.django_db
def test_log_search_query() -> None:
    """Valida persistência de consultas no SearchLog."""

    user = get_user_model().objects.create_user(username="usuario_teste")

    # Salvar uma válida
    log_search_query(
        user=user,
        query_text="  Teste de Consulta  ",
        category_name="Categoria de Teste"
    )

    # Salvar uma vazia
    log_search_query(
        user=user,
        query_text="   ",
        category_name="Categoria de Teste"
    )

    # Verificar que apenas a consulta válida foi persistida
    assert SearchLog.objects.filter(user=user).count() == 1

    log = SearchLog.objects.get(user=user)
    assert log.user == user
    assert log.query_text == "teste de consulta"
    assert log.category_name == "Categoria de Teste"
