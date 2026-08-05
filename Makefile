.PHONY: up up-gpu down down-clean logs test lint bench smoke help

# =============================================================================
# Chronoscope Makefile
# =============================================================================

COMPOSE := docker compose
COMPOSE_GPU := docker compose -f docker-compose.yml -f docker-compose.gpu.yml
ENV_FILE := .env

# Ensure .env exists before any compose command
check-env:
	@if [ ! -f "$(ENV_FILE)" ]; then \
		echo "ERROR: .env not found. Copy .env.example to .env and fill in values."; \
		exit 1; \
	fi

## up: Start all infrastructure containers (CPU mode)
up: check-env
	$(COMPOSE) up -d --build
	@echo "Waiting for services to be healthy..."
	@$(COMPOSE) ps

## up-gpu: Start all containers with GPU passthrough
up-gpu: check-env
	$(COMPOSE_GPU) up -d --build
	@echo "GPU mode started. Waiting for services..."
	@$(COMPOSE_GPU) ps

## down: Stop containers (volumes preserved)
down:
	$(COMPOSE) down

## down-clean: Stop containers and remove all volumes (DESTRUCTIVE)
down-clean:
	@echo "WARNING: This will delete all data volumes. Press Ctrl+C to cancel, or Enter to proceed."
	@read _
	$(COMPOSE) down --volumes --remove-orphans

## logs: Tail logs for all services (or SERVICE=name for one service)
logs:
	$(COMPOSE) logs -f $(SERVICE)

## test: Run full test suite (all services)
test: check-env
	@echo "=== Running API Gateway tests ==="
	cd services/api-gateway && python -m pytest tests/ --cov=app --cov-report=term-missing -v
	@echo "=== Running Ingestion Service tests ==="
	cd services/ingestion && python -m pytest tests/ --cov=app --cov-report=term-missing -v
	@echo "=== Running Agent Orchestrator tests ==="
	cd services/agent-orchestrator && python -m pytest tests/ --cov=app --cov-report=term-missing -v
	@echo "=== Running Graph Service tests ==="
	cd services/graph-service && python -m pytest tests/ --cov=app --cov-report=term-missing -v
	@echo "=== Running Vector Service tests ==="
	cd services/vector-service && python -m pytest tests/ --cov=app --cov-report=term-missing -v
	@echo "=== Running Model Server tests ==="
	cd services/model-server && python -m pytest tests/ --cov=app --cov-report=term-missing -v

## lint: Run ruff + mypy on all Python services
lint:
	@echo "=== Running ruff ==="
	ruff check services/ ml/
	ruff format --check services/ ml/
	@echo "=== Running mypy ==="
	mypy services/api-gateway/app/ --strict
	mypy services/ingestion/app/ --strict
	mypy services/agent-orchestrator/app/ --strict
	mypy services/graph-service/app/ --strict
	mypy services/vector-service/app/ --strict
	mypy services/model-server/app/ --strict

## bench: Run benchmark harness (requires GPU hardware)
bench:
	@echo "Running benchmark harness... (requires GPU hardware)"
	python bench/run_benchmarks.py

## smoke: Smoke-test all infra service endpoints
smoke: check-env
	@bash scripts/smoke_test_infra.sh

## setup: First-time setup (copy .env, create directories)
setup:
	@if [ ! -f .env ]; then cp .env.example .env; echo "Created .env from .env.example — please edit it."; fi
	@mkdir -p secrets bench/results

## models: Download all model weights (hash-verified)
models:
	@bash scripts/download_models.sh

## seed: Seed the demo case
seed:
	@python scripts/seed_demo_case.py

## migrate: Run Alembic migrations for API Gateway
migrate:
	cd services/api-gateway && alembic upgrade head

## help: Show this help
help:
	@grep -E '^##' Makefile | sed 's/## /  /'
