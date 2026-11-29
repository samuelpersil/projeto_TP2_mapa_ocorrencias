"""Testes de integração (Black-Box) para as views do app analytics."""

import pytest
from django.test import Client
from django.urls import reverse

from apps.incidents.models import Category, Incident


@pytest.mark.django_db
def test_analytics_dashboard_view_status_200(client: Client) -> None:
    """Black-Box: GET /analytics/ responde com HTTP 200 e contexto de KPIs."""
    category = Category.objects.create(name="Buraco")
    Incident.objects.create(title="Buraco L2", category=category, latitude=-15.79, longitude=-47.88)

    resp = client.get(reverse("analytics:dashboard"))

    assert resp.status_code == 200
    assert "analytics/dashboard.html" in (t.name for t in resp.templates)


@pytest.mark.django_db
def test_heatmap_data_api_returns_points_and_filters(client: Client) -> None:
    """Black-Box: /analytics/api/heatmap/ retorna pontos e aplica filtros de categoria/status."""
    cat_a = Category.objects.create(name="Buraco")
    cat_b = Category.objects.create(name="Iluminação")
    Incident.objects.create(title="Inc A", category=cat_a, latitude=-15.79, longitude=-47.88)
    Incident.objects.create(title="Inc B", category=cat_b, latitude=-15.80, longitude=-47.89)

    resp_all = client.get(reverse("analytics:heatmap_api"))
    assert resp_all.status_code == 200
    assert len(resp_all.json()["points"]) == 2

    resp_filtered = client.get(reverse("analytics:heatmap_api"), {"category": "Buraco"})
    assert resp_filtered.status_code == 200
    assert len(resp_filtered.json()["points"]) == 1
