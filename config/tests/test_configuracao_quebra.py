"""Leitura das variáveis de ambiente nas settings.

Spec: docs/testes/spec-testes.md, seção 3.10 (INF-01, INF-03). Cada caso roda em
subprocesso para carregar as settings do zero.
"""

import os
import subprocess
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]


def _rodar(argumentos, **ambiente):
    env = {**os.environ, "DJANGO_SETTINGS_MODULE": "config.settings", **ambiente}
    return subprocess.run(
        [sys.executable, *argumentos], cwd=RAIZ, env=env, capture_output=True, text=True, check=False
    )


# ------------------------------------------------------------------ INF-01
@pytest.mark.xfail(
    raises=AssertionError,
    reason=(
        "BUG-INF-01: com SECRET_KEY vazia o manage.py check passa; o erro só aparece "
        "quando algo lê a chave (login), como 500"
    ),
)
def test_check_falha_com_mensagem_clara_sem_secret_key():
    # Vazia em vez de ausente: o load_dotenv não sobrescreve variável definida, então
    # um .env local não mascara o teste.
    resultado = _rodar(["manage.py", "check"], DJANGO_SECRET_KEY="")

    assert resultado.returncode != 0
    assert "SECRET_KEY" in resultado.stderr.strip().splitlines()[-1]


# ------------------------------------------------------------------ INF-03
def _allowed_hosts(valor):
    resultado = _rodar(
        ["-c", "from django.conf import settings; print('|'.join(settings.ALLOWED_HOSTS))"],
        DJANGO_ALLOWED_HOSTS=valor,
    )
    assert resultado.returncode == 0, resultado.stderr
    return resultado.stdout.strip().split("|")


def test_lista_sem_espacos_e_lida_como_esta():
    assert _allowed_hosts("a,b") == ["a", "b"]


@pytest.mark.xfail(
    raises=AssertionError,
    reason="BUG-INF-03: 'a, b' vira ['a', ' b'] e o host b nunca casa",
)
def test_espacos_em_volta_dos_hosts_sao_ignorados():
    assert _allowed_hosts("a, b") == ["a", "b"]
