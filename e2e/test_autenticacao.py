"""Fase 1 — barreiras de acesso (spec E2E, seção 3.1: E2E-AUT-01 a 08).

Únicos testes que passam pelo formulário de login real.
"""

import re

import pytest

from alertas.models import Alerta
from e2e.conftest import ARACAJU, DENGUE, SENHA, SERIE_COM_PICO
from e2e.paginas import DetalheAlerta, Login, expect

pytestmark = pytest.mark.e2e


# ------------------------------------------------------------- E2E-AUT-01
@pytest.mark.xfail(
    raises=AssertionError,
    reason=(
        "E2E-AUT-01: o login é o do admin e recusa quem não é staff; um gestor comum "
        "não consegue entrar (BUG/DECISÃO: login próprio, PB06/HU-26)"
    ),
)
def test_gestor_sem_staff_consegue_entrar(page, url, gestor):
    Login(page, url).abrir(proximo="/dashboard/").entrar("gestora", SENHA)

    expect(page).to_have_url(url("/dashboard/"))


# ------------------------------------------------------------- E2E-AUT-02
def test_login_volta_para_a_url_pedida_com_os_filtros(page, url, staff):
    page.goto(url("/alertas/?situacao=todos&municipio=2800308"))
    expect(page).to_have_url(re.compile(r"/admin/login/\?next="))

    Login(page, url).entrar("equipe", SENHA)

    expect(page).to_have_url(url("/alertas/?situacao=todos&municipio=2800308"))


# ------------------------------------------------------------- E2E-AUT-03
@pytest.mark.xfail(
    raises=AssertionError,
    reason="E2E-AUT-03: login sem next cai no índice do admin, não no dashboard",
)
def test_login_direto_leva_ao_dashboard(page, url, staff):
    Login(page, url).abrir().entrar("equipe", SENHA)

    expect(page).to_have_url(url("/dashboard/"))


# ------------------------------------------------------------- E2E-AUT-04
@pytest.mark.xfail(
    raises=AssertionError,
    reason=(
        "E2E-AUT-04: sessão expirada no envio leva a login?next=/situacao/; depois do "
        "login o navegador faz GET nessa rota e recebe 405"
    ),
)
def test_sessao_expirada_no_envio_volta_ao_detalhe_sem_gravar(page, url, staff, carregar, entrar):
    carregar({(ARACAJU, DENGUE): SERIE_COM_PICO})
    alerta = Alerta.objects.get()
    entrar(page.context, staff)
    detalhe = DetalheAlerta(page, url).abrir(alerta)
    detalhe.situacao.select_option("em_investigacao")
    detalhe.observacao.fill("observação que não pode se perder")

    page.context.clear_cookies(name="sessionid")
    detalhe.registrar.click()
    Login(page, url).entrar("equipe", SENHA)

    alerta.refresh_from_db()
    assert alerta.versao == 1  # nada gravado sem confirmação
    expect(page).to_have_url(url(f"/alertas/{alerta.pk}/"))


# ------------------------------------------------------------- E2E-AUT-05
@pytest.mark.xfail(
    raises=AssertionError,
    reason="E2E-AUT-05: sem o cookie CSRF a página 403 é a padrão do Django, em inglês",
)
def test_falha_de_csrf_tem_pagina_em_portugues(logado, url, carregar):
    carregar({(ARACAJU, DENGUE): SERIE_COM_PICO})
    alerta = Alerta.objects.get()
    detalhe = DetalheAlerta(logado, url).abrir(alerta)
    detalhe.situacao.select_option("em_investigacao")

    logado.context.clear_cookies(name="csrftoken")
    detalhe.registrar.click()

    alerta.refresh_from_db()
    assert alerta.versao == 1
    expect(logado.locator("body")).not_to_contain_text("CSRF verification failed")


# ------------------------------------------------------------- E2E-AUT-06
@pytest.mark.xfail(
    raises=AssertionError,
    reason="E2E-AUT-06: não existe ação de sair na interface",
)
def test_existe_acao_de_sair_e_depois_dela_nada_protegido_aparece(logado, url):
    logado.goto(url("/dashboard/"))

    sair = logado.get_by_role("button", name=re.compile("sair", re.IGNORECASE)).or_(
        logado.get_by_role("link", name=re.compile("sair", re.IGNORECASE))
    )
    expect(sair).to_have_count(1, timeout=1000)
    sair.click()
    logado.go_back()
    logado.reload()
    expect(logado).to_have_url(re.compile(r"/login/"))


# ------------------------------------------------------------- E2E-AUT-07
def test_usuario_desativado_com_sessao_aberta_volta_ao_login(logado, url, gestor):
    logado.goto(url("/alertas/"))
    expect(logado.get_by_role("heading", level=1)).to_be_visible()

    gestor.is_active = False
    gestor.save()
    logado.reload()

    expect(logado).to_have_url(re.compile(r"/admin/login/\?next=/alertas/"))


# ------------------------------------------------------------- E2E-AUT-08
@pytest.mark.parametrize("caminho", ["/", "/dashboard/", "/alertas/", "/cargas/"])
def test_anonimo_vai_para_o_login_sem_ver_dados(page, url, carregar, caminho):
    carregar({(ARACAJU, DENGUE): SERIE_COM_PICO})

    page.goto(url(caminho))

    expect(page).to_have_url(re.compile(r"/admin/login/"))
    corpo = page.locator("body")
    for dado in ("Aracaju", "Dengue", "Tendências temporais", "carga"):
        expect(corpo).not_to_contain_text(dado)
