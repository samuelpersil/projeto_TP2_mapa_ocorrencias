"""Views de caixa de entrada e inscrições de acompanhamento.

Responsável pelo Módulo 4: Renato Gabriel Lima da Silva.
"""

import json

from django.contrib.auth.decorators import login_required
from django.db import IntegrityError
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.incidents.models import Incident
from apps.notifications.models import AreaSubscription, IncidentSubscription, Notification


@login_required
def inbox_view(request: HttpRequest) -> HttpResponse:
    """Exibe a caixa de entrada de notificações do usuário autenticado.

    Recupera todas as instâncias de ``Notification`` de ``request.user``,
    ordenadas da mais recente para a mais antiga, marca as não lidas como lidas
    e renderiza ``notifications/inbox.html``.

    Args:
        request (HttpRequest): Requisição HTTP GET autenticada.
            Precondition: ``request.user.is_authenticated``.

    Returns:
        HttpResponse: Página da caixa de entrada renderizada (HTTP 200).
            Postcondition: O template ``notifications/inbox.html`` é renderizado
            com a chave de contexto ``notifications``.
    """
    assert request.user.is_authenticated, "Usuário deve estar autenticado."

    notificacoes = Notification.objects.filter(user=request.user).order_by("-created_at")
    notificacoes.filter(is_read=False).update(is_read=True)
    return render(
        request,
        "notifications/inbox.html",
        {"notifications": notificacoes},
    )


@login_required
@require_POST
def subscribe_incident_view(
    request: HttpRequest,
    incident_id: int,
) -> HttpResponse:
    """Alterna a inscrição (seguir/deixar de seguir) em uma ocorrência específica.

    Se o usuário ainda não estiver inscrito, cria um ``IncidentSubscription``.
    Caso já esteja inscrito, remove a inscrição. Retorna JSON para requisições
    AJAX (``Accept: application/json`` ou ``X-Requested-With: XMLHttpRequest``)
    ou redireciona para requisições de formulário HTML padrão.

    Args:
        request (HttpRequest): Requisição HTTP POST autenticada.
            Precondition: ``request.user.is_authenticated``.
        incident_id (int): Chave primária da ``Incident`` a acompanhar.
            Precondition: ``incident_id > 0`` e a ocorrência deve existir.

    Returns:
        HttpResponse: ``JsonResponse`` com ``{"subscribed": <bool>}`` (HTTP 201
            ao inscrever ou HTTP 200 ao desinscrever) para requisições AJAX, ou
            ``HttpResponseRedirect`` para formulários HTML padrão.
            Postcondition: Existe exatamente uma ou nenhuma ``IncidentSubscription``
            para o par ``(user, incident)`` após a chamada.
    """
    assert request.user.is_authenticated, "Usuário deve estar autenticado."
    assert incident_id > 0, "incident_id deve ser positivo."

    incident = get_object_or_404(Incident, pk=incident_id)
    try:
        sub, created = IncidentSubscription.objects.get_or_create(
            user=request.user,
            incident=incident,
        )
        if not created:
            sub.delete()
            subscribed = False
        else:
            subscribed = True
    except IntegrityError:
        subscribed = True

    is_ajax = (
        request.headers.get("X-Requested-With") == "XMLHttpRequest"
        or "application/json" in request.headers.get("Accept", "")
    )
    if is_ajax:
        status_code = 201 if subscribed else 200
        return JsonResponse({"subscribed": subscribed}, status=status_code)

    return redirect(request.META.get("HTTP_REFERER") or "incidents:map")


def _validate_area_params(
    label: str,
    center_lat: float,
    center_lng: float,
    radius_km: float,
) -> str:
    """Valida parâmetros de inscrição em área e retorna mensagem de erro ou string vazia.

    Args:
        label (str): Rótulo não vazio da área monitorada.
            Precondition: ``isinstance(label, str)``.
        center_lat (float): Latitude do centro da área.
            Precondition: ``-90 <= center_lat <= 90``.
        center_lng (float): Longitude do centro da área.
            Precondition: ``-180 <= center_lng <= 180``.
        radius_km (float): Raio de cobertura em quilômetros.
            Precondition: ``radius_km > 0``.

    Returns:
        str: String vazia quando todos os parâmetros são válidos; mensagem de
            erro legível caso contrário.
    """
    if not label:
        return "O campo label é obrigatório."
    if not -90 <= center_lat <= 90:
        return "Latitude fora do intervalo [-90, 90]."
    if not -180 <= center_lng <= 180:
        return "Longitude fora do intervalo [-180, 180]."
    if radius_km <= 0:
        return "O raio deve ser maior que zero."
    return ""


@login_required
@require_POST
def subscribe_area_view(request: HttpRequest) -> JsonResponse:
    """Cria uma inscrição de monitoramento geográfico para o usuário autenticado.

    Aceita requisições POST com payload JSON (``application/json``) ou formulário
    (``request.POST``) contendo ``center_lat``, ``center_lng``, ``radius_km`` e
    ``label``. Valida limites geográficos e raio positivo antes de persistir.

    Args:
        request (HttpRequest): Requisição HTTP POST autenticada com os campos:
            ``center_lat`` (float), ``center_lng`` (float),
            ``radius_km`` (float > 0) e ``label`` (str, não vazio).
            Precondition: ``request.user.is_authenticated``.

    Returns:
        JsonResponse: JSON com ``id``, ``label``, ``center_lat``, ``center_lng``,
            ``radius_km`` e ``message`` em sucesso (HTTP 201), ou
            ``{"error": <str>}`` em falha de validação (HTTP 400) ou rótulo
            duplicado (HTTP 409).
            Postcondition: Um novo registro ``AreaSubscription`` é persistido em
            caso de sucesso.
    """
    assert request.user.is_authenticated, "Usuário deve estar autenticado."

    payload: dict[str, object]
    if request.content_type == "application/json":
        try:
            parsed = json.loads(request.body.decode("utf-8") or "{}")
            payload = parsed if isinstance(parsed, dict) else {}
        except (ValueError, UnicodeDecodeError):
            return JsonResponse({"error": "JSON inválido."}, status=400)
    else:
        payload = request.POST

    try:
        center_lat = float(payload.get("center_lat", ""))
        center_lng = float(payload.get("center_lng", ""))
        radius_km = float(payload.get("radius_km", ""))
        label = str(payload.get("label", "")).strip()
    except (ValueError, TypeError):
        return JsonResponse({"error": "Parâmetros numéricos inválidos."}, status=400)

    error = _validate_area_params(label, center_lat, center_lng, radius_km)
    if error:
        return JsonResponse({"error": error}, status=400)

    try:
        sub = AreaSubscription.objects.create(
            user=request.user,
            label=label,
            center_lat=center_lat,
            center_lng=center_lng,
            radius_km=radius_km,
        )
    except IntegrityError:
        return JsonResponse({"error": "Já existe uma inscrição com esse rótulo."}, status=409)

    assert sub.pk is not None, "AreaSubscription deve ter PK após criação."
    return JsonResponse(
        {
            "id": sub.pk,
            "label": sub.label,
            "center_lat": sub.center_lat,
            "center_lng": sub.center_lng,
            "radius_km": sub.radius_km,
            "message": "Área de interesse salva com sucesso!",
        },
        status=201,
    )
