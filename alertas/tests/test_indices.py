"""ALE-12: o índice único parcial (um alerta vigente por série e semana) existe no MongoDB."""

import pytest
from django.db import IntegrityError

from alertas.models import Alerta
from alertas.services import _novo_alerta

pytestmark = [pytest.mark.django_db, pytest.mark.integracao]


def test_segundo_alerta_vigente_da_mesma_serie_e_semana_e_recusado_pelo_banco(anomalia):
    _novo_alerta(anomalia(), "primeiro").save()

    with pytest.raises(IntegrityError):
        _novo_alerta(anomalia(observado=31), "duplicata").save()

    assert Alerta.objects.count() == 1


def test_alertas_substituidos_nao_contam_para_a_unicidade(anomalia):
    """O índice é parcial (substituido=False): o histórico de substituições cabe."""
    for observado in (30, 31, 32):
        antigo = _novo_alerta(anomalia(observado=observado), "versão")
        antigo.substituido = True
        antigo.save()
    _novo_alerta(anomalia(observado=33), "vigente").save()

    assert Alerta.objects.filter(substituido=True).count() == 3
    assert Alerta.objects.filter(substituido=False).count() == 1
