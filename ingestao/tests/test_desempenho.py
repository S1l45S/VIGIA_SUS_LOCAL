"""INF-06: orçamento de tempo da importação. Spec: seção 3.10.

Usa a base sintética versionada (20 municípios × 5 agravos × 100 semanas = 10 mil
linhas). Só roda quando pedido: ``pytest -m lento``.

Medido em 04/12/2026 numa máquina de desenvolvimento: 78 s, acima da sugestão de 60 s
da spec. O orçamento é decisão da equipe (INF-06); o teste falha até lá.
"""

from io import StringIO
from pathlib import Path
from time import perf_counter

import pytest
from django.core.management import call_command

from ingestao.models import RegistroSemanal
from ingestao.services.carga import importar_csv

RAIZ = Path(__file__).resolve().parents[2]
SINTETICOS = RAIZ / "data" / "sinteticos"
ORCAMENTO_SEGUNDOS = 60


@pytest.mark.lento
@pytest.mark.integracao
@pytest.mark.django_db
def test_importar_dez_mil_linhas_cabe_no_orcamento(banco_limpo):
    call_command(
        "popular_catalogos",
        municipios=str(SINTETICOS / "catalogo_municipios.csv"),
        agravos=str(SINTETICOS / "catalogo_agravos.csv"),
        stdout=StringIO(),
    )

    inicio = perf_counter()
    carga = importar_csv(SINTETICOS / "base_sintetica_s42.csv")
    duracao = perf_counter() - inicio

    assert carga.status == "ACEITA", carga.motivo_rejeicao
    assert RegistroSemanal.objects.count() == 10_000
    assert duracao < ORCAMENTO_SEGUNDOS, f"{duracao:.1f} s"
