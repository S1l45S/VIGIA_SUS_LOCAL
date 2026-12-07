"""Formatação e seleção do dashboard. Spec: seção 3.9 (DSH-02 a DSH-10)."""

import json
import math
from datetime import date, timedelta

import pytest
from django.utils import timezone
from django.urls import reverse

from dashboard.services import consulta
from dashboard.services.consulta import formatar_decimal
from deteccao.models import ResultadoDeteccao
from ingestao.models import CargaDeDados
from ingestao.services.status_cargas import montar_status_cargas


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


# ================================================================ fase 4
SEGUNDA = date(2025, 1, 6)


# ------------------------------------------------------------------ DSH-04
@pytest.mark.xfail(
    raises=AssertionError,
    reason=(
        "BUG-DSH-04: a tabela arredonda meio para o par (0,25 → '0,2') e o gráfico "
        "(toLocaleString) arredonda para cima ('0,3')"
    ),
)
@pytest.mark.parametrize(("valor", "como_o_grafico_mostra"), [(0.25, "0,3"), (2.25, "2,3")])
def test_tabela_e_grafico_mostram_o_mesmo_numero(valor, como_o_grafico_mostra):
    assert formatar_decimal(valor) == como_o_grafico_mostra


# ------------------------------------------------------------------ DSH-05
@pytest.mark.django_db
def test_so_inicio_depois_do_ultimo_dado_avisa_que_nao_ha_dados(cliente_logado, criar_serie):
    criar_serie([5] * 9)

    resposta = cliente_logado.get(
        reverse("dashboard:painel"), {"municipio": "2800308", "agravo": "A90", "inicio": "2030-01-01"}
    )

    assert resposta.status_code == 200
    assert resposta.context["serie"].vazia
    assert "sem notificações no período" in resposta.content.decode()


# ------------------------------------------------------------------ DSH-06
@pytest.mark.django_db
@pytest.mark.parametrize(
    ("inicio", "fim"),
    [("0001-01-01", "9999-12-31"), ("9999-12-31", ""), ("0001-01-01", "0001-01-07"),
     ("06/01/2025", "10/03/2025"), ("2025-02-30", "")],
)
def test_datas_extremas_ou_em_outro_formato_nunca_dao_500(cliente_logado, criar_serie, inicio, fim):
    criar_serie([5] * 9)

    resposta = cliente_logado.get(
        reverse("dashboard:painel"),
        {"municipio": "2800308", "agravo": "A90", "inicio": inicio, "fim": fim},
    )

    assert resposta.status_code == 200


@pytest.mark.django_db
@pytest.mark.xfail(
    raises=OverflowError,
    reason=(
        "BUG-DSH-11: só fim=0001-01-01 dá 500; o início padrão (fim − 51 semanas) "
        "estoura o calendário"
    ),
)
def test_so_fim_no_comeco_do_calendario_nao_da_500(cliente_logado, criar_serie):
    criar_serie([5] * 9)

    resposta = cliente_logado.get(
        reverse("dashboard:painel"), {"municipio": "2800308", "agravo": "A90", "fim": "0001-01-01"}
    )

    assert resposta.status_code == 200


# ------------------------------------------------------------------ DSH-08
@pytest.mark.django_db
def test_dados_do_grafico_sao_json_estrito_com_listas_alinhadas(cliente_logado, criar_serie):
    criar_serie([5, 7, 6, 8, 5, 7, 6, 8, 30, 6])  # 8 semanas sem referência + 2 avaliadas

    resposta = cliente_logado.get(reverse("dashboard:painel"), {"municipio": "2800308", "agravo": "A90"})
    html = resposta.content.decode()
    bruto = html.split('id="dados-grafico" type="application/json">')[1].split("</script>")[0]

    def recusa(constante):
        raise ValueError(f"constante não JSON: {constante}")

    dados = json.loads(bruto, parse_constant=recusa)
    tamanhos = {len(v) for v in dados.values()}
    assert tamanhos == {10}
    assert dados["media_movel"][:8] == [None] * 8
    assert all(v is None or math.isfinite(v) for v in dados["media_movel"] + dados["limite_superior"])
    assert dados["anomalia"][8] is True


# ------------------------------------------------------------------ DSH-09
@pytest.mark.django_db
@pytest.mark.xfail(
    raises=AssertionError,
    reason="BUG-DSH-09: ultima_carga_aceita não desempata por -pk como a T04",
)
def test_ultima_carga_aceita_usa_o_mesmo_desempate_da_t04(banco_limpo):
    for i in range(3):
        CargaDeDados.objects.create(origem=f"c{i}.csv", status="ACEITA")
    CargaDeDados.objects.update(criada_em=timezone.now())

    assert str(consulta.ultima_carga_aceita().pk) == montar_status_cargas()["ultima_carga_valida"]["id"]


# ------------------------------------------------------------------ DSH-10
@pytest.mark.django_db
def test_semana_sem_resultado_fica_sem_banda_e_resultado_orfao_nao_aparece(criar_serie):
    criar_serie([5] * 10)
    ResultadoDeteccao.objects.filter(semana_inicio=SEGUNDA + timedelta(weeks=9)).delete()
    orfa = SEGUNDA + timedelta(weeks=20)
    ResultadoDeteccao.objects.create(
        agravo_codigo="A90", municipio_codigo="2800308", semana_inicio=orfa,
        quantidade_observada=99, media_movel=5, desvio_padrao=0, limite_superior=5,
        anomalia=True, janela_semanas=8,
    )

    serie = consulta.montar_serie("2800308", "A90", SEGUNDA, orfa)

    assert [p.semana_inicio for p in serie.pontos] == [SEGUNDA + timedelta(weeks=i) for i in range(10)]
    assert serie.pontos[8].limite_superior is not None
    assert serie.pontos[9].limite_superior is None and not serie.pontos[9].anomalia
    assert serie.semanas_em_anomalia == 0
