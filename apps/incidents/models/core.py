"""Modelos principais de ocorrências, categorias e configuração do sistema.

Responsável pelo Módulo 1: Giovanna Sperandio (Scrum Master).
"""

from typing import Any

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

MIN_LATITUDE = -90.0
MAX_LATITUDE = 90.0
MIN_LONGITUDE = -180.0
MAX_LONGITUDE = 180.0
DEFAULT_MIN_LAT = -16.489427
DEFAULT_MAX_LAT = -15.326843
DEFAULT_MIN_LNG = -48.482469
DEFAULT_MAX_LNG = -47.079097
DEFAULT_LATITUDE = -15.7942
DEFAULT_LONGITUDE = -47.8822
DEFAULT_CATEGORY_NAME = "Geral"
DEFAULT_INCIDENT_TITLE = "Ocorrência sem título"


class Category(models.Model):
    """Categoria de ocorrência urbana permitida no sistema."""

    name = models.CharField(
        max_length=100,
        unique=True,
        default=DEFAULT_CATEGORY_NAME,
        verbose_name="Nome",
    )
    icon = models.CharField(
        max_length=50,
        default="bi-exclamation-triangle",
        verbose_name="Ícone",
    )
    color = models.CharField(
        max_length=20,
        default="#dc3545",
        verbose_name="Cor",
    )
    is_active = models.BooleanField(default=True, verbose_name="Ativa")

    class Meta:
        verbose_name = "Categoria"
        verbose_name_plural = "Categorias"
        ordering = ["name"]

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        """Initialises a Category accepting Portuguese-alias kwargs.

        Provides backwards compatibility for modules or tests that instantiate
        ``Category`` using kwargs in Portuguese (``nome``, ``icone``, ``cor``).

        Args:
            *args (Any): Positional arguments forwarded to ``Model.__init__()``.
            **kwargs (Any): Keyword arguments forwarded to ``Model.__init__()``.
                May contain canonical keys (``name``, ``icon``, ``color``) or
                aliases (``nome``, ``icone``, ``cor``).
                Precondition: Aliases and canonical keys are mutually exclusive.

        Returns:
            None: Attributes are populated on the instance.
                Postcondition: canonical attributes ``name``, ``icon``, ``color``
                are set.
        """
        if not args:
            if "nome" in kwargs and "name" not in kwargs:
                kwargs["name"] = kwargs.pop("nome")
            if "icone" in kwargs and "icon" not in kwargs:
                kwargs["icon"] = kwargs.pop("icone")
            if "cor" in kwargs and "color" not in kwargs:
                kwargs["color"] = kwargs.pop("cor")
        super().__init__(*args, **kwargs)

    @property
    def nome(self) -> str:
        """Alias de leitura para compatibilidade com `category.nome`."""
        return self.name

    @nome.setter
    def nome(self, value: str) -> None:
        """Alias de escrita para compatibilidade com `category.nome`."""
        self.name = value

    @property
    def icone(self) -> str:
        """Alias de leitura para compatibilidade com `category.icone`."""
        return self.icon

    @icone.setter
    def icone(self, value: str) -> None:
        """Alias de escrita para compatibilidade com `category.icone`."""
        self.icon = value

    @property
    def cor(self) -> str:
        """Alias de leitura para compatibilidade com `category.cor`."""
        return self.color

    @cor.setter
    def cor(self, value: str) -> None:
        """Alias de escrita para compatibilidade com `category.cor`."""
        self.color = value

    def clean(self) -> None:
        """Validates name, icon, and color invariants for the category.

        Normalises whitespace in ``name`` and raises ``ValidationError`` for
        any empty required field before persistence.

        Args:
            self (Category): The category instance being validated.
                Precondition: ``isinstance(self, Category)``.

        Returns:
            None: Returns without error when all fields are valid.
                Postcondition: ``self.name`` is stripped of leading/trailing
                whitespace.

        Raises:
            ValidationError: If ``name``, ``icon``, or ``color`` is blank.
        """
        assert isinstance(self, Category), "Instância deve ser Category."
        super().clean()

        errors: dict[str, str] = {}
        normalized_name = (self.name or "").strip()
        if not normalized_name:
            errors["name"] = "O nome da categoria é obrigatório."
        else:
            self.name = normalized_name

        if not (self.icon or "").strip():
            errors["icon"] = "O ícone da categoria é obrigatório."

        if not (self.color or "").strip():
            errors["color"] = "A cor da categoria é obrigatória."

        if errors:
            raise ValidationError(errors)

    def save(self, *args: Any, **kwargs: Any) -> None:
        """Ensures full validation before persisting the category.

        Calls ``self.full_clean()`` before delegating to ``Model.save()``,
        preventing invalid categories from being persisted via ORM.

        Args:
            *args (Any): Positional arguments forwarded to ``Model.save()``.
            **kwargs (Any): Keyword arguments forwarded to ``Model.save()``.
                Precondition: Instance satisfies all ``clean()`` rules.

        Returns:
            None: Category is persisted with a populated ``pk``.
                Postcondition: ``self.pk is not None``.

        Raises:
            ValidationError: If ``full_clean()`` finds invalid data.
        """
        self.full_clean()
        super().save(*args, **kwargs)
        assert self.pk is not None, "Categoria deve possuir PK após save()."

    def __str__(self) -> str:
        """Returns the category name as a human-readable string.

        Returns:
            str: The category name.
                Precondition: ``self.name is not None``.
                Postcondition: Returned value is a non-empty string.
        """
        assert self.name is not None, "Nome da categoria não pode ser None."
        resultado = str(self.name)
        assert isinstance(resultado, str), "Retorno de __str__ deve ser str."
        return resultado


class SystemConfiguration(models.Model):
    """Configuração global singleton com bounding box GPS e limiares."""

    min_lat = models.FloatField(
        default=DEFAULT_MIN_LAT,
        validators=[MinValueValidator(-90.0), MaxValueValidator(90.0)],
        verbose_name="Latitude mínima",
    )
    max_lat = models.FloatField(
        default=DEFAULT_MAX_LAT,
        validators=[MinValueValidator(-90.0), MaxValueValidator(90.0)],
        verbose_name="Latitude máxima",
    )
    min_lng = models.FloatField(
        default=DEFAULT_MIN_LNG,
        validators=[MinValueValidator(-180.0), MaxValueValidator(180.0)],
        verbose_name="Longitude mínima",
    )
    max_lng = models.FloatField(
        default=DEFAULT_MAX_LNG,
        validators=[MinValueValidator(-180.0), MaxValueValidator(180.0)],
        verbose_name="Longitude máxima",
    )
    confirm_threshold = models.PositiveIntegerField(
        default=2,
        verbose_name="Limiar de confirmação",
    )
    resolve_threshold = models.PositiveIntegerField(
        default=2,
        verbose_name="Limiar de resolução",
    )
    is_active = models.BooleanField(default=True, verbose_name="Ativa")

    class Meta:
        verbose_name = "Configuração do Sistema"
        verbose_name_plural = "Configurações do Sistema"

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        """Initialises SystemConfiguration accepting the ``limiar_confirmacao`` alias.

        Maps ``limiar_confirmacao`` to ``confirm_threshold`` for backwards
        compatibility with other modules or tests.

        Args:
            *args (Any): Positional arguments forwarded to ``Model.__init__()``.
            **kwargs (Any): Keyword arguments forwarded to ``Model.__init__()``.
                May contain ``confirm_threshold`` or ``limiar_confirmacao``.
                Precondition: Both keys should not be present simultaneously.

        Returns:
            None: Canonical attributes are populated on the instance.
        """
        if not args and "limiar_confirmacao" in kwargs and "confirm_threshold" not in kwargs:
            kwargs["confirm_threshold"] = kwargs.pop("limiar_confirmacao")
        super().__init__(*args, **kwargs)

    @property
    def limiar_confirmacao(self) -> int:
        """Alias de leitura para compatibilidade com `config.limiar_confirmacao`."""
        return self.confirm_threshold

    @limiar_confirmacao.setter
    def limiar_confirmacao(self, value: int) -> None:
        """Alias de escrita para compatibilidade com `config.limiar_confirmacao`."""
        self.confirm_threshold = value

    @classmethod
    def get_active(cls) -> "SystemConfiguration | None":
        """Retrieves the active global system configuration.

        Queries the database for a ``SystemConfiguration`` instance marked as
        active, used for geographic bounds validation and vote thresholds.

        Args:
            cls (type[SystemConfiguration]): The model class.
                Precondition: Database is accessible via Django ORM.

        Returns:
            SystemConfiguration | None: The active configuration instance, or
                ``None`` if no active configuration has been created.
                Postcondition: If not ``None``, ``result.is_active is True``.
        """
        config = cls.objects.filter(is_active=True).first()
        assert config is None or config.is_active, "Configuração retornada deve estar ativa."
        return config

    def clean(self) -> None:
        """Validates bounding-box, threshold, and active-singleton invariants.

        Requires ``min_lat < max_lat``, ``min_lng < max_lng``,
        ``confirm_threshold >= 1``, ``resolve_threshold >= 1``, and prevents
        more than one active configuration at a time.

        Args:
            self (SystemConfiguration): The configuration instance being validated.
                Precondition: ``self.min_lat``, ``self.max_lat``, ``self.min_lng``,
                and ``self.max_lng`` are set.

        Returns:
            None: Returns without error when all rules are satisfied.

        Raises:
            ValidationError: If any bounding-box or threshold rule is violated,
                or if another active configuration already exists.
            AssertionError: If latitude or longitude fields are ``None``.
        """
        assert self.min_lat is not None and self.max_lat is not None, "Latitudes obrigatórias."
        assert self.min_lng is not None and self.max_lng is not None, "Longitudes obrigatórias."
        super().clean()

        errors: dict[str, str] = {}

        if self.min_lat >= self.max_lat:
            errors["max_lat"] = "min_lat deve ser menor que max_lat."

        if self.min_lng >= self.max_lng:
            errors["max_lng"] = "min_lng deve ser menor que max_lng."

        if self.confirm_threshold < 1:
            errors["confirm_threshold"] = "O limiar de confirmação deve ser ao menos 1."
        if self.resolve_threshold < 1:
            errors["resolve_threshold"] = "O limiar de resolução deve ser ao menos 1."

        if self.is_active:
            other_active = SystemConfiguration.objects.filter(is_active=True).exclude(pk=self.pk)
            if other_active.exists():
                errors["is_active"] = "Já existe uma configuração ativa no sistema."

        if errors:
            raise ValidationError(errors)

    def save(self, *args: Any, **kwargs: Any) -> None:
        """Enforces singleton validation and bounds before persisting.

        Calls ``self.full_clean()`` before delegating to ``Model.save()``.

        Args:
            *args (Any): Positional arguments forwarded to ``Model.save()``.
            **kwargs (Any): Keyword arguments forwarded to ``Model.save()``.
                Precondition: Instance satisfies structural and uniqueness rules
                enforced by ``clean()``.

        Returns:
            None: Configuration is persisted with a populated ``pk``.
                Postcondition: ``self.pk is not None``.

        Raises:
            ValidationError: If ``full_clean()`` finds invalid data.
        """
        self.full_clean()
        super().save(*args, **kwargs)
        assert self.pk is not None, "SystemConfiguration deve possuir PK após save()."

    def __str__(self) -> str:
        """Returns a human-readable summary of the system configuration.

        Returns:
            str: Formatted string with active/inactive state, coordinate bounds,
                and confirmation threshold.
                Postcondition: Non-empty string.
        """
        estado = "Ativa" if self.is_active else "Inativa"
        resultado = (
            f"Configuração ({estado}) | Lat [{self.min_lat}, {self.max_lat}] "
            f"| Lng [{self.min_lng}, {self.max_lng}] | Limiar: {self.confirm_threshold}"
        )
        assert isinstance(resultado, str) and len(resultado) > 0, "Descrição inválida."
        return resultado


class Incident(models.Model):
    """Registro de ocorrência urbana geolocalizada."""

    class Status(models.TextChoices):
        """Estados possíveis no ciclo de vida de uma ocorrência."""

        ABERTA = "ABERTA", "Aberta"
        CONFIRMADA = "CONFIRMADA", "Confirmada"
        RESOLVIDA = "RESOLVIDA", "Resolvida"

    title = models.CharField(
        max_length=150,
        default=DEFAULT_INCIDENT_TITLE,
        verbose_name="Título",
    )
    category = models.ForeignKey(
        Category,
        on_delete=models.PROTECT,
        related_name="incidents",
        verbose_name="Categoria",
    )
    reporter = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reported_incidents",
        verbose_name="Autor",
    )
    latitude = models.FloatField(
        default=DEFAULT_LATITUDE,
        validators=[MinValueValidator(-90.0), MaxValueValidator(90.0)],
        verbose_name="Latitude",
    )
    longitude = models.FloatField(
        default=DEFAULT_LONGITUDE,
        validators=[MinValueValidator(-180.0), MaxValueValidator(180.0)],
        verbose_name="Longitude",
    )
    photo = models.ImageField(
        upload_to="incidents/photos/",
        blank=True,
        null=True,
        verbose_name="Foto",
    )
    description = models.TextField(blank=True, default="", verbose_name="Descrição")
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.ABERTA,
        verbose_name="Status",
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Criado em")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Atualizado em")

    class Meta:
        verbose_name = "Ocorrência"
        verbose_name_plural = "Ocorrências"
        ordering = ["-created_at"]

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        """Initialises an Incident filling in default coordinates when omitted.

        Ensures that direct instantiation without explicit ``latitude``/
        ``longitude`` receives the default administrative centre coordinates,
        while field validators still reject out-of-range values.

        Args:
            *args (Any): Positional arguments forwarded to ``Model.__init__()``.
            **kwargs (Any): Keyword arguments forwarded to ``Model.__init__()``.
                May omit or pass ``None`` for ``latitude``/``longitude``.
                Precondition: If provided, latitude ∈ [-90, 90] and
                longitude ∈ [-180, 180].

        Returns:
            None: Numeric ``latitude`` and ``longitude`` are set on the instance.
                Postcondition: ``self.latitude is not None and self.longitude is not None``.
        """
        if not args:
            if kwargs.get("latitude") is None:
                kwargs["latitude"] = DEFAULT_LATITUDE
            if kwargs.get("longitude") is None:
                kwargs["longitude"] = DEFAULT_LONGITUDE
        super().__init__(*args, **kwargs)

    def clean(self) -> None:
        """Validates domain invariants and geographic perimeter for the incident.

        Checks that the title is non-empty, the category is active, and the
        coordinates fall within the active ``SystemConfiguration`` bounding box
        (global WGS-84 bounds ``[-90, 90]`` × ``[-180, 180]`` are enforced
        separately by field validators).

        Args:
            self (Incident): The incident instance being validated before persistence.
                Precondition: ``self.latitude is not None``.
                Precondition: ``self.longitude is not None``.
                Precondition: ``self.category_id is not None``.

        Returns:
            None: Returns without error when all domain rules are satisfied.

        Raises:
            ValidationError: If title is blank, category is inactive, or
                coordinates are outside the configured bounding box.
            AssertionError: If latitude, longitude, or category_id is ``None``.
        """
        if self.latitude is None:
            self.latitude = DEFAULT_LATITUDE
        if self.longitude is None:
            self.longitude = DEFAULT_LONGITUDE

        assert self.latitude is not None and self.longitude is not None, (
            "Coordenadas geográficas são obrigatórias."
        )
        assert self.category_id is not None, "Categoria é obrigatória para validação."
        super().clean()

        errors: dict[str, str] = {}

        normalized_title = (self.title or "").strip()
        if not normalized_title:
            errors["title"] = "O título da ocorrência é obrigatório."
        else:
            self.title = normalized_title

        if not self.category.is_active:
            errors["category"] = "Não é permitido registrar ocorrência em categoria inativa."

        config = SystemConfiguration.get_active()
        if config is not None:
            if not config.min_lat <= self.latitude <= config.max_lat:
                errors["latitude"] = f"Latitude fora da área permitida ({config.min_lat} a {config.max_lat})."
            if not config.min_lng <= self.longitude <= config.max_lng:
                errors["longitude"] = (
                    f"Longitude fora da área permitida ({config.min_lng} a {config.max_lng})."
                )

        if errors:
            raise ValidationError(errors)

    def save(self, *args: Any, **kwargs: Any) -> None:
        """Enforces contract validation before persisting the incident.

        Assigns a default category if ``category_id`` is ``None`` and calls
        ``self.full_clean()`` before saving to trigger field validators and
        domain rules.

        Args:
            *args (Any): Positional arguments forwarded to ``Model.save()``.
            **kwargs (Any): Keyword arguments forwarded to ``Model.save()``.
                Precondition: Instance has valid or default-compatible fields.

        Returns:
            None: Incident is persisted with a populated ``pk``.
                Postcondition: ``self.pk is not None``.

        Raises:
            ValidationError: If ``full_clean()`` finds invalid data.
        """
        if self.category_id is None:
            default_category, _ = Category.objects.get_or_create(
                name=DEFAULT_CATEGORY_NAME,
                defaults={"is_active": True},
            )
            self.category = default_category
        self.full_clean()
        super().save(*args, **kwargs)
        assert self.pk is not None, "Ocorrência deve possuir PK após save()."

    def __str__(self) -> str:
        """Returns a human-readable summary of the incident.

        Returns:
            str: Formatted string with title and status display.
                Precondition: ``self.title is not None``.
                Postcondition: Non-empty string.
        """
        assert self.title is not None, "Título da ocorrência não pode ser None."
        resultado = f"{self.title} [{self.get_status_display()}]"
        assert isinstance(resultado, str) and len(resultado) > 0, "Resumo inválido."
        return resultado
