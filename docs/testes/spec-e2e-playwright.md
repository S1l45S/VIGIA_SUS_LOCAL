# Spec de testes E2E com Playwright — VigiaSUS Local

**Status:** proposta para revisão da equipe
**Branch de referência:** `pb02-deteccao-estatistica` (a partir de `d400c4c`)
**Última revisão:** 04/12/2026
**Complementa:** `docs/testes/spec-testes.md` (unitários e integração)

## 1. Objetivo e postura

Os testes de view atuais usam o `Client` do Django: conferem status HTTP, contexto e
trechos do HTML. Eles **não** veem o que o gestor vê. Ficam de fora o JavaScript do
gráfico, os arquivos estáticos, o login real, o comportamento do navegador com
formulários, o duplo clique, as abas concorrentes, o layout no celular e a
acessibilidade.

Os testes E2E existem para quebrar a aplicação **pelo navegador**: sessão que expira no
meio da ação, duas abas alterando o mesmo alerta, script externo que não carrega, nome
de município com HTML, usuário só de teclado. A postura é a mesma da spec de unitários:
cada caso nasceu de "o que acontece se…", e bug encontrado vira teste vermelho
(`xfail(strict=True)`), nunca teste ajustado ao bug.

**Não é objetivo** repetir aqui o que o `Client` já cobre bem: status 405, 404 de ID
malformado e regras da máquina de estados. Um caso E2E só entra se o navegador tiver
algo a dizer que o `Client` não tem.

Legenda (igual à spec de unitários):

- Evidência: **📖 código** (lido sem ambiguidade), **❓ navegador** (confirmar ao
  rodar).
- Tipo: **GUARDA** (proteger o que funciona), **BUG** (`xfail(strict=True)`),
  **DECISÃO** (definir antes de testar).

## 2. Telas no escopo

| Tela | Rota | Template | Comportamento no cliente |
|---|---|---|---|
| Login | `/login/` (`LOGIN_URL`) | `admin/login/templates/login.html` | Formulário próprio; aceita contas sem `is_staff`, sem cadastro público |
| T02 — Tendências | `/dashboard/` (`/` redireciona para cá) | `dashboard/painel.html` | Chart.js 4.4.7 local + `grafico.js`; dados via `json_script` |
| T03 — Painel de alertas | `/alertas/` | `alertas/painel.html` | Filtros GET, paginação de 20 |
| Detalhe do alerta | `/alertas/<pk>/` | `alertas/detalhe.html` | Formulário POST com `versao` oculto (controle de concorrência) |
| T04 — Status das cargas | `/cargas/` | `ingestao/status_cargas.html` | `<details>` com o motivo da rejeição |

O layout é comum (`dashboard/base.html`): navegação lateral, nome do usuário e
ação de sair via POST protegido por CSRF. O link de alertas só aparece para o perfil
Gestor; o Operador acessa dashboard e status de cargas, e recebe 403 ao abrir alertas
diretamente.

## 3. Inventário de pontos de quebra

### 3.1 Autenticação e sessão

| ID | Ataque | Evidência | Observado | Esperado | Tipo |
|---|---|---|---|---|---|
| E2E-AUT-01 | Gestor **sem `is_staff`** faz login pela tela | `e2e/test_autenticacao.py::test_gestor_sem_staff_consegue_entrar` | O login próprio autentica contas comuns | Gestor entra e volta à URL solicitada | Implementado; validar E2E |
| E2E-AUT-02 | Usuário staff faz login a partir de `/alertas/?situacao=todos&municipio=2800308` | 📖 | O login próprio respeita o `next` | Volta para a mesma URL, **com os filtros** preservados | GUARDA |
| E2E-AUT-03 | Login sem `next` (acesso direto a `/login/`) | `e2e/test_autenticacao.py::test_login_direto_leva_ao_dashboard` | O login próprio usa `LOGIN_REDIRECT_URL` | Gestor chega ao dashboard | Implementado; validar E2E |
| E2E-AUT-04 | Sessão expira (cookie `sessionid` apagado) com o detalhe do alerta aberto; o gestor envia "Registrar situação" | 📖 `LoginRequiredMixin` usa `get_full_path()` | Vai para `login?next=/alertas/<pk>/situacao/`; depois do login, o navegador faz **GET** nessa rota e recebe **405**. A observação digitada se perde | Depois do login, volta ao **detalhe** do alerta; nada é gravado sem confirmação | BUG |
| E2E-AUT-05 | Cookie `csrftoken` apagado antes do POST | 📖 | Página 403 padrão do Django, em inglês | 403 com página própria em português e caminho de volta | BUG (baixo) |
| E2E-AUT-06 | Procurar como sair da aplicação | `e2e/test_autenticacao.py::test_existe_acao_de_sair_e_depois_dela_nada_protegido_aparece` | A ação de sair envia POST protegido por CSRF | Após sair, voltar no navegador não revela dados protegidos | Implementado; validar E2E |
| E2E-AUT-07 | Usuário desativado no admin enquanto a sessão dele está aberta; ele recarrega o painel | 📖 | O backend trata como anônimo | Redireciona para o login | GUARDA |
| E2E-AUT-08 | Anônimo acessa cada rota da navegação e `/` | 📖 | 302 para o login | Login, sem nenhum dado da tela no HTML | GUARDA |

### 3.2 T02 — Tendências (dashboard)

| ID | Ataque | Evidência | Observado | Esperado | Tipo |
|---|---|---|---|---|---|
| E2E-DSH-01 | Abrir sem parâmetros com uma base carregada | 📖 | Seleção de maior volume; períodos de 52 semanas | Selects preenchidos com o par de maior volume; gráfico desenhado (`Chart.getChart(canvas)` existe); a tabela tem o mesmo número de linhas que o gráfico tem de barras | GUARDA |
| E2E-DSH-02 | Comparar, para cada semana, a cor da barra (`datasets[0].backgroundColor[i]`) com a linha "Acima do limite" da tabela | 📖 | — | Barra vermelha ⇔ linha marcada; nenhuma divergência | GUARDA |
| E2E-DSH-03 | Bloquear `chart.umd.js` com `page.route(...).abort()` | 📖 `grafico.js` → `mostrarFalha()` | — | Canvas oculto; aviso "Não foi possível carregar o gráfico" visível; tabela ainda disponível; nenhum erro não tratado | GUARDA |
| E2E-DSH-04 | Entregar um `chart.umd.js` que lança exceção no construtor | 📖 `try/catch` | — | Mesmo resultado do E2E-DSH-03 | GUARDA |
| E2E-DSH-05 | Gravar todas as requisições de rede durante a navegação completa | 📖 HU-19 (offline, sem CDN) | — | **Nenhuma** requisição para fora do `live_server` | GUARDA |
| E2E-DSH-06 | Tooltip da semana com média 0,25 | 📖 (DSH-04 da spec de unitários) | Tabela "0,2" × tooltip "0,3" | Mesmo número nos dois | BUG (baixo) |
| E2E-DSH-07 | Trocar só o município e aplicar | 📖 (DSH-02) | O agravo selecionado é mantido porque o form envia os dois campos | O par mostrado no título (h2) é o selecionado | GUARDA |
| E2E-DSH-08 | Município de maior volume **inativo** no catálogo | 📖 (DSH-01) | A primeira visita já abre com erro de validação | Abre num par válido, sem erro | BUG |
| E2E-DSH-09 | Alterar o `value` de uma `<option>` pelo DOM para um código inexistente e enviar | 📖 | Erro "Select a valid choice…" **em inglês** (`LANGUAGE_CODE="en-us"`) | Mensagem em português; nenhum gráfico de outra série | BUG |
| E2E-DSH-09b | Período invertido digitado nos campos de data | 📖 | Mensagem de erro | Mensagem visível e associada ao campo; o gráfico anterior não fica na tela | GUARDA |
| E2E-DSH-10 | Preencher datas com `fill()` no Chromium, Firefox e WebKit | ❓ | Comportamento do `type=date` varia entre motores | Mesma URL e mesmo resultado nos três | GUARDA |
| E2E-DSH-11 | Aplicar filtro, depois usar Voltar e Avançar do navegador | 📖 GET | — | Selects, datas e gráfico coerentes com a URL a cada passo | GUARDA |
| E2E-DSH-12 | Série curta (< 9 semanas) | 📖 | Aviso de histórico insuficiente | O gráfico mostra só barras; as linhas de média e limite não aparecem (dataset sem pontos) | GUARDA |
| E2E-DSH-13 | Série só com zeros | 📖 | "sem notificações no período" | Sem `<canvas>` e sem `<script id="dados-grafico">` | GUARDA |
| E2E-DSH-14 | Link "Ver os alertas desta série" | 📖 | Leva para `/alertas/?municipio=…&agravo=…&situacao=todos` | Os selects do painel de alertas chegam preenchidos e a lista só tem a série | GUARDA |
| E2E-DSH-15 | Tempo percebido: da navegação até o gráfico desenhado, com a base de 10 mil registros | 📖 RNF001 (hoje medido à mão no DevTools) | — | p95 < 3 s em 10 navegações (marca `lento`) | GUARDA |
| E2E-DSH-16 | Gráfico que falha (script bloqueado ou quebrado), achado ao implementar o E2E-DSH-03 | ✅ navegador | `grafico.js` põe `hidden` no canvas, mas `.grafico canvas { display: block }` anula o atributo: fica um quadro vazio de 500 px, exposto ao leitor de tela como imagem | Canvas oculto (`[hidden] { display: none }` vencendo, ou `style.display`) | BUG |

### 3.3 T03 — Painel e detalhe do alerta

| ID | Ataque | Evidência | Observado | Esperado | Tipo |
|---|---|---|---|---|---|
| E2E-ALE-01 | Fluxo feliz: Novo → Em investigação → Encerrado pelo formulário | 📖 | — | Mensagem de sucesso; selo atualizado; histórico com duas entradas novas, usuário e observação; formulário some quando encerra | GUARDA |
| E2E-ALE-02 | **Duas abas** (dois `BrowserContext`, mesmo alerta): a aba A muda a situação, a aba B envia com a página antiga | 📖 `versao` oculto | `ConflitoDeVersao` | A aba B vê "alterado por outra pessoa"; nada gravado por B; ao recarregar, B vê o estado de A e só as opções válidas | GUARDA |
| E2E-ALE-03 | **Duplo clique** em "Registrar situação" | ✅ Chromium: grava uma vez e mostra sucesso; Firefox e WebKit ainda não rodados | Dois POSTs com a mesma `versao`: um grava e o outro dá conflito; a página final pode mostrar a mensagem de conflito para uma ação que deu certo | Uma entrada no histórico e mensagem coerente (botão desabilitado no envio, ou conflito silencioso para a mesma transição) | BUG / DECISÃO |
| E2E-ALE-04 | Alterar `versao` pelo DOM para 999 e enviar | 📖 | Conflito | Mensagem de conflito; nada gravado | GUARDA |
| E2E-ALE-05 | Adicionar pelo DOM a opção `novo` num alerta "Em investigação" e enviar | 📖 | O form recusa a escolha | Mensagem de erro em português; nada gravado | GUARDA (verificar o idioma, ver E2E-DSH-09) |
| E2E-ALE-06 | Atualizar a página (F5) depois do POST bem-sucedido | 📖 padrão POST/redirect/GET | — | Nenhum diálogo de reenvio; nenhuma entrada duplicada | GUARDA |
| E2E-ALE-07 | Alerta substituído | 📖 | — | Selo "Substituído…"; sem formulário; sem o aviso de "encerrado" | GUARDA |
| E2E-ALE-08 | Observação com 600 caracteres colada | 📖 o Django gera `maxlength="500"` no `<textarea>` (conferido) | O navegador **corta em silêncio** os 100 caracteres finais da colagem; o gestor grava um texto truncado sem saber | Contador de caracteres ou aviso visível do limite; o teste confere o que foi gravado | BUG (baixo) |
| E2E-ALE-09 | Nomes de agravo e município e observação com `<img src=x onerror=alert(1)>` | 📖 autoescape | — | Nenhum `dialog` disparado (`page.on("dialog")` falha o teste); o texto aparece literal | GUARDA |
| E2E-ALE-10 | 45 alertas: navegar pelas páginas com filtro ativo | 📖 | Links `?{{querystring}}&pagina=N` | Filtro mantido em todas as páginas; nenhum alerta repetido ou perdido entre páginas (comparar o conjunto de IDs com o banco) | GUARDA |
| E2E-ALE-11 | `?pagina=999` e `?pagina=abc` digitados na URL | 📖 `get_page` | — | Última e primeira página, sem erro | GUARDA |
| E2E-ALE-12 | Filtro com um parâmetro inválido (`?municipio=9999999&agravo=A90`) | 📖 (ALE-08) | Mostra o erro **e** a lista de todos os abertos, ignorando o agravo válido | A lista não contradiz os filtros pedidos | BUG |
| E2E-ALE-13 | Contadores (KPIs) × lista | 📖 | Os contadores ignoram os filtros | Documentar na tela que os contadores são gerais, ou filtrá-los | DECISÃO |
| E2E-ALE-14 | Horários do histórico com o navegador em `America/Maceio` | 📖 | Exibidos em UTC, com o aviso "Horários em UTC" | Coerente com o aviso; ou passar a exibir no fuso local | DECISÃO |
| E2E-ALE-15 | Duas abas, e a aba antiga envia a **mesma** transição que a outra já gravou (achado ao implementar o E2E-ALE-02) | ✅ navegador | O form é montado com o estado atual e recusa antes de olhar a versão: "Dados inválidos: Select a valid choice. em_investigacao is not one of the available choices." Nada é gravado | "Este alerta foi alterado por outra pessoa", como em qualquer conflito (ver ALE-18 na spec de unitários) | BUG |

### 3.4 T04 — Status das cargas

| ID | Ataque | Evidência | Observado | Esperado | Tipo |
|---|---|---|---|---|---|
| E2E-T04-01 | Importar um CSV inválido pelo comando e abrir a tela | 📖 | — | Carga "Rejeitada" no topo; `<details>` "Ver motivo" abre e fecha pelo teclado e mostra o motivo | GUARDA |
| E2E-T04-02 | Carga com `origem` em caminho Windows | 📖 (T04-01 da spec de unitários) | O caminho inteiro aparece na tela | Só o nome do arquivo | BUG |
| E2E-T04-03 | `origem` com 300 caracteres sem espaço | ❓ | — | A tabela rola dentro do contêiner `.tabela-cargas-scroll`; a página não ganha rolagem horizontal | GUARDA |
| E2E-T04-04 | 51 cargas | 📖 | — | 50 linhas e a nota de histórico limitado | GUARDA |

### 3.5 Transversais: layout, acessibilidade e robustez

| ID | Ataque | Evidência | Esperado | Tipo |
|---|---|---|---|---|
| E2E-UX-01 | Viewport 360×740 (celular) em todas as telas | 📖 `@media (max-width: 600px)` | `document.documentElement.scrollWidth <= innerWidth`; filtros empilhados; tabelas rolam dentro de `.rolagem` | GUARDA |
| E2E-UX-02 | `color_scheme="dark"` | 📖 `prefers-color-scheme: dark` | axe sem violações de contraste; selos legíveis | GUARDA |
| E2E-A11Y-01 | axe-core (WCAG 2.1/2.2 AA) em todas as telas e estados: vazio, com dados, com erro, com mensagem | — | Zero violações `serious` e `critical`; as outras são listadas no relatório | GUARDA |
| E2E-A11Y-02 | Fluxo completo **só com teclado**: filtrar o dashboard, abrir um alerta, mudar a situação | 📖 `:focus-visible` existe | Todos os controles alcançáveis por Tab, em ordem lógica, com foco visível | GUARDA |
| E2E-A11Y-03 | Mensagens de sucesso e erro depois do POST | 📖 `role="status"` em sucesso **e** erro | O erro usa `role="alert"` para ser anunciado | BUG (baixo) |
| E2E-A11Y-04 | Link da tela atual na navegação | 📖 | Nenhum `aria-current="page"` | `aria-current` no link ativo | BUG (baixo) |
| E2E-A11Y-05 | Gráfico | 📖 `role="img"` + `aria-label` | O rótulo cita agravo e município; a tabela `<details>` é a alternativa textual | GUARDA |
| E2E-ROB-01 | Em **todos** os testes: `page.on("pageerror")` e `console` com nível `error` | — | Falha o teste se houver qualquer erro de JS ou de console | GUARDA (fixture automática) |
| E2E-ROB-02 | Em todos os testes: respostas 5xx | — | Falha o teste se o servidor devolver 5xx | GUARDA (fixture automática) |
| E2E-ROB-03 | Zoom de texto 200% (`device_scale_factor` + CSS) | ❓ | Conteúdo legível, sem sobreposição; WCAG 1.4.4 | GUARDA |

### 3.6 Jornada ponta a ponta (arquivo → tela)

Um único teste longo, marcado `lento`, percorre o sistema inteiro como em produção:

1. `call_command("popular_catalogos")` com os catálogos versionados.
2. `call_command("importar_dados", arquivo=<CSV de 9 semanas com pico na 9ª>)`.
3. Login **pela tela** com usuário staff.
4. O dashboard abre na série importada, com a última barra vermelha.
5. "Ver os alertas desta série" leva ao alerta da SE certa (o rótulo "SE nn/aaaa" é
   conferido contra uma data fixa, não recalculado).
6. O gestor põe o alerta em investigação.
7. Um CSV **corrigido** com outro valor para a semana é importado.
8. Ao recarregar o painel, o alerta antigo aparece "Substituído" e o novo aparece "Novo".
9. A T04 mostra as duas cargas aceitas, na ordem certa.

Esse teste prova que a cadeia ingestão → detecção → alerta → interface funciona junta.

## 4. Infraestrutura

### 4.1 Dependências e configuração

```text
# requirements-e2e.txt (separado: a imagem principal não precisa de navegador)
-r requirements.txt
pytest-playwright
axe-playwright-python
```

```toml
# pyproject.toml — complementa a proposta da spec de unitários
[tool.pytest.ini_options]
markers = [
    "e2e: navegador real (Playwright); fora do ciclo padrão",
    # ... integracao, propriedade, lento
]
addopts = "--strict-markers -ra -m 'not e2e'"
```

Os testes ficam em `e2e/` na raiz, porque cruzam apps:

```
e2e/
  conftest.py          # live_server, usuários, sessão, guardas de erro, dados
  paginas/             # page objects: Login, Dashboard, PainelAlertas, DetalheAlerta, StatusCargas
  test_autenticacao.py
  test_dashboard.py
  test_alertas.py
  test_status_cargas.py
  test_transversais.py  # a11y, layout, rede
  test_jornada.py
```

### 4.2 Armadilhas conhecidas (resolver antes de escrever casos)

1. **ORM do Django dentro de teste Playwright síncrono.** O `pytest-playwright` (API
   síncrona) mantém um event loop no thread principal. O Django então recusa o ORM
   com `SynchronousOnlyOperation`, e as fixtures que criam dados quebram. No
   `e2e/conftest.py`: `os.environ.setdefault("DJANGO_ALLOW_ASYNC_UNSAFE", "true")`.
   Isso só vale para a suíte E2E.
2. **Estáticos com `DEBUG=False`.** A CI roda com `DJANGO_DEBUG=False`, e o `runserver`
   não serve estáticos nesse modo. Use a fixture `live_server` do `pytest-django`, que
   serve `staticfiles` em qualquer modo. **Não** aponte os testes para o container
   `app`: o gráfico falharia por falta do Chart.js e o teste mostraria um falso BUG.
3. **Banco do `live_server`.** (Confirmado: dois testes seguidos não se enxergam; ver `e2e/test_base.py`.) O servidor roda em outro thread e exige
   `transactional_db`. Com o MongoDB, a limpeza entre testes é por `flush`. Use o
   `banco_limpo` unificado proposto na spec de unitários (seção 4.1) e confirme que dois
   testes seguidos não enxergam dados um do outro (❓).
4. **Login rápido sem perder o teste real.** Só os testes de 3.1 usam o formulário de
   login. Os demais criam a sessão com `Client.force_login(usuario)` e copiam o cookie
   `sessionid` para o `BrowserContext` (`context.add_cookies`). Isso economiza segundos
   por teste e isola as falhas de login nos testes de login.
5. **Usuários de teste.** Os testes de login cobrem tanto usuários comuns sem
   `is_staff` quanto usuários staff; os demais podem autenticar com a sessão de teste.
6. **Python 3.14.** Confirmar se `playwright` e `greenlet` têm wheel para 3.14 antes de
   fixar a versão (❓). Se não tiverem, o job E2E roda em 3.13 até sair o wheel.
7. **Esperas.** Nada de `wait_for_timeout`. Para o gráfico, espere
   `page.wait_for_function("() => window.Chart && Chart.getChart(document.getElementById('grafico-serie'))")`.
   Para navegações, use as asserções do `expect`, que já esperam.

### 4.3 Fixtures automáticas (valem para todo teste)

```python
@pytest.fixture(autouse=True)
def guarda_de_erros(page, live_server):
    erros = []
    page.on("pageerror", lambda exc: erros.append(f"pageerror: {exc}"))
    page.on("console", lambda msg: msg.type == "error" and erros.append(f"console: {msg.text}"))
    page.on("response", lambda r: r.status >= 500 and erros.append(f"{r.status} {r.url}"))
    page.on("request", lambda r: not r.url.startswith(live_server.url)
            and erros.append(f"requisição externa: {r.url}"))
    page.on("dialog", lambda d: erros.append(f"dialog inesperado: {d.message}"))
    yield
    assert not erros, "\n".join(erros)
```

Teste que espera um erro (por exemplo, E2E-DSH-03 com o script bloqueado) limpa a lista
explicitamente e afirma o erro esperado. Assim, nenhum erro passa sem alguém ver.

### 4.4 Seletores

O HTML não tem `data-testid`. **Use primeiro os seletores por papel e rótulo**
(`get_by_role`, `get_by_label`), porque eles também testam a acessibilidade: se o
Playwright não acha o campo pelo rótulo, um leitor de tela também não acha. Use
`data-testid` só onde não houver papel nem rótulo estável (cards de alerta, linhas de
tabela) e crie-o nos templates como parte da implementação.

### 4.5 CI

Job separado, que depende do job `ci` atual:

```yaml
e2e:
  needs: ci
  runs-on: ubuntu-latest
  # mesmo serviço MongoDB em replica set do job ci
  steps:
    - pip install -r requirements-e2e.txt
    - python -m playwright install --with-deps chromium firefox webkit
    - pytest -m e2e --browser chromium --browser firefox --browser webkit
        --tracing retain-on-failure --screenshot only-on-failure
    - upload-artifact: test-results/   # traces para abrir no trace viewer
```

- Em PR: só Chromium, sem `lento`. Em `main` e nas tags: os três navegadores mais
  `lento`.
- Nenhum `retry` automático. Teste intermitente é bug do teste ou da aplicação: abra
  issue e corrija a causa.

## 5. Ordem de implementação

| Fase | Itens | Por quê |
|---|---|---|
| 0 — Base | Seção 4 inteira, fixtures automáticas, page objects | Sem isso, cada teste reinventa a espera e a sessão |
| 1 — Barreiras de acesso | E2E-AUT-01 a 08 | Login próprio, logout, redirecionamentos e controle de acesso |
| 2 — Integridade da ação | E2E-ALE-01 a 06, E2E-ALE-09, jornada 3.6 | A alteração de situação é a única escrita da interface; concorrência e duplo clique só aparecem no navegador |
| 3 — Gráfico e dados exibidos | E2E-DSH-01 a 05, 08, 09, 14, 15 | O gráfico é JS e não tem nenhum teste hoje |
| 4 — Transversais | E2E-UX, E2E-A11Y, E2E-ROB | Celular, teclado e leitor de tela |
| 5 — Restante | Demais itens | — |

## 6. Critério de pronto

- Fases 0–3 implementadas; os BUG com `xfail(strict=True, reason="E2E-…")`.
- `pytest -m e2e` passa 5 vezes seguidas, sem retry, nos três navegadores.
- Toda tela tem ao menos um teste com axe, sem violações `serious` ou `critical` além
  das registradas como BUG.
- Cada teste falho na CI publica trace e screenshot como artefato.
- Os itens `DECISÃO` têm resposta registrada (ADR ou documento da tela) antes do teste
  correspondente.

## 7. Andamento da implementação

Atualizado em 04/12/2026. Checklist item a item: `docs/testes/checklist.md`.

| Fase | Situação | Arquivos |
|---|---|---|
| 0 — Base | Feita: `requirements-e2e.txt`; marca `e2e` fora do ciclo padrão (`-m 'not e2e'` no `pyproject.toml`); pasta `e2e/` ignorada quando o Playwright não está instalado; `live_server` com `transactional_db`; sessão por cookie; vigia automático de erro de JS e de console, 5xx, requisição externa e `dialog`; page objects; job `e2e` na CI (Chromium, sem `lento`, trace e screenshot nas falhas); sentinelas da base | `e2e/conftest.py`, `e2e/paginas/__init__.py`, `e2e/test_base.py`, `.github/workflows/ci-cd.yml` |
| 1 — Barreiras de acesso | Feita: AUT-02, 07 e 08 passam; AUT-01, 03, 04, 05 e 06 são xfail | `e2e/test_autenticacao.py` |
| 2 — Integridade da ação | Feita: ALE-01 a 06 e 09 passam, e a jornada 3.6 também; o ALE-03 não se confirmou como bug no Chromium; achado novo: ALE-15 | `e2e/test_alertas.py`, `e2e/test_jornada.py` |
| 3 — Gráfico e dados | Feita: DSH-01 a 05, 14 e 15 passam; DSH-08 e 09 são xfail; achado novo: DSH-16 | `e2e/test_dashboard.py` |
| 4 — Transversais | ROB-01 e ROB-02 feitos pela fixture automática; UX e A11Y pendentes | — |
| 5 — Restante | Pendente | — |

Notas da implementação:

- O console do navegador registra "Failed to load resource" em toda resposta 4xx/5xx. O vigia ignora essa mensagem: as 5xx já são pegas pelo vigia de respostas, e as 4xx (403, 405) são esperadas em alguns testes.
- As asserções de URL comparam a URL inteira. Uma regex como `/dashboard/$` também casa com `?next=/dashboard/` e fez o E2E-AUT-01 passar por engano na primeira versão.
- Só o Chromium foi rodado localmente. Firefox e WebKit ficam para o job de `main` (seção 4.5).

