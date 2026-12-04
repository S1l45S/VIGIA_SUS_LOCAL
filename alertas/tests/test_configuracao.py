"""ALE-10, ALE-11 e ALE-17: a leitura de ALERTAS_SEMANAS_RECENTES nas settings."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]


def _carregar_settings(valor):
    env = {**os.environ, "ALERTAS_SEMANAS_RECENTES": valor, "DJANGO_SETTINGS_MODULE": "config.settings"}
    return subprocess.run(
        [sys.executable, "-c", "from django.conf import settings; settings.ALERTAS_SEMANAS_RECENTES"],
        cwd=RAIZ, env=env, capture_output=True, text=True, check=False,
    )


@pytest.mark.parametrize(("valor", "esperado"), [("0", None), ("4", 4)])
def test_valores_validos_carregam(valor, esperado):
    env = {**os.environ, "ALERTAS_SEMANAS_RECENTES": valor, "DJANGO_SETTINGS_MODULE": "config.settings"}
    saida = subprocess.run(
        [sys.executable, "-c", "from django.conf import settings; print(settings.ALERTAS_SEMANAS_RECENTES)"],
        cwd=RAIZ, env=env, capture_output=True, text=True, check=True,
    )
    assert saida.stdout.strip() == str(esperado)


@pytest.mark.xfail(
    raises=AssertionError,
    reason=(
        "BUG-ALE-10: ALERTAS_SEMANAS_RECENTES negativo é aceito; `desde` cai no futuro "
        "e nenhum alerta é emitido"
    ),
)
def test_valor_negativo_e_recusado_ao_carregar_as_settings():
    assert _carregar_settings("-3").returncode != 0


@pytest.mark.xfail(
    raises=AssertionError,
    reason=(
        "BUG-ALE-17: o comentário das settings diz '0/vazio = todas', mas a variável "
        "definida e vazia derruba a aplicação com ValueError ao iniciar"
    ),
)
def test_valor_vazio_equivale_a_todas_as_anomalias():
    assert _carregar_settings("").returncode == 0


@pytest.mark.xfail(
    raises=AssertionError,
    reason="BUG-ALE-11: valor não numérico dá ValueError do int() sem citar a variável",
)
def test_valor_nao_numerico_falha_citando_a_variavel():
    resultado = _carregar_settings("abc")

    mensagem = resultado.stderr.strip().splitlines()[-1]  # a do erro, não o traceback

    assert resultado.returncode != 0
    assert "ALERTAS_SEMANAS_RECENTES" in mensagem, mensagem
