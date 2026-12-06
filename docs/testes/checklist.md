# Checklist de testes — VigiaSUS Local

Gerado a partir das tabelas de `spec-testes.md` e `spec-e2e-playwright.md`.
Atualizado em 04/12/2026. Marque o item quando o teste existir na suíte; BUG conta como
feito quando entra como `xfail(strict=True)` com o ID na `reason`.

Legenda: **G** = GUARDA · **B** = BUG · **D** = DECISÃO · *(fase N)* = fase da ordem de execução.

## Resumo

| Spec | Itens | Feitos | Pendentes | Aguardam decisão |
|---|---|---|---|---|
| Unitários e integração | 139 | 123 | 1 | 15 |
| E2E (Playwright) | 54 | 28 | 24 | 2 |

Suíte atual: 493 passando, 73 xfail, 0 XPASS, 1 pulado (o `lento`, que só roda com `-m lento`); estável em ordem aleatória.

## Unitários e integração — infraestrutura (fase 0)

- [x] `pyproject.toml` com `DJANGO_SETTINGS_MODULE`, marcas, `--strict-markers` e `xfail_strict`
- [x] `hypothesis`, `pytest-randomly` e `sortedcontainers` no `requirements.txt`
- [x] `banco_limpo` único no `conftest.py` da raiz (isolamento por flush confirmado)
- [x] Sentinela de replica set · `config/tests/test_infraestrutura.py`
- [x] Suíte estável em ordem aleatória (3 execuções)
- [x] Teste de mutação manual: sem `transaction.atomic()`, os testes de reversão falham
- [ ] `.venv` local alinhado ao Python 3.14 do projeto (hoje 3.12, sem pandas/numpy)
- [ ] Atualizar o passo de teste da CI para aproveitar o `pyproject.toml` (o `--ds` fica redundante)
- [ ] Opcional: `mutmut` em `deteccao/services/estatistica.py` e `alertas/dominio.py`


## Unitários e integração — `deteccao` — estatística (`deteccao/services/estatistica.py`)

- [x] **DET-01** [G] *(fase 2)* `calcular_referencias` comparada a `statistics.fmean`/`pstdev` em centenas de janelas aleatórias de inteiros… — passa · `deteccao/tests/test_estatistica_quebra.py`
- [x] **DET-02** [G] *(fase 2)* Invariantes: `limite ≥ média`; somar `c` a todos os valores desloca média e limite em `c` e mantém σ;… — passa · `deteccao/tests/test_estatistica_quebra.py`
- [x] **DET-03** [G] *(fase 2)* Fronteira estrita: observado igual ao limite, limite + 1e-9, limite − 1e-9 — passa · `deteccao/tests/test_estatistica_quebra.py`
- [ ] **DET-04** [D] *(fase 2)* Histórico só de zeros e semana atual = 1 — aguarda decisão da equipe
- [x] **DET-05** [B] *(fase 2)* Valores `numpy.int64` (o que sai de pandas) na janela — xfail (bug registrado) · `deteccao/tests/test_estatistica_quebra.py`
- [x] **DET-06** [B] *(fase 2)* Valores negativos no histórico — xfail (bug registrado) · `deteccao/tests/test_estatistica_quebra.py`
- [x] **DET-07** [B] *(fase 2)* Valores finitos enormes (`1e308`) — xfail (bug registrado) · `deteccao/tests/test_estatistica_quebra.py`
- [x] **DET-08** [G] *(fase 2)* Entrada como gerador (`(x for x in ...)`) — passa · `deteccao/tests/test_estatistica_quebra.py`
- [x] **DET-09** [B] *(fase 2)* `quantidade` da semana atual `None` ou `"30"` — xfail (bug registrado) · `deteccao/tests/test_estatistica_quebra.py`
- [x] **DET-10** [B] *(fase 2)* `quantidade` atual negativa — xfail (bug registrado) · `deteccao/tests/test_estatistica_quebra.py`
- [x] **DET-11** [B] *(fase 2)* Série com `date` e `datetime` misturados — xfail (bug registrado) · `deteccao/tests/test_estatistica_quebra.py`
- [x] **DET-12** [G] `agravo_codigo` com espaço (`"A90 "`) vira outra série — passa; a garantia é a da ingestão (ING-05) · `deteccao/tests/test_estatistica_quebra.py`
- [x] **DET-13** [G] Semanas fora de ordem na entrada — passa · `deteccao/tests/test_estatistica_quebra.py`
- [x] **DET-14** [G] Lacuna no meio: 8 semanas, buraco, 8 semanas, mais 1 — passa · `deteccao/tests/test_estatistica_quebra.py`
- [x] **DET-15** [G] Lacuna de 6 dias (semana que não começa na segunda) — passa · `deteccao/tests/test_estatistica_quebra.py`
- [x] **DET-16** [G] `janela` = `True`, `0`, `-1`, `8.0`, `"8"` — passa · `deteccao/tests/test_estatistica_quebra.py`
- [x] **DET-17** [G] `janela` maior que a série — passa · `deteccao/tests/test_estatistica_quebra.py`
- [x] **DET-18** [G] Ordem da saída com 3 agravos × 2 municípios embaralhados — passa · `deteccao/tests/test_estatistica_quebra.py`
- [x] **DET-19** [B] `persistir=True` com a série A válida e a série B com semana duplicada, fora de transação — xfail (bug registrado) · `deteccao/tests/test_estatistica_quebra.py`
- [ ] **DET-20** [D] Reprocessar depois de remover um `RegistroSemanal` do meio da série — aguarda decisão da equipe
- [x] **DET-21** [G] Rodar `processar_series()` duas vezes e conferir `calculado_em` e a contagem — passa · `deteccao/tests/test_estatistica_quebra.py`
- [x] **DET-22** [G] *(fase 1)* Inserir `ResultadoDeteccao` duplicado direto no banco — passa · `deteccao/tests/test_indices.py`

## Unitários e integração — `deteccao` — backtest (`deteccao/services/backtest.py` e `backtest_sintetico`)

- [x] **BKT-01** [B] `semanas_afetadas` vazio ou com `;` no fim — xfail (bug registrado) · `deteccao/tests/test_backtest_quebra.py`
- [x] **BKT-02** [B] `surto_id` repetido — xfail (bug registrado) · `deteccao/tests/test_backtest_quebra.py`
- [x] **BKT-03** [B] Rótulos de semana fora de ordem (`2025-W12;2025-W10`) — xfail (bug registrado) · `deteccao/tests/test_backtest_quebra.py`
- [ ] **BKT-04** [D] Surto que começa dentro das 8 primeiras semanas (sem histórico) — aguarda decisão da equipe
- [x] **BKT-05** [G] Base e surtos vazios — passa · `deteccao/tests/test_backtest_quebra.py`
- [x] **BKT-06** [G] `media_movel` NaN ou negativa (fora de todas as faixas) — passa · `deteccao/tests/test_backtest_quebra.py`
- [x] **BKT-07** [B] Nome de agravo com ` — xfail (bug registrado) · `deteccao/tests/test_backtest_quebra.py`
- [x] **BKT-08** [B] `nomes_agravos` sem o código, na seção "Surtos não detectados" — xfail (bug registrado) · `deteccao/tests/test_backtest_quebra.py`
- [x] **BKT-09** [B] Comando com `--janela 0` ou sem o `.meta.json` — xfail (bug registrado) · `deteccao/tests/test_backtest_quebra.py`
- [x] **BKT-10** [G] Invariante: `falsos_positivos ≤ alertas` e `semanas_normais ≤ semanas_avaliadas`, por agravo e por faixa — passa · `deteccao/tests/test_backtest_quebra.py`

## Unitários e integração — `ingestao` — validação e carga do CSV (`validacao.py`, `carga.py`)

- [x] **ING-01** [B] *(fase 1)* Coluna proibida com outra caixa ou espaço: `CPF`, ` cpf`, `Nome_Paciente` — xfail (bug registrado) · `ingestao/tests/test_validacao_quebra.py`
- [ ] **ING-02** [D] Colunas pessoais fora da lista: `nome_mae`, `endereco`, `telefone` — aguarda decisão da equipe
- [x] **ING-03** [B] *(fase 1)* Linha com o mesmo (agravo, município, ano, semana) duas vezes no arquivo — xfail (bug registrado) · `ingestao/tests/test_carga_integridade.py`
- [x] **ING-04** [B] Contagem em dígitos arábicos (`"١٠"`), `"+7"`, `"1_000"`, `" 12 "` — xfail (bug registrado) · `ingestao/tests/test_carga_entradas_quebra.py`
- [x] **ING-05** [G] Códigos com espaço, tab ou NBSP (`"A90\u00a0"`) — passa · `ingestao/tests/test_carga_entradas_quebra.py`
- [x] **ING-06** [B] Contagem `1020` — xfail (bug registrado) · `ingestao/tests/test_carga_entradas_quebra.py`
- [x] **ING-07** [B] *(fase 1)* Colunas reordenadas + linha curta: `agravo_nome` vira `None` — xfail (bug registrado) · `ingestao/tests/test_carga_integridade.py`
- [x] **ING-08** [G] Byte NUL dentro de um campo — passa · `ingestao/tests/test_carga_entradas_quebra.py`
- [x] **ING-09** [B] *(fase 1)* Campo maior que `csv.field_size_limit()` — xfail (bug registrado) · `ingestao/tests/test_carga_integridade.py`
- [x] **ING-10** [G] Arquivo Latin-1 com acento — passa · `ingestao/tests/test_carga_entradas_quebra.py`
- [x] **ING-11** [G] Arquivo com `;` como separador — passa · `ingestao/tests/test_carga_entradas_quebra.py`
- [x] **ING-12** [B] Nome com outra normalização Unicode (NFD × NFC: `São Cristóvão`) — xfail (bug registrado) · `ingestao/tests/test_carga_entradas_quebra.py`
- [ ] **ING-13** [D] Nome em outra caixa (`ARACAJU`) — aguarda decisão da equipe
- [ ] **ING-14** [B] Linhas em branco e campos entre aspas com quebra de linha — bloqueado pelo ING-15 (o número da linha não é gravado)
- [x] **ING-15** [B] *(fase 1)* Rejeições por linha — xfail (bug registrado) · `ingestao/tests/test_carga_integridade.py`
- [ ] **ING-16** [D] Carga com 1 linha válida e 99 rejeitadas — aguarda decisão da equipe
- [x] **ING-17** [G] *(fase 1)* Falha injetada em `processar_series` (via `monkeypatch`) durante a carga — passa · `ingestao/tests/test_carga_integridade.py`
- [x] **ING-18** [G] *(fase 1)* Mesma injeção em `sincronizar_alertas` — passa · `ingestao/tests/test_carga_integridade.py`
- [x] **ING-19** [G] *(fase 1)* Falha injetada no meio do laço de `update_or_create`, na 500ª linha — passa · `ingestao/tests/test_carga_integridade.py`
- [ ] **ING-20** [D] Reimportar o arquivo com uma contagem menor — aguarda decisão da equipe
- [ ] **ING-21** [D] Reimportar idêntico: `carga_id` dos registros passa a apontar para a nova carga — aguarda decisão da equipe
- [x] **ING-22** [G] Duas importações concorrentes da mesma série (threads) — passa · `ingestao/tests/test_carga_entradas_quebra.py`
- [ ] **ING-23** [D] Agravo ou município desativado (`ativo=False`) — aguarda decisão da equipe
- [x] **ING-24** [G] Caminho que é diretório — passa · `ingestao/tests/test_carga_entradas_quebra.py`
- [x] **ING-25** [B] Invariante: `registros_lidos == registros_validos + registros_rejeitados` em toda carga, inclusive nas… — xfail (bug registrado) · `ingestao/tests/test_carga_entradas_quebra.py`

## Unitários e integração — `ingestao` — calendário e IBGE (`calendario.py`, `ibge.py`)

- [x] **CAL-01** [G] *(fase 2)* Propriedade: para toda SE de 2000 a 2099, `semana_iso_equivalente` é única e consecutiva — passa · `ingestao/tests/test_calendario_quebra.py`
- [x] **CAL-02** [G] *(fase 2)* Propriedade: ida e volta SE → segunda ISO → `semana_da_data(segunda − 1)` volta à mesma SE — passa · `ingestao/tests/test_calendario_quebra.py`
- [x] **CAL-03** [G] *(fase 2)* Tabela oficial: anos de 53 SE e início da SE 1 em anos-chave — passa · `ingestao/tests/test_calendario_quebra.py`
- [x] **CAL-04** [B] *(fase 2)* `inicio_semana_epidemiologica(2025, 1.5)` — xfail (bug registrado) · `ingestao/tests/test_calendario_quebra.py`
- [x] **CAL-05** [B] *(fase 2)* `inicio_semana_epidemiologica(2025, True)` — xfail (bug registrado) · `ingestao/tests/test_calendario_quebra.py`
- [x] **CAL-06** [B] *(fase 2)* `ano_semana_de_texto("２０２５０１")` (dígitos de largura total) — xfail (bug registrado) · `ingestao/tests/test_calendario_quebra.py`
- [x] **CAL-07** [B] *(fase 2)* `ano_semana_de_texto("000001")` — xfail (bug registrado) · `ingestao/tests/test_calendario_quebra.py`
- [x] **CAL-08** [B] `semana_da_data(date(9999, 12, 31))` e `date(1, 1, 1)` — xfail (bug registrado) · `ingestao/tests/test_calendario_quebra.py`
- [x] **CAL-09** [B] `semana_da_data(datetime(...))` — xfail (bug registrado) · `ingestao/tests/test_calendario_quebra.py`
- [x] **CAL-10** [B] `com_dv("٢٨٠٠٣٠")` (dígitos arábicos) — xfail (bug registrado) · `ingestao/tests/test_calendario_quebra.py`
- [x] **CAL-11** [G] Os 75 municípios de `data/catalogos/municipios_se.csv` passam no dígito verificador — passa · `ingestao/tests/test_calendario_quebra.py`

## Unitários e integração — `ingestao` — fontes, agregação e preparação (`fontes/`, `agregacao.py`, `preparacao.py`, `saida.py`)

- [x] **FON-01** [G] *(fase 2)* Propriedade de conservação em `normalizar_sinan`: `linhas_lidas == len(tabela) + soma(descartes)` — passa · `ingestao/tests/test_fontes_quebra.py`
- [x] **FON-02** [G] *(fase 2)* Mesma conservação ponta a ponta (contrato §12): `linhas_lidas − descartes da fonte − descartes da agregação… — passa · `ingestao/tests/test_fontes_quebra.py`
- [x] **FON-03** [B] *(fase 2)* `FonteSinan.obter(anos=[2025, 2025])` — xfail (bug registrado) · `ingestao/tests/test_fontes_quebra.py`
- [ ] **FON-04** [D] `agravo_codigo="A92"` — aguarda decisão da equipe
- [x] **FON-05** [G] Linha nula em `ID_MUNICIP` e de outro agravo — passa · `ingestao/tests/test_fontes_quebra.py`
- [x] **FON-06** [B] *(fase 2)* `agregar_semanal` com `municipio_codigo` inteiro (sem passar por `verificar_notificacoes`) — xfail (bug registrado) · `ingestao/tests/test_fontes_quebra.py`
- [x] **FON-07** [G] Conservação em `agregar_semanal`: `len(entrada) == contadas + soma(descartes)` — passa · `ingestao/tests/test_fontes_quebra.py`
- [x] **FON-08** [B] `municipios={}` — xfail (bug registrado) · `ingestao/tests/test_fontes_quebra.py`
- [x] **FON-09** [B] `cortar_ultimas` negativo — xfail (bug registrado) · `ingestao/tests/test_fontes_quebra.py`
- [x] **FON-10** [B] `fim` anterior a `inicio` — xfail (bug registrado) · `ingestao/tests/test_fontes_quebra.py`
- [x] **FON-11** [B] Falha entre `escrever_csv` e `escrever_metadados` quando já existe `.meta.json` de uma execução anterior — xfail (bug registrado) · `ingestao/tests/test_fontes_quebra.py`
- [x] **FON-12** [G] O `csv_sha256` do meta é igual a `sha256_arquivo(csv)` para todo arquivo de `data/datasus/` e… — passa · `ingestao/tests/test_fontes_quebra.py`
- [x] **FON-13** [B] `agora` sem fuso — xfail (bug registrado) · `ingestao/tests/test_fontes_quebra.py`
- [x] **FON-14** [G] `verificar_notificacoes` com coluna `object` misturando `str` e `int` — passa · `ingestao/tests/test_fontes_quebra.py`

## Unitários e integração — `ingestao` — catálogos, comandos e base sintética

- [x] **CMD-01** [B] `ler_agravos` com linha curta — xfail (bug registrado) · `ingestao/tests/test_comandos_quebra.py`
- [x] **CMD-02** [B] Agravos `A90` e `a90` no mesmo catálogo — xfail (bug registrado) · `ingestao/tests/test_comandos_quebra.py`
- [x] **CMD-03** [B] UF `"S1"`, `"XX"` — xfail (bug registrado) · `ingestao/tests/test_comandos_quebra.py`
- [ ] **CMD-04** [D] `popular_catalogos` com um município removido do CSV — aguarda decisão da equipe
- [x] **CMD-05** [G] `popular_catalogos` duas vezes — passa · `ingestao/tests/test_comandos_quebra.py`
- [x] **CMD-06** [B] *(fase 3)* `importar_dados` com carga `REJEITADA` — xfail (bug registrado) · `ingestao/tests/test_comandos_quebra.py`
- [x] **CMD-07** [B] `baixar_sinan --municipio 280030` (6 dígitos) — xfail (bug registrado) · `ingestao/tests/test_comandos_quebra.py`
- [x] **CMD-08** [B] `baixar_sinan --ano-inicial 2026 --ano-final 2019` — xfail (bug registrado) · `ingestao/tests/test_comandos_quebra.py`
- [x] **CMD-09** [G] `baixar_sinan` não toca no banco — passa · `ingestao/tests/test_comandos_quebra.py`
- [x] **CMD-10** [G] `gerar_base_sintetica` com `--semanas 21` e `22` — passa · `ingestao/tests/test_comandos_quebra.py`
- [x] **CMD-11** [G] Determinismo entre processos: gerar em dois subprocessos com `PYTHONHASHSEED` diferentes — passa · `ingestao/tests/test_comandos_quebra.py`
- [x] **CMD-12** [G] Invariantes da base gerada para 5 sementes: nenhum surto antes de `HISTORICO_MINIMO`; nenhum par de surtos… — passa · `ingestao/tests/test_comandos_quebra.py`
- [x] **CMD-13** [G] Os arquivos versionados em `data/sinteticos/` são regenerados byte a byte pelo comando com a mesma semente — passa · `ingestao/tests/test_comandos_quebra.py`

## Unitários e integração — `ingestao` — tela T04 (`status_cargas.py`, `views.py`)

- [x] **T04-01** [B] *(fase 3)* `origem="C:\\Users\\fulano\\dados\\x.csv"` em servidor Linux — xfail (bug registrado) · `ingestao/tests/test_comandos_quebra.py`
- [x] **T04-02** [B] `origem=""` e `origem="/"` — xfail (bug registrado) · `ingestao/tests/test_comandos_quebra.py`
- [x] **T04-03** [G] 50 e 51 cargas — passa · `ingestao/tests/test_comandos_quebra.py`
- [x] **T04-04** [G] Cargas com o mesmo `criada_em` — passa · `ingestao/tests/test_comandos_quebra.py`
- [x] **T04-05** [G] Última semana no futuro — passa · `ingestao/tests/test_comandos_quebra.py`
- [x] **T04-06** [G] `motivo_rejeicao` com `<script>` e `origem` com `"><img onerror>` — passa · `ingestao/tests/test_comandos_quebra.py`
- [x] **T04-07** [G] `status` fora das opções — passa · `ingestao/tests/test_comandos_quebra.py`
- [x] **T04-08** [G] `HEAD`, `PUT`, `DELETE` e `OPTIONS` na rota — passa para PUT/DELETE/OPTIONS; HEAD dá 405 e ficou como xfail · `ingestao/tests/test_comandos_quebra.py`
- [ ] **T04-09** [D] Usuário autenticado sem `is_staff` — aguarda decisão da equipe

## Unitários e integração — `alertas`

- [x] **ALE-01** [G] Tabela completa da máquina de estados: 3 origens × 3 destinos × `substituido` (sim/não) × valores inválidos… — passa · `alertas/tests/test_views_quebra.py`
- [x] **ALE-02** [G] *(fase 3)* Duas threads chamam `alterar_situacao` com a mesma `versao_lida` — passa · `alertas/tests/test_views_quebra.py`
- [x] **ALE-03** [G] Alerta substituído entre a leitura e o `update` — passa · `alertas/tests/test_views_quebra.py`
- [x] **ALE-04** [G] *(fase 3)* POST sem token CSRF (`Client(enforce_csrf_checks=True)`) — passa · `alertas/tests/test_views_quebra.py`
- [x] **ALE-05** [G] Observação com 501 caracteres, só espaços, com HTML — passa · `alertas/tests/test_views_quebra.py`
- [x] **ALE-06** [G] `versao` = `0`, `-1`, `abc` ou ausente — passa · `alertas/tests/test_views_quebra.py`
- [x] **ALE-07** [G] `pk` malformado na URL (`zzz`, 24 caracteres hex inexistentes, `%00`) — passa · `alertas/tests/test_views_quebra.py`
- [x] **ALE-08** [B] *(fase 3)* Filtro do painel com um parâmetro inválido (`?municipio=9999999&agravo=A90`) — xfail (bug registrado) · `alertas/tests/test_views_quebra.py`
- [x] **ALE-09** [G] `pagina` = `abc`, `0`, `-1`, `99999` — passa · `alertas/tests/test_views_quebra.py`
- [x] **ALE-10** [B] *(fase 2)* `ALERTAS_SEMANAS_RECENTES=-3` — xfail (bug registrado) · `alertas/tests/test_configuracao.py`
- [x] **ALE-11** [B] `ALERTAS_SEMANAS_RECENTES=abc` — xfail (bug registrado) · `alertas/tests/test_configuracao.py`
- [x] **ALE-12** [G] *(fase 1)* Dois alertas vigentes da mesma série e semana gravados direto no banco — passa · `alertas/tests/test_indices.py`
- [ ] **ALE-13** [D] `assinatura` com média diferindo em 4e-7 em torno do arredondamento da 6ª casa — aguarda decisão da equipe
- [x] **ALE-14** [G] `Alerta.objects.filter(...).delete()` — passa · `alertas/tests/test_views_quebra.py`
- [x] **ALE-15** [G] `montar_anomalia` para toda segunda-feira de 2000 a 2099 — passa · `alertas/tests/test_views_quebra.py`
- [x] **ALE-16** [G] Usuário desativado depois do login (sessão viva) — passa · `alertas/tests/test_views_quebra.py`
- [x] **ALE-17** [B] *(fase 2)* `ALERTAS_SEMANAS_RECENTES=` (definida e vazia), que o comentário das settings documenta como "todas as… — xfail (bug registrado) · `alertas/tests/test_configuracao.py`
- [ ] **ALE-18** [D] Corrida em que o perdedor lê depois da gravação recebe "transição inválida" em vez de "alterado por outra pessoa" — aguarda decisão da equipe

## Unitários e integração — `dashboard`

- [x] **DSH-01** [B] *(fase 2)* O município de maior volume está inativo no catálogo — xfail (bug registrado) · `dashboard/tests/test_views_quebra.py`
- [x] **DSH-02** [B] *(fase 3)* Só `?municipio=X`, sem agravo — xfail (bug registrado) · `dashboard/tests/test_consulta_quebra.py`
- [x] **DSH-03** [B] *(fase 3)* `formatar_decimal` com `nan`, `inf`, `-0.04` — xfail (bug registrado) · `dashboard/tests/test_consulta_quebra.py`
- [x] **DSH-04** [B] `0.25`: tabela (Python) × tooltip (JS `toLocaleString`) — xfail (bug registrado) · `dashboard/tests/test_consulta_quebra.py`
- [x] **DSH-05** [G] Só `inicio`, posterior ao último dado — passa · `dashboard/tests/test_consulta_quebra.py`
- [x] **DSH-06** [G] Datas extremas (`0001-01-01`, `9999-12-31`) e formato `dd/mm/aaaa` — passa · `dashboard/tests/test_consulta_quebra.py`
- [x] **DSH-07** [B] *(fase 3)* Mensagens de erro do form — xfail (bug registrado) · `dashboard/tests/test_consulta_quebra.py`
- [x] **DSH-08** [G] `para_grafico`: listas com o mesmo tamanho e `None` (nunca `NaN`) onde não há referência; o JSON é válido… — passa · `dashboard/tests/test_consulta_quebra.py`
- [x] **DSH-09** [B] `ultima_carga_aceita` com empate de `criada_em` — xfail (bug registrado) · `dashboard/tests/test_consulta_quebra.py`
- [x] **DSH-10** [G] Semana com `RegistroSemanal` e sem `ResultadoDeteccao`, e o contrário — passa · `dashboard/tests/test_consulta_quebra.py`
- [x] **DSH-11** [B] *(fase 4, achado)* Só `fim=0001-01-01` dá 500 (`OverflowError` no início padrão) — xfail (bug registrado) · `dashboard/tests/test_consulta_quebra.py`

## Unitários e integração — Configuração, infraestrutura e transversais

- [x] **INF-01** [G] `DJANGO_SECRET_KEY` ausente — xfail: era GUARDA, virou BUG (o `check` passa sem SECRET_KEY) · `config/tests/test_configuracao_quebra.py`
- [ ] **INF-02** [D] `DJANGO_DEBUG` = `1`, `yes`, `TRUE ` — aguarda decisão da equipe
- [x] **INF-03** [B] `DJANGO_ALLOWED_HOSTS="a, b"` — xfail (bug registrado) · `config/tests/test_configuracao_quebra.py`
- [x] **INF-04** [G] *(fase 3)* Toda rota fora do admin exige login — passa · `config/tests/test_seguranca_transversal.py`
- [x] **INF-05** [G] *(fase 3)* Nenhum template usa o filtro `safe`, `autoescape off` ou `mark_safe` — passa · `config/tests/test_seguranca_transversal.py`
- [x] **INF-06** [G, lento] Desempenho da importação: 10 mil linhas (20 municípios × 5 agravos × 100 semanas) — medido: 78 s, acima da sugestão de 60 s; orçamento aguarda decisão; roda com `-m lento` · `ingestao/tests/test_desempenho.py`

## Unitários e integração — critério de pronto

- [x] Todos os itens das fases 0–4 existem como teste, exceto o ING-14 (bloqueado pelo ING-15)
- [x] `pytest` passa 3× seguidas em ordem aleatória (os `lento` ficam fora por padrão)
- [x] Cobertura de ramos ≥ 90% em `estatistica.py` (100%), `validacao.py` (100%), `carga.py` (94%), `calendario.py` (96%) e `alertas/dominio.py` (100%)
- [ ] Cada DECISÃO registrada no contrato ou em ADR, com o teste correspondente

## E2E — infraestrutura (fase 0)

- [x] `requirements-e2e.txt` com `pytest-playwright` e `axe-playwright-python`
- [x] Marca `e2e` excluída do ciclo padrão (`-m 'not e2e'`)
- [x] `e2e/conftest.py` com `DJANGO_ALLOW_ASYNC_UNSAFE`, `live_server` e sessão por cookie
- [x] Fixture automática que falha em erro de JS/console, 5xx, requisição externa e diálogo
- [x] Page objects em `e2e/paginas/`
- [ ] Confirmar wheel do Playwright e do greenlet para Python 3.14
- [x] Job `e2e` na CI com trace e screenshot como artefato (em PR: só Chromium, sem `lento`)

## E2E — Autenticação e sessão

- [x] **E2E-AUT-01** [B] Gestor sem `is_staff` faz login pela tela — xfail (bug registrado) · `e2e/test_autenticacao.py`
- [x] **E2E-AUT-02** [G] Usuário staff faz login a partir de `/alertas/?situacao=todos&municipio=2800308` — passa · `e2e/test_autenticacao.py`
- [x] **E2E-AUT-03** [B] Login sem `next` (acesso direto a `/admin/login/`) — xfail (bug registrado) · `e2e/test_autenticacao.py`
- [x] **E2E-AUT-04** [B] Sessão expira (cookie `sessionid` apagado) com o detalhe do alerta aberto; o gestor envia "Registrar situação" — xfail (bug registrado) · `e2e/test_autenticacao.py`
- [x] **E2E-AUT-05** [B] Cookie `csrftoken` apagado antes do POST — xfail (bug registrado) · `e2e/test_autenticacao.py`
- [x] **E2E-AUT-06** [B] Procurar como sair da aplicação — xfail (bug registrado) · `e2e/test_autenticacao.py`
- [x] **E2E-AUT-07** [G] Usuário desativado no admin enquanto a sessão dele está aberta; ele recarrega o painel — passa · `e2e/test_autenticacao.py`
- [x] **E2E-AUT-08** [G] Anônimo acessa cada rota da navegação e `/` — passa · `e2e/test_autenticacao.py`

## E2E — T02 — Tendências (dashboard)

- [x] **E2E-DSH-01** [G] Abrir sem parâmetros com uma base carregada — passa · `e2e/test_dashboard.py`
- [x] **E2E-DSH-02** [G] Comparar, para cada semana, a cor da barra (`datasets[0].backgroundColor[i]`) com a linha "Acima do limite"… — passa · `e2e/test_dashboard.py`
- [x] **E2E-DSH-03** [G] Bloquear `chart.umd.js` com `page.route(...).abort()` — passa (aviso e tabela); o canvas que não some virou o E2E-DSH-16 (xfail) · `e2e/test_dashboard.py`
- [x] **E2E-DSH-04** [G] Entregar um `chart.umd.js` que lança exceção no construtor — passa · `e2e/test_dashboard.py`
- [x] **E2E-DSH-05** [G] Gravar todas as requisições de rede durante a navegação completa — passa · `e2e/test_dashboard.py`
- [ ] **E2E-DSH-06** [B] Tooltip da semana com média 0,25
- [ ] **E2E-DSH-07** [G] Trocar só o município e aplicar
- [x] **E2E-DSH-08** [B] Município de maior volume inativo no catálogo — xfail (bug registrado) · `e2e/test_dashboard.py`
- [x] **E2E-DSH-09** [B] Alterar o `value` de uma `<option>` pelo DOM para um código inexistente e enviar — passa (nenhum gráfico de outra série); a mensagem em inglês ficou como xfail · `e2e/test_dashboard.py`
- [ ] **E2E-DSH-09b** [G] Período invertido digitado nos campos de data
- [ ] **E2E-DSH-10** [G] Preencher datas com `fill()` no Chromium, Firefox e WebKit
- [ ] **E2E-DSH-11** [G] Aplicar filtro, depois usar Voltar e Avançar do navegador
- [ ] **E2E-DSH-12** [G] Série curta (< 9 semanas)
- [ ] **E2E-DSH-13** [G] Série só com zeros
- [x] **E2E-DSH-14** [G] Link "Ver os alertas desta série" — passa · `e2e/test_dashboard.py`
- [x] **E2E-DSH-15** [G] Tempo percebido: da navegação até o gráfico desenhado, com a base de 10 mil registros — passa; `lento` (roda com `-m "e2e and lento"`) · `e2e/test_dashboard.py`
- [x] **E2E-DSH-16** [B] *(achado)* Gráfico quebrado: `.grafico canvas { display: block }` anula o `hidden` e deixa um quadro vazio anunciado como imagem — xfail (bug registrado) · `e2e/test_dashboard.py`

## E2E — T03 — Painel e detalhe do alerta

- [x] **E2E-ALE-01** [G] Fluxo feliz: Novo → Em investigação → Encerrado pelo formulário — passa · `e2e/test_alertas.py`
- [x] **E2E-ALE-02** [G] Duas abas (dois `BrowserContext`, mesmo alerta): a aba A muda a situação, a aba B envia com a página antiga — passa com transição diferente; com a mesma transição virou o E2E-ALE-15 (xfail) · `e2e/test_alertas.py`
- [x] **E2E-ALE-03** [B] Duplo clique em "Registrar situação" — passa no Chromium: o duplo clique grava uma vez, com mensagem de sucesso; o BUG não se confirmou · `e2e/test_alertas.py`
- [x] **E2E-ALE-04** [G] Alterar `versao` pelo DOM para 999 e enviar — passa · `e2e/test_alertas.py`
- [x] **E2E-ALE-05** [G] Adicionar pelo DOM a opção `novo` num alerta "Em investigação" e enviar — passa (nada gravado); a mensagem em inglês ficou como xfail · `e2e/test_alertas.py`
- [x] **E2E-ALE-06** [G] Atualizar a página (F5) depois do POST bem-sucedido — passa · `e2e/test_alertas.py`
- [ ] **E2E-ALE-07** [G] Alerta substituído
- [ ] **E2E-ALE-08** [B] Observação com 600 caracteres colada
- [x] **E2E-ALE-09** [G] Nomes de agravo e município e observação com `<img src=x onerror=alert(1)>` — passa · `e2e/test_alertas.py`
- [ ] **E2E-ALE-10** [G] 45 alertas: navegar pelas páginas com filtro ativo
- [ ] **E2E-ALE-11** [G] `?pagina=999` e `?pagina=abc` digitados na URL
- [ ] **E2E-ALE-12** [B] Filtro com um parâmetro inválido (`?municipio=9999999&agravo=A90`)
- [ ] **E2E-ALE-13** [D] Contadores (KPIs) × lista — aguarda decisão da equipe
- [ ] **E2E-ALE-14** [D] Horários do histórico com o navegador em `America/Maceio` — aguarda decisão da equipe
- [x] **E2E-ALE-15** [B] *(achado)* Aba antiga envia a mesma transição: "Select a valid choice" em inglês, em vez de "alterado por outra pessoa" — xfail (bug registrado) · `e2e/test_alertas.py`

## E2E — T04 — Status das cargas

- [ ] **E2E-T04-01** [G] Importar um CSV inválido pelo comando e abrir a tela
- [ ] **E2E-T04-02** [B] Carga com `origem` em caminho Windows
- [ ] **E2E-T04-03** [G] `origem` com 300 caracteres sem espaço
- [ ] **E2E-T04-04** [G] 51 cargas

## E2E — Transversais: layout, acessibilidade e robustez

- [ ] **E2E-UX-01** [G] Viewport 360×740 (celular) em todas as telas
- [ ] **E2E-UX-02** [G] `color_scheme="dark"`
- [ ] **E2E-A11Y-01** [G] axe-core (WCAG 2.1/2.2 AA) em todas as telas e estados: vazio, com dados, com erro, com mensagem
- [ ] **E2E-A11Y-02** [G] Fluxo completo só com teclado: filtrar o dashboard, abrir um alerta, mudar a situação
- [ ] **E2E-A11Y-03** [B] Mensagens de sucesso e erro depois do POST
- [ ] **E2E-A11Y-04** [B] Link da tela atual na navegação
- [ ] **E2E-A11Y-05** [G] Gráfico
- [x] **E2E-ROB-01** [G] Em todos os testes: `page.on("pageerror")` e `console` com nível `error` — fixture automática em todo teste com `page` · `e2e/conftest.py`
- [x] **E2E-ROB-02** [G] Em todos os testes: respostas 5xx — fixture automática em todo teste com `page` · `e2e/conftest.py`
- [ ] **E2E-ROB-03** [G] Zoom de texto 200% (`device_scale_factor` + CSS)

## E2E — jornada ponta a ponta

- [x] Catálogos → importação → login pela tela → gráfico → alerta → investigação → reimportação corrigida → alerta substituído → T04 — passa; `lento` · `e2e/test_jornada.py`

## E2E — critério de pronto

- [x] Fases 0–3 implementadas; BUG com `xfail(strict=True, reason="E2E-…")`
- [ ] `pytest -m e2e` passa 5× seguidas, sem retry, nos três navegadores
- [ ] Toda tela com ao menos um teste axe, sem `serious`/`critical` fora dos BUG registrados
- [x] Falhas na CI publicam trace e screenshot
- [ ] Itens DECISÃO respondidos antes do teste correspondente
