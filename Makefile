# VivaVoce — common tasks. `make help` lists them. Local runs need no Docker, Postgres or Redis.
API := apps/api
WEB := apps/web
PY  := $(API)/.venv/bin/python

.PHONY: help setup seed api web dev build test test-api lint lint-api lint-web typecheck e2e \
        migrate openapi record latency smoke graph docker-up docker-down docker-logs prod-up prod-logs clean

help: ## List targets
	@grep -hE '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*## "} {printf "  \033[36m%-12s\033[0m %s\n", $$1, $$2}'

setup: ## Install API (uv) and web (npm) dependencies + Playwright's chromium
	cd $(API) && uv sync --extra pdf
	cd $(WEB) && npm ci && npx playwright install chromium

seed: ## Create/refresh demo users, sample project and VIVA-DEMO-01 (idempotent)
	cd $(API) && .venv/bin/python -m scripts.seed > /dev/null

api: seed ## Run the API on :8000 with reload
	cd $(API) && .venv/bin/uvicorn app.main:app --port 8000 --reload

web: ## Run the web app on :3000 (dev server, hot reload)
	cd $(WEB) && npm run dev

dev: seed ## Run API and web together (Ctrl-C stops both)
	@trap 'kill 0' INT TERM; \
	  (cd $(API) && .venv/bin/uvicorn app.main:app --port 8000 --reload) & \
	  (cd $(WEB) && npm run dev) & \
	  wait

build: ## Production build of the web app
	cd $(WEB) && npm run build

test: test-api lint typecheck ## Backend tests + all linters + type check

test-api: ## Backend tests
	cd $(API) && .venv/bin/python -m pytest -q

lint: lint-api lint-web ## ruff + ESLint

lint-api:
	cd $(API) && .venv/bin/ruff check .

lint-web:
	cd $(WEB) && npx eslint .

typecheck: ## TypeScript type check
	cd $(WEB) && npm run typecheck

e2e: build ## Playwright end-to-end tests (starts API + web itself)
	cd $(WEB) && npx playwright test

migrate: ## Apply Alembic migrations to DATABASE_URL (Postgres); SQLite is created by `make seed`
	cd $(API) && .venv/bin/alembic upgrade head

openapi: ## Regenerate the web app's API types from the FastAPI schema
	cd $(WEB) && npm run gen:api

record: ## Record real AI outputs as replays (needs GEMINI_API_KEY or GROQ_API_KEY in .env)
	cd $(API) && .venv/bin/python -m scripts.record

latency: ## Time prepare/start/assess/score/report in-process (mock AI)
	cd $(API) && .venv/bin/python -m scripts.latency

smoke: ## Smoke-test a running stack (default http://localhost:3000)
	scripts/smoke.sh $(BASE)

graph: ## Rebuild the graphify code graph (local, no LLM)
	graphify update .

docker-up: ## Full stack in Docker: Postgres, Redis, API, worker, web → http://localhost:3000
	docker compose up --build -d
	@echo "→ http://localhost:3000  (API http://localhost:8000)"

docker-down: ## Stop the Docker stack (keeps data volumes; add -v to wipe)
	docker compose down

PROD = docker compose -f docker-compose.yml -f docker-compose.prod.yml

prod-up: ## Hosted stack: Docker + Caddy HTTPS for $$DOMAIN (see docs/deploy.md)
	$(PROD) up --build -d --wait

prod-logs:
	$(PROD) logs -f --tail=100

docker-logs:
	docker compose logs -f --tail=100

clean: ## Remove build output and local data (keeps dependencies)
	rm -rf $(WEB)/.next $(WEB)/test-results $(WEB)/playwright-report $(API)/data graphify-out
