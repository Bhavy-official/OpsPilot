.PHONY: help setup-api setup-web lint-api test-api typecheck-api test-web build-web verify-clean-git up down

help:
	@echo "OpsPilot Makefile Targets:"
	@echo "  setup-api        Install Python API dependencies"
	@echo "  setup-web        Install Next.js web dependencies"
	@echo "  lint-api         Run Ruff linter and formatter check"
	@echo "  typecheck-api    Run Mypy type checker"
	@echo "  test-api         Run Pytest test suite"
	@echo "  test-web         Run frontend lint, typecheck, and tests"
	@echo "  build-web        Build Next.js production bundle"
	@echo "  verify-clean-git Ensure no PDF/DOC/MD files are tracked by Git"
	@echo "  up               Start Docker Compose stack"
	@echo "  down             Stop Docker Compose stack"

setup-api:
	python -m pip install -e "apps/api[dev]"

setup-web:
	cd apps/web && npm install

lint-api:
	cd apps/api && ruff check src tests

typecheck-api:
	cd apps/api && mypy src

test-api:
	cd apps/api && pytest -v

test-web:
	cd apps/web && npm run lint && npm run typecheck

build-web:
	cd apps/web && npm run build

verify-clean-git:
	python scripts/verify_no_docs_tracked.py

up:
	docker compose up --build -d

down:
	docker compose down
