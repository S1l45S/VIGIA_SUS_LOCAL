# Módulo de estatística — `deteccao/services/estatistica.py`

**Status:** descreve o código da branch `pb02-deteccao-estatistica` (a partir de `d400c4c`)
**Última revisão:** 04/12/2026
**Testes:** `deteccao/tests/test_estatistica.py`, `deteccao/tests/test_persistencia.py`
**Casos de quebra pendentes:** `docs/testes/spec-testes.md`, seção 3.1 (DET-01 a DET-22)

## 1. Para que serve

O módulo decide se o número de notificações de uma semana está **acima do esperado**
para aquela série (agravo × município). Ele compara cada semana com as oito semanas
imediatamente anteriores e marca anomalia quando o valor observado passa do limite
μ + 2σ (RN02).

Uma anomalia é um **sinal estatístico** para a equipe verificar. Não confirma surto
nem diagnóstico.

O módulo é pequeno e não depende de outros módulos da aplicação. Só importa os modelos
Django quando precisa ler ou gravar no banco, e essas importações ficam dentro das
funções. Por isso o mesmo cálculo serve à ingestão real, ao backtest e aos testes.

## 2. Método

Para a semana *t* de uma série, com as oito semanas anteriores `x[t-8] … x[t-1]`:

```
μ = (x[t-8] + … + x[t-1]) / 8                     média móvel
σ = √( Σ (x[i] − μ)² / 8 )                        desvio padrão POPULACIONAL (divide por 8, não por 7)
L = μ + 2σ                                        limite superior
anomalia = x[t] > L                               ESTRITAMENTE maior
```

| Constante | Valor | Uso |
|---|---|---|
| `JANELA_SEMANAS` | 8 | Tamanho padrão da janela histórica |
| `FATOR_DESVIO` | 2 | Multiplicador de σ no limite; `alertas` também o importa para registrar o fator no alerta |
| `DIAS_POR_SEMANA` | 7 | Distância exigida entre semanas consecutivas |

### 2.1 Regras de elegibilidade da semana

Uma semana só é avaliada quando todas as condições abaixo valem:

1. **Há oito semanas antes dela na série.** A primeira avaliação exige nove semanas;
   as oito primeiras de cada série nunca recebem resultado.
2. **As nove semanas (oito do histórico mais a atual) são consecutivas**, ou seja, cada
   `semana_inicio` está exatamente 7 dias depois da anterior. Se faltar alguma semana,
   a semana atual é **pulada em silêncio**. A avaliação só volta quando houver de novo
   oito semanas consecutivas antes da semana avaliada.
3. **A série não tem semanas repetidas.** Uma data duplicada dentro da mesma série
   interrompe todo o processamento com `ValueError`.

Por causa da regra 2, a ingestão completa com zero toda semana sem caso
(`ingestao/services/agregacao.py`). Zero é dado; semana ausente é lacuna.

### 2.2 Exemplo resolvido

Série de dengue em Aracaju, começando na segunda-feira 06/01/2025:

| Semana (segunda) | 06/01 | 13/01 | 20/01 | 27/01 | 03/02 | 10/02 | 17/02 | 24/02 | **03/03** | **10/03** |
|---|---|---|---|---|---|---|---|---|---|---|
| Notificações | 10 | 12 | 9 | 11 | 10 | 13 | 8 | 11 | **16** | **14** |

- **03/03:** histórico `[10, 12, 9, 11, 10, 13, 8, 11]` → μ = 10,5; σ = 1,5;
  L = 13,5. Observado 16 > 13,5 → **anomalia**.
- **10/03:** histórico `[12, 9, 11, 10, 13, 8, 11, 16]`; o 16 anterior entra no
  histórico. μ = 11,25; σ ≈ 2,33; L ≈ 15,91. Observado 14 ≤ 15,91 → normal.

O segundo caso mostra um efeito do método: **uma semana anômala eleva o limite das
oito semanas seguintes**. Um surto longo tende a ser sinalizado só nas primeiras
semanas.

Os números acima foram obtidos executando o próprio módulo.

## 3. API

O pacote reexporta as duas funções: `from deteccao.services import calcular_referencias, processar_series`.

### 3.1 `calcular_referencias(valores, janela=8) -> dict`

Calcula as referências de **uma** janela. É uma função pura: não acessa banco nem
estado global.

| Parâmetro | Regra |
|---|---|
| `valores` | Iterável com **exatamente** `janela` números. Pode ser um gerador, porque a função copia a entrada para uma lista |
| `janela` | `int` ≥ 1. `bool` é recusado de propósito (`True` não vale como 1) |

Devolve:

```python
{"media_movel": float, "desvio_padrao": float, "limite_superior": float}
```

Levanta `ValueError` quando:

- `janela` não é um inteiro positivo;
- a quantidade de valores é diferente de `janela`;
- algum valor é `bool`, não é `int`/`float`, ou não é finito (`nan`, `inf`).

### 3.2 `processar_series(registros=None, *, janela=8, persistir=True) -> list[dict]`

Agrupa os registros por série, avalia cada semana elegível e, opcionalmente, grava o
resultado.

| Parâmetro | Regra |
|---|---|
| `registros` | Iterável de `dict` **ou** de objetos com atributos (ex.: `RegistroSemanal`). Campos lidos: `agravo_codigo`, `municipio_codigo`, `semana_inicio` (`date`), `quantidade`. Se for `None`, lê **todos** os `RegistroSemanal` do banco |
| `janela` | Mesma regra de `calcular_referencias` |
| `persistir` | `True`: grava cada resultado em `ResultadoDeteccao`. `False`: só calcula (usado pelo backtest e pelos testes sem banco) |

Comportamento:

- Os registros podem vir em qualquer ordem; o módulo ordena cada série por
  `semana_inicio`.
- A chave da série é o par `(agravo_codigo, municipio_codigo)` **exatamente como veio**.
  O módulo não remove espaços nem muda a caixa; isso é tarefa da ingestão.
- A lista devolvida tem **um item por semana avaliada**, ordenada por agravo, município
  e data. Semanas sem histórico suficiente não aparecem.

Cada item devolvido:

```python
{
    "agravo_codigo": str,
    "municipio_codigo": str,
    "semana_inicio": date,          # segunda-feira da semana avaliada
    "quantidade_observada": int,
    "media_movel": float,
    "desvio_padrao": float,
    "limite_superior": float,
    "anomalia": bool,
    "janela_semanas": int,
}
```

Levanta `ValueError` para janela inválida, semana duplicada numa série ou valor
inválido no histórico (repassado de `calcular_referencias`).

## 4. Persistência — `ResultadoDeteccao` (coleção `resultados_deteccao`)

| Campo | Tipo | Origem |
|---|---|---|
| `agravo_codigo` | `CharField(30)` | chave da série |
| `municipio_codigo` | `CharField(7)` | chave da série |
| `semana_inicio` | `DateField` | segunda-feira da semana avaliada |
| `quantidade_observada` | `PositiveIntegerField` | `quantidade` da semana |
| `media_movel` | `FloatField` | μ |
| `desvio_padrao` | `FloatField` | σ |
| `limite_superior` | `FloatField` | μ + 2σ |
| `anomalia` | `BooleanField` | observado > limite |
| `janela_semanas` | `PositiveSmallIntegerField` | janela usada |
| `calculado_em` | `DateTimeField(auto_now)` | data e hora da última gravação |

- **Unicidade:** `uq_deteccao_agravo_municipio_semana` em
  (`agravo_codigo`, `municipio_codigo`, `semana_inicio`).
- **Índice:** `idx_deteccao_mun_semana` em (`municipio_codigo`, `semana_inicio`), usado
  pelo dashboard.
- **Gravação:** `update_or_create` pela chave natural, uma operação por semana.
  Reprocessar a mesma série **atualiza** o resultado, sem duplicar.
- **Resultados nunca são apagados.** Se uma semana deixar de ser elegível (por exemplo,
  porque um registro do histórico foi removido à mão), o resultado antigo continua no
  banco. Ver DET-20 na spec de testes.

## 5. Quem usa o módulo

```mermaid
flowchart LR
    importar_dados[importar_dados] --> carga[ingestao.services.carga.importar_csv]

    subgraph atomic[transaction.atomic]
        registro[1. Grava RegistroSemanal com upsert]
        deteccao[2. processar_series série\neste módulo]
        alertas[3. Sincroniza alertas]
        status[4. carga.status = ACEITA]

        registro --> deteccao --> alertas --> status
    end

    carga --> atomic

    backtest[backtest_sintetico] --> executar[deteccao.services.backtest.executar_backtest]
    executar --> backtest_deteccao[processar_series persistir=False]

    deteccao --> resultados[(ResultadoDeteccao)]

    resultados -->|média, limite e anomalia| dashboard[dashboard.services.consulta.montar_serie]
    resultados -->|anomalia=True; usa FATOR_DESVIO| integracao[alertas.integracao.sincronizar_alertas]
```

Pontos importantes da integração:

- **Na carga, tudo ou nada.** A detecção roda dentro da mesma transação da ingestão.
  Se ela falhar, os registros e os alertas são revertidos, e a carga é gravada como
  `REJEITADA`, fora da transação, com o motivo. Isso exige o MongoDB em replica set.
- **Escopo do recálculo.** A carga recalcula **a série inteira** de cada par
  (agravo, município) presente no arquivo, e não só as semanas novas. Corrigir uma
  semana antiga atualiza também as oito semanas seguintes, que a usam como histórico.
- **Calendário.** `semana_inicio` é a **segunda-feira** da semana ISO lida do CSV. A
  semana epidemiológica real começa no domingo anterior. A conversão para rótulos
  "SE nn/aaaa" é feita em `alertas` e `dashboard` com
  `semana_da_data(semana_inicio − 1 dia)`. Este módulo só exige que as datas da série
  estejam espaçadas de 7 em 7 dias.

## 6. Limitações conhecidas

Fatos do código atual. As correções propostas estão na spec de testes (IDs entre
parênteses).

| Limitação | Efeito | Ref. |
|---|---|---|
| Histórico constante dá σ = 0 e limite = média | Depois de oito semanas com zero caso, **um único caso** já é anomalia. No backtest da base sintética (semente 42), 625 dos 829 alertas ocorreram em semanas cuja média das 8 anteriores era < 1, e a taxa de falsos positivos sobre alertas ficou em 82,3% (meta: < 15%) | DET-04; `docs/base_sintetica/relatorio_backtest_s42.md` |
| Sem tratamento de sazonalidade ou tendência | Picos sazonais esperados (dengue no 1º semestre) geram alerta como se fossem anômalos | — |
| A semana anômala entra no histórico das seguintes | O limite sobe durante um surto, e as semanas seguintes do surto tendem a não ser sinalizadas | — |
| Só a janela histórica é validada | `quantidade` da semana atual com `None`, texto ou valor negativo não gera erro claro: dá `TypeError` ou é classificada como normal | DET-09, DET-10 |
| Valores negativos e valores enormes no histórico são aceitos | Limite negativo, ou `inf` | DET-06, DET-07 |
| Inteiros do NumPy (`numpy.int64`) são recusados | Quem chamar com dados vindos direto do pandas recebe "números finitos" | DET-05 |
| `date` e `datetime` misturados na série | `TypeError` na ordenação | DET-11 |
| Persistência fora de transação não é atômica | Com `persistir=True` fora da carga, as séries processadas antes de um erro ficam gravadas | DET-19 |
| Uma operação de banco por semana avaliada | Custo linear no tamanho da série a cada carga, porque a série inteira é recalculada | INF-06 |

## 7. Como testar

- **Unitário (sem banco):** chame `processar_series(registros, persistir=False)` com
  listas de `dict`. Use um oráculo independente para as referências:
  `statistics.fmean` e `statistics.pstdev`.
- **Fronteira:** inclua sempre um caso com observado **igual** ao limite (não é
  anomalia) e um caso imediatamente acima (é anomalia).
- **Integração:** `RegistroSemanal` no banco e depois `processar_series()`, ou a
  carga completa por `importar_csv`. Confira a contagem em `ResultadoDeteccao` depois de
  rodar duas vezes.
- **Cuidado:** `processar_series()` sem argumentos processa **o banco inteiro**. Num
  teste com o banco sujo, qualquer série duplicada de outro teste derruba este. Prefira
  passar os registros explicitamente ou garantir o `banco_limpo`.

Os casos de quebra a implementar estão catalogados em `docs/testes/spec-testes.md`,
seção 3.1.
