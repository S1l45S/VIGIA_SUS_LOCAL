SHELL := /bin/bash

COMPOSE := docker compose
APP_URL := http://127.0.0.1:8000/dashboard/
DOCS_ADDR := 127.0.0.1:8001
DEMO_USER := admin
DEMO_PASSWORD := admin123

.PHONY: help demo demo-reset up down restart reset demo-user demo-data open
.PHONY: test test-unit test-integracao test-e2e check lint migrate logs ps
.PHONY: docs docs-install docs-build

help:
	@printf '%s\n' \
		'Comandos da demonstracao' \
		'  make demo          Sobe a app e prepara dados + usuario de demonstracao' \
		'  make demo-reset     Apaga os dados Docker e prepara uma nova demonstracao' \
		'  make up             Sobe os containers em segundo plano' \
		'  make down           Para e remove os containers da aplicacao' \
		'  make restart        Reinicia os containers' \
		'  make reset          Remove containers, rede, volume e imagem local' \
		'  make demo-user      Cria/atualiza usuario admin / admin123' \
		'  make demo-data      Popula catalogos e importa dados de dengue' \
		'  make open           Abre o dashboard no navegador' \
		'' \
		'Comandos de testes e qualidade' \
		'  make test           Executa a suite Docker, excluindo testes E2E' \
		'  make test-unit      Executa testes unitarios no Docker' \
		'  make test-integracao Executa testes com MongoDB integrado' \
		'  make test-e2e       Executa testes Playwright no navegador' \
		'  make check          Executa lint, check do Django e todos os testes' \
		'  make lint           Executa Ruff e python manage.py check' \
		'' \
		'Documentacao (MkDocs)' \
		'  make docs-install   Instala as dependencias da documentacao' \
		'  make docs           Serve a documentacao em http://$(DOCS_ADDR)' \
		'  make docs-build     Gera o site em site/ (falha em qualquer aviso)' \
		'' \
		'Manutencao' \
		'  make migrate        Aplica migracoes' \
		'  make logs           Exibe logs da aplicacao' \
		'  make ps             Lista os containers do projeto'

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

demo-user:
	$(COMPOSE) exec -T app python manage.py shell -c "from django.contrib.auth import get_user_model; U=get_user_model(); u,created=U.objects.get_or_create(username='$(DEMO_USER)', defaults={'email':'admin@localhost','is_staff':True,'is_superuser':True}); u.email='admin@localhost'; u.is_staff=True; u.is_superuser=True; u.set_password('$(DEMO_PASSWORD)'); u.save(); print('Usuario demo pronto:', u.username)"

demo-data:
	$(COMPOSE) exec app python manage.py popular_catalogos
	$(COMPOSE) exec app python manage.py importar_dados --arquivo data/datasus/dengue_aracaju.csv

demo: up migrate demo-user demo-data
	@printf 'Demo pronta em %s\nUsuario: %s\nSenha: %s\n' '$(APP_URL)' '$(DEMO_USER)' '$(DEMO_PASSWORD)'

demo-reset:
	$(COMPOSE) down --volumes --remove-orphans
	$(MAKE) demo

open:
	@xdg-open '$(APP_URL)' >/dev/null 2>&1 || true

test:
	$(COMPOSE) --profile test run --rm tests

test-unit:
	$(COMPOSE) --profile test run --rm tests pytest --ds=config.settings -q -m 'not integracao and not lento and not e2e'

test-integracao:
	$(COMPOSE) --profile test run --rm tests pytest --ds=config.settings -q -m 'integracao and not e2e'

test-e2e:
	.venv/bin/python -m pytest -m 'e2e and not lento' --browser chromium --tracing retain-on-failure --screenshot only-on-failure --output test-results

lint:
	@test -x .venv/bin/ruff || (echo 'Ruff nao encontrado em .venv. Execute: python -m pip install ruff' && exit 1)
	.venv/bin/ruff check . --ignore F401,I001,RUF012,EXE001,N999
	.venv/bin/python manage.py check

check: lint test

docs-install:
	.venv/bin/python -m pip install -r requirements-docs.txt

docs:
	@test -x .venv/bin/mkdocs || (echo 'MkDocs nao encontrado em .venv. Execute: make docs-install' && exit 1)
	NO_MKDOCS_2_WARNING=1 .venv/bin/mkdocs serve --dev-addr $(DOCS_ADDR)

docs-build:
	@test -x .venv/bin/mkdocs || (echo 'MkDocs nao encontrado em .venv. Execute: make docs-install' && exit 1)
	NO_MKDOCS_2_WARNING=1 .venv/bin/mkdocs build --strict
