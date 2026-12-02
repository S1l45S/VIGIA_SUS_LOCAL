from django.urls import path

from . import views

app_name = "ingestao"

urlpatterns = [
    path("cargas/", views.status_cargas, name="status_cargas"),
]
