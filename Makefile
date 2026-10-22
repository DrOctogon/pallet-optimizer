unexport PYTHONPATH
SHELL := /bin/bash

.PHONY: setup setup-py setup-web setup-e2e test test-py test-web lint lint-py lint-web bench dev e2e

setup: setup-py setup-web setup-e2e

setup-py:
	uv sync --all-packages

setup-web:
	cd web && npm ci

setup-e2e:
	cd e2e && npm ci && npx playwright install chromium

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

# Runs the API (with --reload, port 8765) and the web dev server (port 5173) together;
# Ctrl-C (or any TERM/INT) stops both via the process group. `env -u PYTHONPATH` keeps the
# host's Python 3.14 PYTHONPATH out of the uv-managed venv (see unexport above / global
# constraints). PALLETOPT_DB points at a fresh temp dir so `make dev` never touches
# api/data/palletopt.db.
dev:
	trap 'kill 0 2>/dev/null; sleep 1; pkill -KILL -f "uvicorn palletopt_api.main:app" 2>/dev/null; true' INT TERM; \
	(env -u PYTHONPATH PALLETOPT_DB=$$(mktemp -d)/dev.db uv run uvicorn palletopt_api.main:app --host 127.0.0.1 --port 8765 --reload) & \
	(cd web && npm run dev) & \
	wait

e2e:
	cd e2e && npx playwright test
