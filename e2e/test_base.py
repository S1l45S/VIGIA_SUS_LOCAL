"""Sentinelas da base E2E: se falharem, nenhum outro teste E2E é confiável."""

import pytest

from e2e.conftest import ARACAJU, DENGUE, SERIE_COM_PICO
from e2e.paginas import Dashboard, expect

pytestmark = pytest.mark.e2e


def test_estaticos_sao_servidos_e_o_grafico_desenha(logado, url, carregar):
    carregar({(ARACAJU, DENGUE): SERIE_COM_PICO})

    painel = Dashboard(logado, url).abrir()

    painel.esperar_grafico()
    expect(painel.canvas).to_be_visible()


def test_dois_testes_seguidos_nao_se_enxergam_1(logado, url, carregar):
    carregar({(ARACAJU, DENGUE): SERIE_COM_PICO})
    expect(Dashboard(logado, url).abrir().titulo_serie).to_contain_text("Dengue")


def test_dois_testes_seguidos_nao_se_enxergam_2(logado, url, banco):
    logado.goto(url("/dashboard/"))
    expect(logado.get_by_text("Nenhum município ou agravo cadastrado")).to_be_visible()
