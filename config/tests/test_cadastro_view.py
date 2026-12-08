"""Contrato HTTP da tela de cadastro de usuário (protótipo front-end)."""

import pytest
from django.urls import reverse

pytestmark = pytest.mark.django_db


def test_rota_cadastro_responde_200_sem_sessao(client):
    assert reverse("cadastro") == "/admin/login/"
    resposta = client.get(reverse("cadastro"))

    assert resposta.status_code == 200
    conteudo = resposta.content.decode()
    assert "Cadastro de usuário" in conteudo
    assert 'id="form-cadastro"' in conteudo


def test_cadastro_renderiza_campos_principais_e_csrf(client):
    resposta = client.get(reverse("cadastro"))
    conteudo = resposta.content.decode()

    for campo in (
        "csrfmiddlewaretoken",
        'name="nome_completo"',
        'name="email"',
        'name="perfil"',
        'name="municipio"',
        'name="username"',
        'name="password"',
        'name="password_confirm"',
        'name="aceite_termos"',
    ):
        assert campo in conteudo


def test_cadastro_post_nao_quebra_e_nao_ecoa_senha(client):
    resposta = client.post(
        reverse("cadastro"),
        {
            "nome_completo": "Maria Clara",
            "email": "maria@saude.se.gov.br",
            "perfil": "gestor",
            "municipio": "Aracaju",
            "username": "maria.clara",
            "password": "SenhaSecreta123",
            "password_confirm": "SenhaSecreta123",
            "aceite_termos": "on",
        },
    )

    assert resposta.status_code == 200
    conteudo = resposta.content.decode()
    assert "Maria Clara" in conteudo
    assert "SenhaSecreta123" not in conteudo
