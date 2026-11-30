"""Testes unitários para IncidentForm."""

import io
from pathlib import Path

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image

from apps.incidents.forms import IncidentForm
from apps.incidents.models.core import Category, Incident, SystemConfiguration


def _make_test_image(filename: str = "foto.png") -> SimpleUploadedFile:
    """Gera uma imagem PNG válida em memória para testes de upload."""
    buffer = io.BytesIO()
    Image.new("RGB", (2, 2), color="red").save(buffer, format="PNG")
    return SimpleUploadedFile(filename, buffer.getvalue(), content_type="image/png")


@pytest.mark.django_db
def test_incident_form_valid_coordinates() -> None:
    """Valida que coordenadas dentro do bounding box são aceitas e persistem."""
    SystemConfiguration.objects.create(
        min_lat=-16.05,
        max_lat=-15.50,
        min_lng=-48.28,
        max_lng=-47.30,
    )
    category = Category.objects.create(name="Buraco")

    form = IncidentForm(
        data={
            "title": "  Cratera na L2 Norte  ",
            "category": category.pk,
            "description": "",
            "latitude": -15.7636,
            "longitude": -47.8703,
        }
    )

    assert form.is_valid(), form.errors
    incident = form.save()
    assert incident.pk is not None
    assert incident.title == "Cratera na L2 Norte"
    assert incident.status == Incident.Status.ABERTA


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("latitude", "longitude", "error_field"),
    [
        (-16.051, -47.87, "latitude"),
        (-15.499, -47.87, "latitude"),
        (-15.76, -48.281, "longitude"),
        (-15.76, -47.299, "longitude"),
    ],
)
def test_incident_form_out_of_bounds_coordinates(
    latitude: float,
    longitude: float,
    error_field: str,
) -> None:
    """Valida que coordenadas fora do bounding box são rejeitadas com erro claro."""
    SystemConfiguration.objects.create(
        min_lat=-16.05,
        max_lat=-15.50,
        min_lng=-48.28,
        max_lng=-47.30,
    )
    category = Category.objects.create(name="Iluminação")

    form = IncidentForm(
        data={
            "title": "Poste sem luz",
            "category": category.pk,
            "latitude": latitude,
            "longitude": longitude,
        }
    )

    assert form.is_valid() is False
    assert error_field in form.errors
    assert "__all__" in form.errors


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("latitude", "longitude"),
    [
        (-16.05, -48.28),
        (-15.50, -47.30),
    ],
)
def test_incident_form_accepts_exact_boundary_coordinates(
    latitude: float,
    longitude: float,
) -> None:
    """Valida valores de fronteira exatos no bounding box da configuração."""
    SystemConfiguration.objects.create(
        min_lat=-16.05,
        max_lat=-15.50,
        min_lng=-48.28,
        max_lng=-47.30,
    )
    category = Category.objects.create(name="Drenagem")

    form = IncidentForm(
        data={
            "title": "Bueiro entupido",
            "category": category.pk,
            "latitude": latitude,
            "longitude": longitude,
        }
    )

    assert form.is_valid(), form.errors


@pytest.mark.django_db
def test_incident_form_filters_inactive_categories() -> None:
    """Valida que apenas categorias ativas ficam disponíveis e aceitas no formulário."""
    active_cat = Category.objects.create(name="Calçada", is_active=True)
    inactive_cat = Category.objects.create(name="Obsoleta", is_active=False)

    form = IncidentForm()
    queryset = form.fields["category"].queryset
    assert list(queryset) == [active_cat]

    invalid_form = IncidentForm(
        data={
            "title": "Calçada quebrada",
            "category": inactive_cat.pk,
            "latitude": -15.79,
            "longitude": -47.88,
        }
    )
    assert invalid_form.is_valid() is False
    assert "category" in invalid_form.errors


@pytest.mark.django_db
def test_incident_form_accepts_optional_photo_and_description(
    settings: pytest.FixtureRequest,
    tmp_path: Path,
) -> None:
    """Valida envio de foto opcional junto com descrição detalhada."""
    settings.MEDIA_ROOT = tmp_path  # type: ignore[attr-defined]
    category = Category.objects.create(name="Vazamento")
    photo = _make_test_image("agua.png")

    form = IncidentForm(
        data={
            "title": "Vazamento de água na via",
            "category": category.pk,
            "description": "Água jorrando próximo ao meio-fio.",
            "latitude": -15.79,
            "longitude": -47.88,
        },
        files={"photo": photo},
    )

    assert form.is_valid(), form.errors
    incident = form.save()
    assert incident.photo.name.startswith("incidents/photos/")
    assert incident.description == "Água jorrando próximo ao meio-fio."


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("payload", "expected_error_field"),
    [
        ({"title": "   ", "latitude": -15.79, "longitude": -47.88}, "title"),
        ({"title": "Sem coords"}, "latitude"),
        ({"title": "Lat global inválida", "latitude": -95.0, "longitude": -47.88}, "latitude"),
        ({"title": "Lng global inválida", "latitude": -15.79, "longitude": 185.0}, "longitude"),
    ],
)
def test_incident_form_rejects_invalid_payloads(
    payload: dict[str, object],
    expected_error_field: str,
) -> None:
    """Valida rejeição de payloads incompletos, título em branco e WGS84 inválido."""
    category = Category.objects.create(name="Trânsito")
    data = {"category": category.pk, **payload}

    form = IncidentForm(data=data)

    assert form.is_valid() is False
    assert expected_error_field in form.errors
