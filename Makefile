.PHONY: up down migrate test lint schema ps logs config

COMPOSE := docker compose -f compose.yaml -f compose.dev.yaml

up:
	$(COMPOSE) up --build -d

down:
	$(COMPOSE) down

ps:
	$(COMPOSE) ps

logs:
	$(COMPOSE) logs --tail=200

config:
	$(COMPOSE) config

migrate:
	$(COMPOSE) run --rm api alembic upgrade head

test:
	$(COMPOSE) run --rm api pytest -q

lint:
	$(COMPOSE) run --rm api ruff check services tests infra

schema:
	$(COMPOSE) run --rm api python infra/scripts/export_schema.py
