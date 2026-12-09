COMPOSE := docker compose
APP_URL := http://127.0.0.1:8000/dashboard/
DOCS_ADDR := 127.0.0.1:8001
DEMO_USER := gestor
DEMO_PASSWORD := admin123
OPERATOR_USER := operador
OPERATOR_PASSWORD := operador123

# Compatibilidade Windows / Linux
ifeq ($(OS),Windows_NT)
    PYTHON := .venv\Scripts\python.exe
    RUFF := .venv\Scripts\ruff.exe
    MKDOCS := .venv\Scripts\mkdocs.exe
    BLANK_LINE := @echo(
    OPEN_URL := @powershell -NoProfile -Command "Start-Process '$(APP_URL)'"
    CHECK_RUFF := @if not exist "$(RUFF)" (echo Ruff nao encontrado. Instale com: $(PYTHON) -m pip install ruff & exit /b 1)
    CHECK_MKDOCS := @if not exist "$(MKDOCS)" (echo MkDocs nao encontrado. Execute: make docs-install & exit /b 1)
    MKDOCS_ENV := set "NO_MKDOCS_2_WARNING=1" && set "PYTHONUTF8=1" && set "PYTHONIOENCODING=utf-8" &&
else
    SHELL := /bin/bash
    PYTHON := .venv/bin/python
    RUFF := .venv/bin/ruff
    MKDOCS := .venv/bin/mkdocs
    BLANK_LINE := @echo ""
    OPEN_URL := @xdg-open '$(APP_URL)' >/dev/null 2>&1 || open '$(APP_URL)' >/dev/null 2>&1 || true
    CHECK_RUFF := @test -x "$(RUFF)" || (echo 'Ruff nao encontrado. Instale com: $(PYTHON) -m pip install ruff' && exit 1)
    CHECK_MKDOCS := @test -x "$(MKDOCS)" || (echo 'MkDocs nao encontrado. Execute: make docs-install' && exit 1)
    MKDOCS_ENV := NO_MKDOCS_2_WARNING=1
endif

.PHONY: help demo demo-reset up down restart reset demo-user demo-data open
.PHONY: test test-unit test-integracao test-e2e check lint migrate logs ps
.PHONY: docs docs-install docs-build

help:
	@echo Comandos da demonstracao
	@echo   make demo          Sobe a app e prepara dados + usuario de demonstracao
	@echo   make demo-reset    Apaga os dados Docker e prepara uma nova demonstracao
	@echo   make up            Sobe os containers em segundo plano
	@echo   make down          Para e remove os containers da aplicacao
	@echo   make restart       Reinicia os containers
	@echo   make reset         Remove containers, rede, volume e imagem local
	@echo   make demo-user     Cria/atualiza usuarios gestor e operador
	@echo   make demo-data     Popula catalogos e importa todos os CSVs de Aracaju
	@echo   make open          Abre o dashboard no navegador
	$(BLANK_LINE)
	@echo Comandos de testes e qualidade
	@echo   make test           Executa a suite Docker, excluindo testes E2E
	@echo   make test-unit      Executa testes unitarios no Docker
	@echo   make test-integracao Executa testes com MongoDB integrado
	@echo   make test-e2e       Executa testes Playwright no navegador
	@echo   make check          Executa lint, check do Django e todos os testes
	@echo   make lint           Executa Ruff e python manage.py check
	$(BLANK_LINE)
	@echo Documentacao (MkDocs)
	@echo   make docs-install   Instala as dependencias da documentacao
	@echo   make docs           Serve a documentacao em http://$(DOCS_ADDR)
	@echo   make docs-build     Gera o site em site/ (falha em qualquer aviso)
	$(BLANK_LINE)
	@echo Manutencao
	@echo   make migrate        Aplica migracoes
	@echo   make logs           Exibe logs da aplicacao
	@echo   make ps             Lista os containers do projeto

# Docker
up:
	$(COMPOSE) up -d --build

down:
	$(COMPOSE) down

restart:
	$(COMPOSE) restart

reset:
	$(COMPOSE) down --volumes --remove-orphans --rmi local

migrate:
	$(COMPOSE) exec app python manage.py migrate --noinput

logs:
	$(COMPOSE) logs -f app

ps:
	$(COMPOSE) ps

# Demonstracao
demo-user:
	$(COMPOSE) exec -T app python manage.py shell -c "from django.contrib.auth import get_user_model; from django.contrib.auth.models import Group; U=get_user_model(); G=Group.objects; u,created=U.objects.get_or_create(username='$(DEMO_USER)', defaults={'email':'gestor@localhost'}); u.email='gestor@localhost'; u.is_staff=False; u.is_superuser=False; u.set_password('$(DEMO_PASSWORD)'); u.save(); u.groups.clear(); u.groups.add(G.get_or_create(name='perfil_gestor')[0]); print('Usuario demo pronto:', u.username); u,created=U.objects.get_or_create(username='$(OPERATOR_USER)', defaults={'email':'operador@localhost'}); u.email='operador@localhost'; u.is_staff=False; u.is_superuser=False; u.set_password('$(OPERATOR_PASSWORD)'); u.save(); u.groups.clear(); u.groups.add(G.get_or_create(name='perfil_operador')[0]); print('Usuario demo pronto:', u.username)"

demo-data:
	$(COMPOSE) exec app python manage.py popular_catalogos
	$(COMPOSE) exec app python -c "import glob, subprocess, sys; arquivos = sorted(glob.glob('data/datasus/*aracaju*.csv')); sys.exit('Nenhum arquivo CSV de Aracaju encontrado em data/datasus/') if not arquivos else [print(f'Importando {f}...') or subprocess.run(['python', 'manage.py', 'importar_dados', '--arquivo', f], check=True) for f in arquivos]"

demo: up migrate demo-user demo-data
	@echo Demo pronta em $(APP_URL)
	@echo Gestor: $(DEMO_USER) / $(DEMO_PASSWORD)
	@echo Operador: $(OPERATOR_USER) / $(OPERATOR_PASSWORD)

demo-reset:
	$(COMPOSE) down --volumes --remove-orphans
	$(MAKE) demo

open:
	$(OPEN_URL)

# Testes
test:
	$(COMPOSE) --profile test run --rm tests

test-unit:
	$(COMPOSE) --profile test run --rm tests pytest --ds=config.settings -q -m "not integracao and not lento and not e2e"

test-integracao:
	$(COMPOSE) --profile test run --rm tests pytest --ds=config.settings -q -m "integracao and not e2e"

test-e2e:
	$(PYTHON) -m pytest -m "e2e and not lento" --browser chromium --tracing retain-on-failure --screenshot only-on-failure --output test-results

# Qualidade
lint:
	$(CHECK_RUFF)
	$(RUFF) check . --ignore F401,I001,RUF012,EXE001,N999
	$(PYTHON) manage.py check

check: lint test

# Documentacao
docs-install:
	$(PYTHON) -m pip install -r requirements-docs.txt

docs:
	$(CHECK_MKDOCS)
	$(MKDOCS_ENV) $(MKDOCS) serve --dev-addr $(DOCS_ADDR)

docs-build:
	$(CHECK_MKDOCS)
	$(MKDOCS_ENV) $(MKDOCS) build --strict