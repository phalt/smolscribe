.PHONY: help install test ty lint lint-imports docs docs-serve deploy-docs format check clean

help:
	@echo Developer commands for smolscribe
	@echo
	@grep -E '^[ .a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-20s\033[0m %s\n", $$1, $$2}'
	@echo

install:  ## Install requirements ready for development
	uv sync

test:  ## Run tests
	uv run pytest -vvv -x

ty: ## Run the type checker
	uv run ty check src tests

lint: ## Check lint and formatting without changing files
	uv run ruff check .
	uv run ruff format --check .

lint-imports: ## Check the import contracts in pyproject.toml
	uv run lint-imports

docs: ## Build the documentation and fail on warnings
	uv run zensical build --clean --strict

docs-serve:  ## Run a local documentation server
	uv run zensical serve

deploy-docs: docs  ## Build and deploy the documentation
	uv run ghp-import --no-jekyll --push --force --message "Deploy docs" site

format: ## Format the code correctly
	uv run ruff format .
	uv run ruff check --fix .

check: lint ty lint-imports docs test ## Run every check. CI runs this.

clean:  ## Clear tool caches
	rm -rf .ty_cache .pytest_cache .ruff_cache site
