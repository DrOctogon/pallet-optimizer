#!/usr/bin/env bash
# Runs the API (uvicorn --reload, 127.0.0.1:8765) and the web dev server
# (Vite, 5173) together for `make dev`. On INT/TERM, kills only the two
# process trees *this invocation* started (via recorded PIDs + recursive
# `pgrep -P` descendants) — never a host-wide command-line pattern match,
# so it can't touch a concurrently running `make e2e` webServer uvicorn or
# a `make dev` session from another worktree/checkout.
set -uo pipefail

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
(env -u PYTHONPATH uv run uvicorn palletopt_api.main:app --host 127.0.0.1 --port 8765 --reload) &
API_PID=$!

(cd web && npm run dev) &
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
