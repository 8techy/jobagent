.PHONY: help up down logs reset-db ingest ingest-fixtures api-install api-lint api-test api-test-db migrate web-install web-lint web-build openapi e2e

PY ?= python
API = apps/api

help:  ## list targets
	@grep -E '^[a-z-]+:.*##' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  %-14s %s\n", $$1, $$2}'

up:  ## build and start the whole stack
	docker compose up --build -d
	@echo "web: http://localhost:3000  mail: http://localhost:8025  api: http://localhost:8000/docs"

down:  ## stop the stack
	docker compose down

logs:  ## tail logs
	docker compose logs -f --tail=100

reset-db:  ## DESTROYS local data: drop the db volume and recreate
	docker compose down -v

ingest:  ## run a live ingest of all feeds now (stack must be up)
	docker compose exec -T worker python -m app.ingest

ingest-fixtures:  ## load the saved feed fixtures (offline; used by e2e/demo)
	docker compose exec -T worker python -m app.ingest --fixtures tests/fixtures

api-install:  ## install API deps into the active venv
	cd $(API) && $(PY) -m pip install -e ".[dev]"

api-lint:  ## ruff + mypy
	cd $(API) && ruff check . && ruff format --check . && mypy

api-test:  ## pytest (DB tests skip if Postgres isn't reachable)
	cd $(API) && pytest -q

# Tests truncate tables, so they use the separate jobagent_test database (never your real data).
TEST_DB_ENV = REQUIRE_DB=1  DATABASE_URL=postgresql+psycopg://app_user:dev_user_pw@127.0.0.1:5432/jobagent_test  DATABASE_OWNER_URL=postgresql+psycopg://app_owner:dev_owner_pw@127.0.0.1:5432/jobagent_test  REDIS_URL=redis://127.0.0.1:6379/1

api-test-db:  ## pytest against the compose jobagent_test db (`docker compose up -d db redis`)
	cd $(API) && $(TEST_DB_ENV) pytest -q

migrate:  ## run migrations against DATABASE_OWNER_URL
	cd $(API) && alembic upgrade head

web-install:
	npm ci

web-lint:
	npm run lint -w apps/web && npm run typecheck -w apps/web

web-build:
	npm run build -w apps/web

openapi:  ## regenerate packages/shared from the API schema
	$(PY) $(API)/scripts/dump_openapi.py && npm run generate -w packages/shared

e2e:  ## Playwright sign-up E2E against a running stack (make up first)
	npm run e2e -w apps/web
