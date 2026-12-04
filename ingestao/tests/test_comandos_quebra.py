"""Contrato dos comandos de ingestão e da tela T04.

Spec: docs/testes/spec-testes.md, seções 3.6 (CMD-06) e 3.7 (T04-01).
"""

from io import StringIO

import pytest
from django.core.management import CommandError, call_command
from django.urls import reverse

from ingestao.models import CargaDeDados
from ingestao.services.status_cargas import _resumo_carga

pytestmark = pytest.mark.django_db


# ------------------------------------------------------------------ CMD-06
@pytest.mark.xfail(
    raises=pytest.fail.Exception,
    reason="BUG-CMD-06: carga REJEITADA termina com código de saída 0 (contrato §6.9)",
)
def test_importacao_rejeitada_termina_com_erro(banco_limpo, tmp_path):
    arquivo = tmp_path / "sem_colunas.csv"
    arquivo.write_text("coluna_errada\n1\n", encoding="utf-8")

    with pytest.raises(CommandError):
        call_command("importar_dados", arquivo=str(arquivo), stdout=StringIO())

    assert CargaDeDados.objects.get().status == "REJEITADA"


def test_importacao_de_arquivo_inexistente_termina_com_erro(banco_limpo, tmp_path):
    with pytest.raises(CommandError, match="não encontrado"):
        call_command("importar_dados", arquivo=str(tmp_path / "nao_existe.csv"))

    assert CargaDeDados.objects.count() == 0


# ------------------------------------------------------------------ T04-01
@pytest.mark.parametrize(
    "origem",
    ["/srv/dados/fulano/dengue.csv", "dengue.csv"],
)
def test_origem_posix_mostra_so_o_nome_do_arquivo(origem):
    assert _resumo_carga(CargaDeDados(origem=origem, status="ACEITA"))["origem"] == "dengue.csv"


@pytest.mark.xfail(
    raises=AssertionError,
    reason="BUG-T04-01: caminho Windows aparece inteiro na T04 (vaza pasta e usuário)",
)
def test_origem_em_caminho_windows_nao_vaza_o_caminho(cliente_logado, banco_limpo):
    CargaDeDados.objects.create(
        origem="C:\\Users\\fulano\\dados\\dengue.csv", status="REJEITADA",
        motivo_rejeicao="teste",
    )

    html = cliente_logado.get(reverse("ingestao:status_cargas")).content.decode()

    assert "dengue.csv" in html
    assert "fulano" not in html
