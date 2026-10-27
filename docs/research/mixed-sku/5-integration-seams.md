# Integration seams for a third tool: "Mixed pallet"

Order of many SKUs -> one or more mixed pallets, built in flat layers. Recon
only; no product code touched; this file is the sole repo write.

## 1. SOLVER

### 1.1 Public API & conventions

- Root re-exports: `solver/src/palletopt_solver/__init__.py:34-67` (`__all__`
  lists `Case`, `Pallet`, `Constraints`, `Inputs`, `solve`, `q`/`qw`,
  `SOLVER_VERSION`, `check_problem_size`, limit constants). A `mixed/` package
  should get its own small `__init__.py` re-export list, same shape as
  `casedesign/__init__.py:10-36` / `vehicle/__init__.py:6-53`.
- `_Wire` base: `extra="forbid", frozen=True` (`models.py:24-27`), **redeclared
  per subpackage** (`vehicle/models.py:25-29` etc.) rather than imported — do
  the same in `mixed/models.py`.
- `schema_version`/`mode` discriminators: `Inputs` is `(1, "single_sku_case")`
  (`models.py:77-78`); vehicle is `(1, "vehicle_load")`
  (`vehicle/models.py:104-105`); case design is `(2|3, "case_design")`
  (`api/src/palletopt_api/models.py:72-76`). A mixed tool needs a fresh,
  never-reused `(schema_version, mode)` pair (next free `schema_version` is 4)
  — the API's project dispatch keys off this exact pair (`routes_projects.py:31-35`).
- Cross-field errors: raise `pydantic_core.ValidationError.from_exception_data`
  with an explicit `loc`, never a bare `ValueError`, inside
  `@model_validator(mode="after")` (`models.py:83-139`, `vehicle/models.py:62-88,111-135`)
  — so FastAPI's 422 carries a field path. Follow this for any new
  mixed-pallet cross-field rule.
- `q()`/`qw()` (`units.py:13-20`): mm->integer µm / kg->integer mg, round to
  *nearest*; `q_floor`/`qw_floor` (`units.py:23-32`) round limits *down* via
  `Decimal(repr(x))` to dodge float noise. Use these at every mm/kg boundary,
  never hand-rolled rounding.
- Limits pattern: `check_problem_size(inputs)` is pure/O(1)-per-upright,
  called from inside the model's own validator before any search runs
  (`models.py:122-138`), with its own measured `UPPER_SNAKE` constants and a
  "how measured" docstring (`limits.py:17-108,118-123`). Vehicle mirrors this
  with its own `vehicle/limits.py` (`MAX_FOOTPRINTS`, `MAX_LOADS`). A mixed
  package needs its *own* `limits.py` with its own measured constants (max
  SKUs/order, max placements/pallet) — don't add mixed constants to slice 1's.
- `SOLVER_VERSION` (`version.py:3`, `"0.1.0"`): bump on any mixed-pallet
  algorithm change that could move a committed numeric result.

### 1.2 Subpackage shape & the no-pools-in-solver rule

- `casedesign/`, `innerdesign/`, `vehicle/` each have their own `models.py` +
  `limits.py` + algorithm module(s), re-exported via `__init__.py`.
  `vehicle/__init__.py:1-5`: depends only on slice 1, "never on `casedesign`
  or `innerdesign`." A `mixed/` package should match this shape and may
  depend on slice 1 (and on `vehicle.load_vehicle` for "on vehicle" later),
  but shouldn't cross-depend on `casedesign`/`innerdesign` without a spec reason.
- **No pools created in the solver.** Every orchestration fn takes
  `executor: Executor | None = None` and only *uses* it —
  `casedesign/sweep.py:11-12` ("`design_cases` never creates a process pool
  itself"); same signature at `vehicle/load.py:179,339-348`. The one real
  `ProcessPoolExecutor` is built/warmed/owned by the API
  (`api/src/palletopt_api/main.py:39-47,72-90`, `app.state.case_executor`). A
  mixed-pallet orchestration fn must take the same `executor=` kwarg, run
  serial on `None`, and dispatch via a top-level JSON-in/JSON-out picklable
  job fn (model: `casedesign.sweep.solve_job`, `vehicle.load.floor_job`
  at `vehicle/load.py:105-129`).
- Pool-worth threshold: `_POOL_MIN_JOBS=8` (`casedesign/sweep.py:85-86`),
  `_POOL_MIN_FOOTPRINTS=8` (`vehicle/load.py:45-48`, "mirrors casedesign's").
  Apply the same kind of threshold to a batch of per-SKU solves (1.3).
- Degradation: `BrokenProcessPool` caught at the call site
  (`vehicle/load.py:364-370`), falls back to serial, surfaced via a
  `meta.pool_degraded: bool` field (`vehicle/models.py:171-174`) the API uses
  to swap in a fresh pool (2.1). A mixed result type needs the same field if
  it ever uses the pool.

### 1.3 Reusing slice-1 `solve()` for one SKU's best homogeneous layer

Pattern (mirrors `vehicle/load.py:61-129`'s `_floor_inputs`/`floor_job`
exactly): build a padded `Inputs` via `model_construct` (skips `Inputs`'s own
validator, so a mixed builder classifies failures itself — call
`check_problem_size` manually first, as `vehicle/load.py:97-102`'s
`_passes_problem_size` does), with `Case` = the SKU's dims/weight/uprights,
`Pallet` = the real target pallet, and `Constraints(max_load_height_mm =
pallet.height_mm + case_H, max_gross_weight_kg = 1e9, max_layers=1)`. Call
`solve(inputs, exact_phase=True)`; `result.solutions[0]` (if any) is the best
single-layer arrangement — `cases_per_layer` and `layer_a: list[Placement]`
(`x_mm,y_mm,dx_mm,dy_mm`, `solver/.../models.py:146-151,183`) are directly
usable as one SKU's candidate block in a mixed layer. `max_layers=1`
(`models.py:73`) plus a one-case-height budget is what forces `k<=1` in
`pipeline._stack_upright`/`layer_count` (`pipeline.py:316`); rank
(`pipeline.py:481-491`) then returns the best such layout first.

Cost: one full `solve()` per *distinct* SKU, same per-call cost already
measured in `limits.py`'s probe table (`:61-77`, ~0.01-3.0s, bounded by the
three `MAX_*` constants). For N>~8 distinct SKUs, batch through the shared
pool via a new `floor_job`-style JSON job fn rather than calling `solve()`
directly in a loop inside a (pool-less, per 1.2) orchestration function.

### 1.4 Vehicle's `UnitLoad`, for a later "On vehicle" feed

`UnitLoad` (`vehicle/models.py:91-100`): `key` (<=120 chars),
`length_mm`/`width_mm` (300-5000), `height_mm` (1-4500), `gross_weight_kg`
(>0), `units` (>=1) — one footprint-per-key, consumed by
`VehicleLoadInputs.loads` (`vehicle/models.py:103-107`). The existing bridge
is `report_vehicle.py`'s `build_unit_load("pallet"|"case", pallet, solution,
count)`, which bounds-checks *before* constructing `UnitLoad`
(`report_vehicle.py:56-64,71-80`, raising `UnitLoadOutOfVehicleBoundsError`,
a controlled domain error, not a bare pydantic one). A finished mixed pallet
becomes exactly one `UnitLoad` the same way; apply the identical bounds
check against its overall footprint/height. `units` on one `UnitLoad` means
"N identical copies" — N *different* mixed pallets from one order need either
N `UnitLoad` entries or a determinism guarantee; flag as an open question (risk 7).

## 2. API

### 2.1 Routes, router registration, pools

- One `routes_<feature>.py` per area, each a `router = APIRouter(prefix=...)`
  included in `main.py:96-101` via `app.include_router`. A mixed tool needs
  its own `routes_mixed.py` + inclusion, same shape.
- **One shared pool for the whole app**: built at `main.py:39-42`, warmed at
  `:45-47`, stored at `app.state.case_executor` by the lifespan handler
  (`:72-90`); every pool-using route reads `request.app.state.case_executor`
  and passes it through (`routes_casedesign.py:77,133`). A mixed route reuses
  this same pool — it does not get its own. `PALLETOPT_CASEDESIGN_WORKERS=0`
  (`main.py:70,74`) governs it for every feature, mixed included.
- Degraded-pool swap: `_replace_degraded_pool(app)`
  (`routes_casedesign.py:37-49`) builds a fresh executor and shuts the old one
  down (`wait=False, cancel_futures=True`) whenever `meta.pool_degraded` comes
  back true (`routes_casedesign.py:86-87,142-143`). Any mixed route
  dispatching to the pool must do the same check-and-replace.
- 422 conventions: (a) ordinary pydantic field 422s pass through untouched;
  (b) a non-pydantic domain error (e.g. `UnitLoadOutOfVehicleBoundsError`) is
  caught and turned into a hand-built body `{"detail": [{"loc": ["body",
  "vehicle_load"], "msg": str(exc), "type": "value_error"}]}`
  (`routes_solve.py:66-72`, `routes_casedesign.py:182-188`); (c) a custom
  `APIRoute` subclass (`routes_casedesign.py:52-70`, `_CaseDesignRoute`)
  rewrites FastAPI's injected discriminated-union index out of `loc` — needed
  only because that endpoint's body param is itself a union; a plain
  `MixedPalletInputs` body param wouldn't need it unless later unioned.
- PDF builders: `report.py` exports shared primitives (`TIMES`,
  `draw_key_line`, `fmt_length`, `fmt_pct`, `fmt_weight`) reused by
  `report_vehicle.py:38` and (by the same convention) `report_case.py`; a new
  `report_mixed.py` should import from `report.py` rather than reimplement
  formatting, and can reuse `report_vehicle.py`'s `draw_vehicle_page`/
  `build_unit_load` unchanged once a mixed pallet is a `UnitLoad` (1.4).
- Every report/solve/case-design route re-solves server-side from raw inputs,
  never trusting client geometry (`routes_solve.py:38-41`,
  `routes_casedesign.py:122-131`); a mixed report endpoint must re-run the
  mixed build server-side identically.

### 2.2 Projects DB schema & the v1/v2/v3 input union

`projects.inputs_json` is one schema-agnostic `TEXT` column
(`db.py:23-32`) — the union lives entirely in the JSON blob, no per-tool
column, **no DB migration needed** for a new tool. Read-time dispatch is a
flat dict, `_INPUTS_MODELS_BY_SCHEMA_AND_MODE: dict[(int,str), type[BaseModel]]`
(`routes_projects.py:31-35`), consulted in `_row_to_project`
(`:38-61`); an unknown pair -> 500 `unsupported_project_schema`. A mixed
project needs one more entry, e.g. `{(4, "mixed_pallet"): MixedPalletInputs}`.
Write-time union is `ProjectInputs = Annotated[Inputs | CaseDesignInputs |
CaseDesignInputsV3, Field(discriminator="schema_version")]`
(`api/src/palletopt_api/models.py:74-76`, used at `ProjectIn.inputs:84`) — add
`| MixedPalletInputs` as a fourth arm; only `schema_version` need be unique,
`mode` is free. `project_vehicle` is a separate 1:1 table written in the
*same transaction* as the project row (`db.py:63-69,125-176`) and is already
tool-agnostic (`VehicleSettings`) — reused unchanged, no new table.
`custom_pallets`/`custom_cases`/`custom_vehicles` have no obvious
mixed-pallet analogue unless the spec wants a reusable "SKU order" library
entity (open question, risk 8).

### 2.3 Share — confirmed no server-side component

Grepping `api/src/palletopt_api/*.py` for `share`/`/api/share` finds nothing
— there is no share route; it's entirely client-side (lz-string in the URL
hash, §3.3). A mixed-pallet share link needs **zero API changes**.

## 3. WEB

### 3.1 Top-level tool switch & per-tool state

- `ModeSwitch` (`web/src/components/ModeSwitch.tsx:5-19`): two buttons bound
  to `useAppStore.mode: 'pallet'|'case'` (`state/store.ts:26`). Widen the
  union to add `'mixed'` and a third button.
- `App.tsx`'s `AppBody` (`:195-237`) is the actual dispatcher: `if (mode ===
  'case') return <CaseAppBody/>` else pallet (`:235-236`) — **the other
  mode's tree isn't mounted at all**, "so the other mode's auto-solve query
  never runs in the background" (`:186-188`). A `MixedAppBody` is a third
  branch, same shape as `CaseAppBody`/`PalletAppBody` (own query hook, own
  input/viewer/table trio, own header row).
- Each tool keeps a **separate zustand store**: `useAppStore` (pallet +
  shared `mode`/`unitSystem`), `useCaseStore`. A mixed tool needs its own
  `useMixedStore` mirroring `caseStore.ts`'s shape (`inputs`, `project`,
  `selectedKey`, `vehicleLoad`, `view`, `loadFromShare`, `reset`), reading
  `mode`/`unitSystem` off the shared `useAppStore`.
- `TopBar` dispatches the same way: `if (mode==='case') return
  <CaseActions/>` else `<PalletTopBar/>` (`TopBar.tsx:51-59`) — a third
  `MixedActions` arm, forwarding the real `isCurrent` (not defaulting it to
  `true`, per the fix-round warning at `:53-57`).

### 3.2 React-query hook pattern

`useSolve()` (`web/src/lib/useSolve.ts:28-76`) is the template: debounce raw
inputs 300ms into `debouncedInputs`+`settled` (`:10,34-41`); `enabled =
schema.safeParse(inputs).success && no fieldErrors` (`:43`); `useQuery({
queryKey: ['solve', stableKey(debouncedInputs)], queryFn: ({signal}) =>
solveRequest(debouncedInputs, signal), enabled: enabled && settled,
placeholderData: keepPreviousData, staleTime: Infinity })` (`:45-51`) —
`AbortSignal` threaded through, `stableKey` canonicalizes the query key;
`isCurrent` additionally requires `settled && data && !isPlaceholderData &&
stableKey(debouncedInputs)===stableKey(inputs)` (`:63-67`, closes a
documented one-render race — don't drop this guard). 4xx-no-retry is one
global `QueryClient` default (`App.tsx:251-260`: `error instanceof ApiError
&& 400<=status<=499 ? no retry : up to 3`), covering any new hook for free.
`useCaseDesign` additionally exposes `isLongRunning` (`App.tsx:55`, drives
`LongSearchNotice`) — worth copying for a potentially-slow mixed solve.
Copy `useSolve.ts` near-verbatim for a new `useMixedPallet()` hook.

### 3.3 Zod schemas & `share.ts` encoding

Per-tool schema files: `lib/schema.ts` (v1), `lib/caseSchema.ts` (v2),
`lib/caseSchemaV3.ts` (v3), `lib/vehicleSchema.ts` (tool-agnostic). A mixed
tool needs its own `lib/mixedSchema.ts`, `.strict()` throughout to match the
solver's `extra="forbid"`.

`share.ts`: three payload types `SharePayloadV1/V2/V3` (`:12-46`) in a
`z.discriminatedUnion('schema_version', [...])` (`:86`). `encodeShare` =
`` #s=${compressToEncodedURIComponent(JSON.stringify(p))} `` (`:91-93`,
`lz-string@^1.5.0`). `decodeShare` (`:100-113`) regexes `^#s=(.*)$`,
decompresses, zod `safeParse`s; any failure -> `{ok:false,error:'malformed'}`.
Length guard: `shareTooLong(hash) => hash.length > 8000` (`:116-118`),
checked before clipboard write (`CaseActions.tsx:178-182`) with a "Link too
long; save the project instead" fallback. A `SharePayloadV4` follows the
identical pattern: new type, new strict zod object, one more union arm.

**Measured** (real `lz-string@1.5.0` `compressToEncodedURIComponent`, same
call `encodeShare` makes, on a payload with pallet+constraints+a `skus[]`
array of `{sku_id, name, length_mm, width_mm, height_mm, weight_kg, qty,
allowed_upright, max_stack_kg, top_only}`, varied values per row):

| SKU rows | raw JSON chars | encoded hash chars | over 8,000? |
|---|---|---|---|
| 20 | 4,227 | 2,380 | no |
| 40 | 8,141 | 3,727 | no |
| 60 | 12,041 | 4,897 | no |

(script: `~/.hermes/cache/scratch/p4-recon/measure_share.cjs`, run via plain
`node` against `web/node_modules/lz-string`; not committed, scratch-only.)
~80-85 encoded chars/row here means the 8,000 budget isn't hit until roughly
150-190 rows for *this* shape — comfortably above a likely order size, but a
longer free-text `name` or more fields would move this; re-measure against
the spec's final wire shape once decided.

### 3.4 Project save/load, PDF/PNG export

`lib/api.ts`'s `createProject`/`getProject`/`updateProject` are generic over
`ProjectIn`/`Project` (the API union, §2.2) and are already reused unchanged
by both `TopBar.tsx:190-216` and `CaseActions.tsx:130-156` with identical
optimistic-concurrency handling (409 -> Reload/"Save as copy"). A mixed
`MixedActions` reuses them unchanged; only `lib/projectDispatch.ts`'s
`dispatchProjectLoad` needs a new case routing a loaded v4 project into
`useMixedStore`. PDF export (`downloadReport` / `caseReportPdf`) both POST to
their `report.pdf` route and return a `Blob`, downloaded via a
`triggerDownload` helper **duplicated verbatim** in `TopBar.tsx:25-32` and
`CaseActions.tsx:17-24` (pre-existing duplication; don't triple it — extract
if touching this again). PNG export (`captureCanvasPng()`,
`Viewer3D.tsx:45-49`, reads `#viewer3d canvas`) is **pallet-tool-only today**
— `CaseActions.tsx` has no PNG button. Decide explicitly whether mixed gets
one; it can reuse `captureCanvasPng()` unchanged if its viewer also mounts at
id `#viewer3d`, else needs a parametrized id.

### 3.5 3D viewer instancing API

`toInstances(solution, pallet, caseHeightMm, visibleLayers): {a,b:
Float32Array}` (`three/instances.ts:61-73`) builds column-major 4x4
scale+translate matrices per placement via `buildMatrices` (`:26-53`), split
by `layer_sequence` A/B. **It assumes one uniform case height for the whole
solution** (`caseHeightMm` is a single scalar) — a mixed pallet with N box
sizes needs a **new instancing function**, since each placement must carry
its own `(dx_mm, dy_mm, h_mm, sku_id)`, not the solver's plain `Placement`
(`x_mm,y_mm,dx_mm,dy_mm` only). Keep the same no-allocation column-major-write
style (`:37-49`), just index height per-placement.

Colouring: exactly two colours today, both via `InstancedMesh.setColorAt`
(`Viewer3D.tsx:69-80`: `CARDBOARD_COLOR`/`OVERHANG_COLOR` by
`isOverhanging(p,pallet)`). **No per-arbitrary-category colour precedent
exists** (case design is single-SKU). Lower-risk path: one `InstancedMesh`
per distinct SKU (uniform `boxGeometry [1,1,1]`, per-instance scale carries
real dims — matches the existing pattern) rather than colour-indexing one
shared mesh.

Edges: `buildEdgePositions(matrices)` (`three/edges.ts:26-47`) reads
scale/translate straight out of each 16-float block and is geometry-agnostic
— **no change needed** once a mixed instancing fn emits the same
column-major layout.

Layer slider: `viewer3d-layer-slider` (`Viewer3D.tsx:274-287`), a plain
`<input type="range">` feeding `visibleLayers` into `toInstances`
(`:237-240`) — directly reusable for mixed's flat-layer structure.

Instance cap: `MAX_VEHICLE_CASE_INSTANCES = 50000`
(`three/vehicleScene.ts:6`, verified exact boundary in
`phase3Scenes.test.ts:120-125`: 25,000x2=50,000 passes, 25,001x2 falls back to
solid unit loads, `VehicleViewer3D.tsx:52`); `edges.ts:23` separately notes
~50,000 cases / 1.2M vertices as its own ceiling. A mixed viewer needs an
analogous cap on *total* instances summed across all SKUs — nothing today
bounds that sum (the existing 50,000 cap on `MAX_CASES_PER_PALLET` is
single-SKU; it doesn't compose).

### 3.6 Units & table/CSV handling

`lib/units.ts` is tool-agnostic (`parseLength`/`parseWeight`/format helpers,
`:17-123`) with Case-Designer caliper/basis-weight helpers and Vehicle
ft-in helpers bolted onto the *same file* (`:128-203`) — follow that
precedent rather than a parallel units module.

**No CSV/paste parsing exists anywhere in `web/src`** (file-glob `*csv*` ->
0 matches). `lib/countParser.ts` (`:1-56`) is the closest-sounding file but
only parses one Search-sizing count text field (`"12"`, `"6-24"`,
`MAX_ENTRIES=60`), not tabular data. A multi-row SKU input — plausibly the
highest-value new UX for this tool — has **zero existing code to build on**:
new table/grid component, add/remove rows, optional CSV/paste import, and
per-row validation wired into the existing `fieldErrors` pattern
(`state/store.ts:25`, `setFieldError`) if rows need inline errors. Existing
tables (`SolutionTable.tsx`, `CandidateTable.tsx`) are read-only result
tables — reference for output styling only, not for an editable input grid.

## 4. E2E / Makefile / test conventions

`make test` = py+web only (`Makefile:11-16`); `make e2e` is separate
(`:35-36`). `e2e/playwright.config.ts` boots both servers
(uvicorn + vite dev) before any spec, `fullyParallel:false`, `retries:0`,
port overrides via env var only for local conflicts (`:1-36`). Spec-per-phase
convention: `slice1.spec.ts`, `phase2.spec.ts`, `phase3.spec.ts` — a
**`phase4.spec.ts`** drops into `e2e/tests/` with no config change (picks up
any `*.spec.ts`). Each spec re-derives the same `API_PORT`/
`rerouteApiIfNeeded` escape hatch independently (`phase3.spec.ts:1-24`) and a
byte-level `countPdfPages(bytes)` helper (`:26-38`, regex over raw latin1 PDF
bytes) — reuse that for a mixed PDF assertion. Python tests mirror package
layout: `api/tests/test_<route>.py`, `solver/tests/<subpackage>/test_*.py`
plus a `bench/` folder gated by `pytest -m bench`. A mixed addition should
land as `solver/tests/mixed/test_*.py` + `api/tests/test_mixed_api.py`.
`api/tests/conftest.py`'s autouse `_casedesign_workers_env`
(`:42-49`) forces the pool off for every test except one named
`test_pool_enabled_smoke` — any pool-dispatch test for mixed needs the same
treatment. Always `env -u PYTHONPATH uv run ...` for Python invocation.

## 5. Ten riskiest integration points

1. **Per-SKU viewer instancing/colouring is new code, not a reuse** —
   `toInstances` assumes one case height; no per-category colour precedent.
   *Rec:* explicit `sku_id`+`height_mm` per placement; one `InstancedMesh`
   per SKU; validate the 50,000 cap against the *summed* instance count.
2. **No SKU-list input UX exists at all** — no CSV parsing, no editable grid
   anywhere in `web/src`. *Rec:* scope SKU-entry as its own spec section with
   its own acceptance criteria, not folded into "wire up the form."
3. **Share-payload size only validated for one plausible row shape** —
   20/40/60-row measurements stay under 8,000 chars, but free-text names
   shrink the margin. *Rec:* re-run `measure_share.cjs` against the final
   wire shape before stating a max-SKU-for-share-link number.
4. **`model_construct`-based per-SKU solving silently bypasses
   `check_problem_size`** — the reusable pattern (1.3) skips `Inputs`'s
   validator on purpose; a call site that forgets its own check lets a
   pathological SKU into unbounded search. *Rec:* one shared, tested helper
   (mirroring `vehicle/load.py`'s `_passes_problem_size`) that always checks first.
5. **No cap bounds "total placements across all SKUs on one pallet"** —
   `MAX_CASES_PER_PALLET` is single-SKU math; N legal SKUs can sum past
   viewer/PDF limits. *Rec:* new `MAX_TOTAL_PLACEMENTS_PER_PALLET`/
   `MAX_SKUS_PER_ORDER` in the mixed package's own `limits.py`, measured the
   same empirical way as the existing three.
6. **The shared pool is tuned for a different job shape (`_POOL_MIN_JOBS=8`)**
   — a 50-SKU order dispatching 50 jobs competes with concurrent case-design
   requests on the same `min(4,cpu_count)` pool. *Rec:* measure the mixed
   job's real per-call cost before reusing the `8` threshold; confirm latency
   under concurrent load.
7. **One `UnitLoad` = one homogeneous stack; N identical mixed pallets have
   no clean representation** — `units>1` only works if the builder is
   deterministic enough that replicas share a footprint. *Rec:* decide
   explicitly whether "N copies of one mix" is in scope, and whether
   `units=N` is safe or N separate `UnitLoad` entries are needed.
8. **The schema/mode dispatch dict is one flat table shared by every tool**
   — a structurally different fourth entry adds real heterogeneity. *Rec:*
   keep `MixedPalletInputs` an independent `_Wire` model, not a
   `CaseDesignInputs` variant, so the unknown-pair 500 backstop stays meaningful.
9. **Server-side PDF re-solve gets materially more expensive for many SKUs**
   — today's re-solve is one call in a synchronous `def` route; mixed is
   potentially dozens of per-SKU calls plus assembly. *Rec:* benchmark the
   full re-solve-for-PDF path at a realistic max-SKU count before assuming
   it can stay synchronous — it may need the pool engaged for reports too.
10. **Five parallel hand-written dispatch touch-points, no single source of
    truth** (`App.tsx`, `TopBar.tsx`, `share.ts`'s union, `routes_projects.py`'s
    dict, `models.py`'s `ProjectInputs` union) — this codebase already has a
    real missed-spot bug here (`App.tsx:188-194`, "enterShared ignores v2").
    *Rec:* one explicit checklist item enumerating all five per Phase 4 task.
