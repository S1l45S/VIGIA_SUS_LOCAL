import pytest
from django.urls import Resolver404, resolve


def test_login_tem_rota_propria():
    assert resolve("/login/").url_name == "login"


def test_cadastro_nao_tem_rota_publica():
    with pytest.raises(Resolver404):
        resolve("/cadastro/")
