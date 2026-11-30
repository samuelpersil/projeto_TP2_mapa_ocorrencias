"""Pipelines analíticos com Pandas para estatísticas e mapas de calor.

Responsável pelo Módulo 5: Samuel Pereira da Silveira (Product Owner).
"""

import json
import math
from functools import lru_cache
from pathlib import Path
from typing import Any

import pandas as pd
from django.conf import settings

_RIDE_DF_GEOJSON_PATH = Path(__file__).resolve().parent / "data" / "ride_df_localidades.geojson"


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calcula a distância geodésica em quilômetros entre dois pontos WGS84."""
    r_km = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)
    a = math.sin(d_phi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2
    return 2 * r_km * math.atan2(math.sqrt(a), math.sqrt(1 - a))


# Nome do campo no QuerySet (ORM) para cada coluna lógica do DataFrame.
# A categoria é uma ForeignKey, então o ORM devolve "category__name".
_CAMPOS_ORM = {"category": "category__name"}

# Quantidade de casas decimais usada para agrupar coordenadas em "regiões".
# Duas casas equivalem a células de grade de aproximadamente 1 km.
_CASAS_REGIAO = 2

# Intensidade de cada ocorrência no mapa de calor, de acordo com o status.
# Ocorrências confirmadas pesam mais; as resolvidas quase não esquentam o mapa.
_INTENSIDADE_POR_STATUS = {"CONFIRMADA": 1.0, "ABERTA": 0.5, "RESOLVIDA": 0.2}
_INTENSIDADE_PADRAO = 0.5


def _to_dataframe(data: Any, fields: list[str]) -> pd.DataFrame:
    """Converte um QuerySet ou uma lista de dicionários em DataFrame.

    Args:
        data: QuerySet do Django (qualquer objeto com ``.values()``) ou lista
            de dicionários com as chaves indicadas em ``fields``.
        fields: Nomes lógicos das colunas desejadas no DataFrame.

    Returns:
        DataFrame com exatamente as colunas pedidas (vazio se não houver dados).
    """
    if hasattr(data, "values"):
        campos_orm = [_CAMPOS_ORM.get(campo, campo) for campo in fields]
        linhas = list(data.values(*campos_orm))
        quadro = pd.DataFrame(linhas, columns=campos_orm)
        return quadro.rename(columns={v: k for k, v in _CAMPOS_ORM.items()})
    return pd.DataFrame(list(data), columns=fields)


def _region_label(latitude: float, longitude: float) -> str:
    """Gera o rótulo da célula de grade, por exemplo ``"-15.76,-47.87"``."""
    return f"{latitude:.{_CASAS_REGIAO}f},{longitude:.{_CASAS_REGIAO}f}"


def _to_local_time(momentos: pd.Series) -> pd.Series:
    """Converte datas e horas para o fuso do projeto (settings.TIME_ZONE)."""
    return pd.to_datetime(momentos, utc=True).dt.tz_convert(settings.TIME_ZONE)


def compute_incidents_by_category_and_region(
    queryset: Any,
) -> dict[str, Any]:
    """Agrega ocorrências por categoria e região utilizando Pandas DataFrame.

    A "região" é uma célula de grade obtida arredondando latitude e longitude
    para duas casas decimais.

    Args:
        queryset: QuerySet de ``Incident`` ou lista de dicionários com as chaves
            ``category``, ``latitude`` e ``longitude``.

    Returns:
        Dicionário serializável em JSON com as chaves ``total``,
        ``by_category``, ``by_region`` e ``by_category_and_region``. Quando não
        há dados, devolve contagens zeradas e coleções vazias.
    """
    quadro = _to_dataframe(queryset, ["category", "latitude", "longitude"])
    if quadro.empty:
        return {
            "total": 0,
            "by_category": {},
            "by_region": {},
            "by_category_and_region": [],
        }

    quadro["region"] = [
        _region_label(lat, lng) for lat, lng in zip(quadro["latitude"], quadro["longitude"], strict=True)
    ]
    por_categoria = quadro.groupby("category").size()
    por_regiao = quadro.groupby("region").size()
    cruzado = quadro.groupby(["category", "region"]).size()

    # int()/str() evitam tipos do numpy, que o json.dumps não consegue serializar.
    return {
        "total": int(len(quadro)),
        "by_category": {str(chave): int(qtd) for chave, qtd in por_categoria.items()},
        "by_region": {str(chave): int(qtd) for chave, qtd in por_regiao.items()},
        "by_category_and_region": [
            {"category": str(cat), "region": str(reg), "total": int(qtd)}
            for (cat, reg), qtd in cruzado.items()
        ],
    }


def compute_temporal_evolution(
    queryset: Any,
    freq: str = "D",
) -> list[dict[str, Any]]:
    """Calcula a evolução temporal (diária ou semanal) das ocorrências.

    As datas são convertidas para o fuso do projeto antes de agrupar, e períodos
    sem ocorrência entram na série com total 0.

    Args:
        queryset: QuerySet de ``Incident`` ou lista de dicionários com a chave
            ``created_at``.
        freq: Frequência do Pandas, ``"D"`` (diária) ou ``"W"`` (semanal). Na
            semanal, a data é o domingo em que a semana termina.

    Returns:
        Lista ordenada de ``{"date": "AAAA-MM-DD", "total": n}``.
    """
    quadro = _to_dataframe(queryset, ["created_at"])
    if quadro.empty:
        return []

    quadro["created_at"] = _to_local_time(quadro["created_at"])
    serie = quadro.set_index("created_at").resample(freq).size()

    return [{"date": momento.strftime("%Y-%m-%d"), "total": int(total)} for momento, total in serie.items()]


def compute_active_users_per_day(queryset: Any) -> list[dict[str, Any]]:
    """Calcula a quantidade de usuários ativos únicos por dia.

    Registros anônimos (sem ``reporter_id``) são ignorados, e dias sem nenhum
    usuário ativo não aparecem na lista.

    Args:
        queryset: QuerySet de ``Incident`` ou lista de dicionários com as chaves
            ``created_at`` e ``reporter_id``.

    Returns:
        Lista ordenada de ``{"date": "AAAA-MM-DD", "active_users": n}``.
    """
    quadro = _to_dataframe(queryset, ["created_at", "reporter_id"])
    quadro = quadro.dropna(subset=["reporter_id"])
    if quadro.empty:
        return []

    quadro["dia"] = _to_local_time(quadro["created_at"]).dt.strftime("%Y-%m-%d")
    por_dia = quadro.groupby("dia")["reporter_id"].nunique()

    # Datas no formato AAAA-MM-DD ordenam em ordem cronológica como texto.
    return [{"date": dia, "active_users": int(qtd)} for dia, qtd in por_dia.items()]


def compute_top_search_queries(
    search_queryset: Any,
    limit: int = 10,
) -> list[dict[str, Any]]:
    """Retorna os termos mais buscados pelos usuários a partir de SearchLog.

    Ordena do mais para o menos buscado, desempatando por ordem alfabética.
    Termos vazios ou nulos são ignorados.

    Args:
        search_queryset: QuerySet de ``SearchLog`` ou lista de dicionários com a
            chave ``query_text``.
        limit: Quantidade máxima de termos no ranking.

    Returns:
        Lista de ``{"query": termo, "total": n}``, do mais para o menos buscado.
    """
    quadro = _to_dataframe(search_queryset, ["query_text"])
    termos = quadro["query_text"].dropna().astype(str).str.strip()
    termos = termos[termos != ""]
    if termos.empty:
        return []

    # sort_index() deixa os termos em ordem alfabética; o sort_values estável
    # por frequência preserva essa ordem entre os empates.
    ranking = termos.value_counts().sort_index()
    ranking = ranking.sort_values(ascending=False, kind="stable").head(limit)

    return [{"query": str(termo), "total": int(qtd)} for termo, qtd in ranking.items()]


def generate_heatmap_coordinates(queryset: Any) -> list[list[float]]:
    """Gera lista [lat, lng, intensity] para renderização no Leaflet.heat.

    A intensidade depende do status (confirmada pesa mais que resolvida).
    Status ausente ou desconhecido usa 0.5.

    Args:
        queryset: QuerySet de ``Incident`` ou lista de dicionários com as chaves
            ``latitude``, ``longitude`` e ``status``.

    Returns:
        Lista de ``[latitude, longitude, intensidade]``, vazia sem ocorrências.
    """
    quadro = _to_dataframe(queryset, ["latitude", "longitude", "status"])

    return [
        [
            float(lat),
            float(lng),
            _INTENSIDADE_POR_STATUS.get(status, _INTENSIDADE_PADRAO),
        ]
        for lat, lng, status in zip(quadro["latitude"], quadro["longitude"], quadro["status"], strict=True)
    ]


# Daqui para baixo é apenas implementação da lógica da RIDE e classificação de regiões


@lru_cache(maxsize=4)
def load_ride_df_geojson(geojson_path: Path | None = None) -> dict[str, Any]:
    """Carrega e valida o GeoJSON de localidades da RIDE-DF em cache.

    Args:
        geojson_path (Path | None): Caminho opcional para o arquivo GeoJSON.
            Precondition: Se informado, o arquivo deve existir.

    Returns:
        dict[str, Any]: Estrutura GeoJSON ``FeatureCollection`` validada.
            Postcondition: ``data["type"] == "FeatureCollection"`` e
            ``len(data["features"]) == 68`` quando usando o arquivo padrão.

    Raises:
        AssertionError: Se o arquivo não for uma ``FeatureCollection`` válida.
    """
    path = geojson_path or _RIDE_DF_GEOJSON_PATH
    with path.open(encoding="utf-8") as fh:
        data = json.load(fh)
    assert data.get("type") == "FeatureCollection", "GeoJSON deve ser FeatureCollection."
    assert isinstance(data.get("features"), list), "GeoJSON deve conter lista de features."
    if geojson_path is None:
        assert len(data["features"]) == 68, "GeoJSON padrão da RIDE-DF deve conter 68 localidades."
    return data


def _point_in_ring(lon: float, lat: float, ring: list[list[float]]) -> bool:
    """Verifica se ``(lon, lat)`` está dentro de um anel poligonal via ray-casting."""
    inside = False
    n = len(ring)
    if n < 3:
        return False
    j = n - 1
    for i in range(n):
        xi, yi = ring[i][0], ring[i][1]
        xj, yj = ring[j][0], ring[j][1]
        if ((yi > lat) != (yj > lat)) and (lon < (xj - xi) * (lat - yi) / ((yj - yi) or 1e-12) + xi):
            inside = not inside
        j = i
    return inside


def _point_in_geometry(lon: float, lat: float, geometry: dict[str, Any]) -> bool:
    """Verifica contenção espacial para geometrias ``Polygon`` e ``MultiPolygon``."""
    gtype = geometry.get("type")
    coords = geometry.get("coordinates") or []
    if gtype == "Polygon" and coords:
        return _point_in_ring(lon, lat, coords[0])
    if gtype == "MultiPolygon":
        return any(_point_in_ring(lon, lat, poly[0]) for poly in coords if poly)
    return False


def _feature_centroid(geometry: dict[str, Any]) -> tuple[float, float]:
    """Extrai ``(lat, lon)`` representativos de ``Point``, ``Polygon`` ou ``MultiPolygon``."""
    gtype = geometry.get("type")
    coords = geometry.get("coordinates") or []
    if gtype == "Point":
        return float(coords[1]), float(coords[0])
    if gtype == "Polygon" and coords and coords[0]:
        ring = coords[0]
    elif gtype == "MultiPolygon" and coords and coords[0] and coords[0][0]:
        ring = coords[0][0]
    else:
        return 0.0, 0.0
    avg_lon = sum(pt[0] for pt in ring) / len(ring)
    avg_lat = sum(pt[1] for pt in ring) / len(ring)
    return float(avg_lat), float(avg_lon)


def classify_ride_df_location(  # pylint: disable=too-many-locals
    latitude: float | None,
    longitude: float | None,
    max_radius_km: float = 120.0,
    geojson_data: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Classifica coordenadas WGS84 na localidade correspondente da RIDE-DF.

    Prioriza contenção espacial (``Polygon``/``MultiPolygon``) e utiliza a
    menor distância de Haversine até os centroides das 68 localidades da
    RIDE-DF (35 RAs do DF e 33 municípios do Entorno em GO/MG).

    Args:
        latitude (float | None): Latitude WGS84 em graus decimais.
            Precondition: ``-90.0 <= latitude <= 90.0`` e não ``NaN``.
        longitude (float | None): Longitude WGS84 em graus decimais.
            Precondition: ``-180.0 <= longitude <= 180.0`` e não ``NaN``.
        max_radius_km (float): Raio máximo em km para considerar dentro da RIDE-DF.
        geojson_data (dict[str, Any] | None): GeoJSON opcional para testes.

    Returns:
        dict[str, Any]: Dicionário com ``nome``, ``uf``, ``tipo``, ``codigo``
            e ``distancia_km``. Retorna ``"Fora da RIDE-DF"`` se a distância
            mínima exceder ``max_radius_km``.
            Postcondition: ``"nome" in result and "distancia_km" in result``.

    Raises:
        ValueError: Se latitude/longitude forem ``None``, ``NaN`` ou fora de WGS84.
    """
    if latitude is None or longitude is None:
        raise ValueError("Latitude e longitude não podem ser nulas.")
    lat = float(latitude)
    lon = float(longitude)
    if math.isnan(lat) or math.isnan(lon):
        raise ValueError("Latitude e longitude não podem ser NaN.")
    if not (-90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0):
        raise ValueError("Coordenadas fora dos limites válidos WGS84.")

    data = geojson_data if geojson_data is not None else load_ride_df_geojson()
    features = data.get("features", [])

    for feature in features:
        geom = feature.get("geometry", {})
        if geom.get("type") in ("Polygon", "MultiPolygon") and _point_in_geometry(lon, lat, geom):
            props = feature.get("properties", {})
            c_lat, c_lon = _feature_centroid(geom)
            dist = _haversine_km(lat, lon, c_lat, c_lon)
            return {
                "nome": props["nome"],
                "uf": props["uf"],
                "tipo": props["tipo"],
                "codigo": props["codigo"],
                "distancia_km": round(dist, 2),
            }

    best_props: dict[str, Any] | None = None
    min_dist = float("inf")
    for feature in features:
        geom = feature.get("geometry", {})
        c_lat, c_lon = _feature_centroid(geom)
        dist = _haversine_km(lat, lon, c_lat, c_lon)
        if dist < min_dist:
            min_dist = dist
            best_props = feature.get("properties", {})

    if best_props is None or min_dist > max_radius_km:
        return {
            "nome": "Fora da RIDE-DF",
            "uf": "N/A",
            "tipo": "Externo",
            "codigo": "EXTERNO",
            "distancia_km": round(min_dist, 2) if min_dist != float("inf") else 0.0,
        }

    result = {
        "nome": best_props["nome"],
        "uf": best_props["uf"],
        "tipo": best_props["tipo"],
        "codigo": best_props["codigo"],
        "distancia_km": round(min_dist, 2),
    }
    assert "nome" in result and "distancia_km" in result
    return result
