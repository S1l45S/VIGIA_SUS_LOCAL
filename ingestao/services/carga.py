from django_mongodb_backend import transaction

from alertas.integracao import sincronizar_alertas
from deteccao.services.estatistica import processar_series
from dominio.models import Agravo, Municipio
from ingestao.models import CargaDeDados, RegistroSemanal
from ingestao.services.validacao import (
    ErroEsquemaCSV,
    validar_estrutura,
    validar_registro,
)


def importar_csv(caminho):
    """Importa um CSV agregado por semana, no regime tudo ou nada.

    Valida o arquivo inteiro antes de gravar. Depois, numa única transação do MongoDB,
    grava a carga, os registros semanais, a detecção das séries afetadas e os
    alertas. Se algo falha, nada fica gravado além de uma ``CargaDeDados``
    ``REJEITADA`` com o motivo.

    Args:
        caminho: caminho do CSV (UTF-8, contrato em ``docs/ingestao/contrato-csv.md``).

    Returns:
        A ``CargaDeDados`` criada. Arquivo ilegível, cabeçalho inválido ou nenhuma
            linha válida dão carga ``REJEITADA``, sem exceção.

    Raises:
        Exception: falha durante a gravação; a transação é revertida, a carga
            rejeitada é registrada e o erro é relançado.
    """

    rejeicoes = []
    registros = []

    origem = str(caminho)

    # 1. Ler e validar o arquivo antes da persistência.

    try:

        with open(
            caminho,
            "r",
            encoding="utf-8-sig",
            newline=""
        ) as arquivo:

            leitor = validar_estrutura(arquivo)

            for numero, linha in enumerate(leitor, start=2):

                try:

                    registro = validar_registro(linha)

                    agravo = Agravo.objects.filter(
                        codigo=registro["agravo_codigo"],
                        ativo=True
                    ).first()

                    municipio = Municipio.objects.filter(
                        codigo_ibge=registro["municipio_codigo"],
                        ativo=True
                    ).first()

                    if agravo is None:
                        raise ValueError("Agravo não cadastrado.")

                    if municipio is None:
                        raise ValueError("Município não cadastrado.")

                    if agravo.nome != linha["agravo_nome"].strip():
                        raise ValueError("Nome do agravo divergente.")

                    if municipio.nome != linha["municipio_nome"].strip():
                        raise ValueError("Nome do município divergente.")

                    registro["numero_linha"] = numero
                    registros.append(registro)

                except (ValueError, TypeError) as erro:

                    rejeicoes.append({
                        "linha": numero,
                        "motivo": str(erro),
                    })

    except (OSError, UnicodeError, ErroEsquemaCSV) as erro:

        carga = CargaDeDados.objects.create(
            origem=origem,
            status="REJEITADA",
            motivo_rejeicao=str(erro),
        )

        return carga

    # 2. Não aceitar arquivos sem registros válidos.

    if not registros:

        carga = CargaDeDados.objects.create(
            origem=origem,
            status="REJEITADA",
            registros_lidos=len(rejeicoes),
            registros_rejeitados=len(rejeicoes),
            motivo_rejeicao="Nenhum registro válido.",
        )

        return carga

    # 3. Persistir tudo em uma única transação.

    try:

        with transaction.atomic():

            carga = CargaDeDados.objects.create(
                origem=origem,
                status="PROCESSANDO",
                registros_lidos=len(registros) + len(rejeicoes),
                registros_validos=len(registros),
                registros_rejeitados=len(rejeicoes),
                periodo_inicio=min(r["semana_inicio"] for r in registros),
                periodo_fim=max(r["semana_inicio"] for r in registros),
            )

            for registro in registros:

                RegistroSemanal.objects.update_or_create(

                    agravo_codigo=registro["agravo_codigo"],

                    municipio_codigo=registro["municipio_codigo"],

                    semana_inicio=registro["semana_inicio"],

                    defaults={

                        "semana_ord": registro["semana_ord"],

                        "ano": registro["ano"],

                        "semana_epidemiologica": (
                            registro["semana_epidemiologica"]
                        ),

                        "quantidade": registro["quantidade"],

                        "carga_id": str(carga.pk),

                    }

                )

            series_afetadas = {
                (registro["agravo_codigo"], registro["municipio_codigo"])
                for registro in registros
            }
            for agravo_codigo, municipio_codigo in sorted(series_afetadas):
                serie = RegistroSemanal.objects.filter(
                    agravo_codigo=agravo_codigo,
                    municipio_codigo=municipio_codigo,
                ).order_by("semana_inicio")
                processar_series(registros=serie)

            # PB04: emite alertas das anomalias detectadas, na mesma transação da carga
            # (tudo ou nada: carga, detecção e alertas).
            sincronizar_alertas(sorted(series_afetadas), carga_id=str(carga.pk))

            carga.status = "ACEITA"
            carga.save(update_fields=["status"])

        return carga

    except Exception as erro:

        # A transação já foi revertida quando chegamos aqui.
        # Registrar a falha fora da transação original.

        CargaDeDados.objects.create(
            origem=origem,
            status="REJEITADA",
            registros_lidos=len(registros) + len(rejeicoes),
            registros_validos=0,
            registros_rejeitados=len(rejeicoes),
            motivo_rejeicao=str(erro),
        )

        raise