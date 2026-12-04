"""Fase 3 — gráfico e dados exibidos (spec E2E, seção 3.2).

E2E-DSH-01 a 05, 08, 09, 14 e 15. O gráfico é JavaScript: só o navegador o testa.
"""

import re
import statistics
from io import StringIO
from pathlib import Path
from time import perf_counter

import pytest
from django.core.management import call_command

from e2e.conftest import ARACAJU, DENGUE, SERIE_COM_PICO, SOCORRO, ZIKA
from e2e.paginas import JS_GRAFICO, Dashboard, PainelAlertas, StatusCargas, expect
from ingestao.services.carga import importar_csv

pytestmark = pytest.mark.e2e

COR_ANOMALIA = "rgba(192, 38, 38, 0.85)"
SINTETICOS = Path(__file__).resolve().parents[1] / "data" / "sinteticos"


@pytest.fixture
def duas_series(carregar):
    """Aracaju × Dengue tem o maior volume; Socorro × Zika é menor."""
    carregar({
        (ARACAJU, DENGUE): SERIE_COM_PICO + [9, 11, 35],
        (SOCORRO, ZIKA): [1, 2] * 4 + [9],
    })


# ------------------------------------------------------------- E2E-DSH-01
def test_abre_no_par_de_maior_volume_com_grafico_e_tabela_do_mesmo_tamanho(logado, url, duas_series):
    painel = Dashboard(logado, url).abrir()

    expect(painel.municipio).to_have_value(ARACAJU[0])
    expect(painel.agravo).to_have_value(DENGUE[0])
    painel.esperar_grafico()
    grafico = painel.dados_do_grafico()
    assert grafico["barras"] == 12
    expect(painel.linhas_da_tabela()).to_have_count(grafico["barras"])


# ------------------------------------------------------------- E2E-DSH-02
def test_barra_vermelha_se_e_somente_se_a_linha_esta_acima_do_limite(logado, url, duas_series):
    painel = Dashboard(logado, url).abrir()
    painel.esperar_grafico()

    vermelhas = [c == COR_ANOMALIA for c in painel.dados_do_grafico()["cores"]]
    linhas = painel.linhas_da_tabela()
    marcadas = [
        "Acima do limite" in linhas.nth(i).inner_text() for i in range(linhas.count())
    ]

    assert vermelhas == marcadas
    assert sum(vermelhas) == 2  # semanas 9 e 12


# --------------------------------------------------------- E2E-DSH-03 / 04
def _sem_grafico_mas_com_tabela(painel):
    expect(painel.falha).to_be_visible()
    expect(painel.falha).to_contain_text("Não foi possível carregar o gráfico")
    expect(painel.linhas_da_tabela()).to_have_count(12)


def test_chart_js_bloqueado_mostra_aviso_e_mantem_a_tabela(logado, url, duas_series, vigia):
    logado.route("**/chart.umd.js", lambda rota: rota.abort())

    painel = Dashboard(logado, url).abrir()

    _sem_grafico_mas_com_tabela(painel)
    assert vigia.erros == []  # nenhum erro de JS não tratado


def test_chart_js_que_quebra_no_construtor_mostra_aviso(logado, url, duas_series, vigia):
    logado.route("**/chart.umd.js", lambda rota: rota.fulfill(
        content_type="application/javascript",
        body="window.Chart = function () { throw new Error('quebrado de propósito'); };",
    ))

    painel = Dashboard(logado, url).abrir()

    _sem_grafico_mas_com_tabela(painel)
    assert vigia.erros == []


@pytest.mark.xfail(
    raises=AssertionError,
    reason=(
        "E2E-DSH-16: '.grafico canvas { display: block }' anula o atributo hidden; "
        "com o gráfico quebrado fica um quadro vazio de 500 px anunciado como imagem"
    ),
)
def test_canvas_some_quando_o_grafico_falha(logado, url, duas_series):
    logado.route("**/chart.umd.js", lambda rota: rota.abort())

    painel = Dashboard(logado, url).abrir()

    expect(painel.falha).to_be_visible()
    expect(painel.canvas).to_be_hidden()
    expect(logado.get_by_role("img")).to_have_count(0)


# ------------------------------------------------------------- E2E-DSH-05
def test_navegacao_completa_nao_sai_do_servidor_local(logado, url, duas_series, live_server):
    """O vigia (requisição externa) já falha qualquer teste; aqui a navegação é completa."""
    externas = []
    logado.on("request", lambda r: not r.url.startswith(live_server.url) and externas.append(r.url))

    Dashboard(logado, url).abrir().esperar_grafico()
    PainelAlertas(logado, url).abrir().cards.first.get_by_role("link").click()
    StatusCargas(logado, url).abrir()
    logado.goto(url("/dashboard/?municipio=2804805&agravo=A928"))
    Dashboard(logado, url).esperar_grafico()

    assert externas == []


# ------------------------------------------------------------- E2E-DSH-08
@pytest.mark.xfail(
    raises=AssertionError,
    reason="E2E-DSH-08 / DSH-01: município de maior volume inativo abre o painel com erro",
)
def test_maior_volume_inativo_abre_num_par_valido_sem_erro(logado, url, carregar):
    carregar(
        {(ARACAJU, DENGUE): SERIE_COM_PICO, (SOCORRO, ZIKA): [1] * 9},
        inativos=[ARACAJU[0]],
    )

    painel = Dashboard(logado, url).abrir()

    expect(logado.get_by_role("alert")).to_have_count(0)
    expect(painel.titulo_serie).to_have_text("Zika · Nossa Senhora do Socorro")


# ------------------------------------------------------------- E2E-DSH-09
def _enviar_codigo_inexistente(page, url):
    painel = Dashboard(page, url).abrir()
    painel.esperar_grafico()
    painel.municipio.evaluate("s => { s.options[s.selectedIndex].value = '9999999'; }")
    painel.aplicar()
    return painel


def test_codigo_adulterado_nao_mostra_grafico_de_outra_serie(logado, url, duas_series):
    painel = _enviar_codigo_inexistente(logado, url)

    expect(logado.get_by_role("alert")).to_be_visible()
    expect(painel.canvas).to_have_count(0)
    expect(painel.titulo_serie).to_have_count(0)


@pytest.mark.xfail(
    raises=AssertionError,
    reason="E2E-DSH-09 / DSH-07: a mensagem de validação aparece em inglês",
)
def test_codigo_adulterado_tem_mensagem_em_portugues(logado, url, duas_series):
    _enviar_codigo_inexistente(logado, url)

    expect(logado.get_by_role("alert")).not_to_contain_text("Select a valid choice")


# ------------------------------------------------------------- E2E-DSH-14
def test_link_da_serie_abre_os_alertas_so_dela_com_os_filtros(logado, url, duas_series):
    Dashboard(logado, url).abrir()

    logado.get_by_role("link", name=re.compile("Ver os alertas desta série")).click()

    expect(logado).to_have_url(url("/alertas/?municipio=2800308&agravo=A90&situacao=todos"))
    expect(logado.get_by_label("Município")).to_have_value(ARACAJU[0])
    expect(logado.get_by_label("Agravo")).to_have_value(DENGUE[0])
    expect(logado.get_by_label("Situação")).to_have_value("todos")
    cards = PainelAlertas(logado, url).cards
    expect(cards).to_have_count(2)
    for i in range(2):
        expect(cards.nth(i)).to_contain_text("Dengue · Aracaju")


# ------------------------------------------------------------- E2E-DSH-15
@pytest.mark.lento
def test_grafico_desenhado_em_menos_de_3_segundos_no_p95(logado, url, banco):
    call_command(
        "popular_catalogos",
        municipios=str(SINTETICOS / "catalogo_municipios.csv"),
        agravos=str(SINTETICOS / "catalogo_agravos.csv"),
        stdout=StringIO(),
    )
    assert importar_csv(SINTETICOS / "base_sintetica_s42.csv").status == "ACEITA"
    painel = Dashboard(logado, url)
    painel.abrir()  # aquece o servidor e o cache de estáticos

    tempos = []
    for _ in range(10):
        inicio = perf_counter()
        painel.abrir()
        logado.wait_for_function(JS_GRAFICO)
        tempos.append(perf_counter() - inicio)

    p95 = statistics.quantiles(tempos, n=20)[-1]
    assert p95 < 3, f"p95 = {p95:.2f} s; tempos = {[round(t, 2) for t in tempos]}"
