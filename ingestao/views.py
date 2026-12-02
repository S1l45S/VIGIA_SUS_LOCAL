"""Views de acompanhamento das execuções de ingestão (tela T04)."""

from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.views.decorators.http import require_GET

from .services.status_cargas import montar_status_cargas


@login_required
@require_GET
def status_cargas(request):
    """Exibe o histórico de cargas sem permitir alterações pelo gestor."""
    return render(
        request,
        "ingestao/status_cargas.html",
        montar_status_cargas(),
    )
