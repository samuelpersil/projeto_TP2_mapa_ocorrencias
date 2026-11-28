"""Modelo de validação comunitária de ocorrências.

Responsável pelo Módulo 3: Luan Vinicius do Nascimento Alves.
"""

from django.db import models
from django.conf import settings

class IncidentValidation(models.Model):
    """Voto de validação comunitária ('Ainda está lá' ou 'Já foi resolvido')."""

    # --------------------------------------------------------------------------
    # SPRINT 2 - PASSO 1 (Historieta 3): Modelo de Validação Comunitária
    # ORIENTAÇÃO TDD: Testar em tests/incidents/test_validation.py que um mesmo
    # usuário não pode registrar dois votos ativos na mesma ocorrência.
    # NOTAS DE IMPLEMENTAÇÃO: Usar ForeignKey para Incident e User, campo vote_type
    # (CONFIRM / RESOLVE) e UniqueConstraint(fields=['incident', 'user']).
    # --------------------------------------------------------------------------

    class VoteType(models.TextChoices):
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
        """Retorna resumo do voto de validação."""
        return f"{self.user} - {self.get_vote_type_display()} (#{self.incident_id})"
