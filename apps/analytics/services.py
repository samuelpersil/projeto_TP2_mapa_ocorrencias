"""Pipelines analíticos com Pandas para estatísticas e mapas de calor.

Responsável pelo Módulo 5: Samuel Pereira da Silveira (Product Owner).
"""

from typing import Any

import pandas as pd
from django.conf import settings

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
        _region_label(lat, lng)
        for lat, lng in zip(quadro["latitude"], quadro["longitude"], strict=True)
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

    return [
        {"date": momento.strftime("%Y-%m-%d"), "total": int(total)}
        for momento, total in serie.items()
    ]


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
        for lat, lng, status in zip(
            quadro["latitude"], quadro["longitude"], quadro["status"], strict=True
        )
    ]
