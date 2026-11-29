"""Shared query utilities for incident view modules.

Provides reusable helpers to apply category and status filters to Incident
querysets, avoiding code duplication between map_views and analytics views.
"""

from typing import Any


def apply_incident_filters(qs: Any, category_filter: str, status_filter: str) -> Any:
    """Applies category and status filters to an Incident queryset.

    Filters are applied only when the respective parameter is non-empty.
    Category matching is case-insensitive; status matching is case-insensitive.

    Args:
        qs (Any): An ``Incident`` queryset to filter.
            Precondition: ``qs`` supports ``.filter()`` (Django ORM queryset).
        category_filter (str): Category name to filter by (case-insensitive).
            Pass an empty string to skip this filter.
            Precondition: ``isinstance(category_filter, str)``.
        status_filter (str): Incident status to filter by (case-insensitive).
            Pass an empty string to skip this filter.
            Precondition: ``isinstance(status_filter, str)``.

    Returns:
        Any: Filtered queryset. Postcondition: result supports further ORM chaining.
    """
    assert isinstance(category_filter, str), "category_filter deve ser string."
    assert isinstance(status_filter, str), "status_filter deve ser string."

    if category_filter:
        qs = qs.filter(category__name__iexact=category_filter)
    if status_filter:
        qs = qs.filter(status__iexact=status_filter)
    return qs
