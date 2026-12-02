from datetime import date, timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from ingestao.models import CargaDeDados, RegistroSemanal

pytestmark = pytest.mark.django_db

URL = "ingestao:status_cargas"


def test_tela_exige_sessao(client, banco_limpo):
    resposta = client.get(reverse(URL))

    assert resposta.status_code == 302
    assert "login" in resposta["Location"]


def test_tela_e_somente_leitura(cliente_logado, banco_limpo):
    assert cliente_logado.post(reverse(URL)).status_code == 405


def test_tela_exibe_estado_vazio(cliente_logado, banco_limpo):
    resposta = cliente_logado.get(reverse(URL))

    assert resposta.status_code == 200
    assert "Nenhuma carga registrada" in resposta.content.decode()


def test_tela_exibe_historico_e_mantem_ultima_carga_aceita(
    cliente_logado, banco_limpo
):
    aceita = CargaDeDados.objects.create(
        origem="/dados/dengue_aracaju.csv",
        status="ACEITA",
        registros_lidos=120,
        registros_validos=118,
        registros_rejeitados=2,
        periodo_inicio=date(2025, 1, 5),
        periodo_fim=date(2025, 3, 30),
    )
    rejeitada = CargaDeDados.objects.create(
        origem="/dados/arquivo_invalido.csv",
        status="REJEITADA",
        registros_lidos=0,
        motivo_rejeicao="Cabeçalho inválido.",
    )
    RegistroSemanal.objects.create(
        agravo_codigo="A90",
        municipio_codigo="2800308",
        semana_inicio=date(2025, 3, 23),
        semana_ord=100,
        ano=2025,
        semana_epidemiologica=12,
        quantidade=8,
        carga_id=str(aceita.pk),
    )

    resposta = cliente_logado.get(reverse(URL))
    html = resposta.content.decode()

    assert resposta.status_code == 200
    assert resposta.context["ultima_carga"]["id"] == str(rejeitada.pk)
    assert resposta.context["ultima_carga_valida"]["id"] == str(aceita.pk)
    assert "dengue_aracaju.csv" in html
    assert "arquivo_invalido.csv" in html
    assert "Cabeçalho inválido." in html
    assert "Última carga válida publicada" in html
    assert "Não rastreadas nesta versão" in html
    assert resposta.context["total_cargas"] == 2


def test_defasagem_considera_fim_da_semana_epidemiologica(
    cliente_logado, banco_limpo
):
    semana_inicio = timezone.localdate() - timedelta(days=20)
    RegistroSemanal.objects.create(
        agravo_codigo="A90",
        municipio_codigo="2800308",
        semana_inicio=semana_inicio,
        semana_ord=100,
        ano=2025,
        semana_epidemiologica=12,
        quantidade=8,
        carga_id="carga-teste",
    )

    resposta = cliente_logado.get(reverse(URL))

    assert resposta.context["fim_ultima_semana"] == semana_inicio + timedelta(days=6)
    assert resposta.context["defasagem_dias"] == 14
