
.PHONY: typing
typing: ## Run type checker
	mypy . --strict

.PHONY: lint
lint: ## Run linter and formatting check
	ruff check .
	ruff format --check .

.PHONY: lint-fix
lint-fix: ## Auto-fix lint issues and format the code
	ruff check --fix .
	ruff format .

.PHONY: unit-tests
unit-tests: ## Run unit tests
	pytest

.PHONY: migrate
migrate: ## Apply all database migrations
	alembic upgrade head

.PHONY: migration
migration: ## Generate a migration from model changes: make migration m="add column x"
	alembic revision --autogenerate -m "$(m)"

.PHONY: seed
seed: ## Publish the example capabilities that aren't published yet
	python -m bootstrap.seed_examples ../examples

.PHONY: arch
arch: ## Check the layer rules (import-linter)
	lint-imports
