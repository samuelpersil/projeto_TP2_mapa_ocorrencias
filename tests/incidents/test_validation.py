"""Testes unitários e de integração para validação comunitária."""

from datetime import timedelta
from unittest.mock import patch

import pytest
from django.contrib.auth import get_user_model
from django.db import IntegrityError
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from apps.incidents.models import Category, Incident, IncidentValidation, SystemConfiguration

User = get_user_model()
VIEWS = "apps.incidents.views.validation_views"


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
    Category.objects.create()
    incident = Incident.objects.create()
    # campos do modelo Incident ainda nao tao no projeto, por isso ta vazio

    IncidentValidation.objects.create(
        incident=incident,
        user=user,
        vote_type=IncidentValidation.VoteType.CONFIRM,
    )
    with pytest.raises(IntegrityError):
        IncidentValidation.objects.create(
            incident=incident,
            user=user,
            vote_type=IncidentValidation.VoteType.RESOLVE,
        )


@pytest.fixture
def incident() -> Incident:
    inc = Incident.objects.create()
    # TODO(merge Modulo 1): remover quando Incident.status existir no modelo ;)
    inc.status = "ABERTA"
    return inc


@pytest.mark.django_db
def test_confirm_and_resolve_status_at_threshold(client: Client, incident: Incident) -> None:
    """Ao atingir o limiar de confirmacoes, o status vira CONFIRMADA."""
    # --------------------------------------------------------------------------
    # SPRINT 2 - PASSO 2 (Historieta 3): Teste de Transição de Status
    # ORIENTAÇÃO TDD: Simular votos até atingir o limiar de SystemConfiguration
    # e verificar atualização automática do status do Incident.
    # NOTAS DE IMPLEMENTAÇÃO: Testar endpoints confirmar/ e resolver/.
    # --------------------------------------------------------------------------

    user1 = User.objects.create_user(username="1usuario", password="q1w2e3")
    user2 = User.objects.create_user(username="2usuario", password="q1w2e3")
    url = reverse("incidents:confirm_incident", args=[incident.id])

    with (
        patch(f"{VIEWS}.get_object_or_404", return_value=incident),
        patch(f"{VIEWS}.get_confirm_threshold", return_value=2),
    ):
        client.force_login(user1)
        assert client.post(url).status_code == 200
        assert incident.status == "ABERTA"

        assert client.post(url).status_code == 409

        client.force_login(user2)
        assert client.post(url).status_code == 200

    assert incident.status == "CONFIRMADA"
    assert IncidentValidation.objects.filter(incident=incident).count() == 2


@pytest.mark.django_db
def test_confirm_rejects_get(client):
    user = User.objects.create_user(username="1usuario", password="q1w2e3")
    client.force_login(user)
    incident = Incident.objects.create()
    url = reverse("incidents:confirm_incident", args=[incident.id])

    assert client.get(url).status_code == 405


@pytest.mark.django_db
def test_confirm_requires_authentication(client):
    """Usuario anonimo nao pode votar: recebe 401 e nenhum voto eh contado"""
    incident = Incident.objects.create()
    url = reverse("incidents:confirm_incident", args=[incident.id])

    resposta = client.post(url)

    assert resposta.status_code == 401
    assert IncidentValidation.objects.count() == 0


@pytest.mark.django_db
def test_confirm_unknown_incident_returns_404(client):
    """Confirmar uma ocorrencia que nao existe retornar 404"""
    user = User.objects.create_user(username="1usuario", password="q1w2e3")
    client.force_login(user)
    url = reverse("incidents:confirm_incident", args=[99999])  # numero ridiculo de alto pra nao criarem :)

    assert client.post(url).status_code == 404


@pytest.mark.django_db
def test_confirm_registers_vote_and_returns_200(client):
    """Usuario autenticvado registar um novo CONFIRM e recebe 200."""  # nao eh 200 no pix
    user = User.objects.create_user(username="1usuario", password="q1w2e3")
    client.force_login(user)
    incident = Incident.objects.create()
    url = reverse("incidents:confirm_incident", args=[incident.id])

    resposta = client.post(url)

    assert resposta.status_code == 200
    voto = IncidentValidation.objects.get(incident=incident, user=user)
    assert voto.vote_type == IncidentValidation.VoteType.CONFIRM


@pytest.mark.django_db
def test_confirm_blocks_duplicate_vote(client):
    """O mesmo usuario nao pode confirmar duas vezes: recebe 409."""
    user = User.objects.create_user(username="1usuario", password="q1w2e3")
    client.force_login(user)
    incident = Incident.objects.create()
    url = reverse("incidents:confirm_incident", args=[incident.id])

    assert client.post(url).status_code == 200
    assert client.post(url).status_code == 409
    assert IncidentValidation.objects.filter(incident=incident, user=user).count() == 1


@pytest.mark.django_db
def test_confirm_below_threshold_keeps_status(client, incident):
    """Com menos confirmacoes que o limiar, o status continua ABERTA."""
    user = User.objects.create_user(username="1usuario", password="q1w2e3")
    client.force_login(user)
    url = reverse("incidents:confirm_incident", args=[incident.id])

    with (
        patch(f"{VIEWS}.get_object_or_404", return_value=incident),
        patch(f"{VIEWS}.get_confirm_threshold", return_value=2),
    ):
        resposta = client.post(url)

    assert resposta.status_code == 200
    assert resposta.json()["confirmacoes"] == 1
    assert incident.status == "ABERTA"


@pytest.mark.django_db
def test_vote_cooldown_blocks_within_window(client: Client) -> None:
    """White-Box: voto repetido dentro do período de cooldown retorna 409 com tempo restante."""
    SystemConfiguration.objects.create(vote_cooldown_minutes=30, is_active=True)
    user = User.objects.create_user(username="cooldown_user1", password="q1w2e3")
    category = Category.objects.create(name="Buraco")
    incident = Incident.objects.create(title="Buraco", category=category)
    client.force_login(user)

    url = reverse("incidents:confirm_incident", args=[incident.id])
    first = client.post(url)
    assert first.status_code == 200
    assert first.json()["user_vote"] == "AINDA_ESTA_LA"

    second = client.post(url)
    assert second.status_code == 409
    data = second.json()
    assert data["user_vote"] == "AINDA_ESTA_LA"
    assert data["cooldown_remaining_minutes"] >= 1
    assert data["confirm_count"] == 1
    assert data["resolve_count"] == 0


@pytest.mark.django_db
def test_vote_cooldown_allows_renewed_vote_after_expiry(client: Client) -> None:
    """White-Box: após expirar o cooldown, usuário pode renovar/alterar voto e disparar transição."""
    SystemConfiguration.objects.create(
        confirm_threshold=2,
        resolve_threshold=1,
        vote_cooldown_minutes=15,
        is_active=True,
    )
    user = User.objects.create_user(username="cooldown_user2", password="q1w2e3")
    category = Category.objects.create(name="Iluminação")
    incident = Incident.objects.create(title="Poste apagado", category=category)
    client.force_login(user)

    confirm_url = reverse("incidents:confirm_incident", args=[incident.id])
    resolve_url = reverse("incidents:resolve_incident", args=[incident.id])

    assert client.post(confirm_url).status_code == 200
    voto = IncidentValidation.objects.get(incident=incident, user=user)
    IncidentValidation.objects.filter(pk=voto.pk).update(
        created_at=timezone.now() - timedelta(minutes=20)
    )

    resp = client.post(resolve_url)
    assert resp.status_code == 200
    data = resp.json()
    assert data["user_vote"] == "JA_FOI_RESOLVIDO"
    assert data["confirm_count"] == 0
    assert data["resolve_count"] == 1
    assert data["status"] == Incident.Status.RESOLVIDA

    incident.refresh_from_db()
    assert incident.status == Incident.Status.RESOLVIDA
