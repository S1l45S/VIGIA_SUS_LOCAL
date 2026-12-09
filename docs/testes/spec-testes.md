# Spec de testes unitários e de integração — VigiaSUS Local

**Status:** proposta para revisão da equipe
**Branch de referência:** `pb02-deteccao-estatistica` (a partir de `d400c4c`)
**Última revisão:** 04/12/2026

## 1. Objetivo e postura

Esta spec define a próxima leva de testes do projeto. O objetivo não é confirmar que o
caminho feliz funciona, porque os ~190 testes atuais já fazem isso razoavelmente bem.
O objetivo é **procurar entradas, estados e sequências que façam o sistema mentir**:
aceitar dado errado, gravar meia carga, emitir (ou deixar de emitir) alerta, mostrar
número diferente do calculado, ou vazar informação.

Cada caso abaixo nasceu de uma pergunta do tipo "o que acontece se…", feita na leitura
do código. Antes de escrever a spec, as hipóteses sobre funções puras foram **executadas**
numa sonda (seção 3). As que dependem do MongoDB estão marcadas como hipótese até serem
rodadas contra o banco.

Regras do jogo:

1. **Um teste prova uma afirmação.** O nome diz o comportamento esperado, em português,
   no padrão do projeto (`test_<comportamento_esperado>`).
2. **O oráculo é independente do código testado.** Para estatística, compare com
   `statistics.fmean`/`statistics.pstdev`. Para o calendário, use datas oficiais fixas e
   propriedades (ida e volta, consecutividade). Nunca recalcule o esperado chamando a
   própria função.
3. **Bug encontrado vira teste vermelho marcado**, não teste ajustado ao bug:
   `@pytest.mark.xfail(strict=True, reason="BUG-ING-03: ...")`. Quando alguém corrigir,
   o `strict=True` faz o teste falhar como XPASS e obriga a remover a marca.
4. **Comportamento que depende de decisão de produto** (marcado `DECISÃO`) não ganha
   teste antes da decisão. Registre a decisão no contrato (`docs/ingestao/contrato-csv.md`)
   e então escreva o teste.
5. **Nada de rede.** Fontes externas entram por injeção (`FonteSinan(baixar=...)`,
   `FonteEmMemoria`) ou `monkeypatch` de `baixar_sinan_pysus`.

## 2. Classificação e convenções

| Camada | O que é | Banco | Onde fica | Marca |
|---|---|---|---|---|
| Unitário | Função pura: estatística, calendário, IBGE, validação de linha, domínio do alerta, normalização do SINAN, agregação, backtest | Não | `<app>/tests/test_<modulo>.py` | nenhuma |
| Propriedade | Invariantes sobre muitas entradas geradas | Não | junto do unitário | `propriedade` |
| Integração | Serviço + MongoDB real (replica set, por causa das transações) | Sim | `<app>/tests/test_<fluxo>.py` | `django_db` + `integracao` |
| Contrato HTTP | View pelo `Client`: autenticação, método, CSRF, status, contexto | Sim | `<app>/tests/test_views.py` | `django_db` |
| Desempenho | Orçamentos de tempo (RNF001) | Sim | `test_desempenho.py` | `lento` |

Convenções que já existem e devem ser mantidas:

- `pytest` + `pytest-django`, fixtures por app em `conftest.py` (`banco_limpo`,
  `cliente_logado`, `criar_serie`, `anomalia`).
- Dados de série montados a partir de `SEGUNDA_INICIAL = date(2025, 1, 6)`.
- Fontes falsas em `ingestao/tests/fontes_falsas.py`.
- Teste puro **não** recebe `db`. Se precisa de banco, é integração.

## 3. Inventário de pontos de quebra

Legenda da evidência:

- **✅ sonda**: executado durante a investigação; o resultado está na coluna "Observado".
- **📖 código**: comportamento lido direto no código, sem ambiguidade.
- **❓ Mongo**: depende do banco ou de transação; confirmar ao implementar.

Legenda do resultado esperado do teste:

- **GUARDA**: hoje funciona; o teste protege contra regressão.
- **BUG**: hoje está errado; o teste entra com `xfail(strict=True)`.
- **DECISÃO**: precisa de definição antes do teste.

### 3.1 `deteccao` — estatística (`deteccao/services/estatistica.py`)

| ID | Ataque | Evidência | Observado | Esperado | Tipo |
|---|---|---|---|---|---|
| DET-01 | `calcular_referencias` comparada a `statistics.fmean`/`pstdev` em centenas de janelas aleatórias de inteiros ≥ 0 | — | — | Igual com `math.isclose(rel_tol=1e-12)` | GUARDA |
| DET-02 | Invariantes: `limite ≥ média`; somar `c` a todos os valores desloca média e limite em `c` e mantém σ; multiplicar por `k>0` multiplica média, σ e limite | — | — | Valem para qualquer janela | GUARDA |
| DET-03 | Fronteira estrita: observado **igual** ao limite, limite + 1e-9, limite − 1e-9 | 📖 | `>` estrito | Só o maior que o limite é anomalia | GUARDA |
| DET-04 | Histórico só de zeros e semana atual = 1 | ✅ sonda | `anomalia=True` (σ=0 ⇒ limite 0) | Documentar: 1 caso após 8 zeros vira alerta. Agravo raro gera alerta com 1 caso | DECISÃO |
| DET-05 | Valores `numpy.int64` (o que sai de pandas) na janela | ✅ sonda | `ValueError: números finitos` | Aceitar inteiros numpy ou converter na borda | BUG |
| DET-06 | Valores negativos no histórico | ✅ sonda | aceita; limite −5 | Rejeitar: contagem negativa não existe | BUG |
| DET-07 | Valores finitos enormes (`1e308`) | ✅ sonda | média e limite `inf` | Rejeitar ou não estourar; nunca persistir `inf` | BUG |
| DET-08 | Entrada como gerador (`(x for x in ...)`) | ✅ sonda | funciona | Continua funcionando | GUARDA |
| DET-09 | `quantidade` da semana **atual** `None` ou `"30"` | ✅ sonda | `TypeError` cru (o histórico é validado, a semana atual não) | `ValueError` com agravo, município e semana na mensagem | BUG |
| DET-10 | `quantidade` atual negativa | ✅ sonda | classificada como "normal" | `ValueError` | BUG |
| DET-11 | Série com `date` e `datetime` misturados | ✅ sonda | `TypeError: can't compare` | Rejeitar com mensagem clara, ou normalizar para `date` | BUG |
| DET-12 | `agravo_codigo` com espaço (`"A90 "`) vira outra série | ✅ sonda | 2 séries | A detecção não normaliza; o teste prova que a ingestão sempre entrega o código sem espaços (ver ING-05) | GUARDA |
| DET-13 | Semanas fora de ordem na entrada | 📖 | ordena | Mesmo resultado que a entrada ordenada | GUARDA |
| DET-14 | Lacuna no meio: 8 semanas, buraco, 8 semanas, mais 1 | 📖 | volta a avaliar só após 8 contíguas | Contar exatamente quais semanas aparecem | GUARDA |
| DET-15 | Lacuna de 6 dias (semana que não começa na segunda) | 📖 | trata como lacuna | Lacuna, sem resultado | GUARDA |
| DET-16 | `janela` = `True`, `0`, `-1`, `8.0`, `"8"` | ✅ sonda (`True`) | `ValueError` | `ValueError` em todos | GUARDA |
| DET-17 | `janela` maior que a série | 📖 | `[]` | `[]` sem erro | GUARDA |
| DET-18 | Ordem da saída com 3 agravos × 2 municípios embaralhados | 📖 | ordena por (agravo, município, data) | Ordem determinística | GUARDA |
| DET-19 | `persistir=True` com a série A válida e a série B com semana duplicada, fora de transação | 📖 + ❓ | A é gravada antes do erro de B | Nada gravado, ou o comportamento parcial documentado | BUG |
| DET-20 | Reprocessar depois de **remover** um `RegistroSemanal` do meio da série | 📖 + ❓ | `ResultadoDeteccao` das semanas que perderam histórico continua no banco (nunca é apagado) | Resultado sem histórico some, ou é marcado inválido | DECISÃO |
| DET-21 | Rodar `processar_series()` duas vezes e conferir `calculado_em` e a contagem | ❓ | — | Contagem igual; nenhuma duplicata (índice único) | GUARDA |
| DET-22 | Inserir `ResultadoDeteccao` duplicado direto no banco | ❓ | — | `IntegrityError` (prova que o índice único existe no Mongo) | GUARDA |

### 3.2 `deteccao` — backtest (`deteccao/services/backtest.py` e `backtest_sintetico`)

| ID | Ataque | Evidência | Observado | Esperado | Tipo |
|---|---|---|---|---|---|
| BKT-01 | `semanas_afetadas` vazio ou com `;` no fim | ✅ sonda | `ValueError: not enough values to unpack` | Mensagem que cite o `surto_id` | BUG |
| BKT-02 | `surto_id` repetido | ✅ sonda | o segundo sobrescreve o primeiro; o total de surtos cai | Rejeitar ID repetido | BUG |
| BKT-03 | Rótulos de semana fora de ordem (`2025-W12;2025-W10`) | 📖 | "2 primeiras" usa a ordem do texto | Ordenar antes de cortar `[:2]` | BUG |
| BKT-04 | Surto que começa dentro das 8 primeiras semanas (sem histórico) | 📖 | conta no denominador e nunca é detectável | Excluir do denominador ou reportar à parte | DECISÃO |
| BKT-05 | Base e surtos vazios | ✅ sonda | `atende_obj02=False`, sem exceção | Igual | GUARDA |
| BKT-06 | `media_movel` NaN ou negativa (fora de todas as faixas) | 📖 | some de `por_faixa` | A soma das faixas é igual a `geral` (invariante) | GUARDA |
| BKT-07 | Nome de agravo com `|` no relatório Markdown | 📖 | quebra a tabela | Escapar `|` | BUG |
| BKT-08 | `nomes_agravos` sem o código, na seção "Surtos não detectados" | 📖 | imprime `None` (as outras seções usam o código) | Usar o código como nas outras seções | BUG |
| BKT-09 | Comando com `--janela 0` ou sem o `.meta.json` | 📖 | `ValueError` / `FileNotFoundError` cru | `CommandError` | BUG |
| BKT-10 | Invariante: `falsos_positivos ≤ alertas` e `semanas_normais ≤ semanas_avaliadas`, por agravo e por faixa | — | — | Vale sempre | GUARDA |

### 3.3 `ingestao` — validação e carga do CSV (`validacao.py`, `carga.py`)

| ID | Ataque | Evidência | Observado | Esperado | Tipo |
|---|---|---|---|---|---|
| ING-01 | Coluna proibida com outra caixa ou espaço: `CPF`, ` cpf`, `Nome_Paciente` | ✅ sonda | **aceita** | Rejeitar, comparando sem caixa e sem espaços (LGPD, contrato §5) | BUG |
| ING-02 | Colunas pessoais fora da lista: `nome_mae`, `endereco`, `telefone` | ✅ sonda (`nome_mae`) | aceita | O contrato §4.1 pede política explícita: rejeitar colunas inesperadas | DECISÃO |
| ING-03 | Linha com o mesmo (agravo, município, ano, semana) duas vezes no arquivo | 📖 | as duas contam como válidas; a última vence em silêncio | Contrato §4.3: rejeitar as linhas conflitantes ou o arquivo | BUG |
| ING-04 | Contagem em dígitos arábicos (`"١٠"`), `"+7"`, `"1_000"`, `" 12 "` | ✅ sonda | todas aceitas por `int()` | Aceitar só `^\d+$` ASCII depois do `strip` | BUG |
| ING-05 | Códigos com espaço, tab ou NBSP (`"A90\u00a0"`) | 📖 | `strip()` remove o NBSP; tab também | Gravados sem espaços; a série não se divide | GUARDA |
| ING-06 | Contagem `10**20` | ✅ sonda (validação) + ❓ | passa na validação; o Mongo deve estourar no `int64` dentro da transação | Rejeitar a linha na validação, com teto explícito | BUG |
| ING-07 | Colunas reordenadas + linha curta: `agravo_nome` vira `None` | ✅ sonda | `validar_registro` passa e `carga.py:56` faz `None.strip()` → `AttributeError`, que não é capturado: a importação quebra sem gravar `CargaDeDados` | Linha rejeitada com motivo | BUG |
| ING-08 | Byte NUL dentro de um campo | ✅ sonda | lido como texto (`"De\x00ngue"`) | Linha rejeitada (o nome não bate) e motivo legível | GUARDA |
| ING-09 | Campo maior que `csv.field_size_limit()` | 📖 | `csv.Error` não é capturado (só `OSError`, `UnicodeError`, `ErroEsquemaCSV`) | Carga `REJEITADA` com motivo | BUG |
| ING-10 | Arquivo Latin-1 com acento | 📖 | `UnicodeDecodeError` → `REJEITADA` | `REJEITADA`; contadores coerentes | GUARDA |
| ING-11 | Arquivo com `;` como separador | 📖 | uma única coluna → "Colunas obrigatórias ausentes" | Igual, com motivo claro | GUARDA |
| ING-12 | Nome com outra normalização Unicode (NFD × NFC: `São Cristóvão`) | 📖 | "Nome do município divergente" | Comparar em NFC | BUG |
| ING-13 | Nome em outra caixa (`ARACAJU`) | 📖 | rejeitado | Definir se a comparação ignora caixa | DECISÃO |
| ING-14 | Linhas em branco e campos entre aspas com quebra de linha | 📖 | `numero = enumerate(start=2)` não acompanha `leitor.line_num` | O número de linha informado bate com a linha real do arquivo. **Bloqueado pelo ING-15:** o número da linha não é gravado em lugar nenhum, então não há o que conferir de fora | BUG |
| ING-15 | Rejeições por linha | 📖 | ficam só na lista `rejeicoes` e se perdem; a carga guarda só a contagem | Contrato §6.7: gravar número da linha e motivo | BUG |
| ING-16 | Carga com 1 linha válida e 99 rejeitadas | 📖 | `ACEITA` | Contrato §6: não declarar a carga concluída integralmente com rejeições | DECISÃO |
| ING-17 | Falha **injetada** em `processar_series` (via `monkeypatch`) durante a carga | ❓ | — | Nenhum `RegistroSemanal`, `ResultadoDeteccao` ou `Alerta` novo; uma única `CargaDeDados` `REJEITADA` com o motivo; a exceção sobe | GUARDA (prioridade máxima: promessa do README, sem teste hoje) |
| ING-18 | Mesma injeção em `sincronizar_alertas` | ❓ | — | Mesmo resultado do ING-17 | GUARDA |
| ING-19 | Falha injetada no meio do laço de `update_or_create`, na 500ª linha | ❓ | — | Nenhum registro das 499 anteriores permanece | GUARDA |
| ING-20 | Reimportar o arquivo com uma contagem **menor** | ❓ | `RegistroSemanal` e `ResultadoDeteccao` atualizados; o alerta antigo vira obsoleto, mas `importar_csv` descarta `res.obsoletos` | O gestor tem algum sinal de que o alerta perdeu a base | DECISÃO |
| ING-21 | Reimportar idêntico: `carga_id` dos registros passa a apontar para a nova carga | 📖 | a carga antiga continua dizendo "N válidos" | Definir a rastreabilidade (contrato §4.3) | DECISÃO |
| ING-22 | Duas importações concorrentes da mesma série (threads) | ❓ | possível `WriteConflict` | Uma `ACEITA` e outra `REJEITADA`, ou ambas `ACEITA` sem duplicata; nunca uma meia carga | GUARDA |
| ING-23 | Agravo ou município desativado (`ativo=False`) | 📖 | linha rejeitada "não cadastrado" | Igual; a mensagem distingue "inativo" de "inexistente" | DECISÃO |
| ING-24 | Caminho que é diretório | 📖 | `IsADirectoryError` (`OSError`) → `REJEITADA` | Igual | GUARDA |
| ING-25 | Invariante: `registros_lidos == registros_validos + registros_rejeitados` em toda carga, inclusive nas rejeitadas por exceção | 📖 | no caminho de exceção `validos=0` e `rejeitados=len(rejeicoes)`, então a soma não fecha | Fechar a conta ou documentar o significado | BUG |

### 3.4 `ingestao` — calendário e IBGE (`calendario.py`, `ibge.py`)

| ID | Ataque | Evidência | Observado | Esperado | Tipo |
|---|---|---|---|---|---|
| CAL-01 | Propriedade: para toda SE de 2000 a 2099, `semana_iso_equivalente` é única e consecutiva | ✅ sonda | 5218 semanas, únicas e consecutivas | Igual | GUARDA |
| CAL-02 | Propriedade: ida e volta SE → segunda ISO → `semana_da_data(segunda − 1)` volta à mesma SE | ✅ sonda | vale para os 100 anos | Igual | GUARDA |
| CAL-03 | Tabela oficial: anos de 53 SE e início da SE 1 em anos-chave | ✅ sonda (de 2000 a 2030, o código dá 53 SE em 2003, 2008, 2014, 2020 e 2025; SE1/2025 começa em 29/12/2024) | — | Conferir contra o calendário oficial do Ministério da Saúde e fixar a tabela no teste | GUARDA |
| CAL-04 | `inicio_semana_epidemiologica(2025, 1.5)` | ✅ sonda | devolve **quarta-feira** 01/01/2025 | `TypeError`/`ValueError`: semana precisa ser `int` | BUG |
| CAL-05 | `inicio_semana_epidemiologica(2025, True)` | ✅ sonda | trata como semana 1 | Rejeitar `bool` | BUG |
| CAL-06 | `ano_semana_de_texto("２０２５０１")` (dígitos de largura total) | ✅ sonda | aceito como (2025, 1) | Aceitar só ASCII (`[0-9]` ou `re.ASCII`) | BUG |
| CAL-07 | `ano_semana_de_texto("000001")` | ✅ sonda | `OverflowError` cru | `ValueError` com a mensagem do formato | BUG |
| CAL-08 | `semana_da_data(date(9999, 12, 31))` e `date(1, 1, 1)` | ✅ sonda | `ValueError: year 10000 is out of range` | `ValueError` com a mensagem do módulo | BUG (baixo) |
| CAL-09 | `semana_da_data(datetime(...))` | ✅ sonda | `TypeError: can't compare` | Aceitar e usar `.date()`, ou rejeitar com mensagem clara | BUG |
| CAL-10 | `com_dv("٢٨٠٠٣٠")` (dígitos arábicos) | ✅ sonda | devolve `'٢٨٠٠٣٠8'`, um código misto que vai para o catálogo | Aceitar só ASCII | BUG |
| CAL-11 | Todos os municípios de `data/catalogos/municipios_se.csv` passam no dígito verificador (hoje o arquivo tem só Aracaju, não 75) | ✅ teste | — | Todos válidos (oráculo: lista oficial do IBGE) | GUARDA |

### 3.5 `ingestao` — fontes, agregação e preparação (`fontes/`, `agregacao.py`, `preparacao.py`, `saida.py`)

| ID | Ataque | Evidência | Observado | Esperado | Tipo |
|---|---|---|---|---|---|
| FON-01 | Propriedade de conservação em `normalizar_sinan`: `linhas_lidas == len(tabela) + soma(descartes)` | ✅ sonda (5 = 5) | vale | Vale para qualquer DataFrame gerado | GUARDA |
| FON-02 | Mesma conservação ponta a ponta (contrato §12): `linhas_lidas − descartes da fonte − descartes da agregação == notificacoes_contadas` | 📖 | — | Vale | GUARDA |
| FON-03 | `FonteSinan.obter(anos=[2025, 2025])` | ✅ sonda | **conta tudo em dobro** (3 → 6) | Rejeitar ou remover anos repetidos | BUG |
| FON-04 | `agravo_codigo="A92"` | ✅ sonda | captura chikungunya (A920) **e** zika (A928) | Exigir código do catálogo, ou documentar que o prefixo é ambíguo | DECISÃO |
| FON-05 | Linha nula em `ID_MUNICIP` **e** de outro agravo | 📖 | contada como `campo_nulo`, não como `agravo_diferente` | Documentar a ordem dos filtros; o teste fixa a ordem | GUARDA |
| FON-06 | `agregar_semanal` com `municipio_codigo` inteiro (sem passar por `verificar_notificacoes`) | ✅ sonda | **0 notificações**; o descarte é contado como `municipio_fora_do_recorte`, embora o município esteja no recorte: a conta fecha, mas o motivo engana | Erro de tipo antes de agregar | BUG |
| FON-07 | Conservação em `agregar_semanal`: `len(entrada) == contadas + soma(descartes)` | 📖 | — | Vale | GUARDA |
| FON-08 | `municipios={}` | 📖 | tabela vazia; CSV só com cabeçalho; a importação depois rejeita "Nenhum registro válido" | `preparar_csv` falha antes de escrever | BUG |
| FON-09 | `cortar_ultimas` negativo | 📖 | estende o período para depois do fim da fonte, preenchido com zeros | Rejeitar `< 0` | BUG |
| FON-10 | `fim` anterior a `inicio` | 📖 | o erro só aparece **depois** do download | Validar antes de chamar a fonte (a fonte falsa conta as chamadas) | BUG |
| FON-11 | Falha entre `escrever_csv` e `escrever_metadados` quando já existe `.meta.json` de uma execução anterior | 📖 | CSV novo com meta velho: o `csv_sha256` não bate | Escrita atômica (arquivo temporário + `rename`), ou apagar o meta antes | BUG |
| FON-12 | O `csv_sha256` do meta é igual a `sha256_arquivo(csv)` para todo arquivo de `data/datasus/` e `data/sinteticos/` | 📖 | — | Igual (pega CSV editado à mão) | GUARDA |
| FON-13 | `agora` sem fuso | 📖 | `extraido_em` sem offset | Exigir datetime com fuso | BUG (baixo) |
| FON-14 | `verificar_notificacoes` com coluna `object` misturando `str` e `int` | ❓ pandas 3 | — | `ErroContratoFonte` | GUARDA |

### 3.6 `ingestao` — catálogos, comandos e base sintética

| ID | Ataque | Evidência | Observado | Esperado | Tipo |
|---|---|---|---|---|---|
| CMD-01 | `ler_agravos` com linha curta | ✅ sonda | `AttributeError` cru; o comando não converte em `CommandError` | `ErroCatalogo` com o número da linha | BUG |
| CMD-02 | Agravos `A90` e `a90` no mesmo catálogo | ✅ sonda | os dois aceitos | Rejeitar duplicata ignorando a caixa | BUG |
| CMD-03 | UF `"S1"`, `"XX"` | 📖 | aceita (só confere o tamanho) | Aceitar só as 27 UFs | BUG (baixo) |
| CMD-04 | `popular_catalogos` com um município removido do CSV | 📖 | continua `ativo=True` para sempre | Desativar o que saiu, ou documentar | DECISÃO |
| CMD-05 | `popular_catalogos` duas vezes | 📖 | `update_or_create` | Contagens iguais; idempotente | GUARDA |
| CMD-06 | `importar_dados` com carga `REJEITADA` | 📖 | imprime erro e **sai com código 0** | Contrato §6.9: código de saída ≠ 0 (`CommandError`) | BUG |
| CMD-07 | `baixar_sinan --municipio 280030` (6 dígitos) | 📖 | "Nenhum município no recorte. Rode popular_catalogos" (enganoso) | Normalizar com `com_dv` ou dizer que o código é inválido | BUG |
| CMD-08 | `baixar_sinan --ano-inicial 2026 --ano-final 2019` | 📖 | `CommandError("Falha ao preparar a carga: Informe ao menos um ano.")` | Mensagem sobre o intervalo invertido, antes de qualquer consulta | BUG (baixo) |
| CMD-09 | `baixar_sinan` não toca no banco | 📖 | — | `CargaDeDados`, `RegistroSemanal` e `ResultadoDeteccao` com contagem inalterada (com `baixar_sinan_pysus` trocado por fonte falsa) | GUARDA |
| CMD-10 | `gerar_base_sintetica` com `--semanas 21` e `22` | 📖 | 21 recusa, 22 aceita | Fronteira exata | GUARDA |
| CMD-11 | Determinismo entre processos: gerar em dois subprocessos com `PYTHONHASHSEED` diferentes | 📖 | `_rng` usa sha256 | SHA-256 dos arquivos idêntico (RNF005) | GUARDA |
| CMD-12 | Invariantes da base gerada para 5 sementes: nenhum surto antes de `HISTORICO_MINIMO`; nenhum par de surtos da mesma série a menos de `INTERVALO_ENTRE_SURTOS`; `len(semanas_afetadas) == duracao_semanas`; `casos_observados_no_periodo` bate com a soma da base | 📖 | — | Vale | GUARDA |
| CMD-13 | Os arquivos versionados em `data/sinteticos/` são regenerados byte a byte pelo comando com a mesma semente | 📖 | — | Iguais; se o gerador mudar, `VERSAO_GERADOR` muda junto | GUARDA |

### 3.7 `ingestao` — tela T04 (`status_cargas.py`, `views.py`)

| ID | Ataque | Evidência | Observado | Esperado | Tipo |
|---|---|---|---|---|---|
| T04-01 | `origem="C:\\Users\\fulano\\dados\\x.csv"` em servidor Linux | 📖 | `Path(...).name` devolve o caminho inteiro: **vaza o caminho e o usuário** | Mostrar só `x.csv` (`PureWindowsPath` ou corte em `/` e `\`) | BUG |
| T04-02 | `origem=""` e `origem="/"` | 📖 | `""` e `"/"` | Exibir "—" | BUG (baixo) |
| T04-03 | 50 e 51 cargas | 📖 | `historico_limitado` só com 51 | Fronteira exata; a lista tem 50 | GUARDA |
| T04-04 | Cargas com o mesmo `criada_em` | 📖 | desempate por `-pk` | Ordem estável | GUARDA |
| T04-05 | Última semana no futuro | 📖 | `max(..., 0)` | Defasagem 0, nunca negativa | GUARDA |
| T04-06 | `motivo_rejeicao` com `<script>` e `origem` com `"><img onerror>` | 📖 | autoescape | Escapado no HTML | GUARDA |
| T04-07 | `status` fora das opções | 📖 | o rótulo cai no valor bruto | Exibe sem 500 | GUARDA |
| T04-08 | `HEAD`, `PUT`, `DELETE` e `OPTIONS` na rota | 📖 | `require_GET` | 405 em todos, menos `HEAD` | GUARDA |
| T04-09 | Usuário autenticado sem `is_staff` | 📖 | Acessa pela autenticação própria | Login não exige `is_staff`; Gestor acessa alertas, Operador só dashboard e status de cargas | GUARDA |

### 3.8 `alertas`

| ID | Ataque | Evidência | Observado | Esperado | Tipo |
|---|---|---|---|---|---|
| ALE-01 | Tabela completa da máquina de estados: 3 origens × 3 destinos × `substituido` (sim/não) × valores inválidos (`""`, `None`, `"NOVO"`, `" novo"`) | 📖 | — | Só TR-02, TR-03 e TR-04 passam; o resto levanta a exceção certa | GUARDA |
| ALE-02 | Duas threads chamam `alterar_situacao` com a mesma `versao_lida` | ❓ | filtro por `versao` | Exatamente 1 sucesso e 1 `ConflitoDeVersao`; o histórico ganha 1 entrada | GUARDA |
| ALE-03 | Alerta substituído **entre** a leitura e o `update` | ❓ | o `update` com `substituido=False` devolve 0 → `ConflitoDeVersao` | Nada gravado; a mensagem pode ser a de conflito | GUARDA |
| ALE-04 | POST sem token CSRF (`Client(enforce_csrf_checks=True)`) | 📖 | middleware ativo | 403; nada gravado | GUARDA |
| ALE-05 | Observação com 501 caracteres, só espaços, com HTML | 📖 | o form recusa 501; espaços viram `""`; HTML escapado | Igual | GUARDA |
| ALE-06 | `versao` = `0`, `-1`, `abc` ou ausente | 📖 | o form recusa | Mensagem de erro; nada gravado | GUARDA |
| ALE-07 | `pk` malformado na URL (`zzz`, 24 caracteres hex inexistentes, `%00`) | 📖 | 404 | 404 em GET e POST; nunca 500 | GUARDA |
| ALE-08 | Filtro do painel com **um** parâmetro inválido (`?municipio=9999999&agravo=A90`) | 📖 | o form fica inválido, `filtros={}` e o painel lista **todos** os alertas abertos, ignorando também o agravo válido | Mostrar erro e nenhuma lista, ou aplicar os filtros válidos | BUG |
| ALE-09 | `pagina` = `abc`, `0`, `-1`, `99999` | 📖 | `get_page` | 200, página válida | GUARDA |
| ALE-10 | `ALERTAS_SEMANAS_RECENTES=-3` | 📖 | `int("-3") or None` dá −3, que é verdadeiro; `desde` cai no futuro e **nenhum alerta é emitido** | Rejeitar valor negativo ao carregar as settings | BUG |
| ALE-11 | `ALERTAS_SEMANAS_RECENTES=abc` | 📖 | `ValueError` ao importar as settings | Mensagem clara ao iniciar | BUG (baixo) |
| ALE-12 | Dois alertas vigentes da mesma série e semana gravados direto no banco | ❓ | índice parcial `uq_alerta_vigente_serie_semana` | `IntegrityError` (prova que o índice parcial existe no Mongo) | GUARDA |
| ALE-13 | `assinatura` com média diferindo em 4e-7 em torno do arredondamento da 6ª casa | 📖 | pode criar um substituto por ruído de ponto flutuante | Documentar a tolerância; o teste fixa o comportamento | DECISÃO |
| ALE-14 | `Alerta.objects.filter(...).delete()` | 📖 | **apaga** (a proteção existe só em `Model.delete`) | Garantir que nenhuma rota, admin ou comando chame isso: varrer `urlpatterns` e `admin.site._registry` | GUARDA |
| ALE-15 | `montar_anomalia` para toda segunda-feira de 2000 a 2099 | 📖 | — | (ano_epi, semana_epi) igual ao `rotulo_semana` do dashboard: os dois módulos concordam | GUARDA |
| ALE-16 | Usuário desativado depois do login (sessão viva) | 📖 | o backend devolve anônimo | Redireciona para o login; nada gravado | GUARDA |
| ALE-17 | `ALERTAS_SEMANAS_RECENTES=` (definida e vazia), que o comentário das settings documenta como "todas as anomalias" | ✅ teste | `int("")` → `ValueError`: a aplicação **não sobe** | Vazio equivale a 0 (todas) | BUG |
| ALE-18 | Corrida de dois gestores em que o perdedor lê o alerta **depois** da gravação do vencedor | ✅ teste | Recusado com `TransicaoInvalida` ("Encerrado → Em investigação"), porque a transição é conferida antes da versão (SEQ-07); nada é gravado | A integridade está garantida. A mensagem pode confundir quem viu o alerta como "Novo"; avaliar trocar pela de conflito quando a situação lida pela tela difere da atual | DECISÃO |

### 3.9 `dashboard`

| ID | Ataque | Evidência | Observado | Esperado | Tipo |
|---|---|---|---|---|---|
| DSH-01 | O município de maior volume está **inativo** no catálogo | 📖 | `selecao_inicial` o escolhe, o `ChoiceField` o recusa e o painel abre com erro já na primeira visita | `selecao_inicial` só considera o catálogo ativo | BUG |
| DSH-02 | Só `?municipio=X`, sem agravo | 📖 | o agravo vem do município de **maior volume**, não de X | Agravo de maior volume **dentro de X** | BUG |
| DSH-03 | `formatar_decimal` com `nan`, `inf`, `-0.04` | ✅ sonda | `"nan"`, `"inf"`, `"-0,0"` | `"—"` para não finito; `"0,0"` sem sinal | BUG |
| DSH-04 | `0.25`: tabela (Python) × tooltip (JS `toLocaleString`) | ✅ sonda (Python dá `"0,2"`) | o JS mostra `"0,3"` | A tabela e o gráfico mostram o mesmo número | BUG (baixo) |
| DSH-05 | Só `inicio`, posterior ao último dado | 📖 | série vazia, sem aviso | Aviso de "sem dados no período" | GUARDA |
| DSH-06 | Datas extremas (`0001-01-01`, `9999-12-31`) e formato `dd/mm/aaaa` | 📖 | o formato errado vira erro no form | 200 em todos; nunca 500 | GUARDA |
| DSH-07 | Mensagens de erro do form | 📖 | `LANGUAGE_CODE="en-us"`: "Select a valid choice" numa interface em pt-BR | Mensagens em português (`pt-br`) | BUG |
| DSH-08 | `para_grafico`: listas com o mesmo tamanho e `None` (nunca `NaN`) onde não há referência; o JSON é válido para `JSON.parse` | 📖 | — | Igual | GUARDA |
| DSH-09 | `ultima_carga_aceita` com empate de `criada_em` | 📖 | sem desempate por `-pk` (T04 tem) | Mesma regra da T04 | BUG (baixo) |
| DSH-10 | Semana com `RegistroSemanal` e sem `ResultadoDeteccao`, e o contrário | 📖 | o ponto sai sem banda; resultado órfão é ignorado | Igual; o resultado órfão não aparece | GUARDA |
| DSH-11 | Só `fim=0001-01-01`, sem `inicio` (achado na fase 4) | ✅ teste | `resolver_periodo` calcula `fim − 51 semanas` → `OverflowError` → 500 | 200, com o início limitado a `date.min` ou erro no form | BUG (baixo) |

### 3.10 Configuração, infraestrutura e transversais

| ID | Ataque | Evidência | Observado | Esperado | Tipo |
|---|---|---|---|---|---|
| INF-01 | `DJANGO_SECRET_KEY` ausente | ✅ teste | `manage.py check` **passa**; o `ImproperlyConfigured` só aparece quando algo lê a chave (sessão, login), como 500 | `manage.py check` falha com mensagem clara | BUG |
| INF-02 | `DJANGO_DEBUG` = `1`, `yes`, `TRUE ` | 📖 | só `true` (sem espaços) liga | Documentar ou aceitar os sinônimos | DECISÃO |
| INF-03 | `DJANGO_ALLOWED_HOSTS="a, b"` | 📖 | `" b"` com espaço não casa | `strip` em cada item | BUG (baixo) |
| INF-04 | Toda rota fora do admin exige login | 📖 | — | Teste gerado a partir de `get_resolver()`: toda URL nomeada responde 302 para o login quando anônima | GUARDA |
| INF-05 | Nenhum template exibe `{{ ...|safe }}` ou `autoescape off` com dado do banco | 📖 | — | Teste estático por `grep` nos templates | GUARDA |
| INF-06 | Desempenho da importação: 10 mil linhas (20 municípios × 5 agravos × 100 semanas) | ✅ teste | **78 s** numa máquina de desenvolvimento (2 consultas de catálogo por linha + upsert + detecção por série) | Orçamento de tempo definido (sugestão: < 60 s no CI); hoje acima | `lento`, DECISÃO |

## 4. Problemas na infraestrutura de testes atual

Precisam ser resolvidos **antes** dos casos acima, porque afetam a confiança em todos.

1. **Isolamento: era uma suspeita e não se confirmou.** O `django_mongodb_backend`
   declara `supports_transactions = False` para o Django, então o pytest-django isola
   cada teste com **flush** do banco (semântica de `TransactionTestCase`). Um teste de
   sonda provou que nada vaza entre testes, nem no modo `transaction=True`, e a suíte
   passa em ordem aleatória. As três cópias de `banco_limpo` que apagavam coleções à mão
   eram redundantes: foram trocadas por uma única fixture no `conftest.py` da raiz.
   Consequência útil: o `atomic()` do backend abre uma transação **real** do MongoDB,
   independente do teste, então os testes de "tudo ou nada" funcionam com `django_db`
   comum.
2. **Sem configuração do pytest.** Hoje é preciso passar `--ds=config.settings`. Falta
   registrar marcas. Proposta para um `pyproject.toml`:

   ```toml
   [tool.pytest.ini_options]
   DJANGO_SETTINGS_MODULE = "config.settings"
   addopts = "--strict-markers -ra"
   markers = [
       "integracao: usa MongoDB real (replica set)",
       "propriedade: teste baseado em propriedades",
       "lento: orçamento de desempenho; fora do ciclo rápido",
   ]
   xfail_strict = true
   ```
3. **Ambiente local divergente.** O `.venv` local é Python 3.12 e não tem `pandas` nem
   `numpy`, embora o `requirements.txt` e a CI usem 3.14. Os testes de `ingestao` nem são
   coletados localmente. Rode a suíte pelo Compose
   (`docker compose --profile test run --rm tests`) ou recrie o venv.
4. **Transações exigem replica set.** ING-17 a ING-19, ALE-02, ALE-03 e ING-22 só fazem
   sentido com o Mongo em replica set (como na CI e no `compose.yaml`). O teste sentinela
   `config/tests/test_infraestrutura.py` falha com mensagem clara se
   `connection.features._supports_transactions` for falso.
5. **Dependências de teste.** Adicione `hypothesis` (propriedades: DET-01/02, CAL-01/02,
   FON-01/07) e `pytest-randomly` (ordem aleatória) ao `requirements.txt`. Opcional:
   `mutmut`, rodado sob demanda em `deteccao/services/estatistica.py` e
   `alertas/dominio.py`. Um mutante `>` → `>=` que sobreviva prova que falta teste de
   fronteira.

## 5. Padrões de implementação

### 5.1 Teste unitário com oráculo independente

```python
from statistics import fmean, pstdev

from hypothesis import given, strategies as st

from deteccao.services.estatistica import calcular_referencias

janelas = st.lists(st.integers(min_value=0, max_value=10_000), min_size=8, max_size=8)


@given(janelas)
def test_referencias_batem_com_a_biblioteca_padrao(valores):
    refs = calcular_referencias(valores)
    assert refs["media_movel"] == pytest.approx(fmean(valores), rel=1e-12)
    assert refs["desvio_padrao"] == pytest.approx(pstdev(valores), rel=1e-12, abs=1e-12)
    assert refs["limite_superior"] >= refs["media_movel"]
```

### 5.2 Bug registrado como teste vermelho

```python
@pytest.mark.xfail(strict=True, reason="BUG-ING-01: coluna proibida ignora caixa/espaço")
@pytest.mark.parametrize("coluna", ["CPF", " cpf", "Nome_Paciente", "CNS "])
def test_coluna_pessoal_e_rejeitada_independente_de_caixa_e_espacos(coluna):
    with pytest.raises(ErroEsquemaCSV, match="proibidas"):
        validar_estrutura(StringIO(f"{CABECALHO},{coluna}\n"))
```

### 5.3 Integração com falha injetada (tudo ou nada)

```python
pytestmark = [pytest.mark.django_db, pytest.mark.integracao]


def test_falha_na_deteccao_reverte_carga_inteira(catalogo, tmp_path, monkeypatch):
    def explode(*a, **kw):
        raise RuntimeError("falha simulada na detecção")

    monkeypatch.setattr("ingestao.services.carga.processar_series", explode)

    with pytest.raises(RuntimeError, match="falha simulada"):
        importar_csv(_csv(tmp_path, [10] * 8 + [30]))

    assert RegistroSemanal.objects.count() == 0
    assert ResultadoDeteccao.objects.count() == 0
    assert Alerta.objects.count() == 0
    carga = CargaDeDados.objects.get()
    assert carga.status == "REJEITADA" and "falha simulada" in carga.motivo_rejeicao
```

Observação: o `monkeypatch` precisa mirar o nome **importado em `carga.py`**
(`ingestao.services.carga.processar_series`), não o módulo de origem.

### 5.4 Concorrência

Use `threading.Barrier(2)` para soltar as duas chamadas ao mesmo tempo. Cada thread
precisa da própria conexão: chame `django.db.connections.close_all()` no fim de cada
thread. Repita o cenário 20 vezes no mesmo teste para pegar a corrida.

### 5.5 Contrato HTTP gerado a partir das rotas (INF-04)

Percorra `get_resolver().reverse_dict` e as rotas nomeadas das apps `dashboard`,
`alertas` e `ingestao`. Para rotas com `<pk>`, use um ObjectId qualquer. Afirme
`302` com `login` no `Location` para o cliente anônimo. Uma rota nova entra no teste
sem ninguém precisar lembrar.

## 6. Ordem de execução sugerida

| Fase | Itens | Por quê |
|---|---|---|
| 0 — Base | Seção 4 inteira | Sem isolamento confiável, os testes de integração mentem |
| 1 — Integridade dos dados | ING-17, ING-18, ING-19, ING-07, ING-09, ING-03, ING-01, ING-15, DET-22, ALE-12 | Promessa central do README (tudo ou nada) e LGPD; hoje sem teste |
| 2 — Correção do sinal | DET-01 a DET-11, CAL-01 a CAL-07, FON-01 a FON-03, FON-06, ALE-10, DSH-01 | Erro aqui gera alerta falso ou esconde surto |
| 3 — Contrato com o usuário | CMD-06, ALE-02, ALE-04, ALE-08, T04-01, DSH-02, DSH-03, DSH-07, INF-04, INF-05 | Comportamento visível e segurança |
| 4 — Restante | Demais GUARDA e BUG (baixo), `lento` | Robustez e regressão |
| Paralelo | Todos os itens `DECISÃO` | Levar à equipe e registrar no contrato antes de testar |

## 7. Critério de pronto

- Todo item das fases 0–3 existe como teste. Os BUG estão com `xfail(strict=True)` e o
  ID na `reason`.
- `pytest -m "not lento"` passa em ordem aleatória (`-p randomly`) três vezes seguidas.
- Cobertura de ramos (`pytest --cov --cov-branch`) ≥ 90% em
  `deteccao/services/estatistica.py`, `ingestao/services/validacao.py`,
  `ingestao/services/carga.py`, `ingestao/services/calendario.py` e `alertas/dominio.py`.
  Cobertura é o piso, não a meta: o critério real são os itens desta spec.
- Cada `DECISÃO` tem resposta registrada no contrato ou em ADR, com o teste
  correspondente.

## 8. Andamento da implementação

Checklist item a item: `docs/testes/checklist.md`.

Atualizado em 04/12/2026. Suíte: **493 passando, 73 xfail** (nenhum XPASS) e 1 pulado
(o `lento`, que só roda com `pytest -m lento`), estável em três execuções em ordem aleatória;
`ruff` (flags da CI) e `manage.py check` limpos. Cobertura de ramos dos módulos críticos:
`estatistica.py`, `validacao.py` e `alertas/dominio.py` 100%, `calendario.py` 96%, `carga.py` 94%.

| Fase | Situação | Arquivos |
|---|---|---|
| 0 — Base | Feita: `pyproject.toml` (settings, marcas, `--strict-markers`, `xfail_strict`); `hypothesis`, `pytest-randomly` e `sortedcontainers` no `requirements.txt`; `banco_limpo` único na raiz; sentinela de replica set | `pyproject.toml`, `conftest.py`, `config/tests/test_infraestrutura.py` |
| 1 — Integridade | Feita: ING-17, ING-18, ING-19 (e reimportação que falha preserva a carga anterior), DET-22, ALE-12 como GUARDA; ING-01, ING-03, ING-07, ING-09 e ING-15 como BUG | `ingestao/tests/test_carga_integridade.py`, `ingestao/tests/test_validacao_quebra.py`, `deteccao/tests/test_indices.py`, `alertas/tests/test_indices.py` |
| 2 — Correção do sinal | Feita, exceto DET-04 (DECISÃO): DET-01 a DET-03 e DET-08 como GUARDA; DET-05, 06, 07, 09, 10 e 11 como BUG; CAL-01 a CAL-03 como GUARDA e CAL-04 a CAL-07 como BUG; FON-01 e FON-02 como GUARDA e FON-03 e FON-06 como BUG; ALE-10 e ALE-17 e DSH-01 como BUG | `deteccao/tests/test_estatistica_quebra.py`, `ingestao/tests/test_calendario_quebra.py`, `ingestao/tests/test_fontes_quebra.py`, `alertas/tests/test_configuracao.py`, `dashboard/tests/test_views_quebra.py` |
| 3 — Contrato com o usuário | Feita: ALE-02 (corrida real com threads, 10 rodadas), ALE-04, INF-04 (todas as rotas das telas descobertas no resolver) e INF-05 (todos os templates) como GUARDA; CMD-06, ALE-08, T04-01, DSH-02, DSH-03 e DSH-07 como BUG. A corrida revelou o ALE-18 (DECISÃO) | `alertas/tests/test_views_quebra.py`, `ingestao/tests/test_comandos_quebra.py`, `dashboard/tests/test_consulta_quebra.py`, `config/tests/test_seguranca_transversal.py` |
| 4 — Restante | Feita: todos os itens GUARDA e BUG restantes, exceto o ING-14, que depende do ING-15 (o número da linha não é gravado). Achados durante a fase: DSH-11 (BUG novo), INF-01 (era GUARDA, é BUG) e INF-06 (78 s, acima da sugestão; orçamento é DECISÃO). Os testes `lento` só rodam com `-m lento` | `deteccao/tests/test_backtest_quebra.py`, `ingestao/tests/test_carga_entradas_quebra.py`, `ingestao/tests/test_desempenho.py`, `config/tests/test_configuracao_quebra.py` e os arquivos `*_quebra.py` das fases anteriores |

Conferência dos testes GUARDA de reversão: com o `transaction.atomic()` de `carga.py`
trocado por um contexto vazio, os 4 testes de "tudo ou nada" falham. Eles detectam a
regressão que prometem detectar. O mesmo vale para o ALE-02: sem o controle de versão
em `alterar_situacao`, o teste de corrida falha.
