"""Registro de modelos no Django Admin para o app incidents.

Responsável pelo Módulo 1: Giovanna Sperandio (Scrum Master).
"""

from typing import Any

from django.contrib import admin
from django.db.models import QuerySet
from django.http import HttpRequest, HttpResponse

from apps.incidents.models.core import Category, Incident, SystemConfiguration


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    """Configuração do painel administrativo para categorias de ocorrência."""

    list_display = ("name", "icon", "color", "is_active")
    list_filter = ("is_active",)
    search_fields = ("name",)
    ordering = ("name",)


@admin.register(SystemConfiguration)
class SystemConfigurationAdmin(admin.ModelAdmin):
    """Configuração do painel administrativo para parametrização global."""

    list_display = (
        "bounding_box_summary",
        "confirm_threshold",
        "resolve_threshold",
        "is_active",
    )
    list_filter = ("is_active",)

    @admin.display(description="Bounding Box (Lat / Lng)")
    def bounding_box_summary(self, obj: SystemConfiguration) -> str:
        """Formats the geographic bounds for the Admin list display.

        Args:
            obj (SystemConfiguration): The configuration row being displayed.
                Precondition: ``isinstance(obj, SystemConfiguration)``.

        Returns:
            str: Formatted string with latitude and longitude intervals.
                Postcondition: Non-empty string.
        """
        assert isinstance(obj, SystemConfiguration), "Objeto deve ser SystemConfiguration."
        summary = f"Lat [{obj.min_lat}, {obj.max_lat}] | Lng [{obj.min_lng}, {obj.max_lng}]"
        assert isinstance(summary, str) and len(summary) > 0, "Resumo inválido."
        return summary


@admin.register(Incident)
class IncidentAdmin(admin.ModelAdmin):
    """Configuração do painel administrativo e relatório resumido de ocorrências."""

    list_display = (
        "id",
        "title",
        "category",
        "status",
        "latitude",
        "longitude",
        "reporter",
        "created_at",
    )
    list_filter = ("status", "category", "created_at")
    search_fields = ("title", "description", "category__name", "reporter__username")
    readonly_fields = ("created_at", "updated_at")
    actions = ("mark_as_confirmed", "mark_as_resolved")

    @admin.action(description="Marcar ocorrências selecionadas como Confirmadas")
    def mark_as_confirmed(
        self,
        request: HttpRequest,
        queryset: QuerySet[Incident],
    ) -> None:
        """Bulk-confirms selected incidents in the Admin.

        Args:
            request (HttpRequest): HTTP request from the administrator.
                Precondition: ``request is not None``.
            queryset (QuerySet[Incident]): Selected incidents in the list view.
                Precondition: ``queryset is not None``.

        Returns:
            None: Updates the selected records and shows a success message.
        """
        assert queryset is not None, "QuerySet não pode ser None."
        updated = queryset.update(status=Incident.Status.CONFIRMADA)
        self.message_user(request, f"{updated} ocorrência(s) marcada(s) como confirmada(s).")

    @admin.action(description="Marcar ocorrências selecionadas como Resolvidas")
    def mark_as_resolved(
        self,
        request: HttpRequest,
        queryset: QuerySet[Incident],
    ) -> None:
        """Bulk-resolves selected incidents in the Admin.

        Args:
            request (HttpRequest): HTTP request from the administrator.
                Precondition: ``request is not None``.
            queryset (QuerySet[Incident]): Selected incidents in the list view.
                Precondition: ``queryset is not None``.

        Returns:
            None: Updates the selected records and shows a success message.
        """
        assert queryset is not None, "QuerySet não pode ser None."
        updated = queryset.update(status=Incident.Status.RESOLVIDA)
        self.message_user(request, f"{updated} ocorrência(s) marcada(s) como resolvida(s).")

    def changelist_view(
        self,
        request: HttpRequest,
        extra_context: dict[str, Any] | None = None,
    ) -> HttpResponse:
        """Injects a quantitative status summary into the Admin list view context.

        Calculates open, confirmed, and resolved counts and passes them in
        ``extra_context`` for display in the administrative list view.

        Args:
            request (HttpRequest): HTTP request from the administrator.
                Precondition: ``request is not None``.
            extra_context (dict[str, Any] | None): Optional extra template context.
                Defaults to ``None``.

        Returns:
            HttpResponse: Response from ``super().changelist_view()``.
                Postcondition: ``response is not None``.
        """
        assert request is not None, "HttpRequest é obrigatório."
        context = dict(extra_context or {})
        context["incident_summary"] = {
            "total": Incident.objects.count(),
            "abertas": Incident.objects.filter(status=Incident.Status.ABERTA).count(),
            "confirmadas": Incident.objects.filter(status=Incident.Status.CONFIRMADA).count(),
            "resolvidas": Incident.objects.filter(status=Incident.Status.RESOLVIDA).count(),
        }
        response = super().changelist_view(request, extra_context=context)
        assert response is not None, "Resposta da changelist_view não pode ser None."
        return response
