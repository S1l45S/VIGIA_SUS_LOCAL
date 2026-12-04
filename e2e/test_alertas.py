"""Fase 2 — integridade da ação (spec E2E, seção 3.3: E2E-ALE-01 a 06 e 09).

A alteração de situação é a única escrita da interface.
"""

import re

import pytest

from alertas.models import Alerta
from e2e.conftest import ARACAJU, DENGUE, SERIE_COM_PICO
from e2e.paginas import DetalheAlerta, PainelAlertas, expect

pytestmark = pytest.mark.e2e


@pytest.fixture
def alerta(carregar):
    carregar({(ARACAJU, DENGUE): SERIE_COM_PICO})
    return Alerta.objects.get()


def _no_banco(alerta):
    alerta.refresh_from_db()
    return alerta.situacao, alerta.versao, len(alerta.historico)


# ------------------------------------------------------------- E2E-ALE-01
def test_fluxo_novo_investigacao_encerrado_pelo_formulario(logado, url, alerta):
    detalhe = DetalheAlerta(logado, url).abrir(alerta)
    expect(detalhe.selo).to_have_text("Novo")

    detalhe.alterar("em_investigacao", "Equipe acionada")
    expect(detalhe.mensagem).to_have_text("Situação atualizada para “Em investigação”.")
    expect(detalhe.selo).to_have_text("Em investigação")

    detalhe.alterar("encerrado", "Descartado após investigação")
    expect(detalhe.selo).to_have_text("Encerrado")
    expect(detalhe.registrar).to_have_count(0)
    expect(logado.get_by_text("Alerta encerrado: permanece no histórico")).to_be_visible()

    expect(detalhe.historico).to_have_count(3)
    recente = detalhe.historico.first
    expect(recente).to_contain_text("Em investigação → Encerrado")
    expect(recente).to_contain_text("gestora")
    expect(recente).to_contain_text("Descartado após investigação")
    assert _no_banco(alerta) == ("encerrado", 3, 3)


# ------------------------------------------------------------- E2E-ALE-02
@pytest.fixture
def duas_abas(logado, url, alerta, browser, entrar, staff):
    """Aba A (gestora) e aba B (outro usuário) abertas no mesmo alerta, versão 1."""
    contexto_b = browser.new_context()
    entrar(contexto_b, staff)
    aba_b = contexto_b.new_page()
    detalhe_a = DetalheAlerta(logado, url).abrir(alerta)
    detalhe_b = DetalheAlerta(aba_b, url).abrir(alerta)
    yield detalhe_a, detalhe_b, aba_b
    contexto_b.close()


def test_duas_abas_a_segunda_recebe_conflito_e_nada_grava(duas_abas, alerta):
    detalhe_a, detalhe_b, aba_b = duas_abas

    detalhe_a.alterar("em_investigacao")
    expect(detalhe_a.selo).to_have_text("Em investigação")
    detalhe_b.alterar("encerrado", "enviado com a página antiga")

    expect(detalhe_b.mensagem).to_contain_text("alterado por outra pessoa")
    assert _no_banco(alerta) == ("em_investigacao", 2, 2)

    aba_b.reload()
    expect(detalhe_b.selo).to_have_text("Em investigação")
    expect(detalhe_b.situacao.locator("option")).to_have_text(["Encerrado"])


@pytest.mark.xfail(
    raises=AssertionError,
    reason=(
        "E2E-ALE-15: se a aba antiga envia a MESMA transição, o form (montado com o "
        "estado atual) recusa antes da versão: 'Select a valid choice', em inglês, "
        "em vez de 'alterado por outra pessoa'"
    ),
)
def test_duas_abas_com_a_mesma_transicao_tambem_dizem_conflito(duas_abas, alerta):
    detalhe_a, detalhe_b, _ = duas_abas

    detalhe_a.alterar("em_investigacao")
    expect(detalhe_a.selo).to_have_text("Em investigação")
    detalhe_b.alterar("em_investigacao")

    assert _no_banco(alerta) == ("em_investigacao", 2, 2)
    expect(detalhe_b.mensagem).to_contain_text("alterado por outra pessoa")


# ------------------------------------------------------------- E2E-ALE-03
def test_duplo_clique_grava_uma_vez_e_a_mensagem_e_coerente(logado, url, alerta):
    detalhe = DetalheAlerta(logado, url).abrir(alerta)
    detalhe.situacao.select_option("encerrado")

    detalhe.registrar.dblclick()
    logado.wait_for_load_state("networkidle")

    assert _no_banco(alerta) == ("encerrado", 2, 2)
    expect(detalhe.selo).to_have_text("Encerrado")
    expect(detalhe.mensagem).to_have_count(1)
    expect(detalhe.mensagem).to_have_class("sucesso")


# ------------------------------------------------------------- E2E-ALE-04
def test_versao_adulterada_no_dom_da_conflito(logado, url, alerta):
    detalhe = DetalheAlerta(logado, url).abrir(alerta)
    logado.locator("input[name=versao]").evaluate("e => e.value = '999'")

    detalhe.alterar("encerrado")

    expect(detalhe.mensagem).to_contain_text("alterado por outra pessoa")
    assert _no_banco(alerta) == ("novo", 1, 1)


# ------------------------------------------------------------- E2E-ALE-05
def _injetar_opcao_novo_e_enviar(page, url, alerta):
    detalhe = DetalheAlerta(page, url).abrir(alerta)
    detalhe.alterar("em_investigacao")
    expect(detalhe.selo).to_have_text("Em investigação")
    detalhe.situacao.evaluate(
        "s => { const o = new Option('Novo', 'novo'); s.add(o); s.value = 'novo'; }"
    )
    detalhe.registrar.click()
    return detalhe


def test_opcao_injetada_no_dom_e_recusada_sem_gravar(logado, url, alerta):
    detalhe = _injetar_opcao_novo_e_enviar(logado, url, alerta)

    expect(detalhe.mensagem).to_have_class("erro")
    assert _no_banco(alerta) == ("em_investigacao", 2, 2)


@pytest.mark.xfail(
    raises=AssertionError,
    reason="E2E-ALE-05 / DSH-07: o erro do form chega em inglês ('Select a valid choice')",
)
def test_erro_da_opcao_injetada_esta_em_portugues(logado, url, alerta):
    detalhe = _injetar_opcao_novo_e_enviar(logado, url, alerta)

    expect(detalhe.mensagem).not_to_contain_text("Select a valid choice")


# ------------------------------------------------------------- E2E-ALE-06
def test_recarregar_depois_do_envio_nao_reenvia(logado, url, alerta):
    detalhe = DetalheAlerta(logado, url).abrir(alerta)
    detalhe.alterar("em_investigacao")
    expect(detalhe.selo).to_have_text("Em investigação")

    resposta = logado.reload()

    assert resposta.request.method == "GET"
    expect(detalhe.historico).to_have_count(2)
    assert _no_banco(alerta) == ("em_investigacao", 2, 2)


# ------------------------------------------------------------- E2E-ALE-09
HOSTIL = '<img src=x onerror=alert(1)>'


def test_html_em_nomes_e_observacao_aparece_literal_sem_executar(logado, url, carregar):
    carregar({((("2800308", f"Aracaju {HOSTIL}")), ("A90", f"Dengue {HOSTIL}")): SERIE_COM_PICO})
    alerta = Alerta.objects.get()
    painel = PainelAlertas(logado, url).abrir()
    expect(painel.cards.first).to_contain_text(HOSTIL)

    detalhe = DetalheAlerta(logado, url).abrir(alerta)
    detalhe.alterar("em_investigacao", HOSTIL)

    expect(logado.get_by_role("heading", level=1)).to_contain_text(HOSTIL)
    expect(detalhe.historico.first).to_contain_text(HOSTIL)
    expect(logado.locator("img")).to_have_count(0)  # o vigia falha o teste se houver dialog
