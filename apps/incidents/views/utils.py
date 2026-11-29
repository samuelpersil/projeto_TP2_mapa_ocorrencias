"""Utilitários compartilhados de consulta para as views do app incidents.

Fornece funções auxiliares reutilizáveis para aplicar filtros de categoria e
status em QuerySets de ``Incident``, evitando duplicação entre views.
"""

from typing import Any


def apply_incident_filters(qs: Any, category_filter: str, status_filter: str) -> Any:
    """Aplica filtros opcionais de categoria e status a um QuerySet de ocorrências.

    Os filtros são aplicados apenas quando os respectivos parâmetros não estão
    vazios. A correspondência de categoria e status é insensível a maiúsculas.

    Args:
        qs (Any): QuerySet de ``Incident`` a ser filtrado.
            Precondition: ``qs`` suporta ``.filter()`` (QuerySet do Django ORM).
        category_filter (str): Nome da categoria para filtrar (case-insensitive).
            Passe string vazia para ignorar este filtro.
            Precondition: ``isinstance(category_filter, str)``.
        status_filter (str): Status da ocorrência para filtrar (case-insensitive).
            Passe string vazia para ignorar este filtro.
            Precondition: ``isinstance(status_filter, str)``.

    Returns:
        Any: QuerySet filtrado. Postcondition: o resultado suporta encadeamento ORM.
    """
    assert isinstance(category_filter, str), "category_filter deve ser string."
    assert isinstance(status_filter, str), "status_filter deve ser string."

    if category_filter:
        qs = qs.filter(category__name__iexact=category_filter)
    if status_filter:
        qs = qs.filter(status__iexact=status_filter)
    return qs
