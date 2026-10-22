unexport PYTHONPATH

.PHONY: setup setup-py setup-web test test-py test-web lint lint-py lint-web bench

setup: setup-py setup-web

setup-py:
	uv sync --all-packages

setup-web:
	cd web && npm ci

test: test-py test-web

test-py:
	uv run pytest

test-web:
	cd web && npm test

lint: lint-py lint-web

lint-py:
	uv run ruff check . && uv run ruff format --check .

lint-web:
	cd web && npm run lint && npx tsc -b

bench:
	uv run pytest -m bench solver/tests/bench -s
