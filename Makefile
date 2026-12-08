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
# override with PALLETOPT_API_PORT / PALLETOPT_WEB_PORT, e.g. `PALLETOPT_API_PORT=8780 make dev`;
# Ctrl-C (or any TERM/INT) stops both. `env -u PYTHONPATH` keeps the host's Python 3.14
# PYTHONPATH out of the uv-managed venv (see unexport above / global constraints).
# PALLETOPT_DB is deliberately unset here, so the API falls through to its default
# (api/data/palletopt.db, gitignored) and dev projects persist across restarts.
# Cleanup logic lives in scripts/dev.sh: it records this invocation's own API/web PIDs
# and kills only their process trees (recursive pgrep -P descendants), never a host-wide
# command-line pattern match — that would also catch a concurrent `make e2e` webServer
# uvicorn or a `make dev` session from another worktree/checkout.
dev:
	./scripts/dev.sh

e2e:
	cd e2e && npx playwright test
