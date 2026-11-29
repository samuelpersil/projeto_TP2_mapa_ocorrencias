"""Modelo de validação comunitária de ocorrências.

Responsável pelo Módulo 3: Luan Vinicius do Nascimento Alves.
"""

from django.conf import settings
from django.db import models


class IncidentValidation(models.Model):
    """Voto de validação comunitária ('Ainda está lá' ou 'Já foi resolvido').

    Cada usuário autenticado pode manter um voto ativo por ocorrência, garantido
    por uma ``UniqueConstraint`` em ``(incident, user)``.

    Attributes:
        incident: Ocorrência avaliada pelo voto.
        user: Cidadão que registrou o voto.
        vote_type: ``CONFIRM`` ('Ainda está lá') ou ``RESOLVE`` ('Já foi resolvido').
        created_at: Data e hora de criação ou última atualização do voto.
    """

    class VoteType(models.TextChoices):
        """Tipos de voto permitidos para validação comunitária."""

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
        """Retorna um resumo legível do voto de validação.

        Returns:
            str: Texto combinando o usuário, o tipo de voto e o ID da ocorrência.
                Postcondition: string não vazia.
        """
        return f"{self.user} - {self.get_vote_type_display()} (#{self.incident_id})"
