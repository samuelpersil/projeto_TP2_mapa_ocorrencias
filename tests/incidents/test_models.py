"""Testes unitários para os modelos Category, SystemConfiguration e Incident."""

import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError

from apps.incidents.models.core import Category, Incident, SystemConfiguration


@pytest.mark.django_db
def test_create_category() -> None:
    """Valida a criação de uma categoria de ocorrência."""

    categoria = Category.objects.create(nome="Buraco", icone="marker", cor="#FF0000")
    categoria_repetida = Category(nome="Buraco", icone="marker", cor="#FF0000")

    assert str(categoria) == "Buraco"

    # Validar que tentar criar uma categoria com nome duplicado lança ValidationError
    with pytest.raises(ValidationError):
        categoria_repetida.full_clean()

    # Validar que tentar salvar uma categoria com nome duplicado lança IntegrityError,
    # mesmo sem o clean(), por causa do unique=True no campo nome
    with pytest.raises(IntegrityError):
        categoria_repetida.save()


@pytest.mark.parametrize(
    "limites",
    [
        {"min_lat": -15.0, "max_lat": -16.0},
        {"min_lng": -47.0, "max_lng": -48.0},
        {"min_lat": -91.0},
        {"max_lat": 91.0},
        {"min_lng": -181.0},
        {"max_lng": 181.0},
    ],
)
def test_system_configuration_rejeita_limites_invalidos(
    limites: dict[str, float],
) -> None:
    """Valida ordem e intervalo geográfico dos limites."""
    configuracao = SystemConfiguration(**limites)

    with pytest.raises(ValidationError):
        configuracao.full_clean()


@pytest.mark.django_db
@pytest.mark.parametrize(
    "latitude, longitude",
    [
        (-91.0, -47.93),
        (91.0, -47.93),
        (-15.78, -181.0),
        (-15.78, 181.0),
    ],
)
def test_incident_rejeita_coordenadas_fora_do_globo(
    latitude: float,
    longitude: float,
) -> None:
    """Valida que ocorrências rejeitam latitude ou longitude fora do globo."""
    categoria = Category.objects.create(nome="Buraco")
    incidente = Incident(
        category=categoria,
        latitude=latitude,
        longitude=longitude,
        description="Buraco na rua",
    )

    with pytest.raises(ValidationError):
        incidente.full_clean()


@pytest.mark.django_db
def test_create_incident() -> None:
    """Valida a criação de uma ocorrência com coordenadas GPS válidas."""

    categoria = Category.objects.create(nome="Buraco")
    reporter = get_user_model().objects.create_user(username="usuario_teste")

    incidente = Incident.objects.create(
        category=categoria,
        latitude=-15.78,
        longitude=-47.93,
        description="Buraco na rua",
        reporter=reporter,
    )
    salvo = Incident.objects.get(pk=incidente.pk)

    assert salvo.category == categoria
    assert salvo.latitude == -15.78
    assert salvo.longitude == -47.93
    assert salvo.description == "Buraco na rua"
    assert salvo.reporter == reporter
    assert salvo.status == Incident.Status.ABERTA
    assert not salvo.photo
    assert salvo.created_at is not None
