"""Views do mapa comunitário e cadastro de ocorrências.

Responsável pelo Módulo 2: Leonardo Aoki Sachi.
"""

from datetime import timedelta

from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from apps.incidents.forms import IncidentForm
from apps.incidents.models import Category, Incident, IncidentValidation, SystemConfiguration
from apps.incidents.views.utils import apply_incident_filters
from apps.incidents.views.validation_views import get_vote_cooldown_minutes
from apps.notifications.models import IncidentSubscription
from apps.notifications.services import log_search_query, notify_area_subscribers


def map_view(request: HttpRequest) -> HttpResponse:
    """Renderiza a página principal do mapa comunitário com categorias e limites ativos.

    Envia os registros ativos de ``Category`` e a instância ativa de
    ``SystemConfiguration`` para ``incidents/map.html``, permitindo que o
    JavaScript inicialize o Leaflet e popule os filtros de categoria.

    Args:
        request (HttpRequest): Qualquer requisição HTTP GET (autenticada ou anônima).

    Returns:
        HttpResponse: Página ``incidents/map.html`` renderizada com as chaves de
            contexto ``categorias`` (lista de ``Category`` ativas) e ``config``
            (``SystemConfiguration`` ativa ou ``None``).
            Postcondition: HTTP 200 e template ``incidents/map.html`` renderizado.
    """
    categorias = list(Category.objects.filter(is_active=True).order_by("name"))
    config = SystemConfiguration.get_active()
    return render(
        request,
        "incidents/map.html",
        {"categorias": categorias, "config": config},
    )


def _build_incident_feature(
    inc: Incident,
    user_votes: dict[int, IncidentValidation],
    subscribed_ids: set[int],
    cooldown_minutes: int,
    now: timezone.datetime,
) -> dict[str, object]:
    """Serializa uma ocorrência em um objeto Feature GeoJSON enriquecido.

    Args:
        inc (Incident): Instância anotada de ``Incident``.
            Precondition: ``inc is not None and inc.pk is not None``.
        user_votes (dict[int, IncidentValidation]): Mapa de votos do usuário por
            ID de ocorrência.
        subscribed_ids (set[int]): Conjunto de IDs de ocorrências acompanhadas.
        cooldown_minutes (int): Tempo de cooldown ativo em minutos.
            Precondition: ``cooldown_minutes >= 0``.
        now (datetime): Instante de referência atual em UTC.

    Returns:
        dict[str, object]: Dicionário no padrão GeoJSON ``Feature``.
            Postcondition: ``result["type"] == "Feature"``.
    """
    assert inc is not None and inc.pk is not None, "Incident deve estar persistido."
    assert cooldown_minutes >= 0, "Cooldown deve ser não-negativo."

    user_vote_label = None
    if inc.pk in user_votes:
        vote_obj = user_votes[inc.pk]
        is_active_vote = cooldown_minutes == 0 or (now - vote_obj.created_at) < timedelta(
            minutes=cooldown_minutes
        )
        if is_active_vote:
            user_vote_label = (
                "AINDA_ESTA_LA"
                if vote_obj.vote_type == IncidentValidation.VoteType.CONFIRM
                else "JA_FOI_RESOLVIDO"
            )

    return {
        "type": "Feature",
        "geometry": {
            "type": "Point",
            "coordinates": [inc.longitude, inc.latitude],
        },
        "properties": {
            "id": inc.pk,
            "title": inc.title,
            "description": inc.description,
            "category": inc.category.name,
            "color": inc.category.color,
            "icon": inc.category.icon,
            "status": inc.status,
            "created_at": timezone.localtime(inc.created_at).strftime("%d/%m/%Y %H:%M"),
            "photo_url": inc.photo.url if inc.photo else None,
            "confirm_count": inc.confirm_count,
            "resolve_count": inc.resolve_count,
            "user_vote": user_vote_label,
            "is_subscribed": inc.pk in subscribed_ids,
        },
    }


def incidents_geojson_api(request: HttpRequest) -> JsonResponse:
    """Retorna ocorrências em formato GeoJSON FeatureCollection com filtros opcionais.

    Suporta parâmetros de consulta para filtragem espacial (``min_lat``,
    ``max_lat``, ``min_lng``, ``max_lng``), por categoria (``category``) e por
    status (``status``). Inclui contadores de votos, voto ativo do usuário
    (respeitando cooldown), status de acompanhamento, descrição e data formatada.

    Args:
        request (HttpRequest): Requisição HTTP GET com parâmetros opcionais:
            ``min_lat`` (float), ``max_lat`` (float), ``min_lng`` (float),
            ``max_lng`` (float), ``category`` (str) e ``status`` (str).

    Returns:
        JsonResponse: Objeto GeoJSON ``FeatureCollection`` contendo um
            ``Feature`` por ocorrência com ``geometry`` (``Point``) e
            ``properties`` enriquecidas.
            Postcondition: ``response["type"] == "FeatureCollection"``.
    """
    qs = Incident.objects.select_related("category").annotate(
        confirm_count=Count(
            "validations",
            filter=Q(validations__vote_type=IncidentValidation.VoteType.CONFIRM),
        ),
        resolve_count=Count(
            "validations",
            filter=Q(validations__vote_type=IncidentValidation.VoteType.RESOLVE),
        ),
    )

    category_filter = request.GET.get("category", "").strip()
    status_filter = request.GET.get("status", "").strip()

    qs = apply_incident_filters(qs, category_filter, status_filter)

    try:
        min_lat = float(request.GET["min_lat"]) if "min_lat" in request.GET else None
        max_lat = float(request.GET["max_lat"]) if "max_lat" in request.GET else None
        min_lng = float(request.GET["min_lng"]) if "min_lng" in request.GET else None
        max_lng = float(request.GET["max_lng"]) if "max_lng" in request.GET else None
    except (ValueError, TypeError):
        min_lat = max_lat = min_lng = max_lng = None

    if all(v is not None for v in (min_lat, max_lat, min_lng, max_lng)):
        qs = qs.filter(
            latitude__gte=min_lat,
            latitude__lte=max_lat,
            longitude__gte=min_lng,
            longitude__lte=max_lng,
        )

    log_search_query(
        user=request.user if request.user.is_authenticated else None,
        query_text=category_filter or "mapa",
        category_name=category_filter,
    )

    cooldown_minutes = get_vote_cooldown_minutes()
    now = timezone.now()
    user_votes: dict[int, IncidentValidation] = {}
    subscribed_ids: set[int] = set()
    if request.user.is_authenticated:
        user_votes = {
            v.incident_id: v for v in IncidentValidation.objects.filter(user=request.user)
        }
        subscribed_ids = set(
            IncidentSubscription.objects.filter(user=request.user).values_list(
                "incident_id", flat=True
            )
        )

    features = [
        _build_incident_feature(inc, user_votes, subscribed_ids, cooldown_minutes, now)
        for inc in qs
    ]

    geojson = {"type": "FeatureCollection", "features": features}
    assert geojson["type"] == "FeatureCollection", "Resposta deve ser FeatureCollection."
    return JsonResponse(geojson)


@login_required
@require_http_methods(["GET", "POST"])
def create_incident_view(request: HttpRequest) -> HttpResponse:
    """Exibe e processa o formulário de registro de nova ocorrência urbana.

    Em requisições GET, renderiza um ``IncidentForm`` vazio. Em requisições POST,
    valida os dados (incluindo ``request.FILES`` para foto), associa o usuário
    autenticado em ``incident.reporter``, salva a ocorrência, dispara
    ``notify_area_subscribers`` e redireciona para o mapa.

    Args:
        request (HttpRequest): Requisição HTTP GET ou POST autenticada.
            Precondition: ``request.user.is_authenticated``.

    Returns:
        HttpResponse: Em GET — página ``incidents/incident_form.html`` (HTTP 200).
            Em POST válido — redirecionamento HTTP 302 para o mapa.
            Em POST inválido — formulário re-renderizado com erros (HTTP 200).
            Postcondition: Em POST válido, um novo ``Incident`` com
            ``reporter=request.user`` é persistido antes do redirecionamento.
    """
    assert request.user.is_authenticated, "Usuário deve estar autenticado."

    if request.method == "POST":
        form = IncidentForm(request.POST, request.FILES)
        if form.is_valid():
            incident = form.save(commit=False)
            incident.reporter = request.user
            incident.save()
            assert incident.pk is not None, "Incident deve ter PK após save()."
            notify_area_subscribers(incident)
            return redirect("incidents:map")
    else:
        form = IncidentForm()

    return render(request, "incidents/incident_form.html", {"form": form})
