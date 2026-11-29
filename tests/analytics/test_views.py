"""Testes das views do painel de estatísticas e da API do mapa de calor."""

from typing import Any

import pytest
from django.contrib.auth import get_user_model
from django.test import Client
from django.urls import reverse

from apps.analytics import services

RESUMO_FALSO = {
    "total": 3,
    "by_category": {"Buraco": 2, "Iluminação": 1},
    "by_region": {"-15.76,-47.87": 3},
    "by_category_and_region": [],
}
EVOLUCAO_FALSA = [{"date": "2026-11-25", "total": 2}]
USUARIOS_FALSOS = [{"date": "2026-11-25", "active_users": 1}]
BUSCAS_FALSAS = [{"query": "buraco", "total": 3}]


@pytest.fixture
def staff_client(client: Client, db: None) -> Client:
    """Retorna um cliente já autenticado como administrador (is_staff)."""
    usuario = get_user_model().objects.create_user(
        username="admin_teste", password="senha_segura_tp2_2026", is_staff=True
    )
    client.force_login(usuario)
    return client


@pytest.fixture
def chamadas_servicos(monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    """Troca os serviços por versões falsas, sem depender do banco de dados.

    Devolve um dicionário onde fica registrada a frequência (freq) recebida
    pelo serviço de evolução temporal.
    """
    chamadas: dict[str, Any] = {}

    def evolucao_falsa(queryset: Any, freq: str = "D") -> list[dict[str, Any]]:
        chamadas["freq"] = freq
        return EVOLUCAO_FALSA

    monkeypatch.setattr(
        services, "compute_incidents_by_category_and_region", lambda qs: RESUMO_FALSO
    )
    monkeypatch.setattr(services, "compute_temporal_evolution", evolucao_falsa)
    monkeypatch.setattr(
        services, "compute_active_users_per_day", lambda qs: USUARIOS_FALSOS
    )
    monkeypatch.setattr(
        services, "compute_top_search_queries", lambda qs, limit=10: BUSCAS_FALSAS
    )
    return chamadas


def test_dashboard_anonimo_e_redirecionado_para_login(client: Client) -> None:
    """Visitante sem login não vê o painel: é enviado para o login do admin."""
    resposta = client.get(reverse("analytics:dashboard"))

    assert resposta.status_code == 302
    assert resposta["Location"].startswith("/admin/login/")


@pytest.mark.django_db
def test_dashboard_usuario_comum_e_redirecionado(client: Client) -> None:
    """Usuário autenticado que não é administrador também não vê o painel."""
    usuario = get_user_model().objects.create_user(
        username="cidadao_teste", password="senha_segura_tp2_2026"
    )
    client.force_login(usuario)

    resposta = client.get(reverse("analytics:dashboard"))

    assert resposta.status_code == 302
    assert resposta["Location"].startswith("/admin/login/")


def test_dashboard_admin_status_200_e_template(
    staff_client: Client, chamadas_servicos: dict[str, Any]
) -> None:
    """Administrador recebe status 200 e a página usa analytics/dashboard.html."""
    resposta = staff_client.get(reverse("analytics:dashboard"))

    assert resposta.status_code == 200
    nomes = [template.name for template in resposta.templates]
    assert "analytics/dashboard.html" in nomes


def test_dashboard_contexto_com_metricas_dos_servicos(
    staff_client: Client, chamadas_servicos: dict[str, Any]
) -> None:
    """O contexto do template traz o resultado de cada serviço de analytics."""
    resposta = staff_client.get(reverse("analytics:dashboard"))

    assert resposta.context["summary"] == RESUMO_FALSO
    assert resposta.context["temporal_evolution"] == EVOLUCAO_FALSA
    assert resposta.context["active_users"] == USUARIOS_FALSOS
    assert resposta.context["top_queries"] == BUSCAS_FALSAS


def test_dashboard_freq_padrao_e_diaria(
    staff_client: Client, chamadas_servicos: dict[str, Any]
) -> None:
    """Sem parâmetro na URL, a evolução temporal é calculada por dia."""
    staff_client.get(reverse("analytics:dashboard"))

    assert chamadas_servicos["freq"] == "D"


def test_dashboard_freq_semanal_pela_url(
    staff_client: Client, chamadas_servicos: dict[str, Any]
) -> None:
    """O parâmetro ?freq=W pede a evolução temporal por semana."""
    staff_client.get(reverse("analytics:dashboard"), {"freq": "W"})

    assert chamadas_servicos["freq"] == "W"


def test_dashboard_freq_invalida_volta_para_diaria(
    staff_client: Client, chamadas_servicos: dict[str, Any]
) -> None:
    """Um valor de freq desconhecido na URL é ignorado e usa o padrão diário."""
    staff_client.get(reverse("analytics:dashboard"), {"freq": "ANO"})

    assert chamadas_servicos["freq"] == "D"
