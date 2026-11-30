"""Testes dos serviços de notificação e registro de buscas."""

import pytest
from django.contrib.auth import get_user_model

from apps.incidents.models import Category, Incident
from apps.notifications.models import AreaSubscription, IncidentSubscription, Notification, SearchLog
from apps.notifications.services import (
    log_search_query,
    notify_area_subscribers,
    notify_incident_status_change,
)

User = get_user_model()


@pytest.mark.django_db
def test_notify_incident_status_change() -> None:
    """Valida envio de notificação aos inscritos quando o status muda.

    White-Box (Caixa Aberta): verifica que notify_incident_status_change cria
    exatamente uma Notification por IncidentSubscription, com is_read=False e
    mensagem contendo o novo status.
    """
    user1 = User.objects.create_user(username="sub_user1", password="senha_123")
    user2 = User.objects.create_user(username="sub_user2", password="senha_456")
    category = Category.objects.create(name="Buraco")
    incident = Incident.objects.create(
        title="Buraco na via",
        category=category,
        latitude=-15.79,
        longitude=-47.88,
    )

    IncidentSubscription.objects.create(user=user1, incident=incident)
    IncidentSubscription.objects.create(user=user2, incident=incident)

    count = notify_incident_status_change(incident, "CONFIRMADA")

    assert count == 2
    notifs = Notification.objects.filter(user__in=[user1, user2])
    assert notifs.count() == 2
    for notif in notifs:
        assert notif.is_read is False
        assert "CONFIRMADA" in notif.message
        assert incident.title in notif.message


@pytest.mark.django_db
def test_notify_incident_status_change_no_subscribers() -> None:
    """Valida que sem inscritos, nenhuma notificação é criada.

    White-Box (Caixa Aberta): branch quando IncidentSubscription.objects.filter retorna vazio.
    """
    category = Category.objects.create(name="Iluminação")
    incident = Incident.objects.create(
        title="Poste sem luz",
        category=category,
        latitude=-15.79,
        longitude=-47.88,
    )

    count = notify_incident_status_change(incident, "RESOLVIDA")

    assert count == 0
    assert Notification.objects.count() == 0


@pytest.mark.django_db
def test_notify_area_subscribers_inside_radius() -> None:
    """Valida que usuários com área cobrindo a ocorrência recebem notificação.

    White-Box (Caixa Aberta): usuário com raio 5 km cobre a ocorrência; deve receber notificação.
    """
    user = User.objects.create_user(username="area_user", password="senha_789")
    # Centro a ~1 km da ocorrência em -15.79, -47.88
    AreaSubscription.objects.create(
        user=user,
        label="Área Teste",
        center_lat=-15.79,
        center_lng=-47.88,
        radius_km=5.0,
    )
    category = Category.objects.create(name="Drenagem")
    incident = Incident.objects.create(
        title="Bueiro entupido",
        category=category,
        latitude=-15.79,
        longitude=-47.88,
    )

    count = notify_area_subscribers(incident)

    assert count == 1
    notif = Notification.objects.get(user=user)
    assert "Bueiro entupido" in notif.message
    assert "Área Teste" in notif.message


@pytest.mark.django_db
def test_notify_area_subscribers_outside_radius() -> None:
    """Valida que usuários fora do raio NÃO recebem notificação.

    White-Box (Caixa Aberta): raio de 0.1 km não cobre ocorrência a >1 km.
    """
    user = User.objects.create_user(username="area_user2", password="senha_111")
    # Centro longe da ocorrência
    AreaSubscription.objects.create(
        user=user,
        label="Área Distante",
        center_lat=-10.00,
        center_lng=-40.00,
        radius_km=0.1,
    )
    category = Category.objects.create(name="Sinalização")
    incident = Incident.objects.create(
        title="Placa quebrada",
        category=category,
        latitude=-15.79,
        longitude=-47.88,
    )

    count = notify_area_subscribers(incident)

    assert count == 0
    assert Notification.objects.count() == 0


@pytest.mark.django_db
def test_log_search_query() -> None:
    """Valida persistência de consultas no SearchLog."""

    user = User.objects.create_user(username="usuario_teste")

    # Salvar uma válida
    log_search_query(
        user=user,
        query_text="  Teste de Consulta  ",
        category_name="Categoria de Teste",
    )

    # Salvar uma vazia
    log_search_query(user=user, query_text="   ", category_name="Categoria de Teste")

    # Verificar que apenas a consulta válida foi persistida
    assert SearchLog.objects.filter(user=user).count() == 1

    log = SearchLog.objects.get(user=user)
    assert log.user == user
    assert log.query_text == "teste de consulta"
    assert log.category_name == "Categoria de Teste"


@pytest.mark.django_db
def test_incident_save_status_transition_notifies_subscribers() -> None:
    """Valida que transição de status para RESOLVIDA via save() notifica inscritos."""
    from django.contrib.auth import get_user_model

    from apps.incidents.models import Category, Incident
    from apps.notifications.models import IncidentSubscription, Notification

    user_model = get_user_model()
    autor = user_model.objects.create_user(username="autor_notif", password="123")
    seguidor = user_model.objects.create_user(username="seguidor_notif", password="123")
    cat = Category.objects.create(name="Iluminação")
    incident = Incident.objects.create(
        title="Poste apagado",
        category=cat,
        reporter=autor,
        latitude=-15.7636,
        longitude=-47.8703,
    )
    IncidentSubscription.objects.create(user=seguidor, incident=incident)

    incident.status = Incident.Status.RESOLVIDA
    incident.save()

    assert Notification.objects.filter(user=seguidor).count() == 1
    notif = Notification.objects.get(user=seguidor)
    assert "Poste apagado" in notif.message
    assert "Resolvida" in notif.message
