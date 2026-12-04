"""Casos de quebra do dashboard. Spec: docs/testes/spec-testes.md, seção 3.9 (DSH-01)."""

import pytest
from django.urls import reverse

from dominio.models import Municipio

pytestmark = pytest.mark.django_db


@pytest.mark.xfail(
    raises=AssertionError,
    reason=(
        "BUG-DSH-01: selecao_inicial escolhe município inativo; o painel abre com erro "
        "de validação já na primeira visita"
    ),
)
def test_abertura_ignora_municipio_inativo_de_maior_volume(cliente_logado, criar_serie):
    criar_serie([1] * 9)  # Aracaju, ativo, pouco volume
    criar_serie([50] * 9, municipio=("2804805", "Nossa Senhora do Socorro"))
    Municipio.objects.filter(codigo_ibge="2804805").update(ativo=False)

    resposta = cliente_logado.get(reverse("dashboard:painel"))

    assert resposta.status_code == 200
    assert not resposta.context["form"].errors
    assert resposta.context["serie"].municipio_codigo == "2800308"
