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
        """
        Nome/Motivo: Inicializar Category aceitando aliases em português (nome, icone, cor).
        Descrição: Garante retrocompatibilidade caso outros módulos ou testes instanciem
            Category utilizando kwargs em português do esboço inicial.

        Parâmetros:
            self (Category): Instância de Category em construção.
            *args (Any): Argumentos posicionais repassados a Model.__init__().
            **kwargs (Any): Argumentos nomeados repassados a Model.__init__().

        Assertiva de Entrada:
            - kwargs pode conter chaves padrão (name, icon, color) ou aliases (nome, icone, cor).

        Assertiva de Saída (Valor Retornado):
            - Retorna None com os atributos canônicos devidamente preenchidos.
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
        """
        Nome/Motivo: Validar invariantes de nome, ícone e cor da categoria.
        Descrição: Normaliza espaços do nome e verifica que nome, ícone e cor
            não estão vazios antes da persistência.

        Parâmetros:
            self (Category): Instância da categoria a ser validada.

        Assertiva de Entrada:
            - self é uma instância de Category com atributos textuais definidos.

        Assertiva de Saída (Valor Retornado):
            - Retorna None se os campos obrigatórios forem válidos; caso contrário,
              lança ValidationError.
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
        """
        Nome/Motivo: Garantir validação completa antes de salvar a categoria.
        Descrição: Executa self.full_clean() antes de delegar para Model.save(),
            impedindo persistência de categorias inválidas via ORM.

        Parâmetros:
            self (Category): Instância da categoria a ser persistida.
            *args (Any): Argumentos posicionais repassados a Model.save().
            **kwargs (Any): Argumentos nomeados repassados a Model.save().

        Assertiva de Entrada:
            - Os dados da categoria satisfazem as regras de clean().

        Assertiva de Saída (Valor Retornado):
            - Retorna None e garante self.pk preenchido após persistência.
        """
        self.full_clean()
        super().save(*args, **kwargs)
        assert self.pk is not None, "Categoria deve possuir PK após save()."

    def __str__(self) -> str:
        """
        Nome/Motivo: Representação textual legível da categoria.
        Descrição: Retorna o nome da categoria para exibição no admin, formulários e logs.

        Parâmetros:
            self (Category): Instância da categoria.

        Assertiva de Entrada:
            - self.name é uma string não nula.

        Assertiva de Saída (Valor Retornado):
            - String contendo o nome da categoria.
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
        """
        Nome/Motivo: Inicializar SystemConfiguration aceitando alias `limiar_confirmacao`.
        Descrição: Mapeia `limiar_confirmacao` para `confirm_threshold` caso utilizado por
            outros módulos ou testes.

        Parâmetros:
            self (SystemConfiguration): Instância em construção.
            *args (Any): Argumentos posicionais repassados a Model.__init__().
            **kwargs (Any): Argumentos nomeados repassados a Model.__init__().

        Assertiva de Entrada:
            - kwargs pode conter `confirm_threshold` ou `limiar_confirmacao`.

        Assertiva de Saída (Valor Retornado):
            - Retorna None com os atributos canônicos preenchidos.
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
        """
        Nome/Motivo: Recuperar a configuração administrativa ativa do sistema.
        Descrição: Consulta o banco por uma instância de SystemConfiguration marcada
            como ativa para uso em validações geográficas e limiares.

        Parâmetros:
            cls (type[SystemConfiguration]): Classe do modelo de configuração.

        Assertiva de Entrada:
            - O banco de dados está acessível para leitura via Django ORM.

        Assertiva de Saída (Valor Retornado):
            - Instância ativa de SystemConfiguration ou None se não houver cadastro.
        """
        config = cls.objects.filter(is_active=True).first()
        assert config is None or config.is_active, "Configuração retornada deve estar ativa."
        return config

    def clean(self) -> None:
        """
        Nome/Motivo: Validar invariantes de bounding box, limiares e unicidade ativa.
        Descrição: Exige min_lat < max_lat, min_lng < max_lng, limiares >= 1 e
            impede múltiplas instâncias ativas simultaneamente.

        Parâmetros:
            self (SystemConfiguration): Instância da configuração a validar.

        Assertiva de Entrada:
            - Coordenadas limítrofes e limiares estão preenchidos na instância.

        Assertiva de Saída (Valor Retornado):
            - Retorna None se todas as regras forem atendidas; caso contrário,
              lança ValidationError ou AssertionError.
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
        """
        Nome/Motivo: Garantir validação de singleton e limites antes de persistir.
        Descrição: Executa self.full_clean() antes de salvar no banco de dados.

        Parâmetros:
            self (SystemConfiguration): Instância da configuração a persistir.
            *args (Any): Argumentos posicionais repassados a Model.save().
            **kwargs (Any): Argumentos nomeados repassados a Model.save().

        Assertiva de Entrada:
            - A instância satisfaz as regras estruturais e de unicidade de clean().

        Assertiva de Saída (Valor Retornado):
            - Retorna None com self.pk preenchido após persistência.
        """
        self.full_clean()
        super().save(*args, **kwargs)
        assert self.pk is not None, "SystemConfiguration deve possuir PK após save()."

    def __str__(self) -> str:
        """
        Nome/Motivo: Descrição resumida da configuração do sistema.
        Descrição: Apresenta estado ativo/inativo, limites de coordenadas e limiares.

        Parâmetros:
            self (SystemConfiguration): Instância da configuração.

        Assertiva de Entrada:
            - Os campos numéricos da configuração estão definidos.

        Assertiva de Saída (Valor Retornado):
            - String formatada descrevendo a configuração.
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
        """
        Nome/Motivo: Inicializar Incident preenchendo coordenadas padrão quando omitidas.
        Descrição: Garante que instanciações diretas sem latitude/longitude explícitos
            recebam o centro administrativo padrão antes da checagem de contrato,
            mantendo bloqueio dos validadores contra valores fora de faixa.

        Parâmetros:
            self (Incident): Instância de Incident em construção.
            *args (Any): Argumentos posicionais repassados a Model.__init__().
            **kwargs (Any): Argumentos nomeados repassados a Model.__init__().

        Assertiva de Entrada:
            - kwargs pode omitir ou passar None para latitude/longitude em instanciação direta.

        Assertiva de Saída (Valor Retornado):
            - Retorna None com latitude e longitude numéricos definidos.
        """
        if not args:
            if kwargs.get("latitude") is None:
                kwargs["latitude"] = DEFAULT_LATITUDE
            if kwargs.get("longitude") is None:
                kwargs["longitude"] = DEFAULT_LONGITUDE
        super().__init__(*args, **kwargs)

    def clean(self) -> None:
        """
        Nome/Motivo: Validar invariantes de domínio e perímetro geográfico da ocorrência.
        Descrição: Verifica se título não é vazio, se a categoria está ativa e se as
            coordenadas estão dentro do perímetro administrativo ativo em SystemConfiguration
            (os limites globais [-90, 90] e [-180, 180] já são validados pelos Field validators).

        Parâmetros:
            self (Incident): Instância da ocorrência a ser validada antes da persistência.

        Assertiva de Entrada:
            - self.latitude is not None and self.longitude is not None
            - self.category_id is not None

        Assertiva de Saída (Valor Retornado):
            - Retorna None se todas as regras de domínio forem satisfeitas; caso contrário,
              lança ValidationError ou AssertionError.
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
        """
        Nome/Motivo: Impor validação de contrato antes da persistência da ocorrência.
        Descrição: Garante categoria padrão caso omitida em instanciações mínimas e
            executa self.full_clean() antes de salvar para acionar validadores de campo
            e regras de domínio.

        Parâmetros:
            self (Incident): Instância da ocorrência a persistir.
            *args (Any): Argumentos posicionais repassados a Model.save().
            **kwargs (Any): Argumentos nomeados repassados a Model.save().

        Assertiva de Entrada:
            - A instância possui campos válidos ou valores padrão compatíveis.

        Assertiva de Saída (Valor Retornado):
            - Retorna None e garante self.pk preenchido após persistência.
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
        """
        Nome/Motivo: Representação textual resumida da ocorrência.
        Descrição: Retorna título, categoria e status para exibição no admin e logs.

        Parâmetros:
            self (Incident): Instância da ocorrência.

        Assertiva de Entrada:
            - self.title e self.status estão definidos.

        Assertiva de Saída (Valor Retornado):
            - String formatada com título e status da ocorrência.
        """
        assert self.title is not None, "Título da ocorrência não pode ser None."
        resultado = f"{self.title} [{self.get_status_display()}]"
        assert isinstance(resultado, str) and len(resultado) > 0, "Resumo inválido."
        return resultado
