"""Consultas de leitura para a tela T04 — Status de Cargas."""

from datetime import timedelta
from pathlib import Path

from django.utils import timezone

from ingestao.models import CargaDeDados, RegistroSemanal

LIMITE_HISTORICO = 50


def _resumo_carga(carga):
    """Converte uma carga persistida em dados seguros para apresentação."""
    return {
        "id": str(carga.pk),
        "origem": Path(carga.origem).name or carga.origem,
        "periodo_inicio": carga.periodo_inicio,
        "periodo_fim": carga.periodo_fim,
        "criada_em": carga.criada_em,
        "registros_lidos": carga.registros_lidos,
        "registros_validos": carga.registros_validos,
        "registros_rejeitados": carga.registros_rejeitados,
        "status": carga.status,
        "status_label": dict(CargaDeDados.STATUS_CHOICES).get(
            carga.status, carga.status
        ),
        "motivo_rejeicao": carga.motivo_rejeicao,
        # O modelo atual não persiste tentativas nem retentativas.
        "tentativas": None,
    }


def montar_status_cargas():
    """Monta indicadores e histórico exclusivamente a partir do banco."""
    cargas = list(CargaDeDados.objects.order_by("-criada_em", "-pk")[:LIMITE_HISTORICO])
    ultima_carga = cargas[0] if cargas else None
    ultima_carga_valida = (
        CargaDeDados.objects.filter(status="ACEITA")
        .order_by("-criada_em", "-pk")
        .first()
    )

    ultima_semana = (
        RegistroSemanal.objects.order_by("-semana_inicio")
        .values_list("semana_inicio", flat=True)
        .first()
    )
    fim_ultima_semana = (
        ultima_semana + timedelta(days=6) if ultima_semana else None
    )
    defasagem_dias = (
        max((timezone.localdate() - fim_ultima_semana).days, 0)
        if fim_ultima_semana
        else None
    )

    return {
        "cargas": [_resumo_carga(carga) for carga in cargas],
        "ultima_carga": _resumo_carga(ultima_carga) if ultima_carga else None,
        "ultima_carga_valida": (
            _resumo_carga(ultima_carga_valida) if ultima_carga_valida else None
        ),
        "total_cargas": CargaDeDados.objects.count(),
        "total_aceitas": CargaDeDados.objects.filter(status="ACEITA").count(),
        "total_rejeitadas": CargaDeDados.objects.filter(status="REJEITADA").count(),
        "fim_ultima_semana": fim_ultima_semana,
        "defasagem_dias": defasagem_dias,
        "historico_limitado": CargaDeDados.objects.count() > LIMITE_HISTORICO,
    }
