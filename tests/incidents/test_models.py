"""Testes unitários para os modelos Category, SystemConfiguration e Incident."""

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError

from apps.incidents.models.core import Category, SystemConfiguration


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

def test_create_incident() -> None:
    """Valida a criação de uma ocorrência com coordenadas GPS válidas."""
    # --------------------------------------------------------------------------
    # SPRINT 1 - PASSO 3 (Historieta 1): Teste de Criação de Ocorrência
    # ORIENTAÇÃO TDD: Criar Category e Incident e validar status inicial ABERTA.
    # NOTAS DE IMPLEMENTAÇÃO: Testar também criação sem foto (campo opcional).
    # --------------------------------------------------------------------------
    raise NotImplementedError("TODO: Implementar seguindo TDD")
