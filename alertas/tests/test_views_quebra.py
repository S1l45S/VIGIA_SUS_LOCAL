"""Contrato do painel e do detalhe do alerta com o usuário.

Spec: docs/testes/spec-testes.md, seção 3.8 (ALE-02, ALE-04, ALE-08).
"""

import threading

import pytest
from django.db import connections
from django.test import Client
from django.urls import reverse

from alertas.dominio import ErroDeAlerta
from alertas.models import Alerta
from alertas.services import alterar_situacao, emitir_alerta
from dominio.models import Agravo, Municipio

pytestmark = pytest.mark.django_db


# ------------------------------------------------------------------ ALE-02
def _alterar_na_corrida(barreira, desfechos, alerta_id, usuario, destino):
    try:
        barreira.wait()
        alterar_situacao(alerta_id=alerta_id, nova_situacao=destino, versao_lida=1, usuario=usuario)
        desfechos.append("ok")
    except ErroDeAlerta:
        desfechos.append("recusado")
    finally:
        connections.close_all()


@pytest.mark.integracao
def test_dois_gestores_com_a_mesma_versao_so_um_grava(banco_limpo, anomalia, gestor, outro_gestor):
    """Corrida real: duas threads soltas juntas pela mesma barreira, repetida 10 vezes.

    A perdedora é recusada com ``ConflitoDeVersao`` ou, se leu depois da gravação da
    vencedora, com ``TransicaoInvalida`` (o serviço confere a transição antes da versão,
    SEQ-07). Em ambos os casos, só uma alteração é gravada. Ver ALE-18 na spec.
    """
    semana = anomalia().semana_inicio
    for rodada in range(10):
        alerta, _ = emitir_alerta(anomalia(semana_inicio=semana.replace(year=2000 + rodada)))
        barreira, desfechos = threading.Barrier(2), []
        threads = [
            threading.Thread(
                target=_alterar_na_corrida,
                args=(barreira, desfechos, alerta.pk, usuario, destino),
            )
            for usuario, destino in ((gestor, "em_investigacao"), (outro_gestor, "encerrado"))
        ]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=30)

        assert sorted(desfechos) == ["ok", "recusado"], f"rodada {rodada}: {desfechos}"
        alerta.refresh_from_db()
        assert alerta.versao == 2
        assert len(alerta.historico) == 2  # emissão + uma única alteração


# ------------------------------------------------------------------ ALE-04
def test_post_sem_token_csrf_e_recusado_e_nada_muda(banco_limpo, anomalia, gestor):
    alerta, _ = emitir_alerta(anomalia())
    cliente = Client(enforce_csrf_checks=True)
    cliente.force_login(gestor)

    resposta = cliente.post(
        reverse("alertas:alterar_situacao", args=[alerta.pk]),
        {"nova_situacao": "encerrado", "versao": 1},
    )

    assert resposta.status_code == 403
    alerta.refresh_from_db()
    assert (alerta.situacao, alerta.versao, len(alerta.historico)) == ("novo", 1, 1)


# ------------------------------------------------------------------ ALE-08
@pytest.mark.xfail(
    raises=AssertionError,
    reason=(
        "BUG-ALE-08: um filtro inválido invalida o form inteiro e o painel lista todos os "
        "alertas abertos, ignorando também o filtro válido"
    ),
)
def test_filtro_invalido_nao_mostra_alertas_que_contradizem_os_filtros_pedidos(
    cliente_logado, banco_limpo, anomalia
):
    Municipio.objects.create(codigo_ibge="2800308", nome="Aracaju", uf="SE")
    Agravo.objects.create(codigo="A90", nome="Dengue")
    Agravo.objects.create(codigo="B01", nome="Varicela")
    emitir_alerta(anomalia())
    emitir_alerta(anomalia(agravo_codigo="B01", agravo_nome="Varicela"))

    resposta = cliente_logado.get(
        reverse("alertas:painel"), {"municipio": "9999999", "agravo": "A90"}
    )

    assert resposta.status_code == 200
    assert resposta.context["form"].errors  # o erro do município aparece
    assert {a.agravo_codigo for a in resposta.context["pagina"]} <= {"A90"}
    assert Alerta.objects.count() == 2
