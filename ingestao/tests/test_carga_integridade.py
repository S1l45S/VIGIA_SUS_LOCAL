"""Integridade da carga: tudo ou nada, e nenhuma entrada derruba a importação sem registro.

Spec: docs/testes/spec-testes.md, seção 3.3 (ING-03, ING-07, ING-09, ING-15, ING-17 a ING-19).
"""

import csv

import pytest

from alertas.models import Alerta
from deteccao.models import ResultadoDeteccao
from dominio.models import Agravo, Municipio
from ingestao.models import CargaDeDados, RegistroSemanal
from ingestao.services.carga import importar_csv

pytestmark = [pytest.mark.django_db, pytest.mark.integracao]

COLUNAS = [
    "agravo_codigo", "agravo_nome", "municipio_codigo", "municipio_nome",
    "ano", "semana_epidemiologica", "contagem",
]
SERIE_COM_ANOMALIA = [10] * 8 + [30]


@pytest.fixture
def catalogo(banco_limpo):
    Municipio.objects.create(codigo_ibge="2800308", nome="Aracaju", uf="SE")
    Agravo.objects.create(codigo="A90", nome="Dengue")


def _linha(semana, contagem):
    return ["A90", "Dengue", "2800308", "Aracaju", 2025, semana, contagem]


def _csv(tmp_path, linhas, *, colunas=COLUNAS, nome="carga.csv"):
    caminho = tmp_path / nome
    with caminho.open("w", encoding="utf-8", newline="") as arquivo:
        escritor = csv.writer(arquivo)
        escritor.writerow(colunas)
        escritor.writerows(linhas)
    return caminho


def _serie(tmp_path, quantidades, nome="carga.csv"):
    return _csv(
        tmp_path,
        [_linha(semana, q) for semana, q in enumerate(quantidades, start=1)],
        nome=nome,
    )


def _explode(*args, **kwargs):
    raise RuntimeError("falha simulada")


def _nada_novo_foi_gravado():
    assert RegistroSemanal.objects.count() == 0
    assert ResultadoDeteccao.objects.count() == 0
    assert Alerta.objects.count() == 0


def _unica_carga_rejeitada_com(motivo):
    carga = CargaDeDados.objects.get()
    assert carga.status == "REJEITADA"
    assert motivo in carga.motivo_rejeicao
    return carga


# --------------------------------------------------------------- tudo ou nada
@pytest.mark.parametrize(
    "alvo",
    [
        "ingestao.services.carga.processar_series",  # ING-17
        "ingestao.services.carga.sincronizar_alertas",  # ING-18
    ],
)
def test_falha_depois_da_gravacao_reverte_a_carga_inteira(catalogo, tmp_path, monkeypatch, alvo):
    monkeypatch.setattr(alvo, _explode)

    with pytest.raises(RuntimeError, match="falha simulada"):
        importar_csv(_serie(tmp_path, SERIE_COM_ANOMALIA))

    _nada_novo_foi_gravado()
    _unica_carga_rejeitada_com("falha simulada")


def test_falha_no_meio_da_gravacao_nao_deixa_registros_anteriores(catalogo, tmp_path, monkeypatch):
    """ING-19: a 10ª gravação falha; as 9 anteriores não podem sobreviver."""
    original = RegistroSemanal.objects.update_or_create
    chamadas = []

    def falha_na_decima(*args, **kwargs):
        chamadas.append(1)
        if len(chamadas) == 10:
            raise RuntimeError("falha simulada na 10ª linha")
        return original(*args, **kwargs)

    monkeypatch.setattr(RegistroSemanal.objects, "update_or_create", falha_na_decima)

    with pytest.raises(RuntimeError, match="10ª linha"):
        importar_csv(_serie(tmp_path, [5] * 12))

    assert len(chamadas) == 10
    _nada_novo_foi_gravado()
    _unica_carga_rejeitada_com("10ª linha")


def test_reimportacao_que_falha_preserva_a_carga_anterior(catalogo, tmp_path, monkeypatch):
    """Uma correção que falha não pode alterar dados, resultados nem alertas já aceitos."""
    primeira = importar_csv(_serie(tmp_path, SERIE_COM_ANOMALIA, nome="v1.csv"))
    assert primeira.status == "ACEITA"
    antes = {
        "registros": sorted(RegistroSemanal.objects.values_list("semana_inicio", "quantidade", "carga_id")),
        "resultados": sorted(ResultadoDeteccao.objects.values_list("semana_inicio", "limite_superior", "anomalia")),
        "alertas": sorted(Alerta.objects.values_list("semana_inicio", "observado", "substituido")),
    }

    monkeypatch.setattr("ingestao.services.carga.sincronizar_alertas", _explode)
    with pytest.raises(RuntimeError):
        importar_csv(_serie(tmp_path, [10] * 8 + [99], nome="v2.csv"))

    depois = {
        "registros": sorted(RegistroSemanal.objects.values_list("semana_inicio", "quantidade", "carga_id")),
        "resultados": sorted(ResultadoDeteccao.objects.values_list("semana_inicio", "limite_superior", "anomalia")),
        "alertas": sorted(Alerta.objects.values_list("semana_inicio", "observado", "substituido")),
    }
    assert depois == antes
    assert list(CargaDeDados.objects.order_by("criada_em").values_list("status", flat=True)) == [
        "ACEITA", "REJEITADA",
    ]


# ------------------------------------------- entradas que não podem derrubar a carga
@pytest.mark.xfail(
    raises=AttributeError,
    reason="BUG-ING-07: agravo_nome None (linha curta) quebra carga.py sem gravar CargaDeDados",
)
def test_linha_curta_com_colunas_reordenadas_e_rejeitada_com_motivo(catalogo, tmp_path):
    colunas = [c for c in COLUNAS if c != "agravo_nome"] + ["agravo_nome"]
    linhas = [
        ["A90", "2800308", "Aracaju", 2025, semana, 10, "Dengue"] for semana in range(1, 10)
    ] + [["A90", "2800308", "Aracaju", 2025, 10, 10]]  # sem agravo_nome
    carga = importar_csv(_csv(tmp_path, linhas, colunas=colunas))

    assert carga.status == "ACEITA"
    assert (carga.registros_validos, carga.registros_rejeitados) == (9, 1)


@pytest.mark.xfail(
    raises=csv.Error,
    reason="BUG-ING-09: csv.Error (campo acima de field_size_limit) não é capturado",
)
def test_campo_gigante_rejeita_a_carga_com_motivo(catalogo, tmp_path):
    gigante = "x" * (csv.field_size_limit() + 1)
    linhas = [_linha(1, 10), ["A90", gigante, "2800308", "Aracaju", 2025, 2, 10]]

    carga = importar_csv(_csv(tmp_path, linhas))

    assert carga.status == "REJEITADA" and carga.motivo_rejeicao


@pytest.mark.xfail(
    raises=AssertionError,
    reason="BUG-ING-03: chave duplicada no arquivo é aceita e a última linha vence (contrato §4.3)",
)
def test_chave_duplicada_no_mesmo_arquivo_nao_e_aceita_em_silencio(catalogo, tmp_path):
    linhas = [_linha(semana, 10) for semana in range(1, 10)] + [_linha(9, 50)]

    carga = importar_csv(_csv(tmp_path, linhas))

    assert carga.status == "REJEITADA" or carga.registros_rejeitados >= 2


@pytest.mark.xfail(
    raises=AssertionError,
    reason=(
        "BUG-ING-15: rejeições por linha se perdem; só a contagem é gravada (contrato §6.7). "
        "Ajustar o oráculo quando existir o lugar definitivo (ex.: rejeicoes_ingestao)."
    ),
)
def test_rejeicao_por_linha_fica_registrada_com_numero_e_motivo(catalogo, tmp_path):
    linhas = [_linha(1, 10), _linha(2, -1), _linha(3, 10)]  # linha 3 do arquivo: contagem negativa

    carga = importar_csv(_csv(tmp_path, linhas))

    assert carga.registros_rejeitados == 1
    assert "3" in carga.motivo_rejeicao and "negativa" in carga.motivo_rejeicao.lower()
