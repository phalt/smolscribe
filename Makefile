.PHONY: help install hooks test test-fast test-slow test-linux e2e e2e-mine ty lint lint-imports docs docs-media docs-media-check docs-serve deploy-docs format check check-fast check-slow release clean

help:
	@echo Developer commands for smolscribe
	@echo
	@grep -E '^[ .a-zA-Z0-9_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-20s\033[0m %s\n", $$1, $$2}'
	@echo

install: hooks  ## Install requirements ready for development
	uv sync

hooks:  ## Turn on the pre-push hook that runs make check
	git config core.hooksPath scripts/hooks

test:  ## Run tests
	uv run pytest -vvv -x

test-fast:  ## Run the tests that do not start the app
	uv run pytest -q -x --ignore=tests/e2e --ignore=tests/tui --ignore=tests/linux

test-slow:  ## Run the app tests and the real-app tests
	uv run pytest -q -x tests/tui tests/e2e

test-linux:  ## Record a simulated call on Linux with PulseAudio and the real model. Skips on a Mac.
	@if [ "$$CLAUDE_CODE_REMOTE" = true ]; then sh scripts/linux-test-setup.sh; fi
	uv run pytest -q -x tests/linux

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

check-fast: lint ty lint-imports docs test-fast ## Run the fast checks. CI runs this.

check-slow: docs-media-check test-slow test-linux ## Run the slow checks. The pre-push hook runs these.

check: check-fast check-slow ## Run every check. The pre-push hook runs this.
	@# The pre-push hook does not run the checks again for a commit that passed them with a clean tree.
	@if [ -z "$$(git status --porcelain)" ]; then git rev-parse HEAD > "$$(git rev-parse --git-path make-check-passed)"; fi

release:  ## Build and publish to PyPI
	uv build
	uv publish

clean:  ## Clear tool caches
	rm -rf .ty_cache .pytest_cache .ruff_cache site .media-check
