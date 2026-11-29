"""Testes unitários para os modelos Category, SystemConfiguration e Incident."""

import pytest

from apps.incidents.models.core import Category, SystemConfiguration, Incident
from django.core.exceptions import ValidationError


@pytest.mark.django_db
def test_create_category() -> None:
    """Valida a criação de uma categoria de ocorrência."""

    categoria = Category.objects.create(nome="Buraco", icone="marker", cor="#FF0000")
    categoria_repetida = Category(nome="Buraco", icone="marker", cor="#FF0000")

    assert str(categoria) == "Buraco"

    # Validar que tentar criar uma categoria com nome duplicado lança ValidationError
    with pytest.raises(ValidationError):
        categoria_repetida.full_clean()


def test_system_configuration_singleton() -> None:
    """Valida que SystemConfiguration mantém apenas uma instância ativa."""
    # --------------------------------------------------------------------------
    # SPRINT 1 - PASSO 2 (Historieta 6): Teste de Singleton de Configuração
    # ORIENTAÇÃO TDD: Garantir que bounding box GPS inválido lance ValidationError.
    # NOTAS DE IMPLEMENTAÇÃO: Usar pytest.raises(ValidationError).
    # --------------------------------------------------------------------------
    raise NotImplementedError("TODO: Implementar seguindo TDD")


def test_create_incident() -> None:
    """Valida a criação de uma ocorrência com coordenadas GPS válidas."""
    # --------------------------------------------------------------------------
    # SPRINT 1 - PASSO 3 (Historieta 1): Teste de Criação de Ocorrência
    # ORIENTAÇÃO TDD: Criar Category e Incident e validar status inicial ABERTA.
    # NOTAS DE IMPLEMENTAÇÃO: Testar também criação sem foto (campo opcional).
    # --------------------------------------------------------------------------
    raise NotImplementedError("TODO: Implementar seguindo TDD")
