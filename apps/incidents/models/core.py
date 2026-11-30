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
        """Inicializa uma Category aceitando argumentos nomeados em português.

        Mantém compatibilidade retroativa para módulos ou testes que instanciam
        ``Category`` utilizando os aliases ``nome``, ``icone`` e ``cor``.

        Args:
            *args (Any): Argumentos posicionais encaminhados a ``Model.__init__()``.
            **kwargs (Any): Argumentos nomeados encaminhados a ``Model.__init__()``.
                Pode conter chaves canônicas (``name``, ``icon``, ``color``) ou
                aliases (``nome``, ``icone``, ``cor``).
                Precondition: Aliases e chaves canônicas são mutuamente exclusivos.

        Returns:
            None: Os atributos são populados na instância.
                Postcondition: os atributos canônicos ``name``, ``icon`` e
                ``color`` ficam preenchidos.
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
        """Valida invariantes de nome, ícone e cor da categoria.

        Normaliza espaços em branco em ``name`` e lança ``ValidationError`` para
        qualquer campo obrigatório vazio antes da persistência.

        Args:
            self (Category): Instância de categoria em validação.
                Precondition: ``isinstance(self, Category)``.

        Returns:
            None: Retorna sem erros quando todos os campos são válidos.
                Postcondition: ``self.name`` não possui espaços nas extremidades.

        Raises:
            ValidationError: Se ``name``, ``icon`` ou ``color`` estiver vazio.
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
        """Garante validação completa antes de persistir a categoria.

        Chama ``self.full_clean()`` antes de delegar para ``Model.save()``,
        impedindo que categorias inválidas sejam gravadas via ORM.

        Args:
            *args (Any): Argumentos posicionais encaminhados a ``Model.save()``.
            **kwargs (Any): Argumentos nomeados encaminhados a ``Model.save()``.
                Precondition: A instância satisfaz todas as regras de ``clean()``.

        Returns:
            None: A categoria é persistida com ``pk`` preenchido.
                Postcondition: ``self.pk is not None``.

        Raises:
            ValidationError: Se ``full_clean()`` encontrar dados inválidos.
        """
        self.full_clean()
        super().save(*args, **kwargs)
        assert self.pk is not None, "Categoria deve possuir PK após save()."

    def __str__(self) -> str:
        """Retorna o nome da categoria em formato legível.

        Returns:
            str: Nome da categoria.
                Precondition: ``self.name is not None``.
                Postcondition: O valor retornado é uma string não vazia.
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
    vote_cooldown_minutes = models.PositiveIntegerField(
        default=0,
        verbose_name="Cooldown entre votos (minutos)",
    )
    is_active = models.BooleanField(default=True, verbose_name="Ativa")

    class Meta:
        verbose_name = "Configuração do Sistema"
        verbose_name_plural = "Configurações do Sistema"

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        """Inicializa SystemConfiguration aceitando o alias ``limiar_confirmacao``.

        Mapeia ``limiar_confirmacao`` para ``confirm_threshold`` visando
        compatibilidade com outros módulos ou testes.

        Args:
            *args (Any): Argumentos posicionais encaminhados a ``Model.__init__()``.
            **kwargs (Any): Argumentos nomeados encaminhados a ``Model.__init__()``.
                Pode conter ``confirm_threshold`` ou ``limiar_confirmacao``.
                Precondition: Ambas as chaves não devem ser enviadas juntas.

        Returns:
            None: Os atributos canônicos são populados na instância.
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
        """Recupera a configuração global ativa do sistema.

        Consulta no banco uma instância de ``SystemConfiguration`` marcada como
        ativa, usada para validar limites geográficos e limiares de votos.

        Args:
            cls (type[SystemConfiguration]): Classe do modelo.
                Precondition: O banco de dados está acessível via Django ORM.

        Returns:
            SystemConfiguration | None: Instância ativa da configuração ou
                ``None`` caso nenhuma tenha sido cadastrada.
                Postcondition: Se não for ``None``, ``result.is_active is True``.
        """
        config = cls.objects.filter(is_active=True).first()
        assert config is None or config.is_active, "Configuração retornada deve estar ativa."
        return config

    def clean(self) -> None:
        """Valida invariantes de bounding box, limiares e singleton ativo.

        Exige ``min_lat < max_lat``, ``min_lng < max_lng``,
        ``confirm_threshold >= 1``, ``resolve_threshold >= 1`` e impede mais de
        uma configuração ativa simultaneamente.

        Args:
            self (SystemConfiguration): Instância de configuração em validação.
                Precondition: ``self.min_lat``, ``self.max_lat``, ``self.min_lng``
                e ``self.max_lng`` estão definidos.

        Returns:
            None: Retorna sem erros quando todas as regras são satisfeitas.

        Raises:
            ValidationError: Se alguma regra de bounding box ou limiar for
                violada, ou se já existir outra configuração ativa.
            AssertionError: Se os campos de latitude ou longitude forem ``None``.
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
        """Garante validação de singleton e limites antes de persistir.

        Chama ``self.full_clean()`` antes de delegar para ``Model.save()``.

        Args:
            *args (Any): Argumentos posicionais encaminhados a ``Model.save()``.
            **kwargs (Any): Argumentos nomeados encaminhados a ``Model.save()``.
                Precondition: A instância satisfaz as regras estruturais e de
                unicidade impostas por ``clean()``.

        Returns:
            None: A configuração é persistida com ``pk`` preenchido.
                Postcondition: ``self.pk is not None``.

        Raises:
            ValidationError: Se ``full_clean()`` encontrar dados inválidos.
        """
        self.full_clean()
        super().save(*args, **kwargs)
        assert self.pk is not None, "SystemConfiguration deve possuir PK após save()."

    def __str__(self) -> str:
        """Retorna um resumo legível da configuração do sistema.

        Returns:
            str: Texto formatado com estado ativo/inativo, limites de
                coordenadas e limiar de confirmação.
                Postcondition: String não vazia.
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
        """Inicializa um Incident preenchendo coordenadas padrão quando omitidas.

        Garante que a instanciação direta sem ``latitude``/``longitude`` receba
        as coordenadas padrão do centro administrativo, enquanto os validadores
        de campo continuam rejeitando valores fora de faixa.

        Args:
            *args (Any): Argumentos posicionais encaminhados a ``Model.__init__()``.
            **kwargs (Any): Argumentos nomeados encaminhados a ``Model.__init__()``.
                Pode omitir ou informar ``None`` para ``latitude``/``longitude``.
                Precondition: Se informadas, latitude em [-90, 90] e longitude
                em [-180, 180].

        Returns:
            None: Os campos numéricos ``latitude`` e ``longitude`` são definidos.
                Postcondition: ``self.latitude is not None and self.longitude is not None``.
        """
        if not args:
            if kwargs.get("latitude") is None:
                kwargs["latitude"] = DEFAULT_LATITUDE
            if kwargs.get("longitude") is None:
                kwargs["longitude"] = DEFAULT_LONGITUDE
        super().__init__(*args, **kwargs)

    def clean(self) -> None:
        """Valida invariantes de domínio e perímetro geográfico da ocorrência.

        Verifica se o título não está vazio, se a categoria está ativa e se as
        coordenadas pertencem ao bounding box da ``SystemConfiguration`` ativa.

        Args:
            self (Incident): Instância da ocorrência em validação antes de salvar.
                Precondition: ``self.latitude is not None``.
                Precondition: ``self.longitude is not None``.
                Precondition: ``self.category_id is not None``.

        Returns:
            None: Retorna sem erros quando todas as regras de domínio são
                satisfeitas.

        Raises:
            ValidationError: Se o título estiver vazio, a categoria estiver
                inativa ou as coordenadas estiverem fora do bounding box.
            AssertionError: Se latitude, longitude ou category_id for ``None``.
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
        """Garante validação contratual antes de persistir a ocorrência.

        Atribui uma categoria padrão caso ``category_id`` seja ``None`` e chama
        ``self.full_clean()`` antes de salvar no banco de dados.

        Args:
            *args (Any): Argumentos posicionais encaminhados a ``Model.save()``.
            **kwargs (Any): Argumentos nomeados encaminhados a ``Model.save()``.
                Precondition: A instância possui campos válidos ou compatíveis
                com os valores padrão.

        Returns:
            None: A ocorrência é persistida com ``pk`` preenchido.
                Postcondition: ``self.pk is not None``.

        Raises:
            ValidationError: Se ``full_clean()`` identificar dados inválidos.
        """
        if self.category_id is None:
            default_category, _ = Category.objects.get_or_create(
                name=DEFAULT_CATEGORY_NAME,
                defaults={"is_active": True},
            )
            self.category = default_category
        previous_status = (
            Incident.objects.filter(pk=self.pk).values_list("status", flat=True).first()
            if self.pk is not None
            else None
        )
        self.full_clean()
        super().save(*args, **kwargs)
        assert self.pk is not None, "Ocorrência deve possuir PK após save()."
        if previous_status is not None and previous_status != self.status:
            from apps.notifications.services import (  # pylint: disable=import-outside-toplevel
                notify_incident_status_change,
            )

            notify_incident_status_change(self, self.get_status_display())

    def __str__(self) -> str:
        """Retorna um resumo legível da ocorrência.

        Returns:
            str: Texto formatado com título e descrição do status.
                Precondition: ``self.title is not None``.
                Postcondition: String não vazia.
        """
        assert self.title is not None, "Título da ocorrência não pode ser None."
        resultado = f"{self.title} [{self.get_status_display()}]"
        assert isinstance(resultado, str) and len(resultado) > 0, "Resumo inválido."
        return resultado
