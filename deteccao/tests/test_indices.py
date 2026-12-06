"""DET-22: o índice único de ResultadoDeteccao existe de fato no MongoDB."""

from datetime import date

import pytest
from django.db import IntegrityError

from deteccao.models import ResultadoDeteccao

pytestmark = [pytest.mark.django_db, pytest.mark.integracao]


def _resultado(**kw):
    base = {
        "agravo_codigo": "A90", "municipio_codigo": "2800308",
        "semana_inicio": date(2025, 3, 3), "quantidade_observada": 30,
        "media_movel": 10.0, "desvio_padrao": 0.0, "limite_superior": 10.0,
        "anomalia": True,
    }
    base.update(kw)
    return ResultadoDeteccao(**base)


def test_resultado_duplicado_da_mesma_serie_e_semana_e_recusado_pelo_banco():
    _resultado().save()

    with pytest.raises(IntegrityError):
        _resultado(quantidade_observada=31).save()

    assert ResultadoDeteccao.objects.count() == 1


def test_mesma_semana_em_outra_serie_e_permitida():
    _resultado().save()
    _resultado(municipio_codigo="2804805").save()
    _resultado(agravo_codigo="B55").save()

    assert ResultadoDeteccao.objects.count() == 3
