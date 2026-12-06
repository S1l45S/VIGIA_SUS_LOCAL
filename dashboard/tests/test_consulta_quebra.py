"""Formatação e seleção do dashboard. Spec: seção 3.9 (DSH-02, DSH-03, DSH-07)."""

import pytest
from django.urls import reverse

from dashboard.services.consulta import formatar_decimal


# ------------------------------------------------------------------ DSH-03
@pytest.mark.parametrize(
    ("valor", "esperado"),
    [(None, "—"), (10, "10,0"), (2.29, "2,3"), (0.04, "0,0")],
)
def test_formatar_decimal_usa_virgula_e_uma_casa(valor, esperado):
    assert formatar_decimal(valor) == esperado


@pytest.mark.xfail(
    raises=AssertionError,
    reason="BUG-DSH-03: não finitos viram 'nan'/'inf' e -0.04 vira '-0,0'",
)
@pytest.mark.parametrize(
    ("valor", "esperado"),
    [(float("nan"), "—"), (float("inf"), "—"), (-0.04, "0,0")],
)
def test_formatar_decimal_trata_nao_finitos_e_zero_negativo(valor, esperado):
    assert formatar_decimal(valor) == esperado


# ------------------------------------------------------------------ DSH-02
@pytest.mark.django_db
@pytest.mark.xfail(
    raises=AssertionError,
    reason=(
        "BUG-DSH-02: só com ?municipio=X o agravo vem do município de maior volume, "
        "não do agravo de maior volume dentro de X"
    ),
)
def test_so_municipio_informado_escolhe_o_agravo_de_maior_volume_nele(cliente_logado, criar_serie):
    criar_serie([50] * 9)  # Aracaju × Dengue: maior volume geral
    criar_serie([5] * 9, municipio=("2804805", "Nossa Senhora do Socorro"),
                agravo=("B55", "Leishmaniose"))

    resposta = cliente_logado.get(reverse("dashboard:painel"), {"municipio": "2804805"})

    serie = resposta.context["serie"]
    assert (serie.municipio_codigo, serie.agravo_codigo) == ("2804805", "B55")
    assert not serie.vazia


# ------------------------------------------------------------------ DSH-07
@pytest.mark.django_db
@pytest.mark.xfail(
    raises=AssertionError,
    reason="BUG-DSH-07: LANGUAGE_CODE en-us deixa as mensagens de validação em inglês",
)
def test_mensagens_de_validacao_estao_em_portugues(cliente_logado, criar_serie):
    criar_serie([1] * 9)

    html = cliente_logado.get(
        reverse("dashboard:painel"), {"municipio": "9999999", "agravo": "A90"}
    ).content.decode()

    assert "Select a valid choice" not in html
