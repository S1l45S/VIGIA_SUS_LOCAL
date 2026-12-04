"""Garantias que valem para toda rota e todo template.

Spec: docs/testes/spec-testes.md, seção 3.10 (INF-04, INF-05).
Os testes descobrem as rotas e os templates sozinhos: uma rota ou um template novo
entra na verificação sem ninguém precisar lembrar.
"""

import re
from pathlib import Path

import pytest
from bson import ObjectId
from django.urls import URLPattern, URLResolver, get_resolver, reverse

RAIZ = Path(__file__).resolve().parents[2]
APPS_PROTEGIDAS = {"dashboard", "alertas", "ingestao"}


def _rotas(padroes, namespace=None):
    for p in padroes:
        if isinstance(p, URLResolver):
            yield from _rotas(p.url_patterns, p.namespace or namespace)
        elif isinstance(p, URLPattern) and p.name and namespace in APPS_PROTEGIDAS:
            yield f"{namespace}:{p.name}", list(p.pattern.converters)


ROTAS = sorted({(nome, tuple(args)) for nome, args in _rotas(get_resolver().url_patterns)})


def test_descobre_as_rotas_das_telas():
    nomes = {nome for nome, _ in ROTAS}
    assert {"dashboard:painel", "alertas:painel", "alertas:detalhe",
            "alertas:alterar_situacao", "ingestao:status_cargas"} <= nomes


# ------------------------------------------------------------------ INF-04
@pytest.mark.django_db
@pytest.mark.parametrize(("nome", "parametros"), ROTAS, ids=[n for n, _ in ROTAS])
@pytest.mark.parametrize("metodo", ["get", "post"])
def test_toda_rota_das_telas_exige_login(client, nome, parametros, metodo):
    url = reverse(nome, kwargs={p: str(ObjectId()) for p in parametros})

    resposta = getattr(client, metodo)(url)

    # 405 também protege (o método não existe), mas nunca 200 nem dado da tela.
    assert resposta.status_code in (302, 405), resposta.status_code
    if resposta.status_code == 302:
        assert "login" in resposta["Location"]


# ------------------------------------------------------------------ INF-05
TEMPLATES = sorted(
    p for p in RAIZ.glob("*/templates/**/*.html") if ".venv" not in p.parts
)
PERIGOSOS = re.compile(r"\|\s*safe\b|{%\s*autoescape\s+off\s*%}|mark_safe")


def test_encontra_os_templates_do_projeto():
    assert len(TEMPLATES) >= 5


@pytest.mark.parametrize("template", TEMPLATES, ids=[str(t.relative_to(RAIZ)) for t in TEMPLATES])
def test_nenhum_template_desliga_o_escape_automatico(template):
    achados = PERIGOSOS.findall(template.read_text(encoding="utf-8"))

    assert not achados, f"{template.relative_to(RAIZ)}: {achados}"
