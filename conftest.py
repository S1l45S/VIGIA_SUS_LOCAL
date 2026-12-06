"""Fixtures compartilhadas por todas as apps.

Isolamento: o ``django_mongodb_backend`` declara ``supports_transactions = False``
para o Django, então o pytest-django isola cada teste com ``flush`` do banco (como
num ``TransactionTestCase``), e não com rollback. Todo teste marcado com
``django_db`` começa com as coleções vazias.

O ``atomic()`` do backend é outra coisa: abre uma transação real do MongoDB quando o
servidor roda em replica set. É ele que a ingestão usa para o "tudo ou nada".
"""

import importlib.util

import pytest

# A suíte E2E precisa do Playwright (requirements-e2e.txt). Sem ele, a pasta nem é
# coletada, para o ciclo padrão e a CI principal não dependerem do navegador.
if importlib.util.find_spec("playwright") is None:
    collect_ignore = ["e2e"]


@pytest.fixture
def banco_limpo(db):
    """Banco de teste vazio (o pytest-django já faz o ``flush`` entre testes)."""
    yield


def pytest_collection_modifyitems(config, items):
    """Testes ``lento`` só rodam quando a expressão ``-m`` cita ``lento``."""
    expressao = config.getoption("markexpr") or ""
    if "lento" in expressao and "not lento" not in expressao:
        return
    pular = pytest.mark.skip(reason="orçamento de desempenho; rode com -m lento")
    for item in items:
        if "lento" in item.keywords:
            item.add_marker(pular)
