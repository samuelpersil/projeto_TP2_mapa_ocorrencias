"""Registro de modelos no Django Admin para o app notifications.

Responsável pelo Módulo 4: Renato Gabriel Lima da Silva.
"""

from django.contrib import admin

from apps.notifications.models import AreaSubscription, IncidentSubscription, Notification, SearchLog


@admin.register(IncidentSubscription)
class IncidentSubscriptionAdmin(admin.ModelAdmin):
    """Admin configuration for incident follow subscriptions."""

    list_display = ("user", "incident", "created_at")
    list_filter = ("created_at",)
    search_fields = ("user__username", "incident__title")
    readonly_fields = ("created_at",)


@admin.register(AreaSubscription)
class AreaSubscriptionAdmin(admin.ModelAdmin):
    """Admin configuration for geographic area subscriptions."""

    list_display = ("user", "label", "center_lat", "center_lng", "radius_km", "created_at")
    list_filter = ("created_at",)
    search_fields = ("user__username", "label")
    readonly_fields = ("created_at",)


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    """Admin configuration for user inbox notifications."""

    list_display = ("user", "is_read", "created_at", "message_preview")
    list_filter = ("is_read", "created_at")
    search_fields = ("user__username", "message")
    readonly_fields = ("created_at",)

    @admin.display(description="Mensagem (prévia)")
    def message_preview(self, obj: Notification) -> str:
        """Returns the first 60 characters of the notification message.

        Args:
            obj (Notification): The notification instance.

        Returns:
            str: Truncated message string.
        """
        return obj.message[:60]


@admin.register(SearchLog)
class SearchLogAdmin(admin.ModelAdmin):
    """Admin configuration for user search logs."""

    list_display = ("user", "query_text", "category_name", "created_at")
    list_filter = ("created_at",)
    search_fields = ("user__username", "query_text", "category_name")
    readonly_fields = ("created_at",)
