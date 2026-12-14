.PHONY: help install test e2e e2e-mine ty lint lint-imports docs docs-media docs-media-check docs-serve deploy-docs format check release clean

help:
	@echo Developer commands for smolscribe
	@echo
	@grep -E '^[ .a-zA-Z0-9_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-20s\033[0m %s\n", $$1, $$2}'
	@echo

install:  ## Install requirements ready for development
	uv sync

test:  ## Run tests
	uv run pytest -vvv -x

e2e:  ## Run the real app in a terminal with lived-in home folders
	uv run pytest -q tests/e2e

e2e-mine:  ## Run the real-app tests with a copy of your own config. Your files do not change.
	SMOLSCRIBE_E2E_CONFIG=~/.config/smolscribe uv run pytest -q tests/e2e -k mine

ty: ## Run the type checker
	uv run ty check src tests

lint: ## Check lint and formatting without changing files
	uv run ruff check .
	uv run ruff format --check .

lint-imports: ## Check the import contracts in pyproject.toml
	uv run lint-imports

docs: ## Build the documentation and fail on warnings
	cmp CHANGELOG.md docs/CHANGELOG.md
	uv run zensical build --clean --strict

docs-media: ## Make the docs screenshots and CLI clips again
	uv run python -m tests.tui.shots docs/screens
	uv run zoetty record docs/clips/*.toml
	uv run zoetty build docs/clips/*.toml

docs-media-check: ## Fail if a docs screenshot or CLI clip is out of date
	rm -rf .media-check
	mkdir .media-check
	cp -R docs/clips .media-check/clips
	uv run python -m tests.tui.shots .media-check/screens > /dev/null
	uv run zoetty record .media-check/clips/*.toml > /dev/null
	diff -rq docs/screens .media-check/screens || (echo "Screenshots are out of date. Run: make docs-media" && exit 1)
	diff -rq docs/clips/captures .media-check/clips/captures || (echo "CLI clips are out of date. Run: make docs-media" && exit 1)
	uv run zoetty check docs/clips/*.toml
	rm -rf .media-check

docs-serve:  ## Run a local documentation server
	uv run zensical serve

deploy-docs: docs  ## Build and deploy the documentation
	uv run ghp-import --no-jekyll --push --force --message "Deploy docs" site

format: ## Format the code correctly
	uv run ruff format .
	uv run ruff check --fix .

check: lint ty lint-imports docs docs-media-check test ## Run every check. CI runs this.

release:  ## Build and publish to PyPI
	uv build
	uv publish

clean:  ## Clear tool caches
	rm -rf .ty_cache .pytest_cache .ruff_cache site .media-check
