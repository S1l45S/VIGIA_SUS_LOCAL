"""Contrato dos comandos de ingestão e da tela T04.

Spec: docs/testes/spec-testes.md, seções 3.6 (CMD-01 a CMD-13) e 3.7 (T04-01 a T04-08).
"""

import hashlib
import json
import os
import subprocess
import sys
from datetime import date, timedelta
from io import StringIO
from itertools import pairwise
from pathlib import Path

import pytest
from django.core.management import CommandError, call_command
from django.urls import reverse
from django.utils import timezone

import pandas as pd

from deteccao.models import ResultadoDeteccao
from dominio.models import Agravo, Municipio
from ingestao.models import CargaDeDados, RegistroSemanal
from ingestao.services.catalogos import ErroCatalogo, ler_agravos, ler_municipios
from ingestao.sintetica import gerador
from ingestao.services.status_cargas import LIMITE_HISTORICO, _resumo_carga, montar_status_cargas

pytestmark = pytest.mark.django_db

RAIZ = Path(__file__).resolve().parents[2]


# ------------------------------------------------------------------ CMD-06
@pytest.mark.xfail(
    raises=pytest.fail.Exception,
    reason="BUG-CMD-06: carga REJEITADA termina com código de saída 0 (contrato §6.9)",
)
def test_importacao_rejeitada_termina_com_erro(banco_limpo, tmp_path):
    arquivo = tmp_path / "sem_colunas.csv"
    arquivo.write_text("coluna_errada\n1\n", encoding="utf-8")

    with pytest.raises(CommandError):
        call_command("importar_dados", arquivo=str(arquivo), stdout=StringIO())

    assert CargaDeDados.objects.get().status == "REJEITADA"


def test_importacao_de_arquivo_inexistente_termina_com_erro(banco_limpo, tmp_path):
    with pytest.raises(CommandError, match="não encontrado"):
        call_command("importar_dados", arquivo=str(tmp_path / "nao_existe.csv"))

    assert CargaDeDados.objects.count() == 0


# ------------------------------------------------------------------ T04-01
@pytest.mark.parametrize(
    "origem",
    ["/srv/dados/fulano/dengue.csv", "dengue.csv"],
)
def test_origem_posix_mostra_so_o_nome_do_arquivo(origem):
    assert _resumo_carga(CargaDeDados(origem=origem, status="ACEITA"))["origem"] == "dengue.csv"


@pytest.mark.xfail(
    raises=AssertionError,
    reason="BUG-T04-01: caminho Windows aparece inteiro na T04 (vaza pasta e usuário)",
)
def test_origem_em_caminho_windows_nao_vaza_o_caminho(cliente_logado, banco_limpo):
    CargaDeDados.objects.create(
        origem="C:\\Users\\fulano\\dados\\dengue.csv", status="REJEITADA",
        motivo_rejeicao="teste",
    )

    html = cliente_logado.get(reverse("ingestao:status_cargas")).content.decode()

    assert "dengue.csv" in html
    assert "fulano" not in html


# ================================================================ fase 4
def _catalogo(tmp_path, texto, nome="catalogo.csv"):
    caminho = tmp_path / nome
    caminho.write_text(texto, encoding="utf-8")
    return caminho


# ------------------------------------------------------------------ CMD-01
@pytest.mark.xfail(
    raises=AttributeError,
    reason="BUG-CMD-01: linha curta no catálogo de agravos dá AttributeError cru",
)
def test_catalogo_de_agravos_com_linha_curta_cita_a_linha(tmp_path):
    caminho = _catalogo(tmp_path, "codigo,nome\nA90,Dengue\nB55\n")

    with pytest.raises(ErroCatalogo, match="Linha 3"):
        ler_agravos(caminho)


# ------------------------------------------------------------------ CMD-02
@pytest.mark.xfail(
    raises=pytest.fail.Exception,
    reason="BUG-CMD-02: A90 e a90 entram como dois agravos diferentes",
)
def test_catalogo_recusa_agravo_repetido_em_outra_caixa(tmp_path):
    with pytest.raises(ErroCatalogo, match="repetido"):
        ler_agravos(_catalogo(tmp_path, "codigo,nome\nA90,Dengue\na90,Dengue\n"))


# ------------------------------------------------------------------ CMD-03
@pytest.mark.xfail(
    raises=pytest.fail.Exception,
    reason="BUG-CMD-03: a UF só é conferida pelo tamanho; 'S1' e 'XX' passam",
)
@pytest.mark.parametrize("uf", ["S1", "XX"])
def test_catalogo_recusa_uf_inexistente(tmp_path, uf):
    with pytest.raises(ErroCatalogo):
        ler_municipios(_catalogo(tmp_path, f"codigo_ibge,nome,uf\n2800308,Aracaju,{uf}\n"))


# ------------------------------------------------------------------ CMD-05
def test_popular_catalogos_duas_vezes_e_idempotente(banco_limpo):
    call_command("popular_catalogos", stdout=StringIO())
    antes = (Municipio.objects.count(), Agravo.objects.count())

    call_command("popular_catalogos", stdout=StringIO())

    assert (Municipio.objects.count(), Agravo.objects.count()) == antes
    assert antes[0] > 0 and antes[1] > 0


# ------------------------------------------------------- CMD-07 a CMD-09
@pytest.fixture
def sinan_falso(banco_limpo, monkeypatch):
    Municipio.objects.create(codigo_ibge="2800308", nome="Aracaju", uf="SE")
    Agravo.objects.create(codigo="A90", nome="Dengue")
    chamadas = []

    def baixar(doenca, ano):
        chamadas.append((doenca, ano))
        df = pd.DataFrame({"ID_MUNICIP": ["280030"] * 3, "ID_AGRAVO": ["A90"] * 3,
                           "SEM_NOT": [f"{ano}10", f"{ano}10", f"{ano}11"]})
        return df, []

    monkeypatch.setattr("ingestao.management.commands.baixar_sinan.baixar_sinan_pysus", baixar)
    return chamadas


def _baixar(tmp_path, **extra):
    argumentos = {"doenca": "DENG", "agravo_codigo": "A90", "ano_inicial": 2025,
                  "ano_final": 2025, "inicio": "202509", "fim": "202512",
                  "saida": str(tmp_path / "saida.csv")}
    call_command("baixar_sinan", stdout=StringIO(), **{**argumentos, **extra})


@pytest.mark.xfail(
    raises=CommandError,
    reason="BUG-CMD-07: código de 6 dígitos dá 'Nenhum município no recorte. Rode popular_catalogos'",
)
def test_municipio_com_seis_digitos_e_normalizado(sinan_falso, tmp_path):
    _baixar(tmp_path, municipio="280030")

    assert (tmp_path / "saida.csv").exists()


@pytest.mark.xfail(
    raises=AssertionError,
    reason="BUG-CMD-08: anos invertidos dão 'Informe ao menos um ano', sem citar o intervalo",
)
def test_anos_invertidos_explicam_o_intervalo_sem_consultar_a_fonte(sinan_falso, tmp_path):
    with pytest.raises(CommandError, match="(?i)intervalo|posterior|invertid"):
        _baixar(tmp_path, ano_inicial=2026, ano_final=2019)

    assert sinan_falso == []


def test_baixar_sinan_nao_grava_nada_no_banco(sinan_falso, tmp_path):
    def contagens():
        return [m.objects.count() for m in
                (CargaDeDados, RegistroSemanal, ResultadoDeteccao, Municipio, Agravo)]

    antes = contagens()

    _baixar(tmp_path)

    assert sinan_falso == [("DENG", 2025)]
    assert (tmp_path / "saida.csv").exists()
    assert contagens() == antes


# ------------------------------------------------------------------ CMD-10
def test_gerar_base_recusa_21_semanas(tmp_path):
    with pytest.raises(CommandError, match="22 semanas"):
        call_command("gerar_base_sintetica", semanas=21, saida=str(tmp_path),
                     municipios=["2800308"], stdout=StringIO())

    assert list(tmp_path.iterdir()) == []


def test_gerar_base_aceita_22_semanas(tmp_path):
    call_command("gerar_base_sintetica", semanas=22, saida=str(tmp_path),
                 municipios=["2800308"], stdout=StringIO())

    linhas = (tmp_path / "base_sintetica_s42.csv").read_text(encoding="utf-8").splitlines()
    assert len(linhas) == 1 + 22 * len(gerador.PERFIS)


# ------------------------------------------------------------------ CMD-11
def _gerar_em_subprocesso(saida, hashseed):
    ambiente = {**os.environ, "PYTHONHASHSEED": str(hashseed)}
    subprocess.run(
        [sys.executable, "manage.py", "gerar_base_sintetica", "--semanas", "30",
         "--saida", str(saida)],
        cwd=RAIZ, env=ambiente, check=True, capture_output=True,
    )
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(saida.iterdir())}


def test_mesma_semente_gera_os_mesmos_bytes_em_processos_diferentes(tmp_path):
    a = _gerar_em_subprocesso(tmp_path / "a", 1)
    b = _gerar_em_subprocesso(tmp_path / "b", 4242)

    assert len(a) == 5
    assert a == b


# ------------------------------------------------------------------ CMD-12
@pytest.mark.parametrize("semente", [1, 7, 42, 2025, 99999])
def test_invariantes_da_base_sintetica(semente):
    inicio = gerador.INICIO_PADRAO
    base = gerador.gerar_base(semente=semente, semanas=60)
    contagem = {
        (r["agravo_codigo"], r["municipio_codigo"], date.fromisocalendar(
            r["ano"], r["semana_epidemiologica"], 1)): r["contagem"]
        for r in base.registros
    }
    por_serie = {}
    for s in base.surtos:
        semanas = s["semanas_afetadas"].split(";")
        primeira = date.fromisoformat(s["semana_inicio"])
        indice = (primeira - inicio).days // 7

        assert indice >= gerador.HISTORICO_MINIMO, s["surto_id"]
        assert len(semanas) == s["duracao_semanas"], s["surto_id"]
        assert s["casos_observados_no_periodo"] == sum(
            contagem[(s["agravo_codigo"], s["municipio_codigo"], primeira + timedelta(weeks=k))]
            for k in range(s["duracao_semanas"])
        ), s["surto_id"]
        por_serie.setdefault((s["agravo_codigo"], s["municipio_codigo"]), []).append(
            (indice, s["duracao_semanas"])
        )

    for surtos in por_serie.values():
        surtos.sort()
        for (i1, d1), (i2, _) in pairwise(surtos):
            assert i1 + d1 + gerador.INTERVALO_ENTRE_SURTOS <= i2


# ------------------------------------------------------------------ CMD-13
METAS_VERSIONADOS = sorted((RAIZ / "data" / "sinteticos").rglob("base_sintetica_s*.meta.json"))


@pytest.mark.parametrize(
    "meta", METAS_VERSIONADOS, ids=[str(m.relative_to(RAIZ)) for m in METAS_VERSIONADOS]
)
def test_arquivos_versionados_sao_regenerados_byte_a_byte(tmp_path, meta):
    """Os parâmetros vêm do próprio meta; o mesmo comando tem de reproduzir os bytes."""
    m = json.loads(meta.read_text(encoding="utf-8"))
    assert m["versao_gerador"] == gerador.VERSAO_GERADOR
    inicio = date.fromisoformat(m["inicio_segunda"]).isocalendar()
    call_command(
        "gerar_base_sintetica", semente=m["semente"], semanas=m["semanas"],
        inicio=f"{inicio[0]}-W{inicio[1]:02d}", saida=str(tmp_path),
        municipios=[c for c, _, _ in m["municipios_pesos"]], stdout=StringIO(),
    )

    for nome in (*m["sha256"], meta.name):
        assert (tmp_path / nome).read_bytes() == (meta.parent / nome).read_bytes(), nome


def test_encontra_as_bases_versionadas():
    assert len(METAS_VERSIONADOS) == 4


# ------------------------------------------------------- T04-02 a T04-08
@pytest.mark.xfail(
    raises=AssertionError,
    reason="BUG-T04-02: origem vazia ou '/' aparece como texto vazio ou '/'",
)
@pytest.mark.parametrize("origem", ["", "/"])
def test_origem_vazia_ou_raiz_aparece_como_traco(origem):
    assert _resumo_carga(CargaDeDados(origem=origem, status="ACEITA"))["origem"] == "—"


@pytest.mark.parametrize(("total", "limitado"), [(LIMITE_HISTORICO, False), (LIMITE_HISTORICO + 1, True)])
def test_historico_limitado_na_fronteira_exata(banco_limpo, total, limitado):
    CargaDeDados.objects.bulk_create(
        [CargaDeDados(origem=f"c{i}.csv", status="ACEITA") for i in range(total)]
    )

    status = montar_status_cargas()

    assert len(status["cargas"]) == LIMITE_HISTORICO
    assert status["historico_limitado"] is limitado
    assert status["total_cargas"] == total


def test_cargas_com_o_mesmo_instante_tem_ordem_estavel(banco_limpo):
    for i in range(5):
        CargaDeDados.objects.create(origem=f"c{i}.csv", status="ACEITA")
    instante = timezone.now()
    CargaDeDados.objects.update(criada_em=instante)

    ordens = {tuple(c["id"] for c in montar_status_cargas()["cargas"]) for _ in range(5)}

    assert len(ordens) == 1
    assert list(next(iter(ordens))) == sorted(next(iter(ordens)), reverse=True)


def test_ultima_semana_no_futuro_da_defasagem_zero(banco_limpo):
    CargaDeDados.objects.create(origem="c.csv", status="ACEITA")
    segunda = timezone.localdate() + timedelta(weeks=3)
    segunda -= timedelta(days=segunda.weekday())
    RegistroSemanal.objects.create(
        agravo_codigo="A90", municipio_codigo="2800308", semana_inicio=segunda,
        semana_ord=1, ano=segunda.isocalendar()[0],
        semana_epidemiologica=segunda.isocalendar()[1], quantidade=1, carga_id="x",
    )

    assert montar_status_cargas()["defasagem_dias"] == 0


def test_motivo_e_origem_hostis_sao_escapados(cliente_logado, banco_limpo):
    CargaDeDados.objects.create(
        origem='"><img src=x onerror=alert(1)>.csv', status="REJEITADA",
        motivo_rejeicao="<script>alert(1)</script>",
    )

    html = cliente_logado.get(reverse("ingestao:status_cargas")).content.decode()

    assert "<script>alert(1)</script>" not in html
    assert "<img src=x" not in html
    assert "&lt;script&gt;" in html


def test_status_fora_das_opcoes_nao_derruba_a_tela(cliente_logado, banco_limpo):
    CargaDeDados.objects.create(origem="c.csv", status="DESCONHECIDO")

    resposta = cliente_logado.get(reverse("ingestao:status_cargas"))

    assert resposta.status_code == 200
    assert "DESCONHECIDO" in resposta.content.decode()


@pytest.mark.parametrize("metodo", ["put", "delete", "options", "post", "patch"])
def test_metodos_que_nao_sao_leitura_sao_recusados(cliente_logado, metodo):
    resposta = getattr(cliente_logado, metodo)(reverse("ingestao:status_cargas"))

    assert resposta.status_code == 405


@pytest.mark.xfail(
    raises=AssertionError,
    reason="BUG-T04-08: require_GET recusa HEAD com 405 (require_safe aceitaria)",
)
def test_head_e_aceito_como_get(cliente_logado, banco_limpo):
    assert cliente_logado.head(reverse("ingestao:status_cargas")).status_code == 200
