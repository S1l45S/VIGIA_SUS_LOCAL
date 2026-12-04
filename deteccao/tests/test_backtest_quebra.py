"""Casos de quebra do backtest. Spec: docs/testes/spec-testes.md, seção 3.2 (BKT-01 a BKT-10)."""

import csv
import shutil
from datetime import date
from pathlib import Path

import pytest
from django.core.management import CommandError, call_command

from deteccao.services.backtest import _semanas_de_surto, executar_backtest, relatorio_markdown
from ingestao.sintetica import gerador

RAIZ = Path(__file__).resolve().parents[2]
NOMES = {p.codigo: p.nome for p in gerador.PERFIS}


@pytest.fixture(scope="module")
def base():
    b = gerador.gerar_base()
    return b, executar_backtest(b.registros, b.surtos)


def _surto(semanas, surto_id="S1", municipio="2800308"):
    return {"surto_id": surto_id, "agravo_codigo": "A90", "municipio_codigo": municipio,
            "semanas_afetadas": semanas}


def _registros_iso(contagens):
    """contagens: {semana ISO de 2025: contagem}."""
    return [
        {"agravo_codigo": "A90", "municipio_codigo": "2800308", "ano": 2025,
         "semana_epidemiologica": s, "contagem": c}
        for s, c in sorted(contagens.items())
    ]


# ------------------------------------------------------------------ BKT-01
@pytest.mark.xfail(
    raises=AssertionError,
    reason="BUG-BKT-01: semanas_afetadas vazia ou com ';' final dá ValueError sem o surto_id",
)
@pytest.mark.parametrize("semanas", ["", "2025-W10;"])
def test_semanas_afetadas_malformadas_citam_o_surto(semanas):
    with pytest.raises(ValueError, match="S1"):
        _semanas_de_surto([_surto(semanas)])


# ------------------------------------------------------------------ BKT-02
@pytest.mark.xfail(
    raises=pytest.fail.Exception,
    reason="BUG-BKT-02: surto_id repetido sobrescreve o anterior e reduz o total de surtos",
)
def test_surto_id_repetido_e_recusado():
    with pytest.raises(ValueError):
        _semanas_de_surto([_surto("2025-W10"), _surto("2025-W12", municipio="2804805")])


# ------------------------------------------------------------------ BKT-03
@pytest.mark.xfail(
    raises=AssertionError,
    reason="BUG-BKT-03: 'detectado nas 2 primeiras' usa a ordem do texto, não a cronológica",
)
def test_deteccao_precoce_usa_ordem_cronologica_das_semanas():
    contagens = {s: 10 for s in range(1, 13)}
    contagens[10] = 50  # única anomalia: W10, a primeira semana do surto
    resultado = executar_backtest(
        _registros_iso(contagens), [_surto("2025-W12;2025-W11;2025-W10")]
    )

    assert resultado["deteccao_qualquer_semana"] == 1.0
    assert resultado["deteccao_nas_2_primeiras_semanas"] == 1.0


# ------------------------------------------------------------------ BKT-05
def test_base_e_surtos_vazios_nao_quebram():
    resultado = executar_backtest([], [])

    assert resultado["surtos"] == 0 and resultado["semanas_avaliadas"] == 0
    assert resultado["atende_obj02"] is False
    assert resultado["geral"]["alertas"] == 0


# --------------------------------------------------------- BKT-06 / BKT-10
def test_faixas_somam_o_geral(base):
    _, r = base
    for campo in ("alertas", "falsos_positivos", "semanas_normais"):
        assert sum(b[campo] for b in r["por_faixa"].values()) == r["geral"][campo]
        assert sum(b[campo] for b in r["por_agravo"].values()) == r["geral"][campo]


def test_invariantes_de_contagem_por_agravo_e_por_faixa(base):
    _, r = base
    blocos = [r["geral"], *r["por_agravo"].values(), *r["por_faixa"].values()]
    for b in blocos:
        assert 0 <= b["falsos_positivos"] <= b["alertas"]
        assert 0 <= b["semanas_normais"] <= r["semanas_avaliadas"]
        assert 0.0 <= b["fp_sobre_alertas"] <= 1.0
        assert 0.0 <= b["fp_sobre_semanas_normais"] <= 1.0
    assert len(r["surtos_nao_detectados"]) <= r["surtos"]


# ------------------------------------------------------------------ BKT-07
@pytest.mark.xfail(
    raises=AssertionError,
    reason="BUG-BKT-07: '|' no nome do agravo quebra a tabela Markdown do relatório",
)
def test_nome_com_barra_vertical_nao_quebra_a_tabela(base):
    b, r = base
    md = relatorio_markdown(r, b.meta, {**NOMES, "A90": "Dengue | clássica"})

    secao = md.split("## Por agravo")[1].split("##")[0]
    linhas = [linha for linha in secao.splitlines() if linha.startswith("|")]
    assert len({linha.count("|") - linha.count("\\|") for linha in linhas}) == 1


# ------------------------------------------------------------------ BKT-08
@pytest.mark.xfail(
    raises=AssertionError,
    reason="BUG-BKT-08: sem nome no catálogo, 'Surtos não detectados' imprime None",
)
def test_surto_nao_detectado_sem_nome_usa_o_codigo(base):
    b, r = base
    assert r["surtos_nao_detectados"], "a base de referência precisa ter surto não detectado"

    md = relatorio_markdown(r, b.meta, {})

    assert "None" not in md


# ------------------------------------------------------------------ BKT-09
@pytest.fixture
def pasta_s42(tmp_path):
    origem = RAIZ / "data" / "sinteticos" / "aracaju"
    for nome in ("base_sintetica_s42.csv", "surtos_injetados_s42.csv", "base_sintetica_s42.meta.json"):
        shutil.copy(origem / nome, tmp_path / nome)
    return tmp_path


def test_comando_gera_relatorio_na_pasta_informada(pasta_s42):
    call_command("backtest_sintetico", pasta=str(pasta_s42), semente=42)

    assert "Resultado geral" in (pasta_s42 / "relatorio_backtest_s42.md").read_text(encoding="utf-8")


@pytest.mark.xfail(raises=ValueError, reason="BUG-BKT-09: --janela 0 dá ValueError cru")
def test_comando_com_janela_zero_da_erro_de_comando(pasta_s42):
    with pytest.raises(CommandError):
        call_command("backtest_sintetico", pasta=str(pasta_s42), semente=42, janela=0)


@pytest.mark.xfail(raises=FileNotFoundError, reason="BUG-BKT-09: meta ausente dá FileNotFoundError cru")
def test_comando_sem_meta_da_erro_de_comando(pasta_s42):
    (pasta_s42 / "base_sintetica_s42.meta.json").unlink()

    with pytest.raises(CommandError):
        call_command("backtest_sintetico", pasta=str(pasta_s42), semente=42)
