#!/usr/bin/env bash
# Runs the API (uvicorn --reload, 127.0.0.1:${PALLETOPT_API_PORT:-8765}) and the
# web dev server (Vite, ${PALLETOPT_WEB_PORT:-5173}) together for `make dev`.
# Override either port, e.g. `PALLETOPT_API_PORT=8780 make dev`; Vite's /api
# proxy follows PALLETOPT_API_PORT. On INT/TERM, kills only the two
# process trees *this invocation* started (via recorded PIDs + recursive
# `pgrep -P` descendants) — never a host-wide command-line pattern match,
# so it can't touch a concurrently running `make e2e` webServer uvicorn or
# a `make dev` session from another worktree/checkout.
set -uo pipefail

API_PORT="${PALLETOPT_API_PORT:-8765}"
WEB_PORT="${PALLETOPT_WEB_PORT:-5173}"
export PALLETOPT_API_PORT="$API_PORT" PALLETOPT_WEB_PORT="$WEB_PORT"
# The API only accepts carrier/lane/quote writes from these browser origins; follow the web port.
export PALLETOPT_ALLOWED_ORIGINS="${PALLETOPT_ALLOWED_ORIGINS:-http://localhost:$WEB_PORT,http://127.0.0.1:$WEB_PORT}"

# Fail fast (instead of uvicorn's bind error scrolling past) when the API
# port is taken by something else.
if lsof -nP -iTCP:"$API_PORT" -sTCP:LISTEN >/dev/null 2>&1; then
  echo "make dev: port $API_PORT is already in use. Pick another: PALLETOPT_API_PORT=8780 make dev" >&2
  exit 1
fi

API_PID=""
WEB_PID=""

# Print pid's descendants, deepest first, so children are signalled before
# their parents.
descendants() {
  local pid="$1" kids kid
  kids=$(pgrep -P "$pid" 2>/dev/null) || return 0
  for kid in $kids; do
    descendants "$kid"
    echo "$kid"
  done
}

cleanup() {
  trap - INT TERM
  local pid pids=""
  for pid in "$API_PID" "$WEB_PID"; do
    [ -n "$pid" ] || continue
    pids="$pids $(descendants "$pid") $pid"
  done
  pids="$(echo "$pids" | xargs -n1 2>/dev/null | sort -u | xargs)"
  if [ -n "$pids" ]; then
    # shellcheck disable=SC2086
    kill -TERM $pids 2>/dev/null || true
    sleep 1
    # shellcheck disable=SC2086
    kill -KILL $pids 2>/dev/null || true
  fi
}
trap 'cleanup; exit 0' INT TERM

# No PALLETOPT_DB here on purpose: falls through to the API's default
# (api/data/palletopt.db, gitignored) so dev projects persist across restarts.
(env -u PYTHONPATH uv run uvicorn palletopt_api.main:app --host 127.0.0.1 --port "$API_PORT" --reload) &
API_PID=$!

(cd web && npm run dev) &  # vite.config.ts reads PALLETOPT_API_PORT / PALLETOPT_WEB_PORT
WEB_PID=$!

# Bash 3.2 on this Mac has no `wait -n`, and a bare `wait` returns 0 as
# soon as *both* backgrounded jobs have exited -- including the case
# where only one of them exited on its own (crashed) and the other is
# still running, which `wait` alone can't distinguish from a clean dual
# shutdown. Poll both PIDs instead: as soon as either one is no longer
# alive, stop the other and exit 1 (an unexpected single-server exit is
# not success). Ctrl-C/TERM short-circuits this via the trap above,
# which runs cleanup and exits 0 before this loop's next check.
while kill -0 "$API_PID" 2>/dev/null && kill -0 "$WEB_PID" 2>/dev/null; do
  sleep 1
done
cleanup
exit 1
