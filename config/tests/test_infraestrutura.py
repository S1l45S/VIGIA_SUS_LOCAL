"""Sentinelas do ambiente de teste: falham cedo, com mensagem clara, se o ambiente
não permite confiar nos outros testes."""

import pytest
from django.db import connection


@pytest.mark.django_db
def test_mongodb_suporta_transacoes():
    """A ingestão promete "tudo ou nada" com ``atomic()`` do django_mongodb_backend.

    Sem replica set, o MongoDB não abre transação e os testes de reversão da carga
    passariam a medir outra coisa.
    """
    assert connection.features._supports_transactions, (
        "O MongoDB de teste não está em replica set: inicie com "
        "`mongod --replSet rs0` e `rs.initiate()` (ver compose.yaml e a CI)."
    )
