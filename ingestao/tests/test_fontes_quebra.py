"""Conservação das contagens e casos de quebra da fonte SINAN e da agregação.

Spec: docs/testes/spec-testes.md, seção 3.5 (FON-01 a FON-03, FON-06).
"""

from datetime import UTC, datetime

import pandas as pd
import pytest
from hypothesis import given
from hypothesis import strategies as st

from ingestao.fontes.sinan import FonteSinan, normalizar_sinan
from ingestao.services.agregacao import agregar_semanal
from ingestao.services.preparacao import preparar_csv
from ingestao.tests.fontes_falsas import FonteEmMemoria

# Valores válidos e inválidos misturados, inclusive os tipos que o SINAN entrega.
MUNICIPIOS = ["280030", "2800308", "2800309", "x", "", None, 280030, 280030.0]
AGRAVOS = ["A90", "A900", "a90", "B55", "", None]
SEMANAS = ["202510", "202553", "202452", "202500", "2025", "abcdef", None, 202510, 202510.0]

linhas_sinan = st.lists(
    st.tuples(st.sampled_from(MUNICIPIOS), st.sampled_from(AGRAVOS), st.sampled_from(SEMANAS)),
    max_size=60,
)


# ------------------------------------------------------------------ FON-01
@pytest.mark.propriedade
@given(linhas_sinan)
def test_normalizar_sinan_conserva_linhas_lidas(linhas):
    df = pd.DataFrame(linhas, columns=["ID_MUNICIP", "ID_AGRAVO", "SEM_NOT"], dtype=object)

    tabela, lidas, descartes = normalizar_sinan(df, agravo_codigo="A90")

    assert lidas == len(linhas)
    assert lidas == len(tabela) + sum(descartes.values())


# ------------------------------------------------------------------ FON-02
def test_preparacao_conserva_de_ponta_a_ponta(tmp_path):
    """Contrato §12: lidas − descartes da fonte − descartes da agregação == contadas."""
    fonte = FonteEmMemoria([
        ("2800308", 2025, 10),
        ("2800308", 2025, 10),
        ("2800308", 2025, 11),
        ("2804805", 2025, 10),  # fora do recorte
        ("2800308", 2024, 30),  # fora do período
    ])

    resultado, meta, _ = preparar_csv(
        fonte,
        agravo_codigo="A90", agravo_nome="Dengue",
        municipios={"2800308": "Aracaju"}, anos=[2024, 2025],
        inicio=(2025, 9), fim=(2025, 12), saida=tmp_path / "saida.csv",
        agora=datetime(2026, 1, 1, tzinfo=UTC),
    )

    descartados = sum(meta["descartes"]["fonte"].values()) + sum(
        meta["descartes"]["agregacao"].values()
    )
    assert meta["linhas_lidas"] - descartados == meta["notificacoes_contadas"] == 3
    assert resultado.tabela["contagem"].sum() == 3


# ------------------------------------------------------------ FON-03 (BUG)
@pytest.mark.xfail(
    raises=AssertionError,
    reason="BUG-FON-03: ano repetido em `anos` baixa e conta tudo em dobro",
)
def test_ano_repetido_nao_conta_em_dobro():
    df = pd.DataFrame({"ID_MUNICIP": ["280030"] * 3, "ID_AGRAVO": ["A90"] * 3,
                       "SEM_NOT": ["202510"] * 3})
    fonte = FonteSinan("DENG", baixar=lambda doenca, ano: (df.copy(), []))

    try:
        notificacoes = fonte.obter(agravo_codigo="A90", anos=[2025, 2025])
    except ValueError:
        return  # recusar anos repetidos também é aceitável

    assert len(notificacoes.tabela) == 3
    assert notificacoes.linhas_lidas == 3


# ------------------------------------------------------------ FON-06 (BUG)
@pytest.mark.xfail(
    raises=pytest.fail.Exception,
    reason=(
        "BUG-FON-06: município como inteiro zera a série e o descarte sai como "
        "'municipio_fora_do_recorte', embora o município esteja no recorte"
    ),
)
def test_municipio_com_tipo_errado_na_agregacao_e_recusado():
    tabela = pd.DataFrame({"municipio_codigo": [2800308], "ano": [2025], "semana": [10]})

    with pytest.raises((TypeError, ValueError)):
        agregar_semanal(
            tabela, agravo_codigo="A90", agravo_nome="Dengue",
            municipios={"2800308": "Aracaju"}, inicio=(2025, 10), fim=(2025, 10),
        )
