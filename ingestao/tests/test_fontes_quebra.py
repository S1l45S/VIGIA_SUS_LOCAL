"""Conservação das contagens e casos de quebra da fonte SINAN e da agregação.

Spec: docs/testes/spec-testes.md, seção 3.5 (FON-01 a FON-03 e FON-05 a FON-14).
"""

import json
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd
import pytest
from hypothesis import given
from hypothesis import strategies as st

from ingestao.fontes.base import ErroContratoFonte, Notificacoes, verificar_notificacoes
from ingestao.fontes.sinan import FonteSinan, normalizar_sinan
from ingestao.services.agregacao import agregar_semanal
from ingestao.services.preparacao import preparar_csv
from ingestao.services.saida import caminho_metadados, sha256_arquivo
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


# ================================================================ fase 4
RAIZ = Path(__file__).resolve().parents[2]
AGORA = datetime(2026, 1, 1, tzinfo=UTC)


class FonteQueConta(FonteEmMemoria):
    def __init__(self, linhas):
        super().__init__(linhas)
        self.chamadas = 0

    def obter(self, **kwargs):
        self.chamadas += 1
        return super().obter(**kwargs)


def _preparar(fonte, saida, **extra):
    argumentos = {
        "agravo_codigo": "A90", "agravo_nome": "Dengue",
        "municipios": {"2800308": "Aracaju"}, "anos": [2025],
        "inicio": (2025, 9), "fim": (2025, 12), "saida": saida, "agora": AGORA,
    }
    return preparar_csv(fonte, **{**argumentos, **extra})


# ------------------------------------------------------------------ FON-05
def test_linha_nula_de_outro_agravo_conta_como_campo_nulo():
    """A ordem dos filtros é: nulo, agravo, formato da semana, semana, município."""
    df = pd.DataFrame({"ID_MUNICIP": [None], "ID_AGRAVO": ["B55"], "SEM_NOT": ["202510"]})

    _, _, descartes = normalizar_sinan(df, agravo_codigo="A90")

    assert descartes["campo_nulo"] == 1
    assert descartes["agravo_diferente"] == 0


# ------------------------------------------------------------------ FON-07
@pytest.mark.propriedade
@given(st.lists(
    st.tuples(st.sampled_from(["2800308", "2804805", "2800100"]),
              st.sampled_from([2024, 2025]), st.integers(min_value=1, max_value=52)),
    max_size=80,
))
def test_agregar_semanal_conserva_as_notificacoes(linhas):
    tabela = pd.DataFrame(linhas, columns=["municipio_codigo", "ano", "semana"]).astype(
        {"municipio_codigo": str, "ano": "int64", "semana": "int64"}
    )

    resultado = agregar_semanal(
        tabela, agravo_codigo="A90", agravo_nome="Dengue",
        municipios={"2800308": "Aracaju", "2800100": "Amparo"}, inicio=(2025, 5), fim=(2025, 30),
    )

    assert len(linhas) == resultado.notificacoes_contadas + sum(resultado.descartes.values())


# ------------------------------------------------------------------ FON-08
@pytest.mark.xfail(
    raises=pytest.fail.Exception,
    reason="BUG-FON-08: municipios={} grava um CSV só com cabeçalho em vez de falhar",
)
def test_recorte_vazio_falha_antes_de_escrever(tmp_path):
    saida = tmp_path / "saida.csv"

    with pytest.raises(ValueError):
        _preparar(FonteEmMemoria([("2800308", 2025, 10)]), saida, municipios={})

    assert not saida.exists()


# ------------------------------------------------------------------ FON-09
@pytest.mark.xfail(
    raises=pytest.fail.Exception,
    reason="BUG-FON-09: cortar_ultimas negativo estende o período além da fonte com zeros",
)
def test_cortar_ultimas_negativo_e_recusado(tmp_path):
    with pytest.raises(ValueError):
        _preparar(FonteEmMemoria([("2800308", 2025, 12)]), tmp_path / "s.csv",
                  fim=None, cortar_ultimas=-2)


# ------------------------------------------------------------------ FON-10
@pytest.mark.xfail(
    raises=AssertionError,
    reason="BUG-FON-10: fim anterior a inicio só é detectado depois de consultar a fonte",
)
def test_periodo_invertido_falha_antes_de_consultar_a_fonte(tmp_path):
    fonte = FonteQueConta([("2800308", 2025, 10)])

    with pytest.raises(ValueError):
        _preparar(fonte, tmp_path / "s.csv", inicio=(2025, 12), fim=(2025, 9))

    assert fonte.chamadas == 0


# ------------------------------------------------------------------ FON-11
@pytest.mark.xfail(
    raises=AssertionError,
    reason="BUG-FON-11: falha ao gravar o meta deixa CSV novo ao lado do meta antigo",
)
def test_falha_ao_gravar_metadados_nao_deixa_meta_de_outro_csv(tmp_path, monkeypatch):
    saida = tmp_path / "s.csv"
    _preparar(FonteEmMemoria([("2800308", 2025, 10)]), saida)

    def explode(*args, **kwargs):
        raise OSError("disco cheio")

    monkeypatch.setattr("ingestao.services.preparacao.escrever_metadados", explode)
    with pytest.raises(OSError):
        _preparar(FonteEmMemoria([("2800308", 2025, 10)] * 5), saida)

    meta = caminho_metadados(saida)
    assert not meta.exists() or json.loads(meta.read_text())["csv_sha256"] == sha256_arquivo(saida)


# ------------------------------------------------------------------ FON-12
def _pares_csv_meta():
    for meta in sorted((RAIZ / "data" / "datasus").glob("*.meta.json")):
        yield meta, {meta.name.removesuffix(".meta.json"): json.loads(meta.read_text())["csv_sha256"]}
    for meta in sorted((RAIZ / "data" / "sinteticos").rglob("*.meta.json")):
        yield meta, json.loads(meta.read_text())["sha256"]


PARES = list(_pares_csv_meta())


def test_encontra_os_metadados_versionados():
    assert len(PARES) >= 8


@pytest.mark.parametrize(("meta", "hashes"), PARES, ids=[str(m.relative_to(RAIZ)) for m, _ in PARES])
def test_hash_do_meta_bate_com_o_csv_versionado(meta, hashes):
    for nome, esperado in hashes.items():
        assert sha256_arquivo(meta.parent / nome) == esperado, nome


# ------------------------------------------------------------------ FON-13
@pytest.mark.xfail(
    raises=pytest.fail.Exception,
    reason="BUG-FON-13: agora sem fuso grava extraido_em sem offset",
)
def test_agora_sem_fuso_e_recusado(tmp_path):
    with pytest.raises(ValueError):
        _preparar(FonteEmMemoria([("2800308", 2025, 10)]), tmp_path / "s.csv",
                  agora=datetime(2026, 1, 1))


# ------------------------------------------------------------------ FON-14
def test_municipio_misturando_texto_e_inteiro_viola_o_contrato():
    tabela = pd.DataFrame(
        {"municipio_codigo": pd.Series(["2800308", 2800308], dtype=object),
         "ano": [2025, 2025], "semana": [10, 11]}
    )

    with pytest.raises(ErroContratoFonte):
        verificar_notificacoes(Notificacoes(fonte="f", tipo_semana="t", tabela=tabela, linhas_lidas=2))
