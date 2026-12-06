# VigiaSUS Local

Sistema de apoio à vigilância epidemiológica municipal: identifica precocemente
anomalias nas notificações compulsórias e apresenta alertas visuais para a equipe.

!!! warning "Sinal estatístico, não diagnóstico"
    Um alerta indica uma semana acima do limite μ + 2σ das 8 semanas anteriores.
    Ele pede verificação e não confirma, sozinho, um surto.

## Como o sistema funciona

| Etapa | O que faz | Documentação |
|---|---|---|
| Ingestão | Lê o CSV agregado por semana, valida e grava tudo ou nada | [Contrato de CSV](ingestao/contrato-csv.md) |
| Detecção | Calcula média móvel, desvio e limite; marca anomalias | [Módulo de estatística](deteccao/estatistica.md) |
| Alertas | Emite um alerta por anomalia; o gestor acompanha a situação | [Modelo de dados](arquitetura/modelo-dados.md) |
| Dashboard | Série temporal com gráfico e tabela | [Tendências temporais](dashboard/README.md) |
| Validação | Base sintética com surtos injetados e backtest do detector | [Base sintética](base_sintetica/LEIAME.md) |

## Stack

Python 3.14, Django 6.1, MongoDB 7 (replica set, para transações), pytest e Playwright.

## Testes

A suíte é escrita para **quebrar** o sistema, não só para confirmar o caminho feliz.
Bugs conhecidos entram como `xfail(strict=True)`: quando alguém corrige, a suíte avisa.

- [Spec de testes unitários e de integração](testes/spec-testes.md)
- [Spec de testes E2E com Playwright](testes/spec-e2e-playwright.md)
- [Checklist de andamento](testes/checklist.md)

## Esta documentação

```bash
pip install -r requirements-docs.txt
mkdocs serve        # http://127.0.0.1:8000, recarrega ao salvar
mkdocs build --strict
```
