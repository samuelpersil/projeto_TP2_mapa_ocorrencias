"""Testes de integração para as views do mapa e cadastro de ocorrências.

Inclui testes Black-Box (Caixa Fechada) de HTTP e testes de estrutura GeoJSON.
"""

from datetime import timedelta
from pathlib import Path

import pytest
from django.contrib.auth import get_user_model
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from apps.incidents.models import Category, Incident, IncidentValidation, SystemConfiguration
from apps.notifications.models import IncidentSubscription

User = get_user_model()


@pytest.mark.django_db
def test_map_view_status_200(client: Client) -> None:
    """Valida que a página principal do mapa responde com HTTP 200.

    Black-Box: GET / deve retornar HTTP 200 e renderizar incidents/map.html.
    """
    resposta = client.get("/")

    assert resposta.status_code == 200
    assert "incidents/map.html" in (t.name for t in resposta.templates)


@pytest.mark.django_db
def test_incidents_geojson_api_empty(client: Client) -> None:
    """Valida que /api/incidents/ retorna FeatureCollection vazio sem dados.

    Black-Box (Caixa Fechada): sem ocorrências no banco, features deve ser [].
    """
    resposta = client.get("/api/incidents/")

    assert resposta.status_code == 200
    dados = resposta.json()
    assert dados["type"] == "FeatureCollection"
    assert dados["features"] == []


@pytest.mark.django_db
def test_incidents_geojson_api_returns_incident(client: Client) -> None:
    """Valida que /api/incidents/ retorna ocorrências existentes em formato GeoJSON.

    Black-Box (Caixa Fechada): com uma ocorrência no banco, features deve ter 1 item
    com as propriedades corretas.
    """
    category = Category.objects.create(name="Buraco")
    Incident.objects.create(
        title="Buraco na via",
        category=category,
        latitude=-15.79,
        longitude=-47.88,
    )

    resposta = client.get("/api/incidents/")

    assert resposta.status_code == 200
    dados = resposta.json()
    assert dados["type"] == "FeatureCollection"
    assert len(dados["features"]) == 1
    feature = dados["features"][0]
    assert feature["type"] == "Feature"
    assert feature["geometry"]["type"] == "Point"
    assert feature["geometry"]["coordinates"] == [-47.88, -15.79]
    props = feature["properties"]
    assert props["title"] == "Buraco na via"
    assert props["category"] == "Buraco"
    assert "status" in props
    assert "created_at" in props


@pytest.mark.django_db
def test_incidents_geojson_api_bounding_box_filter(client: Client) -> None:
    """Valida que o filtro por bounding box exclui ocorrências fora da área.

    Black-Box (Caixa Fechada): duas ocorrências; apenas a dentro do bbox deve aparecer.
    """
    category = Category.objects.create(name="Iluminação")
    Incident.objects.create(
        title="Dentro do bbox",
        category=category,
        latitude=-15.79,
        longitude=-47.88,
    )
    Incident.objects.create(
        title="Fora do bbox",
        category=category,
        latitude=-10.00,
        longitude=-40.00,
    )

    resposta = client.get(
        "/api/incidents/",
        {"min_lat": -16.0, "max_lat": -15.0, "min_lng": -48.0, "max_lng": -47.0},
    )

    assert resposta.status_code == 200
    dados = resposta.json()
    assert len(dados["features"]) == 1
    assert dados["features"][0]["properties"]["title"] == "Dentro do bbox"


@pytest.mark.django_db
def test_incidents_geojson_api_category_filter(client: Client) -> None:
    """Valida que o filtro por categoria retorna apenas ocorrências da categoria.

    White-Box (Caixa Aberta): testa o branch de filtro por nome de categoria.
    """
    cat_buraco = Category.objects.create(name="Buraco")
    cat_luz = Category.objects.create(name="Iluminação")
    Incident.objects.create(title="Buraco", category=cat_buraco, latitude=-15.79, longitude=-47.88)
    Incident.objects.create(title="Poste", category=cat_luz, latitude=-15.80, longitude=-47.89)

    resposta = client.get("/api/incidents/", {"category": "Buraco"})

    dados = resposta.json()
    assert len(dados["features"]) == 1
    assert dados["features"][0]["properties"]["category"] == "Buraco"


@pytest.mark.django_db
def test_create_incident_view_requires_login(client: Client) -> None:
    """Valida que GET /ocorrencias/nova/ redireciona usuário anônimo para login.

    Black-Box (Caixa Fechada): 302 para página de login.
    """
    url = reverse("incidents:create_incident")
    resposta = client.get(url)

    assert resposta.status_code == 302
    assert "/accounts/login/" in resposta["Location"]


@pytest.mark.django_db
def test_create_incident_view_get_authenticated(client: Client) -> None:
    """Valida que GET /ocorrencias/nova/ renderiza o formulário para usuário autenticado.

    Black-Box (Caixa Fechada): HTTP 200 e template incidents/incident_form.html.
    """
    user = User.objects.create_user(username="cidadao", password="senha_123")
    client.force_login(user)
    url = reverse("incidents:create_incident")

    resposta = client.get(url)

    assert resposta.status_code == 200
    assert "incidents/incident_form.html" in (t.name for t in resposta.templates)


@pytest.mark.django_db
def test_create_incident_view_post_valid(client: Client) -> None:
    """Valida criação de ocorrência via POST com dados válidos.

    Black-Box (Caixa Fechada): POST com dados válidos → 302 e Incident persistido.
    """
    user = User.objects.create_user(username="cidadao2", password="senha_123")
    client.force_login(user)
    category = Category.objects.create(name="Drenagem")
    url = reverse("incidents:create_incident")

    resposta = client.post(
        url,
        {
            "title": "Bueiro entupido",
            "category": category.pk,
            "latitude": -15.79,
            "longitude": -47.88,
            "description": "",
        },
    )

    assert resposta.status_code == 302
    assert Incident.objects.filter(title="Bueiro entupido", reporter=user).exists()


@pytest.mark.django_db
def test_create_incident_view_post_invalid(client: Client) -> None:
    """Valida que POST com título vazio re-renderiza o formulário com erro.

    Black-Box (Caixa Fechada): POST inválido → HTTP 200 com erros de formulário.
    """
    user = User.objects.create_user(username="cidadao3", password="senha_123")
    client.force_login(user)
    category = Category.objects.create(name="Trânsito")
    url = reverse("incidents:create_incident")

    resposta = client.post(
        url,
        {
            "title": "   ",
            "category": category.pk,
            "latitude": -15.79,
            "longitude": -47.88,
        },
    )

    assert resposta.status_code == 200
    assert "incidents/incident_form.html" in (t.name for t in resposta.templates)


@pytest.mark.django_db
def test_incidents_geojson_api_enriched_properties_authenticated(client: Client) -> None:
    """Black-Box: /api/incidents/ inclui contadores, user_vote, is_subscribed e description."""
    user = User.objects.create_user(username="cidadao_geo", password="senha_123")
    category = Category.objects.create(name="Calçada")
    incident = Incident.objects.create(
        title="Calçada quebrada",
        description="Piso solto na entrada",
        category=category,
        latitude=-15.79,
        longitude=-47.88,
    )
    IncidentValidation.objects.create(
        incident=incident,
        user=user,
        vote_type=IncidentValidation.VoteType.CONFIRM,
    )
    IncidentSubscription.objects.create(user=user, incident=incident)
    client.force_login(user)

    resposta = client.get("/api/incidents/")

    assert resposta.status_code == 200
    props = resposta.json()["features"][0]["properties"]
    assert props["confirm_count"] == 1
    assert props["resolve_count"] == 0
    assert props["user_vote"] == "AINDA_ESTA_LA"
    assert props["is_subscribed"] is True
    assert props["description"] == "Piso solto na entrada"
    assert props["created_at"]


@pytest.mark.django_db
def test_incidents_geojson_api_user_vote_none_after_cooldown_expires(client: Client) -> None:
    """White-Box: user_vote volta a None no GeoJSON após expiração do cooldown."""
    SystemConfiguration.objects.create(vote_cooldown_minutes=10, is_active=True)
    user = User.objects.create_user(username="cidadao_cool", password="senha_123")
    category = Category.objects.create(name="Drenagem")
    incident = Incident.objects.create(title="Bueiro", category=category)
    voto = IncidentValidation.objects.create(
        incident=incident,
        user=user,
        vote_type=IncidentValidation.VoteType.RESOLVE,
    )
    IncidentValidation.objects.filter(pk=voto.pk).update(created_at=timezone.now() - timedelta(minutes=15))
    client.force_login(user)

    resposta = client.get("/api/incidents/")

    props = resposta.json()["features"][0]["properties"]
    assert props["resolve_count"] == 1
    assert props["user_vote"] is None


@pytest.mark.django_db
def test_navbar_shows_admin_link_only_for_staff_users(client: Client) -> None:
    """Black-Box: usuário staff vê link /admin/ na navbar; usuário comum não vê."""
    staff_user = User.objects.create_user(username="staff_unb", password="123", is_staff=True)
    regular_user = User.objects.create_user(username="comum_unb", password="123", is_staff=False)

    client.force_login(staff_user)
    staff_html = client.get("/").content.decode("utf-8")
    assert 'href="/admin/"' in staff_html
    assert "Acessar Painel Administrativo" in staff_html

    client.force_login(regular_user)
    regular_html = client.get("/").content.decode("utf-8")
    assert 'href="/admin/"' not in regular_html


@pytest.mark.django_db
def test_map_page_includes_markercluster_and_map_js(client: Client) -> None:
    """Black-Box: página inicial do mapa carrega Leaflet.markercluster e map.js."""
    html = client.get("/").content.decode("utf-8")
    assert "leaflet.markercluster" in html
    assert "js/map.js" in html


def test_map_js_contains_cluster_and_popup_features() -> None:
    """White-Box: static/js/map.js implementa clustering, clique suave, detalhes e inscrição."""
    js_path = Path(__file__).resolve().parents[2] / "static" / "js" / "map.js"
    js_content = js_path.read_text(encoding="utf-8")

    for token in (
        "markerClusterGroup",
        "clusterclick",
        "Mais detalhes",
        "Acompanhar ocorrência",
        "AINDA_ESTA_LA",
        "JA_FOI_RESOLVIDO",
        "initAreaSelectionMode",
    ):
        assert token in js_content


@pytest.mark.django_db
def test_map_page_renders_area_selection_target_button(client: Client) -> None:
    """Black-Box: GET / renderiza botão flutuante de área de interesse e atributos data-*."""
    html = client.get("/").content.decode("utf-8")
    assert 'id="btn-create-area"' in html
    assert 'title="Criar área de interesse"' in html
    assert 'data-authenticated="false"' in html
    assert "data-login-url=" in html
    assert "data-subscribe-area-url=" in html


@pytest.mark.django_db
def test_incidents_api_returns_existing_incidents_unfiltered(client: Client) -> None:
    """Valida que GET /api/incidents/ sem filtros retorna ocorrências cadastradas.

    Black-Box (Caixa Fechada): API retorna FeatureCollection com coordenadas e
    propriedades esperadas pelo front-end Leaflet.
    """
    user = User.objects.create_user(username="cidadao_mapa", password="senha_123")
    category = Category.objects.create(name="Iluminação", color="#ffc107")
    incident = Incident.objects.create(
        title="Poste apagado na quadra",
        category=category,
        reporter=user,
        latitude=-15.7636,
        longitude=-47.8703,
    )

    resposta = client.get(reverse("incidents:incidents_api"))
    assert resposta.status_code == 200
    dados = resposta.json()
    assert dados["type"] == "FeatureCollection"
    assert len(dados["features"]) == 1

    feature = dados["features"][0]
    assert feature["geometry"]["type"] == "Point"
    assert feature["geometry"]["coordinates"] == [-47.8703, -15.7636]
    assert feature["properties"]["id"] == incident.pk
    assert feature["properties"]["title"] == "Poste apagado na quadra"
    assert feature["properties"]["category"] == "Iluminação"
    assert feature["properties"]["status"] == Incident.Status.ABERTA


@pytest.mark.django_db
def test_incidents_api_bounding_box_includes_inside_and_excludes_outside(
    client: Client,
) -> None:
    """Valida filtro espacial por bounding box em /api/incidents/.

    White-Box (Caixa Branca): apenas ocorrências dentro de min_lat/max_lat/
    min_lng/max_lng são incluídas na resposta.
    """
    user = User.objects.create_user(username="cidadao_bbox", password="senha_123")
    category = Category.objects.create(name="Pavimentação")
    dentro = Incident.objects.create(
        title="Buraco na UnB",
        category=category,
        reporter=user,
        latitude=-15.7636,
        longitude=-47.8703,
    )
    Incident.objects.create(
        title="Ocorrência distante",
        category=category,
        reporter=user,
        latitude=-16.0500,
        longitude=-48.1000,
    )

    resposta = client.get(
        reverse("incidents:incidents_api"),
        {
            "min_lat": -15.80,
            "max_lat": -15.70,
            "min_lng": -47.90,
            "max_lng": -47.80,
        },
    )
    assert resposta.status_code == 200
    features = resposta.json()["features"]
    assert len(features) == 1
    assert features[0]["properties"]["id"] == dentro.pk


@pytest.mark.django_db
def test_map_view_renders_map_container_and_script(client: Client) -> None:
    """Valida que GET / renderiza o container #map e o script map.js."""
    resposta = client.get(reverse("incidents:map"))
    assert resposta.status_code == 200
    assert b'id="map"' in resposta.content
    assert b"js/map.js" in resposta.content


@pytest.mark.django_db
def test_map_template_and_static_script_contract(client: Client) -> None:
    """Valida integração entre template /, container #map e static/js/map.js."""
    from pathlib import Path

    resposta = client.get(reverse("incidents:map"))
    assert resposta.status_code == 200
    html = resposta.content.decode("utf-8")
    assert 'id="map"' in html
    assert "js/map.js" in html
    assert "L.map(" not in html

    map_js = Path("static/js/map.js").read_text(encoding="utf-8")
    assert "/api/incidents/" in map_js
    assert "features" in map_js
    assert "geometry" in map_js
    assert "coordinates" in map_js
    assert "properties" in map_js


@pytest.mark.django_db
def test_map_js_cluster_and_compact_photo_contract() -> None:
    """Valida que map.js desativa clustering no zoom 16 e exibe foto fora dos detalhes."""
    from pathlib import Path

    map_js = Path("static/js/map.js").read_text(encoding="utf-8")
    assert "disableClusteringAtZoom: 16" in map_js
    assert "spiderfyOnMaxZoom: true" in map_js
    assert "maxClusterRadius: 45" in map_js

    photo_idx = map_js.index("${photoHtml}")
    details_idx = map_js.index("js-details-panel")
    assert photo_idx < details_idx


@pytest.mark.django_db
def test_map_js_popup_propagation_and_open_guard() -> None:
    """Valida que map.js protege cliques no popup e evita recarga com popup aberto."""
    from pathlib import Path

    map_js = Path("static/js/map.js").read_text(encoding="utf-8")
    assert "disableClickPropagation" in map_js
    assert "disableScrollPropagation" in map_js
    assert "e.stopPropagation()" in map_js
    assert "map._popup.isOpen()" in map_js
