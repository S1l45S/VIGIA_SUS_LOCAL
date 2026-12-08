from django.conf import settings
from django.contrib import messages
from django.contrib.auth.models import Group
from django.contrib.auth import authenticate, get_user_model, login as auth_login
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_http_methods

PERFIS_CADASTRO = [
    ("gestor", "Gestor municipal de saúde"),
    ("analista", "Analista epidemiológico"),
    ("tecnico", "Equipe técnica de vigilância"),
]


@require_http_methods(["GET", "POST"])
def cadastro_usuario(request):
    contexto = {
        "perfis": PERFIS_CADASTRO,
        "login_url": "/login/",
        "dados_post": request.POST if request.method == "POST" else {},
    }
    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        email = request.POST.get("email", "").strip()
        password = request.POST.get("password", "")
        password_confirm = request.POST.get("password_confirm", "")
        perfil = request.POST.get("perfil", "")
        aceite_termos = request.POST.get("aceite_termos")

        if len(username) < 3:
            contexto["erro"] = "O nome de usuário deve ter pelo menos 3 caracteres."
        elif len(password) < 8:
            contexto["erro"] = "A senha deve ter pelo menos 8 caracteres."
        elif password != password_confirm:
            contexto["erro"] = "As senhas não coincidem."
        elif not aceite_termos:
            contexto["erro"] = "É necessário aceitar os termos."
        elif perfil not in dict(PERFIS_CADASTRO):
            contexto["erro"] = "Selecione um perfil válido."
        else:
            user_model = get_user_model()
            try:
                validate_password(password)
            except ValidationError as exc:
                contexto["erro"] = " ".join(exc.messages)
            if "erro" in contexto:
                pass
            elif user_model.objects.filter(username__iexact=username).exists():
                contexto["erro"] = "Esse nome de usuário já está em uso."
            elif user_model.objects.filter(email__iexact=email).exists():
                contexto["erro"] = "Esse e-mail já está cadastrado."
            else:
                usuario = user_model.objects.create_user(
                    username=username,
                    email=email,
                    password=password,
                )
                grupo, _ = Group.objects.get_or_create(name=f"perfil_{perfil}")
                usuario.groups.add(grupo)
                messages.success(request, "Conta criada. Entre com seu usuário e senha.")
                return redirect("login")

    return render(request, "cadastro.html", contexto)


@require_http_methods(["GET", "POST"])
def login_usuario(request):
    next_url = request.POST.get("next") or request.GET.get("next")
    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")
        usuario = authenticate(request, username=username, password=password)
        if usuario is not None:
            auth_login(request, usuario)
            if next_url and url_has_allowed_host_and_scheme(
                next_url, allowed_hosts={request.get_host()}
            ):
                return redirect(next_url)
            return redirect(settings.LOGIN_REDIRECT_URL)
        messages.error(request, "Usuário ou senha inválidos.")

    return render(request, "login.html", {"next": next_url or ""})
