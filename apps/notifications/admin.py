"""Registro de modelos no Django Admin para o app notifications.

Responsável pelo Módulo 4: Renato Gabriel Lima da Silva.
"""

from django.contrib import admin

from apps.notifications.models import AreaSubscription, IncidentSubscription, Notification, SearchLog


@admin.register(IncidentSubscription)
class IncidentSubscriptionAdmin(admin.ModelAdmin):
    """Configuração administrativa para inscrições de acompanhamento de ocorrências."""

    list_display = ("user", "incident", "created_at")
    list_filter = ("created_at",)
    search_fields = ("user__username", "incident__title")
    readonly_fields = ("created_at",)


@admin.register(AreaSubscription)
class AreaSubscriptionAdmin(admin.ModelAdmin):
    """Configuração administrativa para inscrições em áreas geográficas."""

    list_display = ("user", "label", "center_lat", "center_lng", "radius_km", "created_at")
    list_filter = ("created_at",)
    search_fields = ("user__username", "label")
    readonly_fields = ("created_at",)


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    """Configuração administrativa para notificações na caixa de entrada."""

    list_display = ("user", "is_read", "created_at", "message_preview")
    list_filter = ("is_read", "created_at")
    search_fields = ("user__username", "message")
    readonly_fields = ("created_at",)

    @admin.display(description="Mensagem (prévia)")
    def message_preview(self, obj: Notification) -> str:
        """Retorna os primeiros 60 caracteres da mensagem da notificação.

        Args:
            obj (Notification): Instância da notificação exibida.
                Precondition: ``obj is not None``.

        Returns:
            str: Prévia truncada da mensagem.
                Postcondition: ``len(result) <= 60``.
        """
        assert obj is not None, "Notification não pode ser None."
        preview = obj.message[:60]
        assert len(preview) <= 60, "Prévia deve ter no máximo 60 caracteres."
        return preview


@admin.register(SearchLog)
class SearchLogAdmin(admin.ModelAdmin):
    """Configuração administrativa para registros de busca."""

    list_display = ("user", "query_text", "category_name", "created_at")
    list_filter = ("created_at",)
    search_fields = ("user__username", "query_text", "category_name")
    readonly_fields = ("created_at",)
