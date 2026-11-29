"""Modelos principais de ocorrências, categorias e configuração do sistema.

Responsável pelo Módulo 1: Giovanna Sperandio (Scrum Master).
"""

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class Category(models.Model):
    """Categoria de ocorrência urbana permitida no sistema."""

    nome = models.CharField(max_length=100, unique=True)
    icone = models.CharField(max_length=100, default="marker")
    cor = models.CharField(max_length=7, default="#FF0000")

    class Meta:
        verbose_name = "Categoria"
        verbose_name_plural = "Categorias"

    def __str__(self) -> str:
        """Retorna o nome legível da categoria."""
        return self.nome


class SystemConfiguration(models.Model):
    """Configuração global singleton com bounding box GPS e limiares."""

    min_lat = models.FloatField(
        default=-16.489427, validators=[MinValueValidator(-90), MaxValueValidator(90)]
    )

    max_lat = models.FloatField(
        default=-15.326843, validators=[MinValueValidator(-90), MaxValueValidator(90)]
    )

    min_lng = models.FloatField(
        default=-48.482469, validators=[MinValueValidator(-180), MaxValueValidator(180)]
    )

    max_lng = models.FloatField(
        default=-47.079097, validators=[MinValueValidator(-180), MaxValueValidator(180)]
    )

    limiar_confirmacao = models.PositiveIntegerField(default=2)

    def clean(self) -> None:
        """Valida que a bounding box GPS é consistente (min < max)."""

        if self.min_lat >= self.max_lat:
            raise ValidationError("min_lat deve ser menor que max_lat.")

        if self.min_lng >= self.max_lng:
            raise ValidationError("min_lng deve ser menor que max_lng.")

    class Meta:
        verbose_name = "Configuração do Sistema"
        verbose_name_plural = "Configurações do Sistema"

    def __str__(self) -> str:
        """Retorna descrição da configuração ativa."""

        return f"""
        Configuração: {self.min_lat}, {self.max_lat}, {self.min_lng}, {self.max_lng},
        Limiar: {self.limiar_confirmacao}
        """


class Incident(models.Model):
    """Registro de ocorrência urbana geolocalizada."""

    class Status(models.TextChoices):
        ABERTA = "ABERTA", "Aberta"
        CONFIRMADA = "CONFIRMADA", "Confirmada"
        RESOLVIDA = "RESOLVIDA", "Resolvida"

    category = models.ForeignKey(
        Category,
        on_delete=models.PROTECT,
        related_name="incidents",
    )
    latitude = models.FloatField(
        validators=[MinValueValidator(-90), MaxValueValidator(90)]
    )
    longitude = models.FloatField(
        validators=[MinValueValidator(-180), MaxValueValidator(180)]
    )
    photo = models.ImageField(upload_to="incidents/", blank=True)
    description = models.TextField()
    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.ABERTA,
    )
    reporter = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reported_incidents",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Ocorrência"
        verbose_name_plural = "Ocorrências"

    def __str__(self) -> str:
        """Retorna resumo da ocorrência."""
        return f"{self.category}: {self.description[:50]}"
