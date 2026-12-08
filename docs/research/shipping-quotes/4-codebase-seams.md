# Codebase seams for live parcel/freight quotes — pallet-optimizer

Repo: `/Users/tylerkrebs/workspace/pallet-optimizer` (branch `main`, read-only pass).
Scope: where quote inputs already exist, how to add the route, HTTP client/secrets
status, web touch points, DB, test patterns, risks, and measured solve timings to
budget quote latency against.

## 1. Data a quote needs — per tool, with field names and file:line

Every one of these wire models is a frozen, `extra="forbid"` pydantic model
(`_Wire` base in each package). A quote adapter reads *result* objects, never
client-supplied geometry (matches the "server re-solves, never trusts the
client" convention used everywhere else, e.g. `ReportRequest` docstring).

- **Case design (per-case outer dims + gross weight)** — `Candidate` in
  `solver/src/palletopt_solver/casedesign/models.py:281-302`:
  - `outside_mm: Dims3` (`Dims3.length/width/height`, same file `:99` area) — outer case dims.
  - `gross_weight_kg: float` (`:293`) — one packed case's shipping weight.
  - `units_per_case: int` (`:287`), `candidate_key: str` (`:282`) — identity for a quote line.
  v3 (`innerdesign`) candidates reuse the same `Candidate`/`Dims3` shape
  (`solver/src/palletopt_solver/innerdesign/sweep.py:85-86,237-238,391-392` just
  populate the same fields via `board_weight_kg`/`gross_weight_kg`).

- **Pallet (single-SKU, v1) — per-pallet dims + gross weight + count** —
  `Solution` in `solver/src/palletopt_solver/models.py:162-186`:
  - `load_length_mm`, `load_width_mm`, `load_height_mm` (`:171-173`) — plus the
    request's own `pallet.length_mm/width_mm` (`models.py:46-51`) for footprint.
  - `gross_weight_kg: float` (`:174`).
  - `cases_per_pallet: int` (`:170`) — "count" is implicit (1 pallet per `Solution`);
    a quote needs the caller to multiply by however many pallets the order needs
    (not solved here — single-case tool has no multi-pallet order concept).

- **Mixed pallet (per-build height/weight/copies)** — `PalletBuild` in
  `solver/src/palletopt_solver/mixed/models.py:208-223`:
  - `load_height_mm: float` (`:211`), `gross_weight_kg: float` (`:212`),
    `copies: int` (`:210`) — exactly the three fields a freight/LTL quote line
    needs per distinct build; `build_id` (`:209`) is the line identity.
  - Pallet footprint comes from the shared request `pallet` (same `Pallet` model,
    `models.py:46-51`) since `MixedPalletResult` doesn't repeat L/W per build.

- **Vehicle load (counts)** — `LoadResult` in
  `solver/src/palletopt_solver/vehicle/models.py:141-155`:
  - `count: int` (`:143`) — units that fit; `units_per_vehicle` (`:146`) for
    multi-vehicle math. No weight/dims repeated here — those come from the
    `UnitLoad` request echo (`vehicle/models.py:91-100`:
    `length_mm/width_mm/height_mm/gross_weight_kg`), which a quote builder would
    also need since `LoadResult` only carries counts, not geometry.

All four results carry `meta.timings_ms` (`Meta`/`CaseDesignMeta`/`MixedMeta`/
`VehicleLoadMeta`) — the same pattern a quote adapter should extend with its own
`timings_ms["carrier_quote"]` entry for consistency and for budgeting (§ measured
below).

## 2. New route + wire model pattern (copy `routes_mixed.py`)

Reference: `api/src/palletopt_api/routes_mixed.py:1-119`.
- Router: `APIRouter(prefix="/api", tags=[...])` (`:35`); one `run_*(app, inputs)`
  helper (`:38-48`) that is the *only* place the shared executor/pool-degraded
  dance happens (`app.state.case_executor`, `_replace_degraded_pool` imported
  from `routes_casedesign.py:31`) — any new quote route that re-solves should
  call through the matching tool's existing `run_*` helper, not duplicate pool
  logic.
- Endpoint function signature pattern: `(inputs: PydanticModel, request: Request) -> dict`
  with a bare `try/except SpecificDomainError` → structured 422
  (`{"detail":[{"loc":[...], "msg":..., "type":"value_error"}]}`, `:55-59`) and a
  catch-all `except Exception` → `JSONResponse(500, {"error": "..."})` (`:60-62`).
  A quote route (new domain error, e.g. `CarrierUnavailableError`/`CarrierRateError`)
  follows the exact same two-tier shape — model validation (422, pydantic) vs.
  domain failure (422/502, hand-built) vs. unexpected (500, logged via
  `logger.exception`).
- Models: `api/src/palletopt_api/models.py` layers API-only fields on top of
  solver wire models (`PresetPallet(Pallet)`, `CustomVehicle(Vehicle)` pattern,
  `:25-58`) — a `QuoteRequest`/`QuoteResult` pair belongs here, not in
  `solver/`, since quoting is API/integration concern, not solver geometry.
- Registration: `app.include_router(...)` in `main.py:97-103` — a new
  `quotes_router` import + include follows the same six-line pattern.
- Contract generation: `scripts/gen_contract.py --check` plus a
  `test_contract_v*.py` per existing wire version (`api/tests/test_contract_v4.py`
  is the clearest template: loads committed request/result JSON, asserts the
  live endpoint matches (`:35-45`) *and* the committed result matches a fresh
  direct call bypassing the API (`:48-59`), stripping `timings_ms` first via
  `_without_timings` (`:29-32`)). A quote contract test would need the same
  two-sided check, but the "fresh call" side must go through a **mocked**
  carrier transport (see §6), not a live HTTP call, or the contract test becomes
  non-deterministic/flaky/network-dependent.

## 3. HTTP client & secrets status today

- **No runtime outbound HTTP client exists.** `api/pyproject.toml` dependencies:
  `["palletopt-solver", "fastapi>=0.120", "uvicorn>=0.38", "reportlab>=4.4"]` —
  no `httpx`/`requests`. `solver/pyproject.toml`: `["numpy>=2.3", "ortools==9.15.6755", "pydantic>=2.12"]`.
- `httpx` **is** in `uv.lock` (`name = "httpx"` block, version `0.28.1`) but only
  because the workspace-root `pyproject.toml` `[dependency-groups] dev = [...,
  "httpx>=0.28"]` pulls it in — confirmed via `grep -B3 'name = "httpx"' uv.lock`
  showing it under `manifest.dependency-groups` → `dev`. FastAPI's `TestClient`
  needs httpx and that's exactly why it's there: it is a **dev/test-only**
  dependency today, not shipped to a deployed API process. Adding live carrier
  calls means promoting `httpx` (or similar) into `api/pyproject.toml`'s runtime
  `dependencies`.
- **No settings/secrets module exists.** The only env var read anywhere in
  `api/src/palletopt_api/` is `PALLETOPT_DB` (`main.py:54`, `_resolve_db_path`)
  and `PALLETOPT_CASEDESIGN_WORKERS` (`main.py:71`, read once at `create_app`
  time, not per-request). There is no `config.py`/`settings.py`, no `.env`
  loading, no secrets vault. A carrier-key store for the local single-user app
  can follow the exact `PALLETOPT_DB`/`PALLETOPT_CASEDESIGN_WORKERS` pattern:
  read `PALLETOPT_EASYPOST_KEY` / `PALLETOPT_FREIGHT_API_KEY` etc. once in
  `create_app()`, stash on `app.state`, never expose server-side keys past the
  API boundary into any response body. For the later multi-tenant SaaS, this
  single env-var-per-key pattern won't scale (one deployment ≠ one tenant's
  key) — that phase needs a per-tenant credential table (new `carrier_credentials`
  SQLite/Postgres table keyed by tenant/org id, encrypted at rest) fetched inside
  the request handler, not read once at process start.

## 4. Web touch points for a "Shipping quotes" panel/tool

- **Mode/tool switch**: `AppBody`'s `SCHEMA_VERSION_MODE` exhaustive map
  (`web/src/App.tsx:219-224`) plus the `switch (targetMode)` dispatch
  (`:247-264`) is Dispatch-point 1 (spec §8, A-C2) — adding a `quotes` mode
  branch here, in `ModeSwitch.tsx` (mode buttons), and giving quotes its own
  `schema_version` slot would need every one of: the `Record<SharePayload['schema_version'], ...>`
  map, the switch arms, `ModeSwitch.tsx`, and a `useQuoteStore` mirroring
  `useMixedStore`'s shape (`web/src/state/mixedStore.ts:91,102` — "TopBar/share
  need this" comments mark exactly which state a new tool's store must expose:
  project identity, readOnly/shared bookkeeping, New/Open/Save/Share/Duplicate).
  A *simpler, incremental* alternative that avoids touching the version map:
  make shipping quotes a **panel inside each existing tool** (Case, Pallet,
  Mixed) rather than a fifth top-level mode — fetch a quote for the *current*
  result object, no new share/project schema version, no new mode-switch arm.
  This matches how `TopBar`'s report/PDF actions already attach to the current
  tool's result rather than being their own mode.
- **Share/project version unions + `never` check**: `web/src/lib/share.ts:110`
  (`z.discriminatedUnion('schema_version', [v1,v2,v3,v4])`) and
  `api/src/palletopt_api/models.py:77-79` (`ProjectInputs` discriminated union)
  are the two places a brand-new `schema_version=5` would need a slot, plus
  `App.tsx:219` map and its `never` exhaustiveness guard. Only required if
  quotes become their own shareable/saveable project type; the panel approach
  above sidesteps this entirely (a quote is a transient fetch on top of an
  existing project, not a new project *kind*).
- **PDF export**: `report_mixed.py`/`report.py`/`report_case.py`/`report_vehicle.py`
  each build a reportlab PDF from a fresh server-side re-solve
  (`ReportRequest`/`CaseDesignReportRequest`/`MixedReportRequest` in
  `models.py:163-206`). A "quote" page would be the same shape: a new
  `report_quote.py` or an added section inside the existing report builders,
  fed by a fresh quote call alongside the fresh geometry re-solve — never from
  client-supplied numbers, consistent with every existing report route's stated
  rule ("the server re-solves rather than trusting client-supplied geometry").
- **API client layer**: `web/src/lib/api.ts:13,60,188` — `API_BASE = '/api'`,
  `fetch` wrapper, used identically by `caseApi.ts`/`mixedApi.ts`/`vehicleApi.ts`.
  A `quoteApi.ts` sibling following the exact same `fetch(`${API_BASE}${path}`, ...)`
  pattern is the natural fit; `web/vite.config.ts:6` already proxies `/api` to
  `http://127.0.0.1:8765` in dev, so no new proxy config needed.

## 5. DB schema / migrations for quote history + saved addresses

- `api/src/palletopt_api/db.py:18-70` (`_SCHEMA_SQL`) is one `CREATE TABLE IF
  NOT EXISTS ...` script run idempotently at `create_app()` time
  (`db.py:73-83` `init_db`, called from `main.py:66`). **There is no migration
  framework** (no Alembic, no versioned migration files) — `SCHEMA_VERSION = 1`
  (`db.py:16`) is written once into a `schema_version` table but nothing reads
  it to gate/run migrations; it is a marker, not an active migration engine.
  Schema evolution so far = add another `CREATE TABLE IF NOT EXISTS` block to
  `_SCHEMA_SQL` (e.g. `project_vehicle` was added this way, `:63-69`).
- New tables for this phase, following that same convention:
  - `saved_addresses (id TEXT PRIMARY KEY, name TEXT, address_json TEXT, created_at TEXT)`
  - `quote_history (id TEXT PRIMARY KEY, project_id TEXT, tool TEXT, request_json TEXT, response_json TEXT, carrier TEXT, created_at TEXT)`
    — mirrors `custom_cases`/`custom_vehicles`' `spec_json`-as-TEXT-blob pattern
    (`db.py:44-61`) rather than normalizing quote line items into columns.
  - Each gets a `insert_*`/`list_*`/`delete_*` trio of plain functions
    (`insert_custom_pallet`/`list_custom_pallets`/`delete_custom_pallet`,
    `db.py:100-119`, is the template) — one dict-row in, `conn.execute` with
    named params, `with conn:` for the transaction.
  - If per-row optimistic concurrency is needed later, `update_project`'s
    `WHERE id = :id AND version = :expected_version` single-statement pattern
    (`db.py:189-213`) is the version-check template already proven here.

## 6. Test patterns for external HTTP without new deps

- `httpx` is already present (dev group, §3) and ships `httpx.MockTransport` —
  usable today with **zero new dependencies** to stub a carrier API's HTTP
  surface: build a carrier client that takes an injectable `httpx.Client`
  (constructed with `transport=httpx.MockTransport(handler)` in tests, a real
  transport in production), handed in via FastAPI dependency injection
  (`Depends(get_carrier_client)`), exactly the way `app.state.case_executor` is
  injected into route handlers today (`routes_mixed.py:44`,
  `routes_vehicles.py:31-32` reading `request.app.state.case_executor`).
- FastAPI's `app.dependency_overrides[get_carrier_client] = lambda: mock_client`
  is the idiomatic override point for `test_quotes_api.py`, parallel to how
  `conftest.py:60-62`'s `client` fixture constructs a fresh app per test (fresh
  `db_path` via `tmp_path`) — a quote test fixture would add a fresh mock
  carrier client the same way.
- Contract tests (§2) must drive the *mocked* transport for the "fresh call"
  comparison side, or `test_contract_v*`'s reproducibility guarantee breaks.

## 7. Risks

- **Blocking calls in sync FastAPI routes**: every existing route handler here
  is `def` (sync), not `async def` (`routes_mixed.py:52`, `routes_vehicles.py:30`,
  etc.) — FastAPI runs sync `def` routes in its threadpool, so a blocking
  `httpx.Client.post(...)` to a carrier inside a sync route handler is *safe*
  w.r.t. not blocking the event loop (it already runs off-loop), but it does
  consume a threadpool worker for the call's full duration, and with no
  settings/async carrier client today, a slow carrier (seconds, carrier-side
  variance) can exhaust that threadpool under concurrent load. No circuit
  breaker or bulkhead exists anywhere in this codebase yet.
- **Timeouts**: nothing in the current API sets request timeouts anywhere
  (no existing outbound call to time out). A carrier client needs an explicit
  `httpx.Timeout(...)` — there's no precedent to mirror, so pick one
  deliberately (e.g. 5–10s connect+read) rather than defaulting to "no timeout."
- **ProcessPool executor seam**: `app.state.case_executor` (`main.py:40-48,76-84`)
  is a CPU-bound geometry-solving pool (`spawn` context, `min(4, cpu_count)`
  workers) — it is the *wrong* pool for I/O-bound carrier HTTP calls. A quote
  call must not be submitted to `case_executor`; it should run directly in the
  sync route (threadpool-backed by FastAPI/Starlette) or, if truly async, via a
  dedicated `httpx.AsyncClient` in an `async def` route — never mixed into the
  existing CPU pool's queue, which would delay geometry solves behind network
  I/O.
- **CORS/proxy**: no CORS middleware is configured in `main.py` at all (only
  the dev-time Vite proxy, §4) — fine for same-origin local single-user
  deployment, but multi-tenant SaaS will need explicit `CORSMiddleware` once
  web and API are on different origins.
- **Never call carrier APIs from the browser**: no client-side API-key handling
  exists today (`web/src/lib/api.ts` only talks to the local `/api` backend) —
  this is already the right shape to preserve. Any quote call must stay
  server-side (`routes_quotes.py` → carrier), with the carrier key never
  reaching `web/`'s bundle or network tab.
- **Caching**: no HTTP response caching exists anywhere in this codebase
  (SQLite is write-through, no TTL cache layer). Carrier rate quotes are
  usually time-sensitive (rates expire) but repeat-identical-request caching
  (same case dims+weight+zip pair within a short window) would cut carrier
  call volume; nothing to reuse here — would be new infrastructure (e.g. an
  in-memory TTL dict on `app.state`, following the `app.state.case_executor`
  single-shared-object precedent).

## Measured timings (in-process TestClient, serial pool — single-user default)

Method: `env -u PYTHONPATH uv run python measure_timings.py`, `timeout 120`,
one process, `PALLETOPT_CASEDESIGN_WORKERS=0` (serial — the real single-user
default per `main.py:91`'s own comment: "no pool ... runs serial"). Each route
hit twice in-process; `wall_ms_min` is the second (warm) call. Request/response
bodies are the committed `docs/contract/*.v*.example.json` payloads.

| Tool | Route | Status | Req bytes | Resp bytes | Wall ms (run1 / run2 / min) |
|---|---|---|---|---|---|
| solve (pallet, v1) | POST /api/solve | 200 | 504 | 9,404 | 6.74 / 2.45 / 2.45 |
| case-design (v2) | POST /api/case-design | 200 | 1,102 | 13,584 | 610.88 / 596.69 / 596.69 |
| case-design (v3, inner) | POST /api/case-design | 200 | 1,428 | 72,377 | 1,001.32 / 791.60 / 791.60 |
| vehicle-load (v1) | POST /api/vehicle-load | 200 | 644 | 3,624 | 6.21 / 5.07 / 5.07 |
| mixed-pallet (v4) | POST /api/mixed-pallet | 200 | 853 | 2,763 | 7.95 / 4.03 / 4.03 |

Takeaways for budgeting quote calls:
- Single-SKU solve, vehicle-load, and mixed-pallet are all **single-digit-ms**
  in-process (serial, no pool) — any added carrier HTTP round trip (realistically
  100–1000+ ms over the network) will **dominate** total request latency for
  these three tools by 1–2 orders of magnitude. A synchronous "solve then quote
  inline" design turns a ~5ms endpoint into a multi-hundred-ms one; this argues
  for either (a) a separate `/api/*/quote` endpoint called after the fact from
  the UI once geometry is already on screen, not inlined into the solve route,
  or (b) explicit loading state in the UI around the quote fetch specifically.
- Case-design (v2/v3) is already **600ms–1s** even serial (candidate sweep over
  many case layouts) — a quote call here should be per-chosen-candidate (one
  case shape), not per-candidate-in-the-sweep, or quote latency would multiply
  by the candidate count.
- Response payload sizes vary 2.7KB (mixed) to 72KB (case-design v3, inner
  layout detail) — a quote response (a handful of carrier rate rows) is tiny by
  comparison and won't be the payload-size bottleneck; carrier round-trip
  latency is the actual budget item, not bytes.

## Recommended architecture

- **New solver-adjacent package is not needed** — quoting is an *integration*
  concern (carrier HTTP calls, credentials), not geometry, so it belongs in
  `api/`, not `solver/`. Add `api/src/palletopt_api/quotes/` with:
  - `quotes/models.py` — `QuoteRequest`/`ParcelQuote`/`FreightQuote`/`QuoteResult`
    pydantic models (frozen, `extra="forbid"`, mirroring `_Wire` conventions),
    carrying case/pallet dims+weight (reusing `Dims3`-shaped fields) plus
    origin/destination address and service level.
  - `quotes/client.py` — a thin carrier client wrapper taking an injectable
    `httpx.Client`/`httpx.AsyncClient` (constructable with `MockTransport` in
    tests, §6), one adapter class per carrier family (`EasyPostClient`,
    `FreightMarketplaceClient`), each normalizing to the shared `QuoteResult`.
  - `quotes/errors.py` — `CarrierUnavailableError`, `CarrierRateError`, mirroring
    `MixedLimitError`'s role in `routes_mixed.py`.
- **New route file** `api/src/palletopt_api/routes_quotes.py`, registered in
  `main.py` next to the other six `include_router` calls (`main.py:97-103`):
  - `POST /api/quotes/parcel` — body: case outer dims + gross weight (from a
    chosen case-design `Candidate`) + addresses + requested carriers.
  - `POST /api/quotes/freight` — body: one or more pallet/build loads (dims +
    gross weight + copies, from `Solution`/`PalletBuild`) + addresses +
    equipment type (LTL/truckload/container).
  - Both follow the `run_*(app, inputs)` helper pattern from `routes_mixed.py`,
    except the "shared executor" they thread through is a carrier-client
    dependency, not `app.state.case_executor` (§7 — never reuse the geometry
    pool for I/O).
- **Where quoting runs**: directly in a sync FastAPI route (threadpool-backed),
  calling the carrier client with an explicit timeout. Not inside
  `app.state.case_executor` (wrong pool, CPU-bound), not inlined into the
  geometry solve routes (latency budget, §measured). Exposed as a second call
  the UI makes once a candidate/solution is already selected.
- **Credentials**: for the local single-user app, read
  `PALLETOPT_EASYPOST_KEY`/`PALLETOPT_FEDEX_*`/`PALLETOPT_FREIGHT_API_KEY` once
  in `create_app()` (mirrors `PALLETOPT_DB`/`PALLETOPT_CASEDESIGN_WORKERS`,
  `main.py:54,71`), stash on `app.state.carrier_keys`, inject into the carrier
  client at construction. For the later multi-tenant SaaS, replace with a
  `carrier_credentials` table (new `db.py` schema block, §5) keyed by
  tenant/org id, fetched per-request inside the route (never cached across
  tenants on `app.state`), encrypted at rest; this is a clean swap because the
  carrier-client constructor already takes keys as a parameter either way.
- **UI surfacing**: add a "Shipping quotes" panel to each existing tool's result
  view (Pallet's `TopBar` area, Case's `CaseActions`, Mixed's `MixedTool`),
  fetched via a new `web/src/lib/quoteApi.ts` (same `fetch(`${API_BASE}...`)`
  pattern as `api.ts`/`mixedApi.ts`) once a candidate/build is selected — *not*
  a fifth top-level mode, avoiding changes to `SCHEMA_VERSION_MODE`
  (`App.tsx:219`), `share.ts`'s discriminated union (`:110`), or
  `ProjectInputs` (`models.py:77-79`) for v1 of this feature. PDF export gains
  an optional quote section in each `report_*.py` builder, populated the same
  re-solve-then-quote way the vehicle page is already added to `ReportRequest`.

## Files a build would touch

- New: `api/src/palletopt_api/quotes/{__init__.py,models.py,client.py,errors.py}`,
  `api/src/palletopt_api/routes_quotes.py`, `api/tests/test_quotes_api.py`,
  `web/src/lib/quoteApi.ts`, `web/src/lib/quoteApi.test.ts`,
  `web/src/components/*/QuotePanel.tsx` (one per tool, or one shared component).
- Edited: `api/pyproject.toml` (promote `httpx` to runtime deps),
  `api/src/palletopt_api/main.py` (read carrier env vars, include new router,
  stash `app.state.carrier_keys` or a client factory), `api/src/palletopt_api/db.py`
  (`saved_addresses`/`quote_history` tables), `web/src/App.tsx` only if quotes
  become a full mode (not needed for the panel-first design), the per-tool
  result components (`TopBar.tsx`, `CaseActions.tsx`, `MixedTool.tsx`) to mount
  the new panel, `report.py`/`report_case.py`/`report_mixed.py`/`report_vehicle.py`
  if a quote section is added to PDFs, `docs/contract/` + `scripts/gen_contract.py`
  if quotes get their own committed contract example.
