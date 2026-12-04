"""Fixtures compartilhadas por todas as apps.

Isolamento: o ``django_mongodb_backend`` declara ``supports_transactions = False``
para o Django, então o pytest-django isola cada teste com ``flush`` do banco (como
num ``TransactionTestCase``), e não com rollback. Todo teste marcado com
``django_db`` começa com as coleções vazias.

O ``atomic()`` do backend é outra coisa: abre uma transação real do MongoDB quando o
servidor roda em replica set. É ele que a ingestão usa para o "tudo ou nada".
"""

import pytest


@pytest.fixture
def banco_limpo(db):
    """Banco de teste vazio (o pytest-django já faz o ``flush`` entre testes)."""
    yield
