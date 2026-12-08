"""Base da suíte E2E (docs/testes/spec-e2e-playwright.md, seção 4).

Rodar: ``pytest -m e2e`` (instale antes ``requirements-e2e.txt`` e
``python -m playwright install chromium``).

Decisões da base:
- O servidor é o ``live_server`` do pytest-django, que serve os estáticos mesmo com
  ``DEBUG=False``. Apontar para o container ``app`` faria o gráfico falhar por falta do
  Chart.js e geraria falso BUG.
- O Playwright síncrono mantém um event loop no thread principal, e o Django recusa o
  ORM nesse caso. ``DJANGO_ALLOW_ASYNC_UNSAFE`` é ligado só nos testes desta pasta.
- Só os testes de autenticação passam pelo formulário de login. Os outros recebem a
  sessão pronta (``force_login`` + cookie copiado), para isolar falhas de login.
- Toda página é vigiada: erro de JS, erro de console, resposta 5xx, requisição para
  fora do servidor e ``dialog`` inesperado falham o teste no fim.
"""

import csv
from datetime import date, timedelta

import pytest
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import Client

from dominio.models import Agravo, Municipio
from ingestao.services.carga import importar_csv

SENHA = "senha-e2e-123"
SEGUNDA_INICIAL = date(2025, 1, 6)
ARACAJU = ("2800308", "Aracaju")
SOCORRO = ("2804805", "Nossa Senhora do Socorro")
DENGUE = ("A90", "Dengue")
ZIKA = ("A928", "Zika")
COLUNAS = ["agravo_codigo", "agravo_nome", "municipio_codigo", "municipio_nome",
           "ano", "semana_epidemiologica", "contagem"]

# Mensagens de console do próprio navegador para respostas 4xx/5xx. As 5xx já são
# pegas pelo vigia de respostas; as 4xx são esperadas em alguns testes (403, 405).
_RUIDO_DE_REDE = "Failed to load resource"


@pytest.fixture(scope="session", autouse=True)
def _orm_no_thread_do_playwright():
    """De sessão e ``autouse`` nesta pasta: vale antes do navegador subir e só para o E2E."""
    with pytest.MonkeyPatch.context() as mp:
        mp.setenv("DJANGO_ALLOW_ASYNC_UNSAFE", "true")
        yield


@pytest.fixture
def banco(transactional_db):
    """Banco limpo visível para o thread do ``live_server`` (flush entre testes)."""


class Vigia:
    """Coleta o que não deveria acontecer numa página."""

    def __init__(self):
        self.erros = []

    def limpar(self):
        erros, self.erros = self.erros, []
        return erros


@pytest.fixture
def vigia(page, live_server):
    v = Vigia()

    def no_console(msg):
        if msg.type == "error" and not msg.text.startswith(_RUIDO_DE_REDE):
            v.erros.append(f"console: {msg.text}")

    def no_dialog(dialog):
        v.erros.append(f"dialog inesperado: {dialog.message}")
        dialog.dismiss()

    page.on("pageerror", lambda exc: v.erros.append(f"pageerror: {exc}"))
    page.on("console", no_console)
    page.on("response", lambda r: r.status >= 500 and v.erros.append(f"{r.status} {r.url}"))
    page.on("request", lambda r: not r.url.startswith(live_server.url)
            and v.erros.append(f"requisição externa: {r.url}"))
    page.on("dialog", no_dialog)
    return v


@pytest.fixture(autouse=True)
def _guarda_de_erros(request):
    """E2E-ROB-01/02: todo teste que usa ``page`` falha se a página registrou erro."""
    if "page" not in request.fixturenames:
        yield
        return
    v = request.getfixturevalue("vigia")
    yield
    assert not v.erros, "\n".join(v.erros)


# ------------------------------------------------------------------ usuários
@pytest.fixture
def gestor(banco):
    """Gestor comum, sem ``is_staff``: como deve ser em produção."""
    usuario = get_user_model().objects.create_user(username="gestora", password=SENHA)
    grupo, _ = Group.objects.get_or_create(name="perfil_gestor")
    usuario.groups.add(grupo)
    return usuario


@pytest.fixture
def staff(banco):
    """Conta com staff usada para comparar o login com usuários comuns."""
    usuario = get_user_model().objects.create_user(
        username="equipe", password=SENHA, is_staff=True
    )
    grupo, _ = Group.objects.get_or_create(name="perfil_gestor")
    usuario.groups.add(grupo)
    return usuario


def _sessao_no_contexto(contexto, usuario, url):
    cliente = Client()
    cliente.force_login(usuario)
    contexto.add_cookies([{
        "name": settings.SESSION_COOKIE_NAME,
        "value": cliente.cookies[settings.SESSION_COOKIE_NAME].value,
        "url": url,
    }])


@pytest.fixture
def logado(page, live_server, gestor):
    """Página já autenticada como o gestor comum."""
    _sessao_no_contexto(page.context, gestor, live_server.url)
    return page


@pytest.fixture
def entrar(live_server):
    """Autentica outro contexto (segunda aba de outro gestor, por exemplo)."""
    return lambda contexto, usuario: _sessao_no_contexto(contexto, usuario, live_server.url)


@pytest.fixture
def url(live_server):
    return lambda caminho="/": f"{live_server.url}{caminho}"


# ------------------------------------------------------------------ dados
def segunda(indice):
    return SEGUNDA_INICIAL + timedelta(weeks=indice)


def escrever_csv(caminho, series):
    """``series``: {(municipio, agravo): [quantidades a partir de SEGUNDA_INICIAL]}."""
    with caminho.open("w", encoding="utf-8", newline="") as arquivo:
        escritor = csv.writer(arquivo)
        escritor.writerow(COLUNAS)
        for (municipio, agravo), quantidades in series.items():
            for i, q in enumerate(quantidades):
                ano, semana, _ = segunda(i).isocalendar()
                escritor.writerow([*agravo, *municipio, ano, semana, q])
    return caminho


@pytest.fixture
def carregar(banco, tmp_path):
    """Cadastra o catálogo e importa um CSV de verdade (detecção e alertas incluídos)."""
    contador = iter(range(1000))

    def _carregar(series, *, inativos=()):
        for municipio, agravo in series:
            Municipio.objects.get_or_create(
                codigo_ibge=municipio[0], defaults={"nome": municipio[1], "uf": "SE"}
            )
            Agravo.objects.get_or_create(codigo=agravo[0], defaults={"nome": agravo[1]})
        carga = importar_csv(escrever_csv(tmp_path / f"carga{next(contador)}.csv", series))
        assert carga.status == "ACEITA", carga.motivo_rejeicao
        Municipio.objects.filter(codigo_ibge__in=inativos).update(ativo=False)
        return carga

    return _carregar


# Histórico estável de 8 semanas (μ = 10, σ = 2, limite 14) seguido de um pico.
SERIE_COM_PICO = [8, 12] * 4 + [30]
