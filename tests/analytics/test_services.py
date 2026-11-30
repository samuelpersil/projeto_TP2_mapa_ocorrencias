"""Testes dos pipelines analíticos com Pandas e mapa de calor."""

import json
from datetime import UTC, datetime
from typing import Any

import pytest

from apps.analytics.services import (
    compute_active_users_per_day,
    compute_incidents_by_category_and_region,
    compute_temporal_evolution,
    compute_top_search_queries,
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


def _registro_de(reporter_id: int | None, dia: str, hora_utc: int = 15) -> dict[str, Any]:
    """Monta uma ocorrência simulada com autor (None = registro anônimo)."""
    registro = _registro_em(dia, hora_utc)
    registro["reporter_id"] = reporter_id
    return registro


def _buscas(*termos: str | None) -> list[dict[str, Any]]:
    """Monta registros simulados de SearchLog, um para cada termo buscado."""
    return [{"query_text": termo} for termo in termos]


def _ponto(lat: float, lng: float, status: str | None = None) -> dict[str, Any]:
    """Monta uma ocorrência simulada com os campos usados no mapa de calor."""
    ocorrencia: dict[str, Any] = {"latitude": lat, "longitude": lng}
    if status is not None:
        ocorrencia["status"] = status
    return ocorrencia


def _registro_em(dia: str, hora_utc: int = 15) -> dict[str, Any]:
    """Monta uma ocorrência simulada criada em AAAA-MM-DD, no horário UTC dado.

    O padrão (15h UTC) equivale a meio-dia em Brasília, longe da virada do dia.
    """
    momento = datetime.fromisoformat(f"{dia}T{hora_utc:02d}:00:00")
    return {"created_at": momento.replace(tzinfo=UTC)}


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
    queryset = FakeQuerySet([{"latitude": -15.7636, "longitude": -47.8703, "status": "ABERTA"}])

    pontos = generate_heatmap_coordinates(queryset)

    assert json.loads(json.dumps(pontos)) == pontos
    assert pontos == [[-15.7636, -47.8703, 0.5]]


def test_compute_temporal_evolution_empty() -> None:
    """Sem ocorrências, a série temporal deve ser uma lista vazia."""
    assert compute_temporal_evolution([]) == []


def test_compute_temporal_evolution_diaria() -> None:
    """Agrupa as ocorrências por dia (freq='D', que é o padrão)."""
    dados = [
        _registro_em("2026-11-25"),
        _registro_em("2026-11-25"),
        _registro_em("2026-11-26"),
    ]

    serie = compute_temporal_evolution(dados)

    assert serie == [
        {"date": "2026-11-25", "total": 2},
        {"date": "2026-11-26", "total": 1},
    ]


def test_compute_temporal_evolution_preenche_dias_sem_ocorrencia() -> None:
    """Dias sem ocorrência entram na série com total 0 (gráfico sem buracos)."""
    dados = [_registro_em("2026-11-25"), _registro_em("2026-11-27")]

    serie = compute_temporal_evolution(dados)

    assert serie == [
        {"date": "2026-11-25", "total": 1},
        {"date": "2026-11-26", "total": 0},
        {"date": "2026-11-27", "total": 1},
    ]


def test_compute_temporal_evolution_ordem_cronologica() -> None:
    """A série sai em ordem cronológica mesmo com a entrada embaralhada."""
    dados = [_registro_em("2026-11-27"), _registro_em("2026-11-25")]

    datas = [item["date"] for item in compute_temporal_evolution(dados)]

    assert datas == sorted(datas)


def test_compute_temporal_evolution_semanal() -> None:
    """Agrupa por semana (freq='W'); a data é o domingo em que a semana termina."""
    dados = [
        _registro_em("2026-11-23"),  # segunda
        _registro_em("2026-11-25"),  # quarta, mesma semana
        _registro_em("2026-12-01"),  # terça da semana seguinte
    ]

    serie = compute_temporal_evolution(dados, freq="W")

    assert serie == [
        {"date": "2026-11-29", "total": 2},
        {"date": "2026-12-06", "total": 1},
    ]


def test_compute_temporal_evolution_usa_fuso_de_brasilia() -> None:
    """01h UTC de 26/11 ainda é 22h de 25/11 em Brasília, então conta em 25/11."""
    serie = compute_temporal_evolution([_registro_em("2026-11-26", hora_utc=1)])

    assert serie == [{"date": "2026-11-25", "total": 1}]


def test_compute_temporal_evolution_serializavel_e_queryset() -> None:
    """O retorno vira JSON e a entrada pode ser um QuerySet (objeto com .values())."""
    queryset = FakeQuerySet([_registro_em("2026-11-25")])

    serie = compute_temporal_evolution(queryset)

    assert json.loads(json.dumps(serie)) == serie
    assert serie == [{"date": "2026-11-25", "total": 1}]


def test_compute_active_users_per_day_empty() -> None:
    """Sem ocorrências, a lista de usuários ativos deve ser vazia."""
    assert compute_active_users_per_day([]) == []


def test_compute_active_users_per_day() -> None:
    """Conta usuários distintos em cada dia."""
    dados = [
        _registro_de(1, "2026-11-25"),
        _registro_de(2, "2026-11-25"),
        _registro_de(1, "2026-11-26"),
    ]

    resultado = compute_active_users_per_day(dados)

    assert resultado == [
        {"date": "2026-11-25", "active_users": 2},
        {"date": "2026-11-26", "active_users": 1},
    ]


def test_compute_active_users_per_day_mesmo_usuario_conta_uma_vez() -> None:
    """Vários registros do mesmo usuário no mesmo dia contam como 1 (nunique)."""
    dados = [
        _registro_de(1, "2026-11-25"),
        _registro_de(1, "2026-11-25"),
        _registro_de(1, "2026-11-25"),
    ]

    assert compute_active_users_per_day(dados) == [{"date": "2026-11-25", "active_users": 1}]


def test_compute_active_users_per_day_ignora_anonimos() -> None:
    """Registros sem autor não contam e dias só com anônimos não aparecem."""
    dados = [
        _registro_de(1, "2026-11-25"),
        _registro_de(None, "2026-11-25"),
        _registro_de(None, "2026-11-26"),
    ]

    assert compute_active_users_per_day(dados) == [{"date": "2026-11-25", "active_users": 1}]


def test_compute_active_users_per_day_ordem_cronologica() -> None:
    """A lista sai em ordem cronológica mesmo com a entrada embaralhada."""
    dados = [_registro_de(1, "2026-11-27"), _registro_de(2, "2026-11-25")]

    datas = [item["date"] for item in compute_active_users_per_day(dados)]

    assert datas == sorted(datas)


def test_compute_active_users_per_day_usa_fuso_de_brasilia() -> None:
    """01h UTC de 26/11 ainda é 25/11 em Brasília, então os dois caem no mesmo dia."""
    dados = [
        _registro_de(1, "2026-11-26", hora_utc=1),
        _registro_de(2, "2026-11-25"),
    ]

    assert compute_active_users_per_day(dados) == [{"date": "2026-11-25", "active_users": 2}]


def test_compute_active_users_per_day_serializavel_e_queryset() -> None:
    """O retorno vira JSON e a entrada pode ser um QuerySet (objeto com .values())."""
    queryset = FakeQuerySet([_registro_de(1, "2026-11-25")])

    resultado = compute_active_users_per_day(queryset)

    assert json.loads(json.dumps(resultado)) == resultado
    assert resultado == [{"date": "2026-11-25", "active_users": 1}]


def test_compute_top_search_queries_empty() -> None:
    """Sem buscas registradas, o ranking deve ser uma lista vazia."""
    assert compute_top_search_queries([]) == []


def test_compute_top_search_queries_ordem_decrescente() -> None:
    """Os termos saem do mais buscado para o menos buscado."""
    dados = _buscas("lixo", "buraco", "iluminação", "buraco", "iluminação", "buraco")

    ranking = compute_top_search_queries(dados)

    assert ranking == [
        {"query": "buraco", "total": 3},
        {"query": "iluminação", "total": 2},
        {"query": "lixo", "total": 1},
    ]


def test_compute_top_search_queries_respeita_limit() -> None:
    """O parâmetro limit corta o ranking nos N termos mais buscados."""
    dados = _buscas("lixo", "buraco", "iluminação", "buraco", "iluminação", "buraco")

    ranking = compute_top_search_queries(dados, limit=2)

    assert [item["query"] for item in ranking] == ["buraco", "iluminação"]


def test_compute_top_search_queries_limit_padrao_e_10() -> None:
    """Sem informar o limit, devolve no máximo 10 termos."""
    dados = _buscas(*[f"termo{numero:02d}" for numero in range(12)])

    assert len(compute_top_search_queries(dados)) == 10


def test_compute_top_search_queries_desempate_alfabetico() -> None:
    """Em caso de empate na frequência, desempata por ordem alfabética."""
    dados = _buscas("zebra", "abelha", "zebra", "abelha", "mesa")

    ranking = compute_top_search_queries(dados)

    assert [item["query"] for item in ranking] == ["abelha", "zebra", "mesa"]


def test_compute_top_search_queries_ignora_termos_vazios() -> None:
    """Termos vazios, só com espaços ou None não entram no ranking."""
    dados = _buscas("buraco", "", "   ", None, "buraco")

    assert compute_top_search_queries(dados) == [{"query": "buraco", "total": 2}]


def test_compute_top_search_queries_serializavel_e_queryset() -> None:
    """O retorno vira JSON e a entrada pode ser um QuerySet (objeto com .values())."""
    queryset = FakeQuerySet(_buscas("buraco", "buraco"))

    ranking = compute_top_search_queries(queryset)

    assert json.loads(json.dumps(ranking)) == ranking
    assert ranking == [{"query": "buraco", "total": 2}]


def test_load_ride_df_geojson_has_68_localities() -> None:
    """Valida que o GeoJSON padrão possui 35 RAs do DF e 33 municípios do Entorno."""
    from apps.analytics.services import load_ride_df_geojson

    data = load_ride_df_geojson()
    assert data["type"] == "FeatureCollection"
    assert len(data["features"]) == 68
    ras = [f for f in data["features"] if f["properties"]["tipo"] == "RA"]
    muns = [f for f in data["features"] if f["properties"]["tipo"] == "Municipio"]
    assert len(ras) == 35
    assert len(muns) == 33


@pytest.mark.parametrize(
    ("lat", "lon", "expected_name", "expected_uf"),
    [
        (-15.8364, -48.0264, "Águas Claras", "DF"),
        (-15.7942, -47.8825, "Plano Piloto", "DF"),
        (-15.8222, -48.1069, "Ceilândia", "DF"),
        (-16.0658, -47.9794, "Valparaíso de Goiás", "GO"),
        (-16.3575, -46.9061, "Unaí", "MG"),
    ],
)
def test_classify_ride_df_location_known_localities(
    lat: float, lon: float, expected_name: str, expected_uf: str
) -> None:
    """Valida classificação exata para RAs do DF e municípios do Entorno."""
    from apps.analytics.services import classify_ride_df_location

    res = classify_ride_df_location(lat, lon)
    assert res["nome"] == expected_name
    assert res["uf"] == expected_uf
    assert res["distancia_km"] == 0.0


def test_classify_ride_df_location_polygon_priority() -> None:
    """Valida prioridade de contenção Polygon antes do fallback por Haversine."""
    from apps.analytics.services import classify_ride_df_location

    synthetic = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "properties": {"nome": "Zona Teste", "uf": "DF", "tipo": "RA", "codigo": "RA-T"},
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [
                        [
                            [-48.0, -15.8],
                            [-47.9, -15.8],
                            [-47.9, -15.7],
                            [-48.0, -15.7],
                            [-48.0, -15.8],
                        ]
                    ],
                },
            }
        ],
    }
    res = classify_ride_df_location(-15.75, -47.95, geojson_data=synthetic)
    assert res["nome"] == "Zona Teste"


def test_classify_ride_df_location_invalid_and_outside() -> None:
    """Valida ValueError para coordenadas inválidas e retorno Fora da RIDE-DF."""
    from apps.analytics.services import classify_ride_df_location

    for bad_lat, bad_lon in [(None, -47.8), (-15.7, None), (float("nan"), -47.8), (95.0, -47.8)]:
        with pytest.raises(ValueError):
            classify_ride_df_location(bad_lat, bad_lon)

    outside = classify_ride_df_location(-23.5505, -46.6333)
    assert outside["nome"] == "Fora da RIDE-DF"
    assert outside["codigo"] == "EXTERNO"
