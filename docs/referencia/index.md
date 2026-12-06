# Referência do código

Gerada a partir das docstrings e assinaturas do código-fonte com [mkdocstrings](https://mkdocstrings.github.io/). Ela acompanha o código sozinha: uma docstring nova aparece aqui no próximo `make docs-build`.

| App | Conteúdo |
|---|---|
| [Ingestão](ingestao.md) | Leitura, validação e carga do CSV; fontes externas (SINAN/PySUS); calendário epidemiológico; base sintética. |
| [Detecção](deteccao.md) | Média móvel, desvio padrão e limite μ + 2σ; backtest sobre a base sintética. |
| [Alertas](alertas.md) | Emissão de alertas, máquina de estados da situação e telas do painel. |
| [Dashboard](dashboard.md) | Consulta da série temporal e tela de tendências (T02). |
| [Domínio](dominio.md) | Catálogos de municípios e agravos. |
