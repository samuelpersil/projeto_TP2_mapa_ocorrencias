"""Modelo de validação comunitária de ocorrências.

Responsável pelo Módulo 3: Luan Vinicius do Nascimento Alves.
"""

from django.conf import settings
from django.db import models


class IncidentValidation(models.Model):
    """Community validation vote ('Ainda está lá' or 'Já foi resolvido').

    Each authenticated user may cast exactly one vote per incident, enforced
    by a ``UniqueConstraint`` on ``(incident, user)``.

    Attributes:
        incident: The incident being validated.
        user: The citizen casting the vote.
        vote_type: Either ``CONFIRM`` ('Ainda está lá') or
            ``RESOLVE`` ('Já foi resolvido').
        created_at: Timestamp of vote creation.
    """

    class VoteType(models.TextChoices):
        """Allowed vote types for community validation."""

        CONFIRM = "CONFIRM", "AINDA ESTA LA"
        RESOLVE = "RESOLVE", "JA FOI RESOLVIDO"

    incident = models.ForeignKey(
        "incidents.Incident",
        on_delete=models.CASCADE,
        related_name="validations",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="incident_validations",
    )
    vote_type = models.CharField(
        max_length=16,
        choices=VoteType.choices,
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Validação Comunitária"
        verbose_name_plural = "Validações Comunitárias"
        constraints = [
            models.UniqueConstraint(
                fields=["incident", "user"],
                name="unique_incident_user_validation",
            )
        ]

    def __str__(self) -> str:
        """Returns a human-readable summary of the validation vote.

        Returns:
            str: String combining the user, vote display, and incident ID.
                Postcondition: non-empty string.
        """
        return f"{self.user} - {self.get_vote_type_display()} (#{self.incident_id})"
