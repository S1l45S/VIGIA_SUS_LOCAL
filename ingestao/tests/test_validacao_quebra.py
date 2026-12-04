"""Casos de quebra da validação do CSV.

Spec: docs/testes/spec-testes.md, seção 3.3 (ING-01).
"""

from io import StringIO

import pytest

from ingestao.services.validacao import ErroEsquemaCSV, validar_estrutura

CABECALHO = (
    "agravo_codigo,agravo_nome,municipio_codigo,municipio_nome,"
    "ano,semana_epidemiologica,contagem"
)


@pytest.mark.parametrize("coluna", ["cpf", "cns", "cartao_sus", "data_nascimento"])
def test_coluna_pessoal_exata_e_rejeitada(coluna):
    with pytest.raises(ErroEsquemaCSV, match="proibidas"):
        validar_estrutura(StringIO(f"{CABECALHO},{coluna}\n"))


@pytest.mark.xfail(
    raises=pytest.fail.Exception,
    reason="BUG-ING-01: coluna proibida só é reconhecida em minúsculas e sem espaços (LGPD)",
)
@pytest.mark.parametrize("coluna", ["CPF", " cpf", "cpf ", "Nome_Paciente", "CNS"])
def test_coluna_pessoal_e_rejeitada_independente_de_caixa_e_espacos(coluna):
    with pytest.raises(ErroEsquemaCSV, match="proibidas"):
        validar_estrutura(StringIO(f"{CABECALHO},{coluna}\n"))
