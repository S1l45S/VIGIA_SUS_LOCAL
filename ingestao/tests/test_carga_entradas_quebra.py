"""Entradas hostis na importação de CSV.

Spec: docs/testes/spec-testes.md, seção 3.3 (ING-04 a ING-06, ING-08, ING-10 a ING-12,
ING-22, ING-24 e ING-25).
"""

import threading
import unicodedata

import pytest
from django.db import connections

from deteccao.models import ResultadoDeteccao
from dominio.models import Agravo, Municipio
from ingestao.models import CargaDeDados, RegistroSemanal
from ingestao.services.carga import importar_csv
from ingestao.services.validacao import validar_registro

pytestmark = [pytest.mark.django_db, pytest.mark.integracao]

CABECALHO = "agravo_codigo,agravo_nome,municipio_codigo,municipio_nome,ano,semana_epidemiologica,contagem"


@pytest.fixture
def catalogo(banco_limpo):
    Municipio.objects.create(codigo_ibge="2800308", nome="Aracaju", uf="SE")
    Agravo.objects.create(codigo="A90", nome="Dengue")


def _arquivo(tmp_path, corpo, *, encoding="utf-8", nome="carga.csv"):
    caminho = tmp_path / nome
    caminho.write_bytes((CABECALHO + "\n" + corpo).encode(encoding))
    return caminho


def _linha(semana=1, contagem=10, *, agravo="A90", agravo_nome="Dengue",
           municipio="2800308", municipio_nome="Aracaju"):
    return f"{agravo},{agravo_nome},{municipio},{municipio_nome},2025,{semana},{contagem}\n"


def _contas_fecham(carga):
    return carga.registros_lidos == carga.registros_validos + carga.registros_rejeitados


# ------------------------------------------------------------------ ING-04
def test_contagem_com_espacos_em_volta_e_aceita():
    linha = dict(zip(CABECALHO.split(","), _linha(contagem=" 12 ").strip().split(","), strict=True))

    assert validar_registro(linha)["quantidade"] == 12


@pytest.mark.xfail(
    raises=pytest.fail.Exception,
    reason="BUG-ING-04: int() aceita dígitos não ASCII, sinal e separador '_' na contagem",
)
@pytest.mark.parametrize("contagem", ["١٠", "+7", "1_000"])
def test_contagem_so_aceita_digitos_ascii(contagem):
    linha = dict(zip(CABECALHO.split(","), _linha(contagem=contagem).strip().split(","), strict=True))

    with pytest.raises(ValueError):
        validar_registro(linha)


# ------------------------------------------------------------------ ING-05
@pytest.mark.parametrize("sujeira", [" ", "\t", " "])
def test_codigos_com_espaco_tab_ou_nbsp_nao_dividem_a_serie(catalogo, tmp_path, sujeira):
    corpo = _linha(1) + _linha(2, agravo=f"A90{sujeira}", municipio=f"{sujeira}2800308")

    carga = importar_csv(_arquivo(tmp_path, corpo))

    assert carga.status == "ACEITA"
    assert set(RegistroSemanal.objects.values_list("agravo_codigo", "municipio_codigo")) == {
        ("A90", "2800308")
    }


# ------------------------------------------------------------------ ING-06
@pytest.mark.xfail(
    raises=pytest.fail.Exception,
    reason=(
        "BUG-ING-06: contagem acima de int64 passa na validação e só estoura no Mongo "
        "(OverflowError cru na importação)"
    ),
)
def test_contagem_acima_do_int64_e_rejeitada_na_validacao():
    linha = dict(zip(CABECALHO.split(","), _linha(contagem=10**20).strip().split(","), strict=True))

    with pytest.raises(ValueError):
        validar_registro(linha)


# ------------------------------------------------------------------ ING-08
def test_byte_nul_no_nome_rejeita_a_linha_com_motivo_legivel(catalogo, tmp_path):
    carga = importar_csv(_arquivo(tmp_path, _linha(1) + _linha(2, agravo_nome="De\x00ngue")))

    assert (carga.status, carga.registros_validos, carga.registros_rejeitados) == ("ACEITA", 1, 1)
    assert RegistroSemanal.objects.count() == 1


# ------------------------------------------------------------------ ING-10
def test_arquivo_latin1_e_rejeitado_inteiro(banco_limpo, tmp_path):
    Municipio.objects.create(codigo_ibge="2800100", nome="Amparo de São Francisco", uf="SE")
    Agravo.objects.create(codigo="A90", nome="Dengue")
    corpo = _linha(1, municipio="2800100", municipio_nome="Amparo de São Francisco")

    carga = importar_csv(_arquivo(tmp_path, corpo, encoding="latin-1"))

    assert carga.status == "REJEITADA"
    assert "utf-8" in carga.motivo_rejeicao.lower()
    assert _contas_fecham(carga)
    assert RegistroSemanal.objects.count() == 0


# ------------------------------------------------------------------ ING-11
def test_separador_ponto_e_virgula_e_rejeitado_com_motivo_claro(catalogo, tmp_path):
    caminho = tmp_path / "carga.csv"
    caminho.write_text(CABECALHO.replace(",", ";") + "\n" + _linha().replace(",", ";"), encoding="utf-8")

    carga = importar_csv(caminho)

    assert carga.status == "REJEITADA"
    assert "Colunas obrigatórias ausentes" in carga.motivo_rejeicao


# ------------------------------------------------------------------ ING-12
@pytest.mark.xfail(
    raises=AssertionError,
    reason="BUG-ING-12: nome em NFD é 'divergente' do mesmo nome em NFC",
)
def test_nome_em_outra_normalizacao_unicode_e_o_mesmo_nome(banco_limpo, tmp_path):
    nome = "São Cristóvão"
    Municipio.objects.create(codigo_ibge="2806701", nome=unicodedata.normalize("NFC", nome), uf="SE")
    Agravo.objects.create(codigo="A90", nome="Dengue")
    corpo = _linha(1, municipio="2806701", municipio_nome=unicodedata.normalize("NFD", nome))

    carga = importar_csv(_arquivo(tmp_path, corpo))

    assert carga.status == "ACEITA", carga.motivo_rejeicao


# ------------------------------------------------------------------ ING-22
def _importar_na_corrida(barreira, caminho, desfechos):
    try:
        barreira.wait()
        desfechos.append(importar_csv(caminho).status)
    except Exception as erro:  # noqa: BLE001  # o caminho de erro também conta
        desfechos.append(f"erro: {type(erro).__name__}")
    finally:
        connections.close_all()


def test_duas_importacoes_concorrentes_nunca_deixam_meia_carga(catalogo, tmp_path):
    quantidades = [10] * 8 + [30]
    corpo = "".join(_linha(s, q) for s, q in enumerate(quantidades, start=1))
    caminhos = [_arquivo(tmp_path, corpo, nome=f"c{i}.csv") for i in range(2)]
    barreira, desfechos = threading.Barrier(2), []

    threads = [
        threading.Thread(target=_importar_na_corrida, args=(barreira, c, desfechos)) for c in caminhos
    ]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=60)

    assert len(desfechos) == 2
    assert "ACEITA" in desfechos, desfechos
    assert RegistroSemanal.objects.count() == len(quantidades)
    assert ResultadoDeteccao.objects.count() == 1
    statuses = sorted(CargaDeDados.objects.values_list("status", flat=True))
    assert statuses in (["ACEITA", "ACEITA"], ["ACEITA", "REJEITADA"]), statuses


# ------------------------------------------------------------------ ING-24
def test_caminho_que_e_diretorio_e_rejeitado(banco_limpo, tmp_path):
    carga = importar_csv(tmp_path)

    assert carga.status == "REJEITADA"
    assert _contas_fecham(carga)


# ------------------------------------------------------------------ ING-25
@pytest.mark.parametrize(
    "corpo",
    [_linha(1) + _linha(2, contagem=-1), _linha(1, contagem=-1)],
    ids=["aceita_com_rejeicao", "nenhum_valido"],
)
def test_contas_da_carga_fecham(catalogo, tmp_path, corpo):
    carga = importar_csv(_arquivo(tmp_path, corpo))

    assert _contas_fecham(carga)


@pytest.mark.xfail(
    raises=AssertionError,
    reason="BUG-ING-25: carga rejeitada por exceção grava validos=0 e a conta não fecha",
)
def test_contas_fecham_quando_a_carga_cai_por_excecao(catalogo, tmp_path, monkeypatch):
    def explode(*args, **kwargs):
        raise RuntimeError("falha simulada")

    monkeypatch.setattr("ingestao.services.carga.processar_series", explode)

    with pytest.raises(RuntimeError):
        importar_csv(_arquivo(tmp_path, _linha(1) + _linha(2)))

    assert _contas_fecham(CargaDeDados.objects.get())
