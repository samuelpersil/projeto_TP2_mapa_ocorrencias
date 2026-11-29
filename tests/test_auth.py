"""Testes de integração para o fluxo de autenticação (/accounts/login/ e logout)."""

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse

User = get_user_model()


@pytest.mark.django_db
def test_login_page_renders_form(client):
    """Verifica que GET /accounts/login/ retorna 200 e exibe o formulário."""
    response = client.get(reverse("login"))
    assert response.status_code == 200
    assert b"csrfmiddlewaretoken" in response.content
    assert b'name="username"' in response.content
    assert b'name="password"' in response.content


@pytest.mark.django_db
def test_create_incident_unauthenticated_redirects_to_login(client):
    """Verifica que GET /novo/ sem autenticação redireciona para login com next."""
    response = client.get("/novo/")
    assert response.status_code == 302
    assert response.url == "/accounts/login/?next=/novo/"


@pytest.mark.django_db
def test_login_with_valid_credentials_redirects_to_next(client):
    """Verifica que POST válido autentica e redireciona para o parâmetro next."""
    User.objects.create_user(username="cidadao", password="Password123!")
    response = client.post(
        f"{reverse('login')}?next=/novo/",
        {"username": "cidadao", "password": "Password123!", "next": "/novo/"},
    )
    assert response.status_code == 302
    assert response.url == "/novo/"
    assert response.wsgi_request.user.is_authenticated


@pytest.mark.django_db
def test_login_with_invalid_credentials_stays_on_login(client):
    """Verifica que POST inválido permanece em 200 sem autenticar o usuário."""
    User.objects.create_user(username="cidadao", password="Password123!")
    response = client.post(
        reverse("login"),
        {"username": "cidadao", "password": "wrong-password"},
    )
    assert response.status_code == 200
    assert not response.wsgi_request.user.is_authenticated


@pytest.mark.django_db
def test_logout_post_logs_out_and_redirects_to_map(client):
    """Verifica que POST /accounts/logout/ encerra a sessão e redireciona para /."""
    user = User.objects.create_user(username="cidadao", password="Password123!")
    client.force_login(user)

    response = client.post(reverse("logout"))
    assert response.status_code == 302
    assert response.url == "/"
    assert not response.wsgi_request.user.is_authenticated
