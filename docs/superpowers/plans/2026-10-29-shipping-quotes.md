# Phase 6 — Shipping estimates and live quotes: implementation plan

> **Status: done, with gates open.** Tasks 0–18 merged to `main` on 2026-12-08 (`25e42c1`) and released as `v0.6.0`. Still open: G-LIVE and G-FP (live EasyPost and FedEx checks, deferred by Tyler), and G-FX and G-LS (FedEx Freight and Loadsmart, waiting on vendor API access).

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:subagent-driven-development. The Opus controller plans, rules and gates. Each task goes to a fresh Sonnet implementer (`delegate_task`), followed by a fresh Sonnet reviewer. Steps use checkbox (`- [ ]`) syntax.

**Goal:** add shipping estimates that need no account (DIM and billable weight, parcel surcharge flags, NMFC density class, linear feet, trucks needed) and on-demand quotes from the user's own carrier accounts (EasyPost, USPS and FedEx parcel now; FedEx Freight LTL and Loadsmart FTL behind gates), with saved lanes, quote history and CSV export.

**Architecture:**
- **Pure estimate maths:** a new package, `solver/src/palletopt_solver/shipping/`.
- **Carrier integration:** a new `api/src/palletopt_api/quotes/` package (credential store, allow-listed `httpx` client, per-provider adapters, quote engine) plus four new route modules.
- **Web:** a `shipping` lib/store and components mounted into the existing Case, Pallet and Mixed tools. No change to the share, project or PDF schemas.

**Tech stack:** Python 3.13, FastAPI, pydantic v2, `httpx` 0.28.1 (moved from the dev group to the API's runtime dependencies; already in `uv.lock`), SQLite, React 19 + zod + zustand + TanStack Query, Playwright, ego lite.

**Spec:** `docs/superpowers/specs/2026-10-29-shipping-quotes-design.md`, the source of truth. Section numbers below refer to it.

**Worktree:** `/Users/tylerkrebs/workspace/pallet-optimizer-phase6`, branch `feat/phase-6-shipping-quotes`, cut from `main` `150ebd5`.

**Role profiles** (each brief tells the child to read `~/.hermes/profiles/<role>/SOUL.md`): `backend-engineer` (solver and API tasks), `test-writer` (oracle), `frontend-engineer` (web), `security-auditor` (credentials review), `code-reviewer` (task reviews), `accessibility-auditor` (with the visual pass). The model is `delegation.model` (claude-sonnet-5) for every child.

---

## Global constraints

Copy these into `.superpowers/sdd/2026-10-29-shipping-quotes/global-constraints.md`. The Phase 4 rule set in `../pallet-optimizer-phase4/` is gone, so this file restates the standing rules.

- **Clean room:** no competitor product name appears anywhere (code, UI, tests, docs, commit messages).
- **Commits:** explicit paths only, `git commit -m '<msg>' -- <paths>`. New files need `git add -- <path>` first. Never use `git add -A/.`, `commit -a`, `stash`, `reset`, `checkout -- <file>` or `clean`. No merge, no push, no nested subagents.
- **No new dependencies.** The one approved change is that Task 0 moves `httpx>=0.28` into `api/pyproject.toml`.
- **Python:** run it as `env -u PYTHONPATH uv run …`.
- **Gates before every commit:** `make lint-py`, and `cd web && npm run lint && npx tsc -b`.
- **R5 resource rule:** run only your task's test files plus lint, one test process at a time, in the foreground. The controller runs the full suites, the benches and e2e.
- **TDD:** RED output captured, then GREEN. Every new test gets a sabotage check, done **on a scratch copy only** (`~/.hermes/cache/scratch/p6-<task>/`), never in the shared tree.
- **Scratch files** go only under `~/.hermes/cache/scratch/`.
- **Ports:**
  - 8765 isn't ours (an SSH tunnel); never touch it.
  - The controller owns e2e on 8769/5177.
  - Per-task visual checks: W2 uses 8781/5191, W3 8782/5192, W4 8783/5193, V1 8784/5194.
  - Serve the web with a scratch vite config copied from `~/.hermes/cache/scratch/palletopt-run/vite.run.config.mjs`, with root, port and proxy changed.
- **Visual checks** use ego lite (`ego-browser nodejs`; read `ego-browser skill` first), with `PALLETOPT_QUOTES_FAKE=1` and a scratch `PALLETOPT_DB` and `PALLETOPT_CREDENTIALS`. Read the numbers in your screenshots against the fixtures.
- **No live carrier calls** in any test or task. The only live call in this phase is the controller's EasyPost check (criterion 9).
- **Secrets:** never print, log, commit or echo a credential value, including in reports. Test credentials in fixtures are obvious fakes (`EZTK_fake_0000`, `client_secret_fake`).
- **Frozen:** every v1–v4 and vehicle contract file, `report*.py`, the share and project schemas (`web/src/lib/share.ts` unions, `ProjectInputs`), `SCHEMA_VERSION_MODE`, and the slice-1 to Phase 4.1 solver modules except as listed in a task's Files.

## Interfaces fixed up front

Task 0 commits these. Changing one means returning NEEDS_CONTEXT to the controller.

**Python, `solver/src/palletopt_solver/shipping/` (pure; no I/O):**
```python
# units.py
MM_PER_IN = 25.4; KG_PER_LB = 0.45359237
def inch_up(mm: float) -> int                      # ceil(mm/25.4 - 1e-9)
def lb(kg: float) -> float
# rules.py
@dataclass(frozen=True) class RuleSet: effective_from: date; dim_divisor: dict[str, int]; usps_dim_threshold_in3: int; ... ; sources: dict[str, tuple[str, str]]
RULES_2026: RuleSet; def current_rules(today: date) -> RuleSet
# models.py  (wire, frozen, extra="forbid")  — spec §2.5 field-for-field
class PackageIn, HandlingUnitIn, EstimateRequest, Flag, CarrierParcelEstimate, PackageEstimate, HandlingUnitEstimate, ShipmentEstimate, EstimateResult
# parcel.py
def parcel_estimate(pkg: PackageIn, rules: RuleSet) -> PackageEstimate
# freight.py
def nmfc_class(density_lb_ft3: float, rules: RuleSet) -> str
def handling_unit_estimate(hu: HandlingUnitIn, rules: RuleSet) -> HandlingUnitEstimate
def shipment_estimate(hus: list[HandlingUnitIn], rules: RuleSet) -> ShipmentEstimate
def estimate(req: EstimateRequest, today: date) -> EstimateResult
```

**Python, `api/src/palletopt_api/quotes/`:**
```python
# credentials.py
@dataclass(frozen=True) class StoredCredential: provider: str; environment: Literal["test","production"]; fields: dict[str,str]   # __repr__ masks secrets
class CredentialStatus(BaseModel): provider, modes, connected, environment, hint, fields_set, last_test, gate: str | None
class CredentialStore(Protocol): get/put/delete/list   (spec §3.2)
class FileCredentialStore: __init__(self, path: Path)
PROVIDERS: dict[str, ProviderInfo]   # name -> modes, fields, secret_fields, hosts{env: {api, oauth}}, help_text, gate
def get_org_id(request: Request) -> str            # returns "local"
# http.py
def make_client(provider: str, environment: str, *, transport: httpx.BaseTransport | None = None) -> httpx.Client  # allow-list, 3s/10s, no redirects
def decode_json(resp: httpx.Response) -> Any       # json.loads(resp.text, parse_float=Decimal)
def to_cents(value: Decimal | str | int) -> int    # half-up
class TokenCache: get(org, provider, env, fetch: Callable[[], tuple[str, int]]) -> str; clear(org, provider)
# models.py  (wire)  — spec §4.2–4.3 field-for-field
class Lane, FreightLane, ParcelPackageIn, QuoteParcelRequest, FreightHandlingUnitIn, QuoteFreightRequest, RateLine, ProviderErrorOut, CompareEntry, ParcelPackageResult, QuoteParcelResult, QuoteFreightResult
# errors.py
class ProviderError(Exception): code: str; message: str; http_status: int | None; retry_after_s: int | None
# providers/base.py
class ParcelProvider(Protocol): name: str; def parcel_rates(self, client, cred, lane: Lane, pkg: ParcelPackageIn) -> list[RateLine]
class FreightProvider(Protocol): name: str; def ltl_rates(...)->list[RateLine]; def ftl_rates(...)->list[RateLine]
REGISTRY: dict[str, Callable[[], object]]           # lazy imports by provider name; "fake" only when PALLETOPT_QUOTES_FAKE=1
# engine.py
def run_parcel(org_id, store, req, *, clock=time.monotonic, budget_s=15.0, transports=None) -> QuoteParcelResult
def run_freight(org_id, store, req, *, clock=time.monotonic, budget_s=15.0, transports=None) -> QuoteFreightResult
```

**DB (`db.py`):** the `saved_lanes` and `quote_history` tables (spec §6), plus `insert_quote_history(conn, row: dict) -> None` (prunes to 500 per org), `list_quote_history`, `get_quote_history`, `clear_quote_history`, `insert_lane`, `list_lanes`, `delete_lane`.

**Routes** (Task 0 registers empty routers in `main.py`; tasks fill them):
- `routes_shipping.py` (`/api/shipping/estimate`)
- `routes_carriers.py` (`/api/carriers…`)
- `routes_quotes.py` (`/api/quotes/parcel`, `/api/quotes/freight`)
- `routes_history.py` (`/api/lanes…`, `/api/quotes/history…`)
- shared `origin_guard` dependency in `quotes/security.py`

**Web (TypeScript):**
- `web/src/lib/shippingSchema.ts` exports zod schemas and types named after the Python models (`EstimateResult`, `RateLine`, `QuoteParcelResult`, `QuoteFreightResult`, `CredentialStatus`, `Lane`, …).
- `web/src/lib/shippingApi.ts` exports `estimate`, `listCarriers`, `putCarrier`, `deleteCarrier`, `testCarrier`, `quoteParcel`, `quoteFreight`, `listLanes`, `saveLane`, `deleteLane`, `listHistory`, `getHistory`, `clearHistory`, plus `historyCsvUrl`.
- `web/src/state/shippingStore.ts` exports `useShippingStore` with `{lanes: Record<Tool, LaneDraft>, results: Record<Tool, {result, fingerprint}>, carriersOpen, …}`.

---

## Waves and file ownership

| Wave | Tasks (parallel) | Rule |
|---|---|---|
| 0 | Task 0 (controller) | seams, models, routers, DB tables, `httpx` dependency |
| 1 | 1 parcel maths · 2 freight maths · 3 oracle · 4 credentials + carriers routes · 5 HTTP + engine + fake · 6 web lib + store | disjoint files; every consumer codes against Task 0's interfaces |
| 2 | 7 estimate + quote routes · 8 lanes/history/CSV · 9 EasyPost · 10 USPS · 11 FedEx parcel · 12 web Carriers dialog + history | reviews of wave 1 run alongside |
| 3 | 13 web Case designer (flags + ShippingPanel; owns `App.tsx` and `CandidateTable.tsx`) · 14 contracts | |
| 4 | 15 web Freight panel (Pallet in `App.tsx`, `MixedTool.tsx`) · 16 security review of the credential and quote paths | |
| 5 | 17 visual and a11y pass (ego lite) · 18 e2e | then the controller's final gate |
| gated | G-LIVE (controller) · G-FP · G-FX · G-LS | run whenever their inputs arrive |

Each wave's reviews run alongside the next wave. The controller's full gate runs at every wave boundary (lint, tsc, full pytest, full vitest, `gen_contract --check`, frozen diff).

---

### Task 0: Controller — seams (main session)

**Files:**
- Create: `solver/src/palletopt_solver/shipping/{__init__,units,rules,models}.py`, `api/src/palletopt_api/quotes/{__init__,models,errors,security}.py`, `api/src/palletopt_api/quotes/providers/{__init__,base}.py`, `api/src/palletopt_api/routes_{shipping,carriers,quotes,history}.py` (empty routers)
- Modify: `api/pyproject.toml` (add `httpx>=0.28`), `api/src/palletopt_api/main.py` (include 4 routers; read `PALLETOPT_CREDENTIALS`, `PALLETOPT_QUOTES_FAKE` and `PALLETOPT_ALLOWED_ORIGINS` once into `app.state`), `api/src/palletopt_api/db.py` (2 tables plus the history and lane functions with tests)
- Test: `solver/tests/shipping/test_rules.py` (every RuleSet field has a source; `current_rules` picks by date; a staleness test fails 400 days after `effective_from`), `api/tests/test_db_shipping.py`

- [ ] Write the models field-for-field from spec §2.5, §4.2–4.3 and §6. Commit them with a model round-trip test per model and a `uv lock --check` showing no new packages.
- [ ] Run `make lint-py`, the new tests, and `git diff --stat main -- docs/contract web/src/lib/share.ts` (expect empty). Commit.

### Task 1: Solver — parcel estimate

**Files:** Create `solver/src/palletopt_solver/shipping/parcel.py`, `solver/tests/shipping/test_parcel.py`.
**Interfaces:** consumes `units`, `rules`, `models`; produces `parcel_estimate`.

- [ ] **Tests:** E1–E6 from §2.2, every cell (dims, cube, `actual_lb` to 3 dp, `actual_lb_up`, `dim_lb`, per-carrier `billable_lb`, every flag code and sub-code). Also:
  - `inch_up(1219.2) == 48`, `inch_up(1219.3) == 49`;
  - a USPS cube of exactly 1,728 → no DIM; 1,729 → DIM;
  - USPS `usps_dim_capped` on E5;
  - UPS `Large` suppresses `AH` and sets billable to 90 (E6);
  - the UPS note "UPS DIM assumes daily/account rates (÷139)" present.
- [ ] Implement `parcel_estimate`, with thresholds read only from the `RuleSet`.
- [ ] Sabotage on a scratch copy (`>` → `>=` on L+girth 105, and drop the 70 cap): E3 and E5 fail. Commit.

### Task 2: Solver — freight estimate

**Files:** Create `solver/src/palletopt_solver/shipping/freight.py`, `solver/tests/shipping/test_freight.py`, `solver/tests/bench/test_bench_shipping.py`.
**Interfaces:** consumes `units`, `rules`, `models`, `palletopt_solver.vehicle.load.load_vehicle`, the `key == "us-53-van"` entry of the `vehicle.presets.VEHICLE_PRESETS` tuple, and `vehicle.limits.MAX_FOOTPRINTS`; produces `nmfc_class`, `handling_unit_estimate`, `shipment_estimate` and `estimate`.

- [ ] **Tests:**
  - F1 (density 8.9287 → "100"; recompute with `build_mixed_pallets` on the v4 contract example and the build's placement bbox vs the deck: 48 × 40 × 22 in, 218.258 lb), F2, F3;
  - all 12 band edges both sides;
  - linear ft: 12 GMA → 20.0, 13 → 23.3; a 40 × 40 in pallet → per_row 2, rows 40 in;
  - trucks: 40 GMA 1219.2 × 1016 × 1500 mm at 600 kg → 2 (30 per van, `load_vehicle`), at 900 kg → 2 (20 per van);
  - > 8 distinct footprints, or a footprint outside `UnitLoad`'s range → the closed-form path, with the line labelled "rough";
  - multi-line → "approximate";
  - FTL suggestion at 6 pallets / 10,000 lb, and not below;
  - the volume-LTL advisory above 12.0 ft.
- [ ] **Bench** (`-m bench`): `load_vehicle` path at 8 awkward footprints (random sides 300–1,400 mm, 20 units each, seeded) ≤ 500 ms serial; closed-form at 60 lines ≤ 20 ms. If the 500 ms misses, return NEEDS_CONTEXT with the numbers. Don't change the cut-off yourself.
- [ ] Sabotage the band edge `<` → `<=` on a scratch copy: F3 fails. Commit.

### Task 3: Independent oracle for the estimates (test-writer)

**Files:** Create `solver/tests/shipping/oracle.py`, `solver/tests/shipping/test_estimate_properties.py`.
**Independence:** write it from spec §2 only. Don't open `parcel.py` or `freight.py`. `models.py`, `units.py` and `rules.py` may be read.

- [ ] **Oracle** recomputes billable weight and flags (per carrier) and density/class for a package or handling unit.
- [ ] **Property tests** (hypothesis, seeded; the cases cover ≥ 10% heavy, ≥ 10% long > 96 in, and ≥ 10% cube in 1,700–1,760 in³):
  - 2,000 packages: the oracle agrees with `parcel_estimate`;
  - 500 handling units: the class agrees, and density is monotone in weight.
  - The test is marked `xfail(strict=True, reason="needs Task 1/2")` until those land; the controller removes the marker after wave 1.
- [ ] Self-check with hand-built cases at every threshold ±1 unit. Commit.

### Task 4: API — credential store, Origin guard, carriers routes (backend-engineer)

**Files:** Create `api/src/palletopt_api/quotes/credentials.py`, `api/tests/test_credentials.py`, `api/tests/test_carriers_api.py`; fill `routes_carriers.py` and `quotes/security.py`.

- [ ] **Tests:**
  - **File store:** file mode 0600 and directory 0700 when created; atomic write (temp file plus `os.replace`); a world-readable file is fixed at start-up with a warning; `repr` masks secrets.
  - **Routes:** PUT with omitted secret fields keeps the stored value; an unknown provider or field → 422; GET shows only the last-4 hint; DELETE → 204.
  - **Gates:** `gate` is reported for `fedex` LTL and `loadsmart` ("Saved — quotes coming soon").
  - **Test connection:** dispatches to the provider's `test_connection` from `REGISTRY`, faked with `MockTransport`.
  - **Origin guard:** missing, `null` and foreign `Origin` → 403 on PUT, DELETE and test, and on any route using the guard; JSON content type required.
  - **Leak sweep:** after PUT with known secrets, they appear in no GET body, error body, captured log (`caplog`) or file other than the store file. This includes a forced `httpx.ConnectError` raised from a fake adapter, logged by the wrap.
- [ ] Implement `get_org_id`, `FileCredentialStore`, `PROVIDERS` (fields, hosts and help text exactly as in spec §3.1, §3.1a and §9), the routes, and the logging redaction filter. Commit.

### Task 5: API — HTTP client, token cache, engine, fake provider (backend-engineer)

**Files:** Create `api/src/palletopt_api/quotes/{http,engine}.py`, `api/src/palletopt_api/quotes/providers/fake.py`, `api/tests/test_quote_http.py`, `api/tests/test_quote_engine.py`.

- [ ] **Tests:**
  - **Allow-list:** a foreign host or a redirect → `blocked_host`; per-provider, per-environment hosts from `PROVIDERS`.
  - **Money:** `decode_json` gives `Decimal`; `to_cents(Decimal("2.675")) == 268` and `to_cents(Decimal("1.005")) == 101`.
  - **Token cache:** reused until 60 s before expiry; cleared on `clear`; a 401 refreshes once and retries once.
  - **Engine with fakes:** 3 providers, one slow (sleeps past the budget; use a 0.5 s `budget_s` in the test) and one raising, → good lines + `timeout` + error, returning within budget + 0.2 s. Lines sorted (amount, provider, service_code). A per-request pool.
  - **Concurrency:** the 4-request semaphore gives a 5th concurrent call `quotes_busy` (barrier-synchronised test).
  - **Hazmat** → no provider call and `hazmat_unsupported`. Gated → `provider_not_available`. Nothing connected → `not_connected` per mode.
  - The `compare` and `basis` rules (spec §4.3); cost per unit is the ceiling.
  - **Fake provider:** deterministic rates derived from package size and lane (formula documented in `fake.py`); `environment` "test"; only importable when `PALLETOPT_QUOTES_FAKE=1`.
- [ ] Implement, then commit.

### Task 6: Web — shipping lib, API client, store (frontend-engineer)

**Files:** Create `web/src/lib/shippingSchema.ts`, `web/src/lib/shippingApi.ts`, `web/src/state/shippingStore.ts`, `web/src/test/shippingFixtures.ts`, and their tests.

- [ ] zod schemas field-for-field from spec §2.5, §3.3, §4.2–4.3 and §6. `nmfc_class` is a string; money is integer cents.
- [ ] **Fixtures:** E1, E5 and E6 estimates; the F1 handling unit; a parcel quote with 2 providers and 1 error; a freight quote with LTL, FTL, parcel and compare entries (parcel `basis: scaled_estimate`); a carriers list including a gated row.
- [ ] **API client:** quote calls go through `useMutation` hooks (`useParcelQuote`, `useFreightQuote`), never `useQuery`, plus `useEstimate` (a query keyed by the inputs' fingerprint).
- [ ] **Store:** the last lane per tool, the result plus input fingerprint per tool, and a selector `isStale(tool, currentFingerprint)`. A test asserts no credential field exists anywhere in store state after `putCarrier`.
- [ ] Commit.

### Task 7: API — estimate and quote routes (backend-engineer)

**Files:** fill `routes_shipping.py` and `routes_quotes.py`; tests `api/tests/test_shipping_api.py`, `api/tests/test_quotes_api.py`.

- [ ] **Tests:** every §2.5 and §4.3 validation rule → 422 with `loc` (ZIP, dates today..+30 using a frozen clock via a dependency override, the accessorial enum, ≤ 20 lines, Σ count ≤ 2,000, ≤ 5 packages); hazmat; a quote with the fake provider writes one `quote_history` row (`tool` stored); the Origin guard applied; `units_per_case` named everywhere.
- [ ] Commit.

### Task 8: API — lanes, history, CSV (backend-engineer)

**Files:** fill `routes_history.py`; test `api/tests/test_history_api.py`.

- [ ] **Tests:** lanes CRUD (name unique per org → 409); history list and get; pruning at 500; clear; CSV header exactly as in spec §6 (`amount_usd` "8.20", a `basis` column); the formula guard on `=SUM(1)`, `+1`, `-1` and `@x`; no credential string in any row (seeded secret sweep).
- [ ] Commit.

### Task 9: Provider — EasyPost (backend-engineer)

**Files:** Create `api/src/palletopt_api/quotes/providers/easypost.py`, `api/tests/providers/test_easypost.py`, `api/tests/providers/fixtures/easypost_*.json`.

- [ ] Fixtures come from `docs/research/shipping-quotes/6-parcel-contracts.md` (rates response, carrier_accounts, an error). If the controller's G-LIVE check has run, use its recorded, scrubbed responses instead and note it.
- [ ] **Tests:**
  - the request equals the fixture (`POST /beta/rates`, Basic auth with the key as username, inches and ounces rounded up as in C1, ZIP-only addresses per the G-LIVE finding);
  - normalisation (`rate` → `account`, list/retail into `notes`, cents);
  - `messages[]` → per-carrier notes; 401 → `auth_failed`; 429 → `rate_limited` with `Retry-After`;
  - `mode` vs the stored environment → `env_mismatch`;
  - `test_connection` uses `GET /v2/carrier_accounts`.
- [ ] Commit.

### Task 10: Provider — USPS (backend-engineer)

**Files:** `providers/usps.py`, tests and fixtures.

- [ ] Download the USPS Domestic Prices v3 OpenAPI (URL in research 6) to `docs/research/shipping-quotes/usps-prices-v3.yaml` and commit it. Request and response field names come only from it.
- [ ] **Tests:**
  - OAuth client-credentials (form body, token caching);
  - the rates request for each service the spec quotes (Ground Advantage, Priority Mail, Priority Mail Express; one call per mail class if the API needs it, with the count documented);
  - a numeric `price` fixture using a sub-cent value proves `parse_float=Decimal`;
  - the error schema maps to codes;
  - the host-fallback rule (spec §3.1a): a DNS or 404 failure on the onboarding host tries the alternative pair once and reports which one worked.
- [ ] Commit.

### Task 11: Provider — FedEx parcel (backend-engineer)

**Files:** `providers/fedex.py` (parcel part only; LTL is G-FX), tests and fixtures.

- [ ] **Tests:**
  - OAuth;
  - `POST /rate/v1/rates/quotes` with `rateRequestType ["ACCOUNT","LIST"]` and `accountNumber`;
  - ACCOUNT → the line, LIST → `notes`;
  - a numeric `totalNetCharge` sub-cent fixture;
  - unconfirmed response fields are optional, and the fixtures are labelled "doc-derived";
  - surcharges (`shipmentRateDetail.surCharges[]` if present) go into `notes`.
- [ ] ZIP-only per G-FP: build the request with `postalCode` and `countryCode`, plus `city`/`stateOrProvinceCode` only when the lane provides them. A FedEx validation error mentioning city or state becomes `invalid_request` "FedEx needs city and state for this lane".
- [ ] Commit.

### Task 12: Web — Carriers dialog and Quote history (frontend-engineer)

**Files:** Create `web/src/components/shipping/{CarriersDialog,QuoteHistory}.tsx` and tests. Modify `web/src/components/TopBar.tsx` (a "Carriers" button in every tool's bar).

- [ ] **Tests:**
  - **Status per row:** the five states including "Saved — quotes coming soon".
  - **Edit flow:** help text exactly as in spec §9 per provider; the edit form clears secret inputs after save; the hint is shown.
  - **Test connection** and **Disconnect**.
  - **History tab:** list, expand, "Export CSV" link, Clear (with a confirm).
  - **App-level test:** TopBar → dialog → connect fake → test OK.
- [ ] Visual check in ego lite (8781/5191) at 1440. Commit.

### Task 13: Web — Case designer flags and ShippingPanel (frontend-engineer)

**Files:** Create `web/src/components/shipping/{ParcelFlags,ParcelCheck,LaneForm,RateTable,ShippingPanel}.tsx` and tests. Modify `web/src/components/case/CandidateTable.tsx` (Billable wt and Parcel flags columns, from one `useEstimate` over all candidates) and `web/src/App.tsx` (`CaseAppBody` mounts `ShippingPanel` for the selected candidate).

- [ ] **Tests:**
  - columns render E1/E5/E6 fixture values with tooltips;
  - ParcelCheck wording, including "not applied" for a USPS cube ≤ 1 ft³;
  - LaneForm validation (ZIP, date window) and the saved-lane picker;
  - **Get parcel quotes** shows the RateTable, cost per unit (ceiling), surcharges in notes and the TEST badge;
  - **Quote shipping for top 5:** the active-sort line text, the result sorted by cost per unit, the "Cheapest of these 5" badge;
  - the stale state after editing the product;
  - hazmat refusal; not connected with a link; partial-failure row; footer text verbatim.
- [ ] Visual check (8782/5192). Commit.

### Task 14: Contracts (backend-engineer)

**Files:** Modify `scripts/gen_contract.py`. Create `docs/contract/shipping-estimate-{request,result}.v1.example.json`, `parcel-quote-{request,result}.v1.example.json`, `freight-quote-{request,result}.v1.example.json` (all via the fake provider with a fixed clock), `api/tests/test_contract_shipping.py`, `web/src/lib/shippingContract.test.ts`.

- [ ] The generator must be deterministic (`quoted_at` and timings fixed). `--check` passes, and the existing contract files are byte-identical.
- [ ] Commit.

### Task 15: Web — FreightPanel for Pallet and Mixed (frontend-engineer)

**Files:** Create `web/src/components/shipping/{FreightPanel,HandlingUnitTable,CompareModes}.tsx` and tests. Modify `web/src/App.tsx` (`PalletAppBody` mounts `FreightPanel` for the selected solution, with a pallet-count input defaulting to 1) and `web/src/components/mixed/MixedTool.tsx` (mounts it for the builds).

- [ ] **Tests:**
  - **Handling units** from the Pallet tool use max(deck, load) × height, and from Mixed each build × copies with the placement bbox. Class, density, linear ft and trucks shown with the "approximate"/"rough" labels.
  - **Accessorials** and the per-line stackable toggle.
  - **FTL request rule:** truckload is requested only at ≥ 6 pallets / 10,000 lb or with "Also quote truckload".
  - **LTL and FTL tables:** gated placeholder text verbatim.
  - **Parcel mode:** shown only when ≤ 200 cases and no package is `Over max`.
  - **CompareModes:** cheapest highlighted; parcel chip reads "(estimate, N × single-case rate)".
  - Stale state; hazmat refusal.
- [ ] Visual check (8783/5193). Commit.

### Task 16: Security review of the credential and quote paths (security-auditor, read-only)

- [ ] Review Tasks 4, 5, 7, 8, 9, 10 and 11 against spec §3 and criteria 3–4. Try to:
  - leak a secret via logs, errors, history, CSV or web state;
  - bypass the Origin guard (missing, `null`, case variants, a trailing slash);
  - reach a foreign host (redirect, DNS-like host strings, userinfo `@` tricks in a configured URL);
  - cause CSV injection;
  - abuse path traversal in `PALLETOPT_CREDENTIALS`.
- [ ] Write `.superpowers/sdd/2026-10-29-shipping-quotes/task-16-review.md` (findings S-C/I/M with file:line evidence).

### Task 17: Visual and accessibility pass (frontend-engineer plus accessibility-auditor brief)

- [ ] In ego lite at 1024×768, 1440×900 and 1920×1080, with the fake provider: every new panel reachable (clientHeight vs scrollHeight), tables not clipped, badges not colliding, and the numbers read from the screenshots against the fixtures.
- [ ] Keyboard path through the Carriers dialog and both quote forms; screen-reader labels for TEST and the flags.
- [ ] Fix CSS and labels only; behaviour changes go back to the controller. Commit.

### Task 18: e2e (controller-run; the implementer writes the specs)

**Files:** Create `e2e/tests/phase6.spec.ts`; modify the e2e web server env (`PALLETOPT_QUOTES_FAKE=1`, a temp credentials file).

- [ ] Specs:
  - case design → connect fake → quote top 5 → the "Cheapest of these 5" badge;
  - mixed order-8 → freight quotes → compare modes;
  - the Carriers dialog connect/disconnect.
- [ ] The existing 6 tests stay unchanged. Commit.

### G-LIVE: EasyPost live check (controller, main session; needs Tyler's test key)

- [ ] Tyler pastes the **test** key through the app's Carriers dialog. The controller never types it into chat or logs.
- [ ] Quote E1 from 93101 to 10001. Record the scrubbed request and response shapes as fixtures for Task 9 (ZIP-only addresses accepted? `messages[]` shape).
- [ ] Criterion 9 passes: ≥ 1 USPS line with `environment: "test"`. Log it in `progress.md`.

### G-FP / G-FX / G-LS (run when their inputs arrive)

- **G-FP** (after owner step 3): one FedEx sandbox parcel call confirms ZIP-only. If FedEx needs a state, a small web task adds the optional City and State lane fields (spec §3.1a).
- **G-FX** (after owner step 3b): a FedEx Freight LTL adapter task from the exported collection: `CLASS_xxx` mapping, accessorial enums, `freight_account_number`, the test-connection LTL call.
- **G-LS** (after owner step 4): a Loadsmart adapter task from the docs the Account Manager provides. If Loadsmart confirms there is no quote endpoint, apply the spec §3.1a failure path (no shipment creation; the FTL decision goes back to Tyler).

---

## Review Focus (inputs no task's happy path covers)

1. **Exact-inch and exact-threshold inputs** (1219.2 mm, cube = 1,728, L+girth = 105/130/165, density on a band edge): Tasks 1 and 2 pin both sides, and Task 3's generator over-samples them.
2. **A carrier returning money as a JSON number with sub-cent digits:** Tasks 5, 10 and 11 pin `parse_float=Decimal` with 2.675 → 268.
3. **A slow or hanging carrier plus a second user's request at the same time:** Task 5's budget and semaphore tests.
4. **A secret reaching a log through an exception repr or EasyPost's Basic-auth username:** Tasks 4 and 16.
5. **An order whose cases fail parcel limits, or a mixed order with > 8 distinct footprints:** Tasks 15 and 2 (parcel mode hidden; closed-form trucks, labelled "rough").

## Final gate (controller)

- Lint, `tsc`, full pytest, full vitest, benches (including Task 2's), `gen_contract --check`, the frozen diff vs `150ebd5`, the clean-room name grep (excluding docs/research), and e2e (all existing tests plus phase 6).
- An ego lite look at the case designer top-5 compare and the mixed order-8 freight panel.
- Reconcile every task (commit + report + review).
- Then the merge question, listing which gates are still open.
