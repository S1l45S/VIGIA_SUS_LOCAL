"""Casos de quebra do detector (μ + 2σ, 8 semanas).

Spec: docs/testes/spec-testes.md, seção 3.1 (DET-01 a DET-19 e DET-21).
Oráculo independente: ``statistics.fmean`` e ``statistics.pstdev``.
"""

import math
from datetime import date, datetime, timedelta
from statistics import fmean, pstdev

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st

from deteccao.services.estatistica import calcular_referencias, processar_series

SEGUNDA = date(2025, 1, 6)
janelas = st.lists(st.integers(min_value=0, max_value=100_000), min_size=8, max_size=8)


def _registro(indice, quantidade, *, semana=None):
    return {
        "agravo_codigo": "A90",
        "municipio_codigo": "2800308",
        "semana_inicio": semana or SEGUNDA + timedelta(weeks=indice),
        "quantidade": quantidade,
    }


def _serie(historico, atual):
    return [_registro(i, q) for i, q in enumerate(historico)] + [_registro(len(historico), atual)]


# ------------------------------------------------------------ DET-01 / DET-02
@pytest.mark.propriedade
@given(janelas)
def test_referencias_batem_com_a_biblioteca_padrao(valores):
    refs = calcular_referencias(valores)

    assert refs["media_movel"] == pytest.approx(fmean(valores), rel=1e-12)
    assert refs["desvio_padrao"] == pytest.approx(pstdev(valores), rel=1e-9, abs=1e-9)
    assert refs["limite_superior"] == pytest.approx(
        fmean(valores) + 2 * pstdev(valores), rel=1e-9, abs=1e-9
    )


@pytest.mark.propriedade
@given(janelas, st.integers(min_value=0, max_value=1_000))
def test_somar_constante_desloca_media_e_limite_e_mantem_o_desvio(valores, c):
    base = calcular_referencias(valores)
    deslocada = calcular_referencias([v + c for v in valores])

    assert deslocada["media_movel"] == pytest.approx(base["media_movel"] + c)
    assert deslocada["desvio_padrao"] == pytest.approx(base["desvio_padrao"], abs=1e-9)
    assert deslocada["limite_superior"] == pytest.approx(base["limite_superior"] + c, abs=1e-9)


@pytest.mark.propriedade
@given(janelas, st.integers(min_value=1, max_value=50))
def test_multiplicar_por_k_escala_media_desvio_e_limite(valores, k):
    base = calcular_referencias(valores)
    escalada = calcular_referencias([v * k for v in valores])

    for campo in ("media_movel", "desvio_padrao", "limite_superior"):
        assert escalada[campo] == pytest.approx(base[campo] * k, rel=1e-9, abs=1e-9)


@pytest.mark.propriedade
@given(janelas)
def test_limite_nunca_fica_abaixo_da_media(valores):
    refs = calcular_referencias(valores)

    assert refs["limite_superior"] >= refs["media_movel"]


# ------------------------------------------------------------------ DET-03
@pytest.mark.parametrize(
    ("atual", "anomalia"),
    [(13, False), (14, False), (15, True)],  # histórico [8, 12]*4: μ = 10, σ = 2, L = 14
)
def test_fronteira_e_estrita_observado_igual_ao_limite_nao_e_anomalia(atual, anomalia):
    (resultado,) = processar_series(_serie([8, 12] * 4, atual), persistir=False)

    assert resultado["limite_superior"] == 14
    assert resultado["anomalia"] is anomalia


# ------------------------------------------------------------------ DET-08
def test_aceita_gerador_como_entrada():
    refs = calcular_referencias(v for v in [1, 2, 3, 4, 5, 6, 7, 8])

    assert refs["media_movel"] == 4.5


# ------------------------------------------------------- DET-05 a DET-07 (BUG)
@pytest.mark.xfail(
    raises=ValueError,
    reason="BUG-DET-05: inteiros do NumPy (saída do pandas) são recusados como 'não finitos'",
)
def test_aceita_inteiros_do_numpy_com_o_mesmo_resultado():
    valores = [3, 5, 4, 6, 5, 4, 7, 6]

    assert calcular_referencias([np.int64(v) for v in valores]) == calcular_referencias(valores)


@pytest.mark.xfail(
    raises=pytest.fail.Exception,
    reason="BUG-DET-06: contagem negativa no histórico é aceita (limite negativo)",
)
def test_rejeita_contagem_negativa_no_historico():
    with pytest.raises(ValueError):
        calcular_referencias([-5] * 8)


@pytest.mark.xfail(
    raises=AssertionError,
    reason="BUG-DET-07: valores finitos enormes estouram para inf na média e no limite",
)
def test_valores_enormes_nao_produzem_referencias_infinitas():
    try:
        refs = calcular_referencias([1e308] * 8)
    except ValueError:
        return  # recusar também é aceitável

    assert all(math.isfinite(v) for v in refs.values())


# -------------------------------------------------- DET-09 a DET-11 (BUG)
@pytest.mark.xfail(
    raises=TypeError,
    reason="BUG-DET-09: a semana atual não é validada; None/texto dá TypeError sem contexto",
)
@pytest.mark.parametrize("atual", [None, "30"])
def test_quantidade_atual_invalida_da_erro_com_a_serie_na_mensagem(atual):
    with pytest.raises(ValueError, match="2800308"):
        processar_series(_serie([10] * 8, atual), persistir=False)


@pytest.mark.xfail(
    raises=pytest.fail.Exception,
    reason="BUG-DET-10: quantidade atual negativa é classificada como 'normal'",
)
def test_quantidade_atual_negativa_e_recusada():
    with pytest.raises(ValueError):
        processar_series(_serie([10] * 8, -3), persistir=False)


@pytest.mark.xfail(
    raises=TypeError,
    reason="BUG-DET-11: date e datetime misturados quebram a ordenação com TypeError",
)
def test_serie_com_date_e_datetime_misturados_e_tratada():
    registros = [_registro(i, 10) for i in range(8)]
    registros.append(_registro(8, 30, semana=datetime(2025, 3, 3)))

    try:
        resultados = processar_series(registros, persistir=False)
    except ValueError:
        return  # recusar com mensagem clara também é aceitável

    assert [r["anomalia"] for r in resultados] == [True]


# ================================================================ fase 4
def _registros(semanas, *, agravo="A90", municipio="2800308", quantidade=10):
    return [
        {
            "agravo_codigo": agravo,
            "municipio_codigo": municipio,
            "semana_inicio": SEGUNDA + timedelta(weeks=s),
            "quantidade": quantidade,
        }
        for s in semanas
    ]


# ------------------------------------------------------------------ DET-12
def test_detector_nao_normaliza_o_codigo_quem_garante_e_a_ingestao():
    """'A90 ' é outra série para o detector. A ingestão remove os espaços antes
    (ING-05, em ingestao/tests/test_carga_entradas_quebra.py)."""
    registros = _registros(range(5)) + _registros(range(5, 9), agravo="A90 ")

    assert processar_series(registros, persistir=False) == []  # nenhuma série com 9 semanas


# ------------------------------------------------------------------ DET-13
@pytest.mark.propriedade
@given(st.permutations(list(range(12))))
def test_ordem_de_entrada_nao_muda_o_resultado(ordem):
    quantidades = [3, 5, 4, 6, 5, 4, 7, 6, 20, 5, 4, 30]
    registros = [_registro(i, quantidades[i]) for i in range(12)]

    assert processar_series([registros[i] for i in ordem], persistir=False) == processar_series(
        registros, persistir=False
    )


# ------------------------------------------------------------------ DET-14
def test_lacuna_no_meio_avalia_exatamente_as_semanas_com_oito_anteriores_contiguas():
    # semanas 0..8, buraco na 9, semanas 10..19
    registros = _registros(list(range(9)) + list(range(10, 20)))

    resultados = processar_series(registros, persistir=False)

    avaliadas = [(r["semana_inicio"] - SEGUNDA).days // 7 for r in resultados]
    assert avaliadas == [8, 18, 19]


# ------------------------------------------------------------------ DET-15
def test_intervalo_de_seis_dias_e_lacuna():
    registros = _registros(range(8))
    registros.append({**registros[-1], "semana_inicio": registros[-1]["semana_inicio"] + timedelta(days=6)})

    assert processar_series(registros, persistir=False) == []


# ------------------------------------------------------------------ DET-16
@pytest.mark.parametrize("janela", [True, 0, -1, 8.0, "8", None])
def test_janela_invalida_e_recusada_nas_duas_funcoes(janela):
    with pytest.raises(ValueError, match="inteiro positivo"):
        calcular_referencias([1] * 8, janela=janela)
    with pytest.raises(ValueError, match="inteiro positivo"):
        processar_series(_registros(range(9)), janela=janela, persistir=False)


# ------------------------------------------------------------------ DET-17
def test_janela_maior_que_a_serie_nao_gera_resultado():
    assert processar_series(_registros(range(9)), janela=20, persistir=False) == []


# ------------------------------------------------------------------ DET-18
def test_saida_ordenada_por_agravo_municipio_e_data():
    registros = []
    for agravo in ("B55", "A90", "A50"):
        for municipio in ("2804805", "2800308"):
            registros += _registros(range(10), agravo=agravo, municipio=municipio)
    registros.reverse()

    chaves = [
        (r["agravo_codigo"], r["municipio_codigo"], r["semana_inicio"])
        for r in processar_series(registros, persistir=False)
    ]

    assert chaves == sorted(chaves)
    assert len(chaves) == 3 * 2 * 2


# ------------------------------------------------------------------ DET-19
@pytest.mark.django_db
@pytest.mark.integracao
@pytest.mark.xfail(
    raises=AssertionError,
    reason=(
        "BUG-DET-19: com persistir=True fora de transação, as séries processadas antes "
        "do erro ficam gravadas"
    ),
)
def test_erro_numa_serie_nao_deixa_resultados_parciais_de_outra():
    from deteccao.models import ResultadoDeteccao

    valida = _registros(range(9), agravo="A50")  # processada primeiro (ordem alfabética)
    duplicada = _registros(range(9), agravo="A90") + _registros([3], agravo="A90")

    with pytest.raises(ValueError, match="duplicadas"):
        processar_series(valida + duplicada)

    assert ResultadoDeteccao.objects.count() == 0


# ------------------------------------------------------------------ DET-21
@pytest.mark.django_db
@pytest.mark.integracao
def test_reprocessar_atualiza_sem_duplicar_e_renova_calculado_em():
    from deteccao.models import ResultadoDeteccao

    registros = _registros(range(12))
    processar_series(registros)
    primeira = dict(ResultadoDeteccao.objects.values_list("semana_inicio", "calculado_em"))

    processar_series(registros)
    segunda = dict(ResultadoDeteccao.objects.values_list("semana_inicio", "calculado_em"))

    assert ResultadoDeteccao.objects.count() == 4 == len(primeira) == len(segunda)
    assert all(segunda[s] >= primeira[s] for s in primeira)
