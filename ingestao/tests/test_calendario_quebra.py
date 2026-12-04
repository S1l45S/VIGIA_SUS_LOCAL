"""Casos de quebra do calendário epidemiológico.

Spec: docs/testes/spec-testes.md, seção 3.4 (CAL-01 a CAL-07).
"""

from datetime import date, timedelta
from itertools import pairwise

import pytest

from ingestao.services.calendario import (
    ano_semana_de_texto,
    inicio_se1,
    inicio_semana_epidemiologica,
    listar_semanas,
    semana_da_data,
    semana_iso_equivalente,
    semanas_no_ano,
)

SEMANAS_2000_2099 = listar_semanas((2000, 1), (2099, semanas_no_ano(2099)))


# --------------------------------------------------------- CAL-01 / CAL-02
@pytest.mark.propriedade
def test_semana_iso_equivalente_e_unica_e_consecutiva_em_100_anos():
    segundas = [date.fromisocalendar(*semana_iso_equivalente(a, s), 1) for a, s in SEMANAS_2000_2099]

    assert len(set(segundas)) == len(segundas)
    assert all((b - a).days == 7 for a, b in pairwise(segundas))


@pytest.mark.propriedade
def test_ida_e_volta_se_para_segunda_iso_e_de_volta_para_a_mesma_se():
    for ano, semana in SEMANAS_2000_2099:
        segunda = date.fromisocalendar(*semana_iso_equivalente(ano, semana), 1)

        assert semana_da_data(segunda - timedelta(days=1)) == (ano, semana)


# ------------------------------------------------------------------ CAL-03
# Oráculo calculado à mão pela regra oficial: a SE 1 começa no domingo da semana
# que contém 4 de janeiro (dia da semana de 4/jan de cada ano).
SE1_OFICIAL = {
    2019: date(2018, 12, 30),  # 4/jan/2019 sexta
    2020: date(2019, 12, 29),  # sábado
    2021: date(2021, 1, 3),    # segunda
    2022: date(2022, 1, 2),    # terça
    2023: date(2023, 1, 1),    # quarta
    2024: date(2023, 12, 31),  # quinta
    2025: date(2024, 12, 29),  # sábado
    2026: date(2026, 1, 4),    # domingo
}


@pytest.mark.parametrize(("ano", "domingo"), SE1_OFICIAL.items())
def test_inicio_da_se1_bate_com_a_tabela_oficial(ano, domingo):
    assert inicio_se1(ano) == domingo


def test_anos_com_53_semanas_entre_2000_e_2030():
    assert [a for a in range(2000, 2031) if semanas_no_ano(a) == 53] == [
        2003, 2008, 2014, 2020, 2025,
    ]


# ----------------------------------------------------- CAL-04 a CAL-07 (BUG)
@pytest.mark.xfail(
    raises=pytest.fail.Exception,
    reason="BUG-CAL-04: semana float (1.5) é aceita e devolve uma quarta-feira",
)
def test_semana_nao_inteira_e_recusada():
    with pytest.raises((TypeError, ValueError)):
        inicio_semana_epidemiologica(2025, 1.5)


@pytest.mark.xfail(
    raises=pytest.fail.Exception,
    reason="BUG-CAL-05: True é aceito como semana 1",
)
def test_semana_booleana_e_recusada():
    with pytest.raises((TypeError, ValueError)):
        inicio_semana_epidemiologica(2025, True)


@pytest.mark.xfail(
    raises=pytest.fail.Exception,
    reason="BUG-CAL-06: \\d aceita dígitos Unicode (largura total) em AAAASS",
)
def test_texto_aaaass_so_aceita_digitos_ascii():
    with pytest.raises(ValueError):
        ano_semana_de_texto("２０２５０１")


@pytest.mark.xfail(
    raises=OverflowError,
    reason="BUG-CAL-07: '000001' estoura OverflowError em vez de ValueError do formato",
)
def test_ano_zero_em_texto_da_erro_de_formato():
    with pytest.raises(ValueError):
        ano_semana_de_texto("000001")
