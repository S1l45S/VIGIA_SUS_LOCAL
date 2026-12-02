import pytest
from django.contrib.auth import get_user_model
from django.test import Client


@pytest.fixture
def banco_limpo(db):
    """
    Utiliza o banco de testes isolado pelo pytest-django.
    """
    yield


@pytest.fixture
def cliente_logado(db):
    """
    Cria um usuário de teste e retorna um cliente autenticado.
    """
    usuario_model = get_user_model()

    usuario = usuario_model.objects.create_user(
        username="usuario_teste",
        password="senha_teste",
    )

    cliente = Client()
    cliente.force_login(usuario)

    return cliente