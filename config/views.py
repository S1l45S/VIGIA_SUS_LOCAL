"""Views de acesso e protótipo de cadastro de usuários."""

from django.conf import settings
from django.shortcuts import render
from django.views.decorators.http import require_http_methods

PERFIS_CADASTRO = [
    ("gestor", "Gestor municipal de saúde"),
    ("analista", "Analista epidemiológico"),
    ("tecnico", "Equipe técnica de vigilância"),
]


@require_http_methods(["GET", "POST"])
def cadastro_usuario(request):
    """Exibe o front-end da tela de cadastro de usuário (sem persistência no backend)."""
    contexto = {
        "perfis": PERFIS_CADASTRO,
        "login_url": settings.LOGIN_URL,
        "enviado_sem_js": request.method == "POST",
        "dados_post": request.POST if request.method == "POST" else {},
    }
    return render(request, "dashboard/cadastro.html", contexto)
