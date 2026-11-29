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
        """
        Nome/Motivo: Exibir resumo legível dos limites geográficos no Admin.
        Descrição: Formata latitude e longitude mínima/máxima para a listagem do Django Admin.

        Parâmetros:
            self (SystemConfigurationAdmin): Instância da classe Admin.
            obj (SystemConfiguration): Configuração exibida na linha da tabela.

        Assertiva de Entrada:
            - obj é uma instância válida de SystemConfiguration.

        Assertiva de Saída (Valor Retornado):
            - String formatada com intervalos de latitude e longitude.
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
        """
        Nome/Motivo: Ação em lote para confirmar ocorrências no Admin.
        Descrição: Atualiza o status das ocorrências selecionadas para CONFIRMADA.

        Parâmetros:
            self (IncidentAdmin): Instância da classe Admin.
            request (HttpRequest): Requisição HTTP do administrador.
            queryset (QuerySet[Incident]): Ocorrências selecionadas na listagem.

        Assertiva de Entrada:
            - request e queryset são válidos.

        Assertiva de Saída (Valor Retornado):
            - Retorna None após atualizar os registros selecionados.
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
        """
        Nome/Motivo: Ação em lote para resolver ocorrências no Admin.
        Descrição: Atualiza o status das ocorrências selecionadas para RESOLVIDA.

        Parâmetros:
            self (IncidentAdmin): Instância da classe Admin.
            request (HttpRequest): Requisição HTTP do administrador.
            queryset (QuerySet[Incident]): Ocorrências selecionadas na listagem.

        Assertiva de Entrada:
            - request e queryset são válidos.

        Assertiva de Saída (Valor Retornado):
            - Retorna None após atualizar os registros selecionados.
        """
        assert queryset is not None, "QuerySet não pode ser None."
        updated = queryset.update(status=Incident.Status.RESOLVIDA)
        self.message_user(request, f"{updated} ocorrência(s) marcada(s) como resolvida(s).")

    def changelist_view(
        self,
        request: HttpRequest,
        extra_context: dict[str, Any] | None = None,
    ) -> HttpResponse:
        """
        Nome/Motivo: Injetar sumário quantitativo por status na listagem do Admin.
        Descrição: Calcula contagens de ocorrências abertas, confirmadas e resolvidas
            e envia em extra_context para exibição administrativa.

        Parâmetros:
            self (IncidentAdmin): Instância da classe Admin.
            request (HttpRequest): Requisição HTTP do administrador.
            extra_context (dict[str, Any] | None): Contexto adicional opcional do template.

        Assertiva de Entrada:
            - request é um HttpRequest válido.

        Assertiva de Saída (Valor Retornado):
            - HttpResponse renderizada pelo super().changelist_view().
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
