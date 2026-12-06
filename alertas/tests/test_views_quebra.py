"""Contrato do painel e do detalhe do alerta com o usuário.

Spec: docs/testes/spec-testes.md, seção 3.8 (ALE-01 a ALE-09, ALE-14 a ALE-16).
"""

import re
import threading
from datetime import date, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest
from bson import ObjectId
from django.contrib import admin
from django.db import connections
from django.test import Client
from django.urls import reverse

from alertas.dominio import (
    AlertaSubstituido,
    ConflitoDeVersao,
    ErroDeAlerta,
    Situacao,
    TransicaoInvalida,
    validar_transicao,
)
from alertas.integracao import montar_anomalia
from alertas.models import Alerta
from alertas.services import alterar_situacao, emitir_alerta
from dashboard.services.consulta import rotulo_semana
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


# ================================================================ fase 4
def _estado(alerta):
    alerta.refresh_from_db()
    return alerta.situacao, alerta.versao, len(alerta.historico)


INTACTO = ("novo", 1, 1)


# ------------------------------------------------------------------ ALE-01
PERMITIDAS = {("novo", "em_investigacao"), ("novo", "encerrado"), ("em_investigacao", "encerrado")}
VALORES = [s.value for s in Situacao] + ["", None, "NOVO", " novo"]


@pytest.mark.parametrize("substituido", [False, True])
@pytest.mark.parametrize("destino", VALORES)
@pytest.mark.parametrize("origem", VALORES)
def test_tabela_completa_da_maquina_de_estados(origem, destino, substituido):
    if substituido:
        with pytest.raises(AlertaSubstituido):
            validar_transicao(origem, destino, substituido=True)
    elif (origem, destino) in PERMITIDAS:
        assert validar_transicao(origem, destino) is Situacao(destino)
    else:
        with pytest.raises(TransicaoInvalida):
            validar_transicao(origem, destino)


# ------------------------------------------------------------------ ALE-03
def test_alerta_substituido_entre_a_leitura_e_a_gravacao_nao_grava(
    banco_limpo, anomalia, gestor, monkeypatch
):
    alerta, _ = emitir_alerta(anomalia())

    def valida_e_substitui(*args, **kwargs):
        destino = validar_transicao(*args, **kwargs)
        Alerta.objects.filter(pk=alerta.pk).update(substituido=True)  # reprocessamento no meio
        return destino

    monkeypatch.setattr("alertas.services.validar_transicao", valida_e_substitui)

    with pytest.raises(ConflitoDeVersao):
        alterar_situacao(alerta_id=alerta.pk, nova_situacao="encerrado", versao_lida=1, usuario=gestor)

    assert _estado(alerta) == INTACTO


# ------------------------------------------------------- ALE-05 / ALE-06
def _postar(cliente, alerta, **dados):
    return cliente.post(
        reverse("alertas:alterar_situacao", args=[alerta.pk]),
        {"nova_situacao": "em_investigacao", "versao": 1, **dados},
    )


def test_observacao_com_501_caracteres_e_recusada(cliente_logado, banco_limpo, anomalia):
    alerta, _ = emitir_alerta(anomalia())

    assert _postar(cliente_logado, alerta, observacao="x" * 501).status_code == 302
    assert _estado(alerta) == INTACTO

    _postar(cliente_logado, alerta, observacao="x" * 500)
    assert _estado(alerta) == ("em_investigacao", 2, 2)
    assert alerta.historico[-1].observacao == "x" * 500


def test_observacao_so_com_espacos_vira_vazia(cliente_logado, banco_limpo, anomalia):
    alerta, _ = emitir_alerta(anomalia())

    _postar(cliente_logado, alerta, observacao="   \t  ")

    assert _estado(alerta) == ("em_investigacao", 2, 2)
    assert alerta.historico[-1].observacao == ""


def test_observacao_com_html_e_escapada_no_detalhe(cliente_logado, banco_limpo, anomalia):
    alerta, _ = emitir_alerta(anomalia())
    _postar(cliente_logado, alerta, observacao="<script>alert(1)</script>")

    html = cliente_logado.get(reverse("alertas:detalhe", args=[alerta.pk])).content.decode()

    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html


@pytest.mark.parametrize("versao", ["0", "-1", "abc", None])
def test_versao_invalida_nao_grava(cliente_logado, banco_limpo, anomalia, versao):
    alerta, _ = emitir_alerta(anomalia())
    dados = {"nova_situacao": "encerrado"}
    if versao is not None:
        dados["versao"] = versao

    resposta = cliente_logado.post(reverse("alertas:alterar_situacao", args=[alerta.pk]), dados)

    assert resposta.status_code == 302
    assert _estado(alerta) == INTACTO


# ------------------------------------------------------------------ ALE-07
@pytest.mark.parametrize(
    "pk", ["zzz", str(ObjectId()), "%00", "0" * 24, "a" * 300], ids=["texto", "inexistente", "nul", "zeros", "longo"]
)
@pytest.mark.parametrize("sufixo,metodo", [("", "get"), ("situacao/", "post")])
def test_pk_malformado_da_404_e_nunca_500(cliente_logado, banco_limpo, pk, sufixo, metodo):
    resposta = getattr(cliente_logado, metodo)(f"/alertas/{pk}/{sufixo}", {"nova_situacao": "encerrado", "versao": 1})

    assert resposta.status_code == 404


# ------------------------------------------------------------------ ALE-09
@pytest.mark.parametrize("pagina", ["abc", "0", "-1", "99999", ""])
def test_pagina_invalida_mostra_uma_pagina_valida(cliente_logado, banco_limpo, anomalia, pagina):
    for i in range(25):
        emitir_alerta(anomalia(semana_inicio=date(2020, 1, 6) + timedelta(weeks=i)))

    resposta = cliente_logado.get(reverse("alertas:painel"), {"pagina": pagina})

    assert resposta.status_code == 200
    assert resposta.context["pagina"].number in (1, 2)
    assert len(resposta.context["pagina"].object_list) > 0


# ------------------------------------------------------------------ ALE-14
FONTES = [
    p for p in Path(__file__).resolve().parents[2].glob("*/**/*.py")
    if not {"tests", ".venv", "migrations", "mongo_migrations"} & set(p.parts)
]


def test_admin_nao_permite_excluir_alerta(rf, gestor):
    modelo_admin = admin.site._registry.get(Alerta)
    if modelo_admin is None:
        return  # sem admin, não há exclusão pelo admin

    requisicao = rf.get("/")
    requisicao.user = gestor
    assert not modelo_admin.has_delete_permission(requisicao)
    assert "delete_selected" not in modelo_admin.get_actions(requisicao)


def test_nenhum_codigo_de_producao_apaga_alertas_em_massa():
    padrao = re.compile(r"Alerta\.objects\b[^\n]*\.delete\(")
    achados = [str(p) for p in FONTES if padrao.search(p.read_text(encoding="utf-8"))]

    assert len(FONTES) > 20
    assert not achados


# ------------------------------------------------------------------ ALE-15
def test_montar_anomalia_e_o_dashboard_concordam_na_semana_de_2000_a_2099():
    segunda = date(2000, 1, 3)
    divergentes = []
    while segunda.year < 2100:
        a = montar_anomalia(
            SimpleNamespace(semana_inicio=segunda, agravo_codigo="A90", municipio_codigo="2800308",
                            quantidade_observada=1, media_movel=0, desvio_padrao=0,
                            limite_superior=0, janela_semanas=8, pk="x"),
            {}, {},
        )
        if f"SE {a.semana_epi:02d}/{a.ano_epi}" != rotulo_semana(segunda):
            divergentes.append(segunda)
        segunda += timedelta(weeks=1)

    assert divergentes == []


# ------------------------------------------------------------------ ALE-16
def test_usuario_desativado_com_sessao_viva_perde_o_acesso(client, banco_limpo, anomalia, gestor):
    alerta, _ = emitir_alerta(anomalia())
    client.force_login(gestor)
    gestor.is_active = False
    gestor.save()

    painel = client.get(reverse("alertas:painel"))
    post = _postar(client, alerta)

    assert painel.status_code == 302 and "login" in painel["Location"]
    assert post.status_code == 302 and "login" in post["Location"]
    assert _estado(alerta) == INTACTO
