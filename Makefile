.PHONY: help up down logs reset-db api-install api-lint api-test api-test-db migrate web-install web-lint web-build openapi e2e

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

api-install:  ## install API deps into the active venv
	cd $(API) && $(PY) -m pip install -e ".[dev]"

api-lint:  ## ruff + mypy
	cd $(API) && ruff check . && ruff format --check . && mypy

api-test:  ## pytest (DB tests skip if Postgres isn't reachable)
	cd $(API) && pytest -q

api-test-db:  ## pytest against the compose db (start it with `docker compose up -d db redis`)
	cd $(API) && REQUIRE_DB=1 pytest -q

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
