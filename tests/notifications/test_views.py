"""Testes de integração (Black-Box) para as views do app notifications."""

import pytest
from django.contrib.auth import get_user_model
from django.test import Client
from django.urls import reverse

from apps.incidents.models import Category, Incident
from apps.notifications.models import AreaSubscription, IncidentSubscription, Notification

User = get_user_model()


@pytest.mark.django_db
def test_inbox_view_marks_notifications_as_read(client: Client) -> None:
    """Black-Box: GET /notifications/ exibe notificações e marca como lidas."""
    user = User.objects.create_user(username="inbox_user", password="123")
    Notification.objects.create(user=user, message="Status alterado")
    client.force_login(user)

    resp = client.get(reverse("notifications:inbox"))

    assert resp.status_code == 200
    assert Notification.objects.filter(user=user, is_read=False).count() == 0


@pytest.mark.django_db
def test_subscribe_incident_view_ajax_toggle(client: Client) -> None:
    """Black-Box: POST AJAX em seguir ocorrência alterna inscrição e retorna JSON."""
    user = User.objects.create_user(username="sub_ajax_user", password="123")
    category = Category.objects.create(name="Iluminação")
    incident = Incident.objects.create(title="Poste apagado", category=category)
    client.force_login(user)
    url = reverse("notifications:subscribe_incident", args=[incident.id])

    resp1 = client.post(url, HTTP_X_REQUESTED_WITH="XMLHttpRequest")
    assert resp1.status_code == 201
    assert resp1.json() == {"subscribed": True}
    assert IncidentSubscription.objects.filter(user=user, incident=incident).exists()

    resp2 = client.post(url, HTTP_ACCEPT="application/json")
    assert resp2.status_code == 200
    assert resp2.json() == {"subscribed": False}
    assert not IncidentSubscription.objects.filter(user=user, incident=incident).exists()


@pytest.mark.django_db
def test_subscribe_incident_view_html_form_redirects(client: Client) -> None:
    """Black-Box: POST padrão HTML redireciona sem erro."""
    user = User.objects.create_user(username="sub_html_user", password="123")
    category = Category.objects.create(name="Buraco")
    incident = Incident.objects.create(title="Buraco", category=category)
    client.force_login(user)
    url = reverse("notifications:subscribe_incident", args=[incident.id])

    resp = client.post(url)
    assert resp.status_code == 302
    assert IncidentSubscription.objects.filter(user=user, incident=incident).exists()


@pytest.mark.django_db
def test_subscribe_area_view_valid_invalid_and_duplicate(client: Client) -> None:
    """Black-Box: POST em seguir área valida parâmetros, cria inscrição e bloqueia duplicata."""
    user = User.objects.create_user(username="area_view_user", password="123")
    client.force_login(user)
    url = reverse("notifications:subscribe_area")

    resp_bad = client.post(url, {"center_lat": "abc", "center_lng": "-47.8", "radius_km": "1"})
    assert resp_bad.status_code == 400

    resp_ok = client.post(
        url,
        {"label": "Asa Sul", "center_lat": "-15.8", "center_lng": "-47.9", "radius_km": "2.5"},
    )
    assert resp_ok.status_code == 201
    assert AreaSubscription.objects.filter(user=user, label="Asa Sul").exists()

    resp_dup = client.post(
        url,
        {"label": "Asa Sul", "center_lat": "-15.8", "center_lng": "-47.9", "radius_km": "2.5"},
    )
    assert resp_dup.status_code == 409
