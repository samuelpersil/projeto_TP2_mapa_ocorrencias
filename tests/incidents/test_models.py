"""Testes unitários para os modelos Category, SystemConfiguration, Incident e Admin."""

import io
from pathlib import Path

import pytest
from django.contrib import admin
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, RequestFactory
from PIL import Image

from apps.incidents.admin import (
    CategoryAdmin,
    IncidentAdmin,
    SystemConfigurationAdmin,
)
from apps.incidents.models.core import (
    DEFAULT_MAX_LAT,
    DEFAULT_MIN_LAT,
    Category,
    Incident,
    SystemConfiguration,
)

User = get_user_model()


def _make_test_image(filename: str = "foto.png") -> SimpleUploadedFile:
    """Gera uma imagem PNG válida em memória para testes de upload."""
    buffer = io.BytesIO()
    Image.new("RGB", (2, 2), color="blue").save(buffer, format="PNG")
    return SimpleUploadedFile(filename, buffer.getvalue(), content_type="image/png")


@pytest.mark.django_db
def test_create_category() -> None:
    """Valida a criação de uma categoria de ocorrência, __str__ e unicidade."""
    category = Category.objects.create(
        name="  Buraco na via  ",
        icon="bi-cone-striped",
        color="#ff6600",
    )

    assert category.pk is not None
    assert category.name == "Buraco na via"
    assert category.is_active is True
    assert str(category) == "Buraco na via"

    with pytest.raises(ValidationError):
        Category.objects.create(name="Buraco na via")


@pytest.mark.django_db
def test_category_portuguese_aliases_compatibility() -> None:
    """Valida retrocompatibilidade com kwargs e propriedades em português (nome, icone, cor)."""
    category = Category.objects.create(nome="Buraco", icone="marker", cor="#FF0000")

    assert category.name == "Buraco"
    assert category.nome == "Buraco"
    assert category.icone == "marker"
    assert category.cor == "#FF0000"
    assert str(category) == "Buraco"


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("kwargs", "expected_field"),
    [
        ({"name": "   "}, "name"),
        ({"name": "Iluminação", "icon": "  "}, "icon"),
        ({"name": "Iluminação", "color": "  "}, "color"),
    ],
)
def test_category_rejects_empty_required_fields(
    kwargs: dict[str, str],
    expected_field: str,
) -> None:
    """Valida que Category rejeita nome, ícone ou cor vazios."""
    with pytest.raises(ValidationError) as exc_info:
        Category.objects.create(**kwargs)

    assert expected_field in exc_info.value.message_dict


@pytest.mark.django_db
def test_system_configuration_singleton() -> None:
    """Valida que SystemConfiguration mantém apenas uma instância ativa e alias de limiar."""
    active_config = SystemConfiguration.objects.create(
        min_lat=-16.489427,
        max_lat=-15.326843,
        min_lng=-48.482469,
        max_lng=-47.079097,
        limiar_confirmacao=2,
        resolve_threshold=3,
        is_active=True,
    )

    assert SystemConfiguration.get_active() == active_config
    assert active_config.confirm_threshold == 2
    assert active_config.limiar_confirmacao == 2
    assert "Ativa" in str(active_config)

    # Segunda instância ativa deve ser bloqueada.
    with pytest.raises(ValidationError) as exc_info:
        SystemConfiguration.objects.create(is_active=True)
    assert "is_active" in exc_info.value.message_dict

    # Instância inativa pode coexistir para histórico.
    inactive_config = SystemConfiguration.objects.create(is_active=False)
    assert "Inativa" in str(inactive_config)
    assert SystemConfiguration.get_active() == active_config


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("kwargs", "expected_field"),
    [
        ({"min_lat": -15.0, "max_lat": -16.0}, "max_lat"),
        ({"min_lat": -91.0, "max_lat": -15.5}, "min_lat"),
        ({"min_lat": -16.0, "max_lat": 91.0}, "max_lat"),
        ({"min_lng": -47.0, "max_lng": -48.0}, "max_lng"),
        ({"min_lng": -181.0, "max_lng": -47.0}, "min_lng"),
        ({"min_lng": -48.0, "max_lng": 181.0}, "max_lng"),
        ({"confirm_threshold": 0}, "confirm_threshold"),
        ({"resolve_threshold": 0}, "resolve_threshold"),
    ],
)
def test_system_configuration_rejects_invalid_bounds_and_thresholds(
    kwargs: dict[str, float | int],
    expected_field: str,
) -> None:
    """Valida limites WGS84, inversão de bounding box e limiares mínimos."""
    with pytest.raises(ValidationError) as exc_info:
        SystemConfiguration.objects.create(**kwargs)

    assert expected_field in exc_info.value.message_dict


def test_system_configuration_clean_contract_assertions() -> None:
    """Valida assertivas de entrada em SystemConfiguration.clean()."""
    config = SystemConfiguration(min_lat=None, max_lat=-15.5)  # type: ignore[arg-type]
    with pytest.raises(AssertionError):
        config.clean()


@pytest.mark.django_db
def test_create_incident() -> None:
    """Valida a criação de uma ocorrência com coordenadas GPS válidas e sem foto."""
    SystemConfiguration.objects.create()
    category = Category.objects.create(name="Iluminação Pública")
    user = User.objects.create_user(username="cidadao_1", password="secret")

    incident = Incident.objects.create(
        title="Poste apagado na quadra",
        category=category,
        reporter=user,
        latitude=-15.793889,
        longitude=-47.882778,
    )

    assert incident.pk is not None
    assert incident.status == Incident.Status.ABERTA
    assert incident.description == ""
    assert not incident.photo
    assert incident.created_at is not None
    assert "Poste apagado na quadra" in str(incident)
    assert "Aberta" in str(incident)


@pytest.mark.django_db
def test_create_incident_anonymous_with_photo_and_boundary_coords(
    settings: pytest.FixtureRequest,
    tmp_path: Path,
) -> None:
    """Valida criação anônima com foto opcional e coordenadas exatas na borda do DF."""
    settings.MEDIA_ROOT = tmp_path  # type: ignore[attr-defined]
    SystemConfiguration.objects.create(
        min_lat=-16.489427,
        max_lat=-15.326843,
        min_lng=-48.482469,
        max_lng=-47.079097,
    )
    category = Category.objects.create(name="Coleta de Lixo")
    photo = _make_test_image("lixo.png")

    incident = Incident.objects.create(
        title="Entulho na esquina",
        category=category,
        reporter=None,
        latitude=-16.489427,
        longitude=-47.079097,
        description="Acúmulo de entulho na calçada.",
        photo=photo,
    )

    assert incident.reporter is None
    assert incident.photo.name.startswith("incidents/photos/")
    assert incident.description == "Acúmulo de entulho na calçada."


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("latitude", "longitude", "expected_field"),
    [
        (-16.4895, -47.88, "latitude"),
        (-15.3268, -47.88, "latitude"),
        (-15.79, -48.4825, "longitude"),
        (-15.79, -47.0790, "longitude"),
        (-91.0, -47.88, "latitude"),
        (-15.79, 181.0, "longitude"),
    ],
)
def test_incident_rejects_out_of_bounds_coordinates(
    latitude: float,
    longitude: float,
    expected_field: str,
) -> None:
    """Valida rejeição de coordenadas fora do bounding box do DF ou dos limites WGS84."""
    SystemConfiguration.objects.create(
        min_lat=-16.489427,
        max_lat=-15.326843,
        min_lng=-48.482469,
        max_lng=-47.079097,
    )
    category = Category.objects.create(name="Asfalto")

    with pytest.raises(ValidationError) as exc_info:
        Incident.objects.create(
            title="Buraco fundo",
            category=category,
            latitude=latitude,
            longitude=longitude,
        )

    assert expected_field in exc_info.value.message_dict


@pytest.mark.django_db
def test_incident_rejects_inactive_category_invalid_status_and_empty_title() -> None:
    """Valida regras de domínio: categoria ativa, status válido e título não vazio."""
    inactive_category = Category.objects.create(name="Desativada", is_active=False)
    active_category = Category.objects.create(name="Ativa", is_active=True)

    with pytest.raises(ValidationError) as cat_exc:
        Incident.objects.create(
            title="Teste categoria inativa",
            category=inactive_category,
            latitude=-15.79,
            longitude=-47.88,
        )
    assert "category" in cat_exc.value.message_dict

    with pytest.raises(ValidationError) as status_exc:
        Incident.objects.create(
            title="Teste status inválido",
            category=active_category,
            latitude=-15.79,
            longitude=-47.88,
            status="INEXISTENTE",
        )
    assert "status" in status_exc.value.message_dict

    with pytest.raises(ValidationError) as title_exc:
        Incident.objects.create(
            title="   ",
            category=active_category,
            latitude=-15.79,
            longitude=-47.88,
        )
    assert "title" in title_exc.value.message_dict


def test_incident_clean_contract_assertions() -> None:
    """Valida assertivas de pré-condição em Incident.clean()."""
    incident = Incident(title="Teste sem categoria")
    with pytest.raises(AssertionError):
        incident.clean()


@pytest.mark.django_db
def test_admin_registration_actions_and_changelist(client: Client) -> None:
    """Valida registro no Admin, ações em lote, resumo geográfico e changelist."""
    assert isinstance(admin.site._registry[Category], CategoryAdmin)
    assert isinstance(admin.site._registry[SystemConfiguration], SystemConfigurationAdmin)
    assert isinstance(admin.site._registry[Incident], IncidentAdmin)

    config = SystemConfiguration.objects.create()
    config_admin = admin.site._registry[SystemConfiguration]
    assert f"Lat [{DEFAULT_MIN_LAT}, {DEFAULT_MAX_LAT}]" in config_admin.bounding_box_summary(config)

    category = Category.objects.create(name="Sinalização")
    incident = Incident.objects.create(
        title="Semáforo quebrado",
        category=category,
        latitude=-15.79,
        longitude=-47.88,
    )

    superuser = User.objects.create_superuser(
        username="admin_giovanna",
        email="admin@unb.br",
        password="admin_password_123",
    )
    client.force_login(superuser)

    changelist_response = client.get("/admin/incidents/incident/")
    assert changelist_response.status_code == 200
    assert changelist_response.context_data["incident_summary"]["total"] == 1
    assert changelist_response.context_data["incident_summary"]["abertas"] == 1

    request = RequestFactory().post("/admin/incidents/incident/")
    request.user = superuser
    incident_admin = admin.site._registry[Incident]

    # Evita dependência do middleware de mensagens na chamada direta da action.
    incident_admin.message_user = lambda *args, **kwargs: None  # type: ignore[method-assign]
    incident_admin.mark_as_confirmed(request, Incident.objects.filter(pk=incident.pk))
    incident.refresh_from_db()
    assert incident.status == Incident.Status.CONFIRMADA

    incident_admin.mark_as_resolved(request, Incident.objects.filter(pk=incident.pk))
    incident.refresh_from_db()
    assert incident.status == Incident.Status.RESOLVIDA
