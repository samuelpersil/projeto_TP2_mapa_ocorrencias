"""Testes dos pipelines analíticos com Pandas e mapa de calor."""

import json
from typing import Any

from apps.analytics.services import (
    compute_incidents_by_category_and_region,
    generate_heatmap_coordinates,
)


class FakeQuerySet:
    """Simula um QuerySet do Django que só entende o método values()."""

    def __init__(self, rows: list[dict[str, Any]]) -> None:
        """Guarda as linhas, usando os nomes de campo que o ORM devolveria."""
        self._rows = rows

    def values(self, *fields: str) -> list[dict[str, Any]]:
        """Devolve apenas os campos pedidos, como o ORM faria."""
        return [{campo: linha[campo] for campo in fields} for linha in self._rows]


def _incidente(category: str, lat: float, lng: float) -> dict[str, Any]:
    """Monta uma ocorrência simulada com os campos usados na agregação."""
    return {"category": category, "latitude": lat, "longitude": lng}


def _ponto(lat: float, lng: float, status: str | None = None) -> dict[str, Any]:
    """Monta uma ocorrência simulada com os campos usados no mapa de calor."""
    ocorrencia: dict[str, Any] = {"latitude": lat, "longitude": lng}
    if status is not None:
        ocorrencia["status"] = status
    return ocorrencia


# Duas ocorrências na mesma célula da grade (-15.76, -47.87) e uma em outra.
DADOS_EXEMPLO = [
    _incidente("Buraco", -15.7636, -47.8703),
    _incidente("Buraco", -15.7641, -47.8699),
    _incidente("Iluminação", -15.7602, -47.8704),
]


def test_compute_incidents_by_category_and_region_empty() -> None:
    """Conjunto vazio deve retornar estrutura segura, sem lançar exceção."""
    resultado = compute_incidents_by_category_and_region([])

    assert resultado == {
        "total": 0,
        "by_category": {},
        "by_region": {},
        "by_category_and_region": [],
    }


def test_compute_incidents_by_category_and_region() -> None:
    """Valida agregação de ocorrências por categoria e região com Pandas."""
    resultado = compute_incidents_by_category_and_region(DADOS_EXEMPLO)

    assert resultado["total"] == 3
    assert resultado["by_category"] == {"Buraco": 2, "Iluminação": 1}
    # A região é uma célula de grade: lat/lng arredondados para 2 casas.
    assert resultado["by_region"] == {"-15.76,-47.87": 3}


def test_compute_incidents_by_category_and_region_cruzamento() -> None:
    """Valida a contagem cruzada de categoria e região."""
    dados = DADOS_EXEMPLO + [_incidente("Buraco", -15.8100, -47.9000)]

    resultado = compute_incidents_by_category_and_region(dados)

    assert resultado["by_region"] == {"-15.76,-47.87": 3, "-15.81,-47.90": 1}
    assert {
        "category": "Buraco",
        "region": "-15.76,-47.87",
        "total": 2,
    } in resultado["by_category_and_region"]
    assert {
        "category": "Buraco",
        "region": "-15.81,-47.90",
        "total": 1,
    } in resultado["by_category_and_region"]


def test_compute_incidents_by_category_and_region_serializavel() -> None:
    """O retorno deve virar JSON sem erro (sem tipos numpy escondidos)."""
    resultado = compute_incidents_by_category_and_region(DADOS_EXEMPLO)

    assert json.loads(json.dumps(resultado)) == resultado


def test_compute_incidents_by_category_and_region_aceita_queryset() -> None:
    """Valida que um objeto com .values() (QuerySet) também é aceito."""
    # O ORM devolve o nome da categoria na chave "category__name".
    queryset = FakeQuerySet(
        [
            {"category__name": "Buraco", "latitude": -15.7636, "longitude": -47.8703},
            {"category__name": "Buraco", "latitude": -15.7641, "longitude": -47.8699},
        ]
    )

    resultado = compute_incidents_by_category_and_region(queryset)

    assert resultado["total"] == 2
    assert resultado["by_category"] == {"Buraco": 2}


def test_generate_heatmap_coordinates_empty() -> None:
    """Sem ocorrências, a lista de pontos deve ser vazia."""
    assert generate_heatmap_coordinates([]) == []


def test_generate_heatmap_coordinates() -> None:
    """Valida geração de triplas [lat, lng, intensity] para Leaflet.heat."""
    dados = [_ponto(-15.7636, -47.8703, "CONFIRMADA")]

    pontos = generate_heatmap_coordinates(dados)

    assert pontos == [[-15.7636, -47.8703, 1.0]]


def test_generate_heatmap_coordinates_formato() -> None:
    """Cada ponto é uma lista com 3 valores float, como o Leaflet.heat espera."""
    dados = [_ponto(-15.7636, -47.8703, "ABERTA"), _ponto(-15.8, -47.9, "RESOLVIDA")]

    pontos = generate_heatmap_coordinates(dados)

    assert len(pontos) == 2
    for ponto in pontos:
        assert isinstance(ponto, list)
        assert len(ponto) == 3
        assert all(isinstance(valor, float) for valor in ponto)


def test_generate_heatmap_coordinates_intensidade_por_status() -> None:
    """A intensidade depende do status: confirmada pesa mais que resolvida."""
    dados = [
        _ponto(-15.70, -47.80, "CONFIRMADA"),
        _ponto(-15.71, -47.81, "ABERTA"),
        _ponto(-15.72, -47.82, "RESOLVIDA"),
    ]

    intensidades = [ponto[2] for ponto in generate_heatmap_coordinates(dados)]

    assert intensidades == [1.0, 0.5, 0.2]


def test_generate_heatmap_coordinates_status_ausente_ou_desconhecido() -> None:
    """Status ausente ou desconhecido usa a intensidade padrão (0.5)."""
    dados = [_ponto(-15.70, -47.80), _ponto(-15.71, -47.81, "OUTRO")]

    intensidades = [ponto[2] for ponto in generate_heatmap_coordinates(dados)]

    assert intensidades == [0.5, 0.5]


def test_generate_heatmap_coordinates_serializavel_e_queryset() -> None:
    """O retorno vira JSON e a entrada pode ser um QuerySet (objeto com .values())."""
    queryset = FakeQuerySet(
        [{"latitude": -15.7636, "longitude": -47.8703, "status": "ABERTA"}]
    )

    pontos = generate_heatmap_coordinates(queryset)

    assert json.loads(json.dumps(pontos)) == pontos
    assert pontos == [[-15.7636, -47.8703, 0.5]]
