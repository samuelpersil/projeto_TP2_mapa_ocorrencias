"""Testes dos modelos de acompanhamento, notificações e SearchLog."""

import pytest
from datetime import timedelta
from django.contrib.auth import get_user_model

from apps.notifications.models import SearchLog


import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.utils import timezone

from apps.notifications.models import (
    AreaSubscription,
    Notification,
)

User = get_user_model()


@pytest.mark.django_db
def test_incident_and_area_subscriptions() -> None:
    """Valida criação de inscrições em ocorrência e área geográfica."""
    user = User.objects.create_user(username="usuario1", password="senha_123")

    area = AreaSubscription.objects.create(
        user=user,
        label="Asa Norte - Quadra 308",
        center_lat=-15.7654,
        center_lng=-47.8821,
        radius_km=1.5,
    )

    assert area.id is not None
    assert area.user == user
    assert area.label == "Asa Norte - Quadra 308"
    assert area.center_lat == pytest.approx(-15.7654)
    assert area.center_lng == pytest.approx(-47.8821)
    assert area.radius_km == pytest.approx(1.5)
    assert str(area) == "Asa Norte - Quadra 308"


@pytest.mark.django_db
def test_area_subscription_invalid_radius() -> None:
    """Valida que radius_km zero ou negativo gera erro de validação."""
    user = User.objects.create_user(username="usuario2", password="senha_456")

    area = AreaSubscription(
        user=user,
        label="Bairro Teste",
        center_lat=-15.7942,
        center_lng=-47.8822,
        radius_km=0,
    )
    with pytest.raises(ValidationError):
        area.full_clean()


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("lat", "lng"),
    [
        (90.1, 0.0),
        (-90.1, 0.0),
        (0.0, 180.1),
        (0.0, -180.1),
    ],
)
def test_area_subscription_rejects_out_of_range_coordinates(
    lat: float,
    lng: float,
) -> None:
    """Garante que latitude fora de [-90, 90] ou longitude fora de [-180, 180] falhe."""
    user = User.objects.create_user(username=f"user_{lat}_{lng}", password="123")

    area = AreaSubscription(
        user=user,
        label="Coordenada Fora do Limite",
        center_lat=lat,
        center_lng=lng,
        radius_km=1.0,
    )

    with pytest.raises(ValidationError):
        area.full_clean()


@pytest.mark.django_db
def test_notification_is_created_unread() -> None:
    """Notificação nova nasce não lida e associada ao usuário."""
    user = User.objects.create_user(username="usuario3", password="senha_789")

    notificacao = Notification.objects.create(user=user, message="Status alterado")

    assert notificacao.id is not None
    assert notificacao.user == user
    assert notificacao.message == "Status alterado"
    assert notificacao.is_read is False
    assert notificacao.created_at is not None
    # assert notificacao.incident is None


@pytest.mark.django_db
def test_notification_ordering_is_newest_first() -> None:
    """A caixa de entrada lista da notificação mais recente para a mais antiga."""
    user = User.objects.create_user(username="usuario4", password="senha_321")
    antiga = Notification.objects.create(user=user, message="antiga")
    recente = Notification.objects.create(user=user, message="recente")

    agora = timezone.now()
    Notification.objects.filter(pk=antiga.pk).update(
        created_at=agora - timedelta(hours=2)
    )
    Notification.objects.filter(pk=recente.pk).update(created_at=agora)

    assert list(Notification.objects.filter(user=user)) == [recente, antiga]


@pytest.mark.django_db
def test_notification_requires_message() -> None:
    """Mensagem vazia gera erro de validação no campo message."""
    user = User.objects.create_user(username="usuario5", password="senha_654")

    notificacao = Notification(user=user, message="")

    with pytest.raises(ValidationError) as exc:
        notificacao.full_clean()

    assert "message" in exc.value.message_dict


@pytest.mark.django_db
def test_notification_str_is_truncated_summary() -> None:
    """O resumo identifica o usuário e corta a mensagem em 40 caracteres."""
    user = User.objects.create_user(username="ana", password="senha_987")

    notificacao = Notification.objects.create(user=user, message="x" * 100)

    assert str(notificacao) == f"Notificação para ana: {'x' * 40}"
    
def test_search_log_model() -> None:
    """Valida criação de registros de busca no SearchLog."""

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
