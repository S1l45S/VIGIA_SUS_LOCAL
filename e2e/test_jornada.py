"""Jornada ponta a ponta, do arquivo à tela (spec E2E, seção 3.6).

Prova que ingestão → detecção → alerta → interface funcionam juntas, como em
produção: comandos de verdade, login pela tela e reprocessamento com CSV corrigido.
Rodar: ``pytest -m "e2e and lento"``.
"""

import re
from io import StringIO

import pytest
from django.core.management import call_command

from e2e.conftest import ARACAJU, DENGUE, SENHA, SERIE_COM_PICO, escrever_csv
from e2e.paginas import Dashboard, Login, PainelAlertas, StatusCargas, expect

pytestmark = [pytest.mark.e2e, pytest.mark.lento]

COR_ANOMALIA = "rgba(192, 38, 38, 0.85)"
# A 9ª semana começa na segunda 2025-03-03; a SE começa no domingo 2025-03-02, e a
# SE 1 de 2025 começou em 2024-12-29: 63 dias depois → SE 10. Conferido à mão.
ROTULO_ESPERADO = "SE 10/2025"


def test_do_arquivo_a_tela_com_reprocessamento(page, url, staff, banco, tmp_path):
    call_command("popular_catalogos", stdout=StringIO())
    call_command("importar_dados", arquivo=str(escrever_csv(
        tmp_path / "dengue_v1.csv", {(ARACAJU, DENGUE): SERIE_COM_PICO})), stdout=StringIO())

    Login(page, url).abrir(proximo="/dashboard/").entrar("equipe", SENHA)
    expect(page).to_have_url(url("/dashboard/"))

    painel = Dashboard(page, url)
    expect(painel.titulo_serie).to_have_text("Dengue · Aracaju")
    painel.esperar_grafico()
    cores = painel.dados_do_grafico()["cores"]
    assert cores[-1] == COR_ANOMALIA and COR_ANOMALIA not in cores[:-1]

    page.get_by_role("link", name=re.compile("Ver os alertas desta série")).click()
    alertas = PainelAlertas(page, url)
    expect(alertas.cards).to_have_count(1)
    alertas.cards.first.get_by_role("link").click()
    expect(page.get_by_role("heading", level=1)).to_have_text(f"{ROTULO_ESPERADO} · Dengue · Aracaju")
    page.get_by_label("Nova situação").select_option("em_investigacao")
    page.get_by_role("button", name="Registrar situação").click()
    expect(page.locator(".sucesso")).to_be_visible()

    corrigido = [*SERIE_COM_PICO[:-1], 40]
    call_command("importar_dados", arquivo=str(escrever_csv(
        tmp_path / "dengue_v2.csv", {(ARACAJU, DENGUE): corrigido})), stdout=StringIO())

    alertas.abrir("?situacao=todos")
    expect(alertas.cards).to_have_count(2)
    antigo = alertas.cards.filter(has=page.locator(".selo.substituido"))
    novo = alertas.cards.filter(has_not=page.locator(".selo.substituido"))
    expect(antigo).to_contain_text("Em investigação")
    expect(antigo).to_contain_text("observado 30")
    expect(novo).to_contain_text("Novo")
    expect(novo).to_contain_text("observado 40")

    cargas = StatusCargas(page, url).abrir()
    expect(cargas.linhas).to_have_count(2)
    expect(cargas.linhas.nth(0)).to_contain_text("dengue_v2.csv")
    expect(cargas.linhas.nth(1)).to_contain_text("dengue_v1.csv")
    for i in range(2):
        expect(cargas.linhas.nth(i)).to_contain_text("Aceita")
