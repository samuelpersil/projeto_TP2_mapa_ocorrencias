"""Modelos de acompanhamento, notificações e registro de buscas.

Responsável pelo Módulo 4: Renato Gabriel Lima da Silva.
"""

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


class IncidentSubscription(models.Model):
    """Inscrição de um usuário para acompanhar uma ocorrência específica.

    Attributes:
        user: Usuário inscrito na ocorrência.
        incident: Ocorrência monitorada.
        created_at: Data/hora de criação da inscrição.
    """

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="incident_subscriptions",
    )
    incident = models.ForeignKey(
        "incidents.Incident",
        on_delete=models.CASCADE,
        related_name="subscriptions",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Inscrição em Ocorrência"
        verbose_name_plural = "Inscrições em Ocorrências"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "incident"],
                name="unique_user_incident_subscription",
            )
        ]

    def __str__(self) -> str:
        """Returns a human-readable description of the subscription.

        Returns:
            str: String identifying the user and incident being followed.
                Postcondition: result is a non-empty string.
        """
        result = f"{self.user} segue ocorrência #{self.incident_id}"
        assert isinstance(result, str) and len(result) > 0, "Descrição inválida."
        return result


class AreaSubscription(models.Model):
    """Inscrição de um usuário para monitorar um raio geográfico/bairro."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="area_subscriptions",
    )
    label = models.CharField(max_length=120)
    center_lat = models.FloatField()
    center_lng = models.FloatField()
    radius_km = models.FloatField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Inscrição em Área"
        verbose_name_plural = "Inscrições em Áreas"
        ordering = ["-created_at"]
        constraints = [models.UniqueConstraint(fields=["user", "label"], name="unique_area_label_per_user")]

    def clean(self) -> None:
        super().clean()
        errors: dict[str, str] = {}

        if self.radius_km is not None and self.radius_km <= 0:
            errors["radius_km"] = "O raio deve ser maior que zero."

        if self.center_lat is not None and not -90.0 <= self.center_lat <= 90.0:
            errors["center_lat"] = "A latitude deve estar entre -90 e 90."

        if self.center_lng is not None and not -180.0 <= self.center_lng <= 180.0:
            errors["center_lng"] = "A longitude deve estar entre -180 e 180."

        if errors:
            raise ValidationError(errors)

    def __str__(self) -> str:
        """Retorna o rótulo da área monitorada."""
        return self.label


class Notification(models.Model):
    """Notificação entregue na caixa de entrada do usuário."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications",
    )
    message = models.TextField()
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Notificação"
        verbose_name_plural = "Notificações"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        """Retorna resumo da notificação."""
        return f"Notificação para {self.user}: {self.message[:40]}"


class SearchLog(models.Model):
    """Registro de consultas e filtros realizados no mapa pelos usuários."""

    # --------------------------------------------------------------------------
    # SPRINT 2 - PASSO 4 (Historieta 4 e 5): Log de Buscas para Analytics
    # ORIENTAÇÃO TDD: Testar gravação de query_text, category_filter e
    # timestamp para consumo pelo módulo de analytics com Pandas.
    # NOTAS DE IMPLEMENTAÇÃO: Campos user (FK nullable), query_text (CharField),
    # category_name (CharField) e created_at (DateTimeField auto_now_add=True).
    # --------------------------------------------------------------------------

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)

    category_name = models.CharField(max_length=100, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    query_text = models.CharField(max_length=255)

    def clean(self):
        super().clean()
        if not self.query_text:
            raise ValidationError("O campo query_text é obrigatório.")

    class Meta:
        verbose_name = "Registro de Busca"
        verbose_name_plural = "Registros de Busca"

    def __str__(self) -> str:
        """Retorna resumo da busca registrada."""
        return f"Busca: '{self.query_text}'"
