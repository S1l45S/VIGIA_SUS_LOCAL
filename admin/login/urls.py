from django.urls import path

from . import views

urlpatterns = [
    path("entrar/", views.login_usuario, name="login"),
    path("cadastro/", views.cadastro_usuario, name="auth_cadastro")
]
