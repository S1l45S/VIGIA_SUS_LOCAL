import json
import re
from datetime import date
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from ingestao.sintetica import gerador


def _iso(texto):
    m = re.fullmatch(r"(\d{4})-W(\d{2})", texto)
    if not m:
        raise CommandError("Use o formato AAAA-Www, por exemplo 2024-W42.")
    try:
        return date.fromisocalendar(int(m[1]), int(m[2]), 1)
    except ValueError as erro:
        raise CommandError(f"Semana ISO inválida: {texto}.") from erro


def _resolver_municipios(codigos):
    """Sem códigos, os 20 do gerador; com códigos, só os pedidos (na ordem dada)."""
    if not codigos:
        return gerador.MUNICIPIOS
    por_codigo = {m[0]: m for m in gerador.MUNICIPIOS}
    desconhecidos = [c for c in codigos if c not in por_codigo]
    if desconhecidos:
        raise CommandError(
            f"Município fora do gerador: {', '.join(desconhecidos)}. "
            f"Disponíveis: {', '.join(por_codigo)}.")
    return tuple(por_codigo[c] for c in dict.fromkeys(codigos))


class Command(BaseCommand):
    """``manage.py gerar_base_sintetica``: grava a base sintética, os surtos e os catálogos.

    A mesma semente gera os mesmos arquivos byte a byte (RNF005).
    """
    help = (
        "Gera a base sintética rotulada (dengue, zika, chikungunya, leishmaniose e sífilis "
        "congênita) com surtos injetados. Mesma semente, mesmos arquivos (RNF005)."
    )

    def add_arguments(self, parser):
        """Opções: ``--semente``, ``--inicio``, ``--semanas``, ``--saida`` e ``--municipios``."""
        parser.add_argument("--semente", type=int, default=gerador.SEMENTE_PADRAO)
        parser.add_argument("--inicio", default="2024-W42",
                            help="Primeira semana ISO (AAAA-Www). Padrão: 2024-W42.")
        parser.add_argument("--semanas", type=int, default=gerador.SEMANAS_PADRAO)
        parser.add_argument("--saida", default="data/sinteticos")
        parser.add_argument("--municipios", nargs="+", metavar="CODIGO_IBGE",
                            help="Só estes municípios (código IBGE de 7 dígitos). "
                                 "Padrão: os 20 do gerador. Só Aracaju: --municipios 2800308.")

    def handle(self, *args, **opts):
        """Gera a base e grava os arquivos na pasta de saída.

        Raises:
            CommandError: menos de 22 semanas, semana inicial inválida ou município fora
                do gerador.
        """
        if opts["semanas"] < gerador.HISTORICO_MINIMO + 10:
            raise CommandError("Use ao menos 22 semanas para haver histórico e surtos.")
        municipios = _resolver_municipios(opts["municipios"])
        base = gerador.gerar_base(
            semente=opts["semente"], inicio=_iso(opts["inicio"]), semanas=opts["semanas"],
            municipios=municipios)
        textos = gerador.serializar(base)
        pasta = Path(opts["saida"])
        pasta.mkdir(parents=True, exist_ok=True)
        s = opts["semente"]
        arquivos = {
            f"base_sintetica_s{s}.csv": textos["base"],
            f"surtos_injetados_s{s}.csv": textos["surtos"],
        }
        base.meta["sha256"] = {nome: gerador.sha256(t) for nome, t in arquivos.items()}
        arquivos[f"base_sintetica_s{s}.meta.json"] = json.dumps(
            base.meta, ensure_ascii=False, indent=2) + "\n"
        cat = gerador.catalogos_texto(municipios=municipios)
        arquivos["catalogo_municipios.csv"] = cat["municipios"]
        arquivos["catalogo_agravos.csv"] = cat["agravos"]
        for nome, texto in arquivos.items():
            (pasta / nome).write_text(texto, encoding="utf-8", newline="")
        self.stdout.write(self.style.SUCCESS(
            f"{len(base.registros)} registros e {len(base.surtos)} surtos injetados "
            f"(semente {s}) em {pasta}/"))
