# Inner Cartons and Vehicles (Phase 3) Implementation Plan

> **Status: done.** Merged to `main` on 2026-10-27 (`f80bf68`). The unchecked boxes below are the original task list, kept as a record.

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Extend the packaging chain one level in (products → folding-carton inner → case → pallet, Fixed or Designed inner) and one level out (identical pallet loads → container or trailer, with payload, door and height checks and a units-per-vehicle ranking).

**Architecture:**
- **`casedesign` seam (S0, alone, behaviour-neutral):** Phase 2's sweep exposes its stages with the product passed as a `ProductLike` primitive record.
- **`palletopt_solver.innerdesign`:** paperboard geometry, inner enumeration, and `design_cases_v3()`, which runs one joint sweep over inner shapes × case shapes through that seam.
- **`palletopt_solver.vehicle`:** `load_vehicle()` packs the unit-load footprint on the vehicle floor with slice 1's `solve()` unchanged (exact phase on), then applies door, height and payload rules.
- **API:** v2|v3 discriminated case design, `/api/vehicle-load`, vehicles CRUD, `project_vehicle` persistence and the PDF pages.
- **Web:** an Inner carton step, an On vehicle view in both tools, and Rank by units per vehicle.

**Tech Stack:** unchanged from Phase 2 (Python 3.13 / pydantic 2 / NumPy / OR-Tools 9.15.6755 / FastAPI / ReportLab / pytest + Hypothesis / ruff · React 19 / TS ~6.0.3 / Vite 8 / r3f 9 / drei 10 / zustand 5 / zod 4 / TanStack Query 5 / Vitest / Playwright). **No new dependencies.**

**Spec:** `docs/superpowers/specs/2026-10-22-inner-cartons-vehicles-design.md` (the Phase 3 spec, v2 at `ee51f9c` plus the µm correction). Read it before any task. A bare § points there; "P2 §" is the Phase 2 spec (`2026-10-22-case-designer-design.md`) and "slice 1 §" the parent spec.

**Opusplan split:** the Opus controller wrote this plan. It owns rulings, the per-task review gates, spec amendments (measured limits, §6.6 gap counts) and Task F, which it runs itself. Every other task is sized for one Sonnet subagent (`claude-sonnet-5`) briefed with the named profile (`~/.hermes/profiles/<role>/SOUL.md`). Each task gets a separate `code-reviewer` gate (spec, then quality). Nothing touches a remote host.

---

## Global Constraints

- **Worktree:** `/Users/tylerkrebs/workspace/pallet-optimizer-phase3`, branch `feat/phase-3-inner-vehicles`.
  - Stage explicit paths and commit with `git commit -m "<msg>" -- <paths>`.
  - Never use `git add -A`, `.`, `-a`, `stash`, `reset`, `checkout -- <file>` or `clean`. That includes sabotage checks: make the deliberate bug with an edit, run, then revert it with an edit.
  - On `.git/index.lock`, wait 5 s and retry.
- **Python:** run everything as `env -u PYTHONPATH uv run …`.
- **Lint gate:** `make lint-py` and `cd web && npm run lint && npx tsc -b` exit 0 **at every commit**. Reviewers run lint and report a failure as Important.
- **Frozen behaviour:**
  - every slice 1 and Phase 2 test stays green;
  - `docs/contract/*.v1.*` and `*.v2.*` and `SOLVER_VERSION = "0.1.0"` stay byte-identical;
  - slice 1 solver modules (`palletopt_solver/{pipeline,raster,guillotine,fiveblock,exact,stacking,limits,models,units}.py`) are not edited;
  - `casedesign/` changes are limited to Task S0's seam, plus `casedesign/__init__.py` re-exports.
- **No new dependencies** (Python or npm). If one seems necessary, return BLOCKED.
- **Integer geometry:**
  - lengths are `q(mm)` µm and weights `qw(kg)` mg, quantized once on entry;
  - wire floats are µm/1000 mm and mg/1e6 kg;
  - ratios are rounded to 6 dp and areas in m² to 6 dp;
  - upper limits use `q_floor`/`qw_floor` (the slice 1 fix `cee20d1`).
- **Solver purity:** no I/O, no globals, no randomness. Solver functions never create a pool; the API injects the Phase 2 lifespan pool.
- **Clean room** (§3): "TOPS" never appears in code, UI, tests or commit messages. `docs/research/` is internal.
- **Ports:** API 8765, web 5173. During a check, use 8769/5177 if those are busy. Never kill a process you didn't start.
- **Scratch:** `/Users/tylerkrebs/.hermes/cache/scratch/` only, absolute paths. Subagents never dispatch subagents.
- **Sabotage check:** every new oracle, identity or golden test must be shown to fail on a deliberate bug before it's committed. State the bug in the task report.
- **Reports:** each task writes `.superpowers/sdd/2026-10-22-inner-vehicles/task-<ID>-report.md` (gitignored), covering commits, test counts, the sabotage bug, and deviations with reasons.

## Wire Formats (cross-lane contract; field names exact)

**Case design v3 request.** The Phase 2 v2 request (Phase 2 plan, "Wire Format v2"), with `"schema_version": 3` and one more top-level field:
```json
"inner": {"style": "rte",
  "board": {"key": "sbs-18", "name": "SBS 18 pt", "caliper_mm": 0.457, "grammage_gsm": 396.0, "derived": false},
  "blank": {"glue_mm": 15.0, "tuck_mm": 15.0},
  "clearance_mm": {"length": 1.0, "width": 1.0, "height": 1.0},
  "allowed_upright": ["H", "W", "L"],
  "sizing": {"kind": "designed", "units_per_inner": [6]}}
```
- The Fixed variant is `{"kind": "fixed", "basis": "inside"|"outside", "dims_mm": {"length", "width", "height"}, "units": 6}`.
- `inner` may be `null`.
- Style is one of `"rte" | "ste" | "seal_end" | "auto_bottom"`.

**Case design v3 result.** Per §5.4. Key rules:
- `candidate_key` is `"<inner key>#<case key>"` when there's an inner, and exactly the Phase 2 key when `inner` is null. So a Phase 2 share link's selection still resolves.
- Inner key string form is §5.1 step 2.
- `meta.reason` adds `INNER_DOES_NOT_FIT`.

**Vehicle load v1.** Per §6.1–6.2 exactly:
- request: `{"schema_version": 1, "mode": "vehicle_load", "vehicle": {...}, "loads": [...], "gap_mm": 0.0, "allow_rotation": true}`;
- `Vehicle` = `{key, name, kind, inside_mm: {length, width, height}, door_mm: {width, height}, max_payload_kg, source}`; `source` is `""` for custom vehicles;
- `UnitLoad` = `{key, length_mm, width_mm, height_mm, gross_weight_kg, units}`.

**`VehicleSettings`.** Shared by share payloads, projects and PDF requests: `{"vehicle": Vehicle, "gap_mm": number, "allow_rotation": bool, "rank_by_vehicle": bool}`. PDF requests ignore `rank_by_vehicle`.

**Share payloads:**
- **v3 (Case Designer, always written from now on):**
  - the v2 payload with `schema_version: 3`;
  - `inputs` is the v3 request;
  - `view: "case" | "pallet" | "vehicle"`;
  - plus `vehicle_load: VehicleSettings | null`.
- **v1 (pallet tool):** gains the optional `vehicle_load: VehicleSettings | null` and optional `view: "pallet" | "vehicle"`. Old v1 links lack both keys and still decode.

## Review Focus

1. **Exact-fit inner:** a Fixed inner whose inside is exactly `n·p + c` on an axis fits n (not n−1) in integer µm, and a Fixed outside-basis inner of exactly `inside + 2t` reproduces the inside. Pinned in I3 (`test_fixed_inner_exact_fit_inclusive`).
2. **Cube or square products and inners:** physically identical inner orientations or arrangements must not produce duplicate inner shapes or duplicate candidates. Pinned in I3 (`test_cube_product_inner_dedup`) and I5 (`test_no_duplicate_rows_cube`).
3. **One pallet over payload:** when `gross > max_payload`, the count is 0, `limiting = "payload"`, `layout_key` is null and no 500. When a load is exactly at `max_payload / n`, n pallets fit (inclusive, floored limit). Pinned in T2 (`test_payload_below_one_pallet`, `test_payload_exact_boundary_inclusive`).
4. **Old links and projects in the v3 client:**
   - a Phase 2 v2 share link opens, shows the same selection, and re-sharing writes v3 with `inner: null` and the same `candidate_key`;
   - a Phase 2 project opens and re-saves as v3.

   Pinned in W2 (`v2 share opens and re-shares as v3 with same key`) and A3 (`test_phase2_project_resaves_v3`).
5. **Stale vehicle results:** changing the vehicle, gap, rotation or unit system, or picking another pallet solution while `/api/vehicle-load` is debouncing or in flight, must not let the old count show as current or be shared or exported. Pinned in W2 (`useVehicleLoad isCurrent false during debounce and in-flight`).

## File Map

```
solver/src/palletopt_solver/casedesign/sweep.py      S0: public stage API (ProductLike, case_stage, select_solve_set, solve_all, run_exact_phase, rank)
solver/tests/casedesign/test_seam_identity.py + golden/*.json   S0
solver/src/palletopt_solver/innerdesign/
  __init__.py     exports design_cases_v3, models, catalog
  models.py       v3 wire models (I1)
  catalog.py      PAPERBOARDS (I1)
  limits.py       MAX_JOINT_RAW, caps, joint_raw (I1)
  paperboard.py   inner outside, blank per style, area, weight, gross (I2)
  inner.py        inner enumeration, fixed fit, upright composition, inner key, ProductLike for an inner (I3)
  sweep.py        design_cases_v3 (I5)
solver/src/palletopt_solver/vehicle/
  __init__.py  models.py  presets.py  limits.py   (T1)
  load.py      load_vehicle, floor_job (T2)
solver/tests/innerdesign/  test_models.py test_limits.py test_catalog.py test_paperboard.py test_inner.py test_oracles.py test_sweep.py
solver/tests/vehicle/      test_models.py test_presets.py test_load.py
solver/tests/bench/test_bench_inner.py test_bench_vehicle.py (I6)
api/src/palletopt_api/
  routes_casedesign.py  GET /api/paperboards (A2), v2|v3 union (A5), report vehicle_load (A4)
  routes_vehicles.py    POST /api/vehicle-load, /api/vehicles CRUD (A2)
  db.py                 + custom_vehicles, project_vehicle (A2, A3)
  models.py             + VehicleSettings, project vehicle_load, report vehicle_load, inputs union (A3, A4)
  routes_projects.py    vehicle_load read/write in one transaction (A3)
  report_vehicle.py     vehicle page drawer used by both reports (A4)
  report_case.py        inner block, two-level drawing (A4);  report.py: optional vehicle page (A4)
  main.py               router (A2)
docs/contract/case-design-{request,result}.v3.example.json, vehicle-load-{request,result}.v1.example.json, catalog.v3.json (A1)
scripts/gen_contract.py  + v3 and vehicle v1 (A1)
web/src/lib/  caseSchemaV3.ts vehicleSchema.ts paperboardDefaults.ts vehicleDefaults.ts unitLoad.ts units.ts(+pt, ft-in)   (W1)
              share.ts(v3, v1 vehicle) vehicleApi.ts useVehicleLoad.ts useVehicles.ts caseApi.ts(v3)                      (W2)
web/src/state/ caseStore.ts (+inner, vehicleLoad, view "vehicle"), store.ts (+vehicleLoad, palletView)                     (W2)
web/src/components/case/  LevelStepper.tsx InnerCartonSection.tsx (W3); CaseInputPanel.tsx (W3); CandidateTable.tsx CaseNotices.tsx (W5); CaseViewer3D.tsx (W6)
web/src/components/vehicle/ VehiclePicker.tsx VehicleDialog.tsx (W4); VehicleSummary.tsx VehicleViewer3D.tsx (W6); RankByVehicleSwitch.tsx (W7)
web/src/three/ vehicleScene.ts (W6), caseScene.ts (+inners, W6)
web/src/components/SolutionTable.tsx, App.tsx, TopBar.tsx (W7)
e2e/tests/phase3.spec.ts (E1)
```

## Execution Waves (for the controller)

| Wave | Tasks (parallel) | Why this grouping |
|---|---|---|
| 0 | S0, W1 | S0 is the only change to existing solver code, so it runs alone on the solver side; W1 is web-only. |
| A | I1, I2, T1, W2 | |
| B | I3, T2, W3, W4 | |
| C | I4, I5, A2, W5 | I4's oracles use I3's types; I5 needs I3. A2 is vehicles only (needs T2). |
| D | A5, I6, A3, W6 | A5 (case-design v3 endpoint) needs I5. |
| E | A1, A4, W7 | A1's round trips need A2 and A5. |
| F | E1, D1 | |
| G | F (controller) | |

Rules:
- A consumer builds against the producer's Interfaces text. The controller re-runs its tests after the producer lands.
- No two tasks in one wave edit the same file (checked per wave). `CaseNotices.tsx` belongs to W5 only; `CandidateTable.tsx` is W5's in wave C and W7's in wave E.
- I4 runs in wave C beside I5; the controller re-runs it after I5 lands.

---

### Task S0: `casedesign` seam, behaviour-neutral (backend-engineer)

**Files:**
- Modify `solver/src/palletopt_solver/casedesign/sweep.py` and `casedesign/__init__.py`.
- Create `solver/tests/casedesign/test_seam_identity.py`, `solver/tests/casedesign/golden/` (one `<name>.request.json` + `<name>.result.json` per case) and `scripts/gen_seam_golden.py`.

**Interfaces** (produces, in `casedesign.sweep`, re-exported from `casedesign`):
- `ProductLike` is `@dataclass(frozen=True)` with fields `dims_um: tuple[int,int,int]`, `weight_mg: int`, `allowed_upright: tuple[Upright, ...]`, `volume_um3: int`.
- `product_like(product: Product) -> ProductLike`.
- `case_stage(product: ProductLike, clearance_um: tuple[int,int,int], case: CaseSpec, sizing, limits: SearchLimits, library_cases: list[LibraryCase], pallet: Pallet, constraints: Constraints) -> CaseStageOut`.
  - `CaseStageOut` is a frozen dataclass: `raw: int`, `distinct: int`, `survivors: list[tuple[str, Candidate_]]`, `filtered: dict[str,int]`.
  - `Candidate_` is the existing `_Candidate`, re-exported under that public alias.
  - Bounds are already added (enumerate → derive → canonicalize → filter → bound).
- `select_solve_set(survivors, pallet, constraints) -> tuple[list, list, list]`: the existing `_select_solve_set` logic, reading only its arguments.
- `solve_all(jobs, *, exact: bool, executor) -> tuple[dict[str, SolveResult], bool]`.
- `apply_solve_result(cand, result)`, `run_exact_phase(working)`.
- `rank(working: dict[str, Candidate_], weight_key: Callable[[Candidate_], float]) -> list[tuple[str, bool]]` returns `(key, best_tradeoff)` in rank order. `metrics.sort_key` and `metrics.pareto_flags` receive `weight_key(c)` as their third metric. Phase 2 passes `lambda c: c.board_area_per_unit_m2`.
- `design_cases()` keeps its signature and output. It builds `product_like(inputs.product)` and calls the stages in today's order.

Steps:
- [ ] **Step 1: Pin goldens before touching `sweep.py`.**
  - `scripts/gen_seam_golden.py` runs today's `design_cases` (serial, `timings_ms` zeroed) on 12 requests and writes each pair:
    - the v2 contract example;
    - the P7 typical, range and worst-legal bench requests;
    - fixed inside;
    - fixed outside;
    - library with 3 cases;
    - dividers on;
    - FOL and wrap styles;
    - an all-uprights cube product 100×100×100 with counts 6–8;
    - an imperial-converted product 4.0×2.0×8.0 in;
    - a request with `max_inside_mm` and `max_case_gross_kg` filters.
  - `test_seam_identity.py::test_design_cases_matches_golden[<name>]` asserts that `design_cases(req).model_dump_json()`, with timings zeroed, equals the golden **byte for byte**.
  - Commit the goldens and test first: `test(solver): pin design_cases goldens before seam refactor`.
- [ ] **Step 2: Sabotage.** Change the dedup order tie-break in `_derive_all` by edit and show at least one golden fails. Revert by edit.
- [ ] **Step 3: Refactor** to the Interfaces above.
  - `inputs.product` may be read only in `design_cases` (`product_like`).
  - `grep -n "inputs.product" casedesign/sweep.py` must show exactly that one line.
  - Keep `pallet_case_violation` and `solve_job` signatures unchanged; P9's API imports them.
- [ ] **Step 4: Verify.** Run `env -u PYTHONPATH uv run pytest -q` (all, including bench-free) and `make lint-py`. Then check `test_seam_identity` 12/12, `git diff --exit-code docs/contract/` and `git diff 00a076d -- solver/src/palletopt_solver/casedesign/{models,limits,catalog,board,arrange,metrics}.py` empty.
- [ ] **Step 5: Commit** `refactor(casedesign): expose sweep stages with ProductLike (behaviour-neutral)`.

### Task I1: v3 wire models, paperboard catalog, joint cap (backend-engineer)

**Files:**
- Create `innerdesign/{__init__,models,catalog,limits}.py`.
- Create `solver/tests/innerdesign/{__init__,test_models,test_catalog,test_limits}.py`.

**Interfaces:**
- `innerdesign.models`: frozen pydantic models with `extra="forbid"` (Phase 2 `_Wire` base), field names exactly as the Wire Formats:
  - `PaperBoard`, `InnerStyle`, `InnerBlank`, `InnerClearance`, `FixedInnerSizing`, `DesignedInnerSizing` (discriminated on `kind`), `InnerSpec`, `CaseDesignInputsV3`;
  - `InnerArrangement`, `InnerRecord`, `CaseArrangement`, `CandidateV3`, `CaseDesignMetaV3`, `CaseDesignResultV3`.
- `CaseDesignInputsV3`:
  - declares every v2 field with the v2 types, imported from `casedesign.models`, plus `schema_version: Literal[3]` and `inner: InnerSpec | None`;
  - `def as_v2(self) -> CaseDesignInputs` (the same fields with `schema_version=2`, no `inner`);
  - its `model_validator(mode="after")` runs, in order:
    1. the v2 cross-field rules, by validating a v2 dict built from these fields with `CaseDesignInputs.model_validate` and re-raising with the same locs;
    2. if a Designed inner has `sizing.kind != "search"`, 422 at loc `["inner","sizing"]` with "A designed inner carton needs case Search sizing.";
    3. if Designed, `joint_raw` above the cap, 422 at loc `["inner","sizing"]` with the §4.6 message (exact text, comma-grouped number);
    4. if Fixed, the Phase 2 raw cap with `O_i = 2 × |inner.allowed_upright|` in place of product orientations.
- When `inner` is null that v2 validation includes the Phase 2 raw cap, unchanged. When there's an inner, validate the v2 dict with `sizing` swapped for the smallest legal Phase 2 Fixed sizing (one case size, so its raw count is just the orientations and never hits the cap), so only the non-cap v2 rules run; the inner caps in steps 2–4 replace it. Say so in a comment.
- `innerdesign.catalog`: `PAPERBOARDS: tuple[PaperBoard, ...]` is the §4.2 table with calipers in whole-µm mm (`0.406, 0.457, 0.610, 0.457, 0.508`). Also `INNER_STYLE_DESCRIPTIONS: dict[InnerStyle, str]`, one line each (copy for the web, §9 a11y).
- `innerdesign.limits`: `MAX_JOINT_RAW = 30_000`, `MAX_UNITS_PER_INNER = 200`, `MAX_UNITS_LIST = 30`, and `joint_raw(inputs: CaseDesignInputsV3) -> int` (the §4.6 formula, using `casedesign.limits.ordered_factorizations_count`).

Steps:
- [ ] **Step 1: Write the failing tests.**
  - **`test_models.py`:**
    - the Wire Formats v3 request (the v2 contract request + the inner above) parses;
    - `inner: null` parses and `as_v2()` equals the v2 contract request model;
    - every §4.6 bound at its edge:
      - inner dim 0.9 rejected, 1 and 5000 accepted, 5000.1 rejected;
      - units 0 and 201 rejected;
      - 31 list entries rejected;
      - caliper 0.09 and 3.01 rejected;
      - grammage 49 and 2001 rejected;
      - clearance 100.1 rejected;
      - glue and tuck 100.1 rejected;
    - duplicate or empty `allowed_upright` rejected;
    - a Designed inner with case `fixed` sizing → loc `["inner","sizing"]`;
    - the v2 rule `max_load_height_mm <= pallet.height_mm` still rejects with loc `["constraints","max_load_height_mm"]` on v3.
  - **`test_limits.py`:**
    - `joint_raw` for units 2–12 × inners 2–12, product `["H"]`, inner `["H"]` is 146 × 146 = 21,316 and passes;
    - units 2–8 × inners 2–8, all uprights, is 49,284 → rejected, with the message containing "49,284";
    - exactly the cap passes (monkeypatch `MAX_JOINT_RAW` to the computed value);
    - a Fixed inner with counts whose raw is 20,001 under `O_i` → loc `["sizing"]` (Phase 2 message).
  - **`test_catalog.py`:**
    - keys `sbs-16, sbs-18, sbs-24, fbb-18, ccnb-20`, with the §4.2 calipers above and grammages `352, 396, 528, 396, 440`;
    - derived flags `F, F, F, T, T`;
    - every style has a non-empty description.
- [ ] **Step 2:** Run them and see them fail.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run them and see them pass; run lint.
- [ ] **Step 5: Commit** `feat(solver): case-design v3 models, paperboard catalog, joint cap`.

### Task I2: Paperboard inner geometry (backend-engineer)

**Files:** Create `innerdesign/paperboard.py` and `solver/tests/innerdesign/test_paperboard.py`.

**Interfaces** (integer µm/mg throughout):
- `inner_outside_um(inside, caliper_um) -> tuple[int,int,int]`: `+2t` per axis, no rounding.
- `inner_inside_from_outside_um(outside, caliper_um)`: may return ≤ 0 values.
- `inner_blank_um(style, inside, caliper_um, glue_um, tuck_um) -> tuple[int,int]`: the §4.4 table, with L = inside[0], W = inside[1], H = inside[2].
- `inner_board_mg(blank, grammage_gsm) -> int`: `round(bl·bh / 1e12 × gsm × 1000)`, the same rounding as `casedesign.board.board_weight_mg` with zero dividers. Call that function; don't reimplement it.
- `DerivedInner` (frozen dataclass): `inside, outside, blank, area_um2, board_mg, gross_mg`.
- `derive_inner(inside, units, unit_mg, style, caliper_um, grammage_gsm, glue_um, tuck_um) -> DerivedInner`.
- `DERIVED_STYLES = frozenset({"seal_end","auto_bottom"})`.

Steps:
- [ ] **Step 1: Write the failing tests.** `test_criterion1_worked_example` uses inside (301000,101000,201000), units 6, unit 500,000 mg, `rte`, caliper `q(0.457)` = 457 µm, 396 gsm, G = T = 15,000 µm. It asserts:
  - outside == (301914, 101914, 201914);
  - blank == (820828, 434371);
  - area_um2/1e12 rounded to 6 dp == 0.356544;
  - board_mg == 141191;
  - gross_mg == 3141191.

  Then:
  - `seal_end` → blank (820828, 404371), board_mg 131440;
  - `auto_bottom` → (820828, 419371), 136316;
  - `ste` equals `rte`;
  - `inner_inside_from_outside_um(outside, 457)` gives the inside back exactly;
  - outside 900 µm with t 457 gives a non-positive axis (caller's job, asserted as ≤ 0).
- [ ] **Step 2:** Run them and see them fail.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run them and see them pass; run lint.
- [ ] **Step 5: Commit** `feat(solver): folding-carton inner geometry`.

### Task T1: Vehicle models, presets, limits (backend-engineer)

**Files:**
- Create `vehicle/{__init__,models,presets,limits}.py`.
- Create `solver/tests/vehicle/{__init__,test_models,test_presets}.py`.

**Interfaces:**
- `vehicle.models`: `Dims3`, `DoorDims`, `Vehicle`, `UnitLoad`, `VehicleLoadInputs`, `LoadResult`, `Placement`, `Layout`, `VehicleLoadMeta`, `VehicleLoadResult`, with exactly the §6.1–6.2 names and bounds.
  - `Limiting = Literal["floor","payload","door","height"] | None`.
  - `Reason = Literal["DOOR_TOO_NARROW","DOOR_TOO_LOW","TOO_TALL","FOOTPRINT_TOO_FINE"] | None`.
  - Cross-field rules: 422 at loc `["vehicle","door_mm","width"]` when door width > inside width, and the same for height.
- `vehicle.presets`: `VEHICLE_PRESETS: tuple[Vehicle, ...]` is the §6.3 table.
  - The US vans are exactly `in × 25.4` (630 → 16002.0, 98 → 2489.2, 108 → 2743.2, 94 → 2387.6).
  - Payload is `40000 × 0.45359237` = 18143.6948 kg, stored as given.
  - Each preset has `kind` `"container"` or `"trailer"` and a non-empty `source` naming its sources in our own words.
  - Keys: `iso-20, iso-40, iso-40hc, iso-45hc, us-53-van, us-48-van, eu-136-curtain, eu-136-mega`.
- `vehicle.limits`: `MAX_LOADS = 200`, `MAX_FOOTPRINTS = 50`. The 422 at loc `["loads"]` is raised in `VehicleLoadInputs`' validator. `distinct_footprints(inputs)` counts by the §6.2 footprint key **after** the door-orientation set is known; door filtering needs only the vehicle and the load dims, so it's computable in the validator.

Steps:
- [ ] **Step 1: Write the failing tests.**
  - The §6.1 bounds at their edges: inside length 999.9 rejected, and similarly for the other fields.
  - Footprint 299.9 rejected and 300 accepted.
  - The door-larger-than-inside locs.
  - 201 loads rejected.
  - 51 distinct footprints rejected with a message containing "51". 51 loads sharing 2 footprints pass.
  - The preset table values, all 8.
  - The `in × 25.4` exactness.
- [ ] **Step 2:** Run them and see them fail.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run them and see them pass; run lint.
- [ ] **Step 5: Commit** `feat(solver): vehicle-load v1 models, presets, request limits`.

### Task W1: Web lib for v3, vehicles and units (frontend-engineer)

**Files:**
- Create `web/src/lib/{caseSchemaV3,vehicleSchema,paperboardDefaults,vehicleDefaults,unitLoad}.ts` with tests.
- Modify `web/src/lib/units.ts` (+ tests).

**Interfaces:**
- `caseSchemaV3.ts` exports these zod schemas and their `z.infer` types, field-for-field with the Wire Formats:
  - `innerSpecSchema`, `caseDesignInputsV3Schema`, `candidateV3Schema`, `caseDesignResultV3Schema`;
  - `upgradeV2Inputs(v2: CaseDesignInputs): CaseDesignInputsV3`, which sets `schema_version: 3` and `inner: null`.
- `vehicleSchema.ts`: `vehicleSchema`, `unitLoadSchema`, `vehicleLoadInputsSchema`, `vehicleLoadResultSchema`, `vehicleSettingsSchema`, plus types.
- `paperboardDefaults.ts`: `PAPERBOARDS`, `INNER_STYLES: {key, label, description}[]` and `newInnerSpec(): InnerSpec`, the Wire Formats default with Designed `[6]`.
- `vehicleDefaults.ts`:
  - `VEHICLE_PRESETS`, the same values as T1;
  - `VEHICLE_GROUPS: {label: 'Containers'|'US trailers'|'EU trailers', keys: string[]}[]`;
  - `isEditedPreset(v: Vehicle): boolean`, true when the key matches a preset but any value differs.
- `unitLoad.ts`: `unitLoadFromSolution(key: string, solution: Solution, pallet: Pallet, units: number): UnitLoad`, per §6.1 "Unit-load footprint".
- `units.ts` additions:
  - `ptToMm(pt) = pt × 0.0254` and `mmToPt`;
  - `formatFtIn(mm)`, giving e.g. `"52' 6\""` for 16002, rounded to the nearest whole inch;
  - `parseFtIn(s)`, accepting `52' 6"`, `52'6`, `630"`, `630 in`;
  - reuse the existing `formatWeight`/`parseWeight` for payload in lb, and `gsmToLbPerMsf` for grammage; add nothing else.

Steps:
- [ ] **Step 1: Write the failing tests.**
  - The Wire Formats v3 request parses.
  - `upgradeV2Inputs(v2 contract request)` parses as v3 with `inner === null`.
  - `vehicleDefaults` deep-equals T1's table, hard-coded in the test from §6.3.
  - `unitLoadFromSolution` on a fixture: a solution with load 1219.2 × 1016 vs a pallet 1219.2 × 1016 gives that footprint. An overhang solution (load 1240 × 1016) gives 1240.
  - `formatFtIn(16002) === "52' 6\""` and `parseFtIn("52' 6\"") === 16002`.
  - 18 pt round-trips to 0.4572 and displays as 18 after 10 toggles. Pin this as `caliper pt survives 10 unit toggles`.
- [ ] **Step 2:** Run them and see them fail.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run them and see them pass: `cd web && npx vitest run src/lib && npm run lint && npx tsc -b`.
- [ ] **Step 5: Commit** `feat(web): v3 and vehicle schemas, defaults, ft-in and pt units`.

### Task W2: Share, stores, API clients, hooks (frontend-engineer)

**Files:**
- Modify `web/src/lib/share.ts`, `web/src/lib/caseApi.ts`, `web/src/state/{caseStore,store}.ts` (+ tests).
- Create `web/src/lib/{vehicleApi,useVehicleLoad,useVehicles}.ts` (+ tests).

**Interfaces:**
- **`share.ts`:**
  - `SharePayloadV3 = {schema_version: 3, unit_system, inputs: CaseDesignInputsV3, candidate_key, view: 'case'|'pallet'|'vehicle', pallet_solution_key, vehicle_load: VehicleSettings|null}`.
  - `SharePayloadV1` gains optional `vehicle_load?: VehicleSettings|null` and `view?: 'pallet'|'vehicle'`, so the zod v1 schema accepts their absence.
  - `SharePayload = V1 | V2 | V3`.
  - Decoding a v2 payload returns it unchanged; the store upgrades it.
- **`caseStore.ts`:**
  - `inputs` becomes `CaseDesignInputsV3`;
  - `view: 'case'|'pallet'|'vehicle'`;
  - adds `vehicleLoad: VehicleSettings|null`, `setVehicleLoad(v)`, `setInner(inner: InnerSpec|null)`;
  - `loadFromShare(p: SharePayloadV2|SharePayloadV3)` upgrades v2 through `upgradeV2Inputs` and keeps `candidate_key`;
  - `loadProject` accepts v2 or v3 inputs and upgrades them.
- **`store.ts`** (pallet tool): adds `vehicleLoad`, `setVehicleLoad`, `palletView: 'pallet'|'vehicle'` and `setPalletView`. `loadFromShare(v1)` restores them when present.
- **`caseApi.ts`:** `designCases(inputs: CaseDesignInputsV3)` posts v3 and parses `caseDesignResultV3Schema`. The v2 client path is removed; the server still accepts v2.
- **`vehicleApi.ts`:** `vehicleLoad(inputs) -> VehicleLoadResult`, `listVehicles() -> {presets: Vehicle[], custom: (Vehicle & {id})[]}`, `createVehicle(v)`, `deleteVehicle(id)`.
- **422 mapping:** `useCaseDesign` puts a 422 detail whose loc ends in `["inner","sizing"]` into `caseStore.fieldErrors["inner.sizing"]` (message as sent), cleared on the next input change; W5 renders it. `useVehicleLoad` exposes a 422 whose loc ends in `["loads"]` as `error.kind = "too_many_footprints"` with the message.
- **`useVehicleLoad(inputs: VehicleLoadInputs | null) -> {data, isCurrent, isFetching, error}`:**
  - debounce, query-key and `isCurrent` semantics copied from `useCaseDesign`;
  - the query key is the full canonical JSON of `inputs`.
- **`useVehicles()`:** TanStack Query on `listVehicles`, with create and delete mutations that invalidate it.

Steps:
- [ ] **Step 1: Write the failing tests.**
  - Share round trips for v1 without `vehicle_load` (an old fixture string, decoded from a hash committed in the test), v1 with a vehicle, v3 with an inner, and v3 with `inner: null`.
  - `v2 share opens and re-shares as v3 with same key` (Review Focus 4): decode a committed v2 hash, then `loadFromShare`; the store's `selectedKey` equals the v2 `candidate_key`; the re-encoded payload has `schema_version 3`, `inputs.inner === null` and the same key.
  - `useVehicleLoad isCurrent false during debounce and in-flight` (Review Focus 5): change `gap_mm` and `isCurrent` flips false until the new response lands.
  - The `caseStore` view `'vehicle'` survives `loadFromShare`.
- [ ] **Step 2:** Run them and see them fail.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run them and see them pass. Run all web tests (Phase 2's `useCaseDesign` and share tests must pass after updating fixtures to v3 only where the client now sends v3), plus lint and tsc.
- [ ] **Step 5: Commit** `feat(web): v3 share, stores, vehicle API client and hooks`.

### Task I3: Inner enumeration, fixed fit, upright composition (backend-engineer)

**Files:** Create `innerdesign/inner.py` and `solver/tests/innerdesign/test_inner.py`.

**Interfaces:**
- Consumes I1, I2 and `casedesign.arrange` (`ordered_factorizations`, `product_orientations`, `fixed_counts`, `fix_axes`, imported and not reimplemented).
- Produces:
  - `InnerShape` (frozen dataclass): `key: str`, `source: Literal["fixed","designed"]`, `units: int`, `grid: tuple[int,int,int]`, `product_axes: tuple[str,str,str]`, `derived: DerivedInner`, `allowed_upright: tuple[Upright, ...]` (effective, §4.3), `inner_fill: float`.
  - `inner_key(spec_params, clearance_um, outside_um, units, uprights) -> str`, the §5.1 step 2 string form.
  - `enumerate_designed(inputs: CaseDesignInputsV3) -> tuple[int, list[InnerShape], dict[str, int]]`: raw count, deduped shapes in the §5.1 order, and `dropped` counts by reason (`NO_ALLOWED_INNER_UPRIGHT`).
  - `fixed_inner(inputs) -> InnerShape | None`: None means `INNER_DOES_NOT_FIT`.
  - `effective_inner_uprights(product_axes, product_allowed, inner_allowed) -> tuple[Upright, ...]`.
  - `as_product_like(shape: InnerShape) -> ProductLike`, with dims = outside, weight = gross, uprights = effective, volume = outside volume.

Steps:
- [ ] **Step 1: Write the failing tests.**
  - `test_fixed_inner_exact_fit_inclusive` (Review Focus 1): inside exactly `3·100 + 1` = 301 mm on x with clearance 1 fits 3. An outside basis of `inside + 2·457 µm` reproduces the inside.
  - `test_cube_product_inner_dedup` (Review Focus 2): a 100 mm cube, units `[6]`, all uprights. The distinct shape count equals the number of distinct sorted outside triples (computed in the test by brute force), with no two shapes sharing outside dims.
  - The criterion 1 Fixed inner: 6 units, grid 3×2×1.
  - Fixed outside basis with an axis ≤ 0 → None.
  - Product too big for a Fixed inner → None.
  - `effective_inner_uprights` for a product allowed `["H"]` in an inner with product_axes `("L","W","H")` (product H on inner z) and inner allowed all → `("H",)`. With product allowed `["H","W"]` and product_axes `("H","L","W")` → computed by hand in the test.
  - Upright with an empty result → the shape is dropped and counted in `dropped["NO_ALLOWED_INNER_UPRIGHT"]`.
  - The inner key string matches the §5.1 format on the criterion 1 inner.
- [ ] **Step 2:** Run them and see them fail.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run them and see them pass; run lint.
- [ ] **Step 5: Commit** `feat(solver): inner carton enumeration and orientation composition`.

### Task T2: `load_vehicle` (backend-engineer)

**Files:** Create `vehicle/load.py` and `solver/tests/vehicle/test_load.py`.

**Interfaces:**
- Consumes T1 and slice 1 `solve`, `Inputs`, `check_problem_size`.
- Produces:
  - `load_vehicle(inputs: VehicleLoadInputs, *, executor: Executor | None = None) -> VehicleLoadResult`;
  - `floor_job(inputs_json: str) -> str`, top-level and picklable: it solves with the exact phase on (C8), and the API pool uses it;
  - `footprint_key(load, vehicle, gap_um, allow_rotation) -> str | None`, the §6.2 format; None when no orientation passes the door.

The algorithm is §6.4 steps 1–5, in order. Specifics the tests pin:
- coordinates: x runs from the front wall toward the door, and y is centred across the width (C5);
- trimming removes the positions with the largest `x + dx`, ties broken by largest y;
- `turned_count` counts placements with `dx_mm == width` and `dy_mm == length` (for a square footprint, 0);
- the pool is used when there are more than 8 distinct footprints, with the `BrokenProcessPool` fallback to serial and `pool_degraded`.

Steps:
- [ ] **Step 1: Write the failing tests.**
  - `test_criterion4_table`: all 24 cells of the §6.6 table, each `proven_optimal`.
  - `test_starter_53_van`: GMA starter load (1219.2 × 1016 × 1524 mm, 520.72 kg, 50 units) in `us-53-van` gives count 30, `limiting "floor"`, `turned_count` 30 (measured by the controller: 15 rows of 2, every pallet's 1219.2 mm side across), `payload_used_kg` 15621.6, and `payload_used_frac` round(15621.6/18143.6948, 6).
  - `test_exact_phase_on`: GMA on a custom 20000 × 3500 floor gives 55.
  - Height: load height 2800 in `us-53-van` → `TOO_TALL`/`"height"`; 2450 → `DOOR_TOO_LOW`/`"door"`.
  - `DOOR_TOO_NARROW`: a 2400 × 2450 load in `iso-40`.
  - One side passes: a 2350 × 1200 load in `iso-40` gives `orientations "width_across"` and equals the brute-force single-orientation grid.
  - `test_payload_below_one_pallet` (Review Focus 3): gross 30,000 kg in `iso-20` → count 0, `limiting "payload"`, `layout_key` None.
  - `test_payload_exact_boundary_inclusive`: gross = `max_payload / 7` (constructed so that `7 × qw(gross) ≤ qw_floor(max)` exactly) → `payload_count` 7.
  - Payload trimming keeps the front positions: every kept x ≤ every removed x.
  - Gap 25 on EUR in `eu-136-curtain`: count 33, `turned_count` 0 (gap 0 gives 34, all turned), and neighbours exactly 25 mm apart (every pair of placements sharing a row). Gap 25 on GMA in `us-53-van` stays 30.
  - `FOOTPRINT_TOO_FINE` next to a normal load in one request: 300 × 301.3 in `us-53-van` plus GMA → the first gets count 0 with that reason, the second gets 30.
  - Footprint dedup: 3 loads on 1 footprint → 1 solve (spy on `solve`).
  - `test_pool_vs_serial`: JSON equal after zeroing timings, with `ProcessPoolExecutor(2, spawn)`.
  - `test_pool_degraded_fallback`: as Phase 2 P6.
- [ ] **Step 2:** Run them and see them fail.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run them and see them pass; run the slice 1 suite and lint.
- [ ] **Step 5: Commit** `feat(solver): load_vehicle floor packing with door, height and payload checks`.

### Task W3: Level stepper and Inner carton section (frontend-engineer)

**Files:**
- Create `web/src/components/case/{LevelStepper,InnerCartonSection}.tsx` (+ tests).
- Modify `web/src/components/case/CaseInputPanel.tsx` (insert the section between Product and Case; label the Search count "Inners per case" when an inner is on; disable Fixed and My cases with a note while Designed is selected).

**Interfaces:**
- Consumes W1 and W2 (`useCaseStore.setInner`, `inputs.inner`).
- Produces:
  - `<LevelStepper />`, which reads the store. Segments are "Product · Inner carton (optional) · Case · Pallet · Vehicle (optional)"; each is a button that scrolls to and focuses `#case-section-<product|inner|case|pallet|vehicle>`.
  - `<InnerCartonSection />`.

Steps:
- [ ] **Step 1: Write the failing tests** (Testing Library roles):
  - The switch labelled "Use an inner carton" toggles `inputs.inner` between null and `newInnerSpec()`.
  - Fixed/Designed is a `tablist` with two `tab`s and `aria-selected`.
  - The Designed "Units per inner" field uses the Phase 2 count parser, and `4-8` sets `[4,5,6,7,8]`.
  - The board picker shows "derived — check with your mill" for `fbb-18`.
  - Style options each have a text label and description, and the diagram has `alt=""`.
  - Imperial shows caliper in pt (18).
  - Glue and tuck sit behind an "Advanced" disclosure.
  - Fixed and My cases case-sizing are disabled with the note while Designed is selected.
  - The Case count label reads "Inners per case" when the inner is on.
  - The stepper shows "off" for the Inner and Vehicle segments until they're used, and clicking "Case" focuses the Case section.
  - Every input has an accessible name.
- [ ] **Step 2:** Run them and see them fail.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run them and see them pass, plus all web tests, lint and tsc.
- [ ] **Step 5: Commit** `feat(web): inner carton step and level stepper`.

### Task W4: Vehicle picker and New vehicle dialog (frontend-engineer)

**Files:** Create `web/src/components/vehicle/{VehiclePicker,VehicleDialog}.tsx` (+ tests).

**Interfaces:**
- Consumes W1 and W2 (`useVehicles`).
- Produces `<VehiclePicker value: VehicleSettings|null onChange: (v: VehicleSettings|null) => void />`, which is store-agnostic so both tools use it.

Requirements:
- **Dropdown:**
  - a native `<select>` with `<optgroup>`s Containers / US trailers / EU trailers / My vehicles, plus a "New vehicle…" option;
  - the group note "Typical; check your equipment's spec plate";
  - the source note for presets.
- **Editable fields** below it (inside L/W/H, door W/H, payload) edit the project's copy. When values differ from the preset, the option text becomes "<name> (edited)" and the note becomes "edited from <source>".
- **Controls:** a "Save as my vehicle" button, a gap field (mm or in) and an "Allow turned pallets" checkbox.
- **Dialog validation** is inline and linked by `aria-describedby`: door ≤ inside on both axes, plus every §6.1 range. Copy: "Door width can't be more than the inside width."

Steps:
- [ ] **Step 1: Write the failing tests** for each requirement above, plus:
  - imperial shows ft-in for dims and lb for payload;
  - deleting a custom vehicle that is selected sets the value to null.
- [ ] **Step 2:** Run them and see them fail.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run them and see them pass, plus all web tests, lint and tsc.
- [ ] **Step 5: Commit** `feat(web): vehicle picker and custom vehicle dialog`.

### Task I4: Independent oracles (test-writer)

**Files:** Create `solver/tests/innerdesign/test_oracles.py`.

This task doesn't import `innerdesign.inner` or `innerdesign.sweep` internals. It works from the wire result only. Write the I5 tests against `design_cases_v3`'s Interfaces; they run once I5 lands, and the controller re-runs them.

- [ ] **`test_criterion2_units_identity`:** over 4 sweeps (6 × 4 upright; units {2,3,4,6} × inners 2–6 upright; Fixed inner + Search 2–8; Fixed inner + My cases with 3 cases), every candidate satisfies:
  - `units_per_pallet == units_per_inner × inners_per_case × cases_per_pallet`;
  - `cases_per_pallet ==` slice 1 `solve(Inputs(case=candidate.pallet_case, …), exact_phase=rank ≤ 10)` first solution.
- [ ] **`test_criterion3_two_level_rebuild`:** from the result alone, rebuild:
  - the products in each inner, as `grid × product dims by product_axes + clearance ≤ inner inside`, equality on the grid axes;
  - the inners in each case, as `case_arrangement × inner outside by inner_axes + case clearance` equal to the case inside per Phase 2 §4.3.

  Check that the product's vertical dimension, through both levels, is in `product.allowed_upright`.
- [ ] **`test_orientation_composition_bruteforce`:** enumerate all 6 × 6 × 6 three-level rotations by brute force for a 30 × 20 × 10 product with random allowed sets (Hypothesis, `derandomize=True`, 50 examples). Assert that the set of (inner upright, case upright) pairs the result uses is a subset of what the brute force allows, and equals it on a small sweep.
- [ ] **`test_per_unit_board_identity`:** `board_weight_per_unit_g == paperboard_weight_per_unit_g + corrugated_weight_per_unit_g` within 1e-6. On the criterion 1 inner in a 4-inner case, paperboard per unit == 23.532 (3 dp).
- [ ] **Sabotage:** for each oracle, flip one formula in a scratch copy of the oracle's own expected-value code (never in product code), show the failure, and record it.
- [ ] **Commit** `test(solver): independent oracles for inner cartons`.

### Task I5: `design_cases_v3` pipeline (backend-engineer)

**Files:**
- Create `innerdesign/sweep.py` and `solver/tests/innerdesign/test_sweep.py`.
- Modify `innerdesign/__init__.py`.

**Interfaces:**
- Consumes S0, I1, I2, I3.
- Produces:
  - `design_cases_v3(inputs: CaseDesignInputsV3, *, executor=None) -> CaseDesignResultV3`;
  - `to_v3_result(r: CaseDesignResult) -> CaseDesignResultV3`, used for `inner is None`: `inner` null, `inners_per_case = units_per_case`, the paperboard fields 0, corrugated = the v2 board fields, `board_weight_per_unit_g` unchanged, candidate keys unchanged and ranking unchanged.

Algorithm:
- **`inner is None`:** return `to_v3_result(design_cases(inputs.as_v2(), executor=executor))`.
- **Otherwise:** §5.1 steps 2–6 through the S0 stages:
  - `case_stage(as_product_like(shape), …)` per shape;
  - composite keys;
  - `upper_bound_units = units × bound`;
  - one merged static solve set of `MAX_PALLET_SOLVES`;
  - `rank(working, weight_key=lambda c: total board weight per unit)`;
  - §5.3 metrics and warnings, including `DERIVED_INNER_BLANK` for `DERIVED_STYLES` and `DERIVED_PAPERBOARD` when `board.derived`.
- **Meta:** `inner_shapes_raw`, `inner_shapes_distinct`, `reason`. `filtered` merges the inner `dropped` counts and the case-stage counts.

Steps:
- [ ] **Step 1: Write the failing tests.**
  - `test_inner_null_equals_v2`: for the 12 S0 golden requests upgraded to v3 with `inner: null`, `to_v3_result`'s candidates' v2 fields equal the goldens' and the keys are equal.
  - `test_criterion1_fixed_then_search`: criterion 1 + Search `[4]` → every candidate has `units_per_case == 24`, and the top candidate's inner block equals the I2 numbers.
  - `test_designed_6x4`: top candidate `units_per_inner == 6` and `inners_per_case == 4`; `meta.inner_shapes_distinct` equals I3's count.
  - `test_no_duplicate_rows_cube` (Review Focus 2): a cube product, all uprights → no two candidates with equal `(inner outside, case key)`.
  - `test_fixed_inner_does_not_fit` → empty, `reason "INNER_DOES_NOT_FIT"`.
  - `test_static_solve_set_merged`: monkeypatch `MAX_PALLET_SOLVES = 5` → `solved ≤ 5`, chosen by `upper_bound_units ↓, key ↑` across inners (computed in the test from the survivors).
  - `test_rank_uses_total_board_weight`: two candidates equal on units and fill differ only in paperboard → the lighter ranks first, and `best_tradeoff` follows weight, not area.
  - `test_determinism_pool_vs_serial`.
  - `test_pool_degraded_fallback`.
- [ ] **Step 2:** Run them and see them fail.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run them and see them pass, plus I4's oracles, the full suite and lint.
- [ ] **Step 5: Commit** `feat(solver): design_cases_v3 joint inner and case sweep`.

### Task A2: Vehicle API, vehicles CRUD, paperboards, `custom_vehicles` (backend-engineer)

**Files:**
- Create `api/src/palletopt_api/routes_vehicles.py` and `api/tests/test_vehicle_api.py`.
- Modify `routes_casedesign.py` (the `GET /api/paperboards` route only), `db.py`, `main.py`.

**Interfaces:**
- **`GET /api/paperboards`** → `{"paperboards": [...], "styles": [{key, label, description}]}`.
- **`POST /api/vehicle-load`:**
  - `VehicleLoadInputs` → `VehicleLoadResult`;
  - the pool is passed as `executor`;
  - the same `_replace_degraded_pool` handling.
- **Vehicles CRUD:** `GET /api/vehicles` → `{"presets": [...], "custom": [...]}`; `POST /api/vehicles` (body `Vehicle` with kind `"custom"`) → `{id, ...}`; `DELETE /api/vehicles/{id}` → 204 or 404. Modelled on `/api/pallets`.
- **`db.py`:** `custom_vehicles` table (§8) plus `insert_custom_vehicle`, `list_custom_vehicles` and `delete_custom_vehicle`, mirroring the custom pallet functions.

Steps:
- [ ] **Step 1: Write the failing tests.**
  - Paperboards are served (5 boards, 4 styles).
  - `/api/vehicle-load` on the starter load gives 30.
  - 51 footprints → 422 with a loc ending in `["loads"]`.
  - Vehicles CRUD round trip; deleting an unknown id → 404.
  - A preset can't be deleted (404).
- [ ] **Step 2:** Run them and see them fail.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run them and see them pass: `env -u PYTHONPATH uv run pytest api -q`, plus lint.
- [ ] **Step 5: Commit** `feat(api): vehicle-load, vehicles and paperboards endpoints`.

### Task A5: Case-design v3 endpoint (backend-engineer)

**Files:** Modify `api/src/palletopt_api/routes_casedesign.py` (the `POST /api/case-design` route only). Create `api/tests/test_casedesign_v3_api.py`.

**Interfaces:** `POST /api/case-design` body is `Annotated[CaseDesignInputs | CaseDesignInputsV3, Field(discriminator="schema_version")]`. v2 → `design_cases`, v3 → `design_cases_v3`, with the same pool and degraded-pool handling.

- [ ] **Step 1: Write the failing tests.**
  - A v2 request returns exactly the v2 contract result (excluding timings).
  - A v3 request with an inner returns `schema_version 3`.
  - The v3 contract-style request with `inner: null` returns v3 candidates whose keys equal the v2 result's.
  - The v3 cap 422 has a loc **ending** in `["inner","sizing"]` (the union may insert its tag after `"body"`; record the exact loc in the report) and the §4.6 message.
  - A degraded pool is replaced as in Phase 2.
- [ ] **Step 2:** Run them and see them fail.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run them and see them pass: `env -u PYTHONPATH uv run pytest api -q`, plus lint.
- [ ] **Step 5: Commit** `feat(api): case-design accepts v2 or v3`.

### Task W5: Candidate table with inners, badges, §9.1 states (frontend-engineer)

**Files:** Modify `web/src/components/case/{CandidateTable,CaseNotices,CandidateCompare}.tsx` (+ tests).

**Interfaces:** Consumes W1 and W2 (`CandidateV3`, the result meta).

Requirements:
- **Columns:** with an inner, show units/inner, inner arrangement (`3×2×1`), inner size, paperboard/unit and total board/unit. "board/unit" is renamed "case board/unit".
- **Badges:** add a **derived** badge with a tooltip naming which warning; the best-trade-off tooltip names units per pallet, case fill and total board weight per unit.
- **§9.1 states**, owned by `CaseNotices`:
  - `INNER_DOES_NOT_FIT`, with the product dims vs the inner inside dims and a "Let the tool design the inner" button that switches to Designed;
  - Designed nothing-ranked, naming the top reasons;
  - the cap 422 as inline text under both count fields, from `fieldErrors["inner.sizing"]` (W2), linked to each field with `aria-describedby`.
- **Compare:** gains the inner fields.

Steps:
- [ ] **Step 1: Write the failing tests** for each requirement above, plus the column order: units/pallet first (the Phase 2 rule), then units/case, then the inner columns.
- [ ] **Step 2:** Run them and see them fail.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run them and see them pass, plus all web tests, lint and tsc.
- [ ] **Step 5: Commit** `feat(web): inner columns, derived badge and inner empty states`.

### Task A1: Contracts v3 and vehicle v1, plus share-size measurement (backend-engineer)

**Files:**
- Modify `scripts/gen_contract.py`.
- Create the five `docs/contract/*` files in the File Map, `api/tests/test_contract_v3.py` and `web/src/lib/contractV3.test.ts`.

Steps:
- [ ] **Step 1: Generate the files.**
  - The v3 example is the criterion 1 product with a Designed inner `[6]` and case Search `[4]`.
  - The vehicle v1 example is the GMA starter load in `us-53-van`, plus a second load request in `iso-40`, as two files: request and result.
  - `catalog.v3.json` is `{"paperboards", "styles", "vehicles"}`.
  - Running the generator twice must give `git diff --exit-code`, and the v1 and v2 outputs stay byte-identical.
- [ ] **Step 2: Round-trip tests.**
  - API round trip: each example request returns its example result, excluding timings.
  - Web: zod parses all four files, and `catalog.v3.json` deep-equals `paperboardDefaults` and `vehicleDefaults`.
- [ ] **Step 3: Share-size measurement.** A scratch script builds a worst realistic v3 payload (a Fixed inner + My cases with 20 cases + a custom vehicle; My cases can't be combined with a Designed inner). Encode it as `share.ts` does and report the length against 8,000.
- [ ] **Step 4:** Check `git diff --exit-code docs/contract/*.v1.* docs/contract/*.v2.*`.
- [ ] **Step 5: Commit** `feat(contract): case-design v3 and vehicle-load v1 examples`.

### Task I6: Benches and limit measurement (backend-engineer)

**Files:** Create `solver/tests/bench/{test_bench_inner,test_bench_vehicle}.py`. The report carries a measurements table, and the controller amends spec §4.6, §6.5a and criterion 8.

- [ ] **Step 1: Add the criterion 8 bench cases**, each marked `@pytest.mark.bench`, the minimum of 3 warm runs, with a 4-worker spawn pool built in a module fixture:
  - Fixed inner, typical / range / worst-legal;
  - Designed typical (6 × 4 upright) ≤ 2.0 s;
  - Designed range (2–12 × 2–12 upright) ≤ 3.0 s;
  - Designed worst legal: search near `MAX_JOINT_RAW`, with all-orientation and upright mixes, keeping the slowest found; ≤ 5.0 s;
  - vehicle single standard load ≤ 0.2 s;
  - vehicle worst legal (50 near-minimum distinct footprints on a 20,000 × 3,500 floor, per `spike/vehicle_limits.py`) ≤ 5.0 s.
- [ ] **Step 2: If a target misses**, profile with cProfile and stop. Report the dominant cost. Don't loosen targets or tune constants; the controller rules (a lower cap, or vectorizing `case_stage`).
- [ ] **Step 3: Commit** `test(solver): inner and vehicle benchmarks`.

### Task A3: Project vehicle persistence, Duplicate, projects union (backend-engineer)

**Files:**
- Modify `api/src/palletopt_api/{db,models,routes_projects}.py`.
- Create `api/tests/test_project_vehicle.py`.

**Interfaces:**
- Project create and update bodies gain `vehicle_load: VehicleSettings | None = None`, and project responses include it.
- `project_vehicle` is written and deleted in the same `with conn:` transaction as the project row. A null `vehicle_load` deletes the row.
- The `inputs` union gains `CaseDesignInputsV3`.

Steps:
- [ ] **Step 1: Write the failing tests.**
  - Create and get with `vehicle_load`, then update to null, then delete the project → no orphan row.
  - A failure injected after the project write (monkeypatch the vehicle insert to raise) leaves neither row.
  - `test_phase2_project_resaves_v3` (Review Focus 4): open a real copy of a Phase 2 DB (built in the test from Phase 2 `init_db` + a v2 project), get it, then PUT it back as v3 with `inner: null` → 200 and the version increments.
  - An old DB gains both new tables on startup.
  - Duplicate: POST with the shared payload's `vehicle_load` → stored.
- [ ] **Step 2:** Run them and see them fail.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run them and see them pass, plus lint.
- [ ] **Step 5: Commit** `feat(api): project vehicle settings and v3 projects`.

### Task W6: 3D with inners, On vehicle view, summary (frontend-engineer)

**Files:**
- Modify `web/src/components/case/CaseViewer3D.tsx` and `web/src/three/caseScene.ts`.
- Create `web/src/components/vehicle/{VehicleSummary,VehicleViewer3D}.tsx` and `web/src/three/vehicleScene.ts` (+ tests).
- Modify `web/src/components/Viewer3D.tsx` (pallet tool: a "On pallet | On vehicle" toggle bound to `palletView`).

**Interfaces:**
- Consumes W1, W2, W4 and the existing `cameraFit.ts` / `useFittedCameraPosition`.
- Produces:
  - `caseScene.ts` `innerBoxes(candidate) -> Box[]` and `productsInInners(candidate) -> Matrix4[]`, with the 20,000-instance threshold;
  - `vehicleScene.ts` `vehiclePlacements(result, layoutKey) -> Box[]` and `casesOnVehicle(placements, palletSolution) -> Matrix4[]`, with the 50,000-instance threshold;
  - `<VehicleSummary result load settings unitSystem />`;
  - `<VehicleViewer3D …/>`.

Requirements:
- Both On vehicle views call W2's `useVehicleLoad` with the single selected unit load (`unitLoadFromSolution`, key = the selected solution or candidate key). While `isCurrent` is false, the summary shows the Phase 2 "updating" treatment and never a stale count.
- The In case view draws translucent inners with products inside.
- On vehicle draws a wireframe inside, marks the door end and draws the pallets.
- The camera fit covers all 8 corners (the Phase 2 `08cc5f1` method).
- **Summary copy** is exactly the §9 strings, with numbers from the result. Payload uses the result's `payload_used_kg` and `vehicle.max_payload_kg`, rounded to whole kg. The turned-pallets clause appears only when `turned_count > 0`.
- **Count-0 reason sentences** are the four §9 strings.
- **Empty state:** with no vehicle picked, show the dashed outline and "Pick a vehicle to see how many pallets fit".

Steps:
- [ ] **Step 1: Write the failing tests:**
  - scene unit tests, covering counts, the thresholds, and door-end placement at max x;
  - `VehicleSummary` copy for the starter 53' fixture (built inline from T2's measured values: count 30, turned 30, `payload_used_kg` 15621.6, `us-53-van`; A1's contract file lands later) and for each reason;
  - the empty state.
- [ ] **Step 2:** Run them and see them fail.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run them and see them pass, plus all web tests, lint and tsc.
- [ ] **Step 5: Commit** `feat(web): inner cartons in 3D and On vehicle view`.

### Task A4: PDF inner block and vehicle page (backend-engineer)

**Files:**
- Create `api/src/palletopt_api/report_vehicle.py`.
- Modify `report_case.py`, `report.py`, `routes_casedesign.py`, `routes_solve.py` (the v1 report endpoint) and `models.py` (report requests gain `vehicle_load: VehicleSettings | None = None`).
- Tests go in `api/tests/test_report_vehicle.py`.

**Interfaces:** `draw_vehicle_page(c: Canvas, result: VehicleLoadResult, load: UnitLoad, settings: VehicleSettings, unit_system) -> None`. Reuse `report.py::draw_key_line` for the key.

Requirements:
- The page content is §10: a plan view with pallets numbered from the front wall, the door end marked, the dims, count, units per vehicle, payload used and limiting factor, plus the fixed line "Weight distribution and axle loads: not assessed (planned for a later phase)".
- The case report gains the inner block and the two-level drawing when `inner` is set.

Steps:
- [ ] **Step 1: Write the failing tests.**
  - The vehicle page text contains "30", "53' dry van", "limited by floor" and the axle line.
  - The case PDF with an inner contains "SBS 18 pt", "units per inner" and "derived" for `fbb-18`.
  - **Frozen:** the v1 and v2 PDF text extractions without `vehicle_load` equal those at `00a076d`. Generate the reference text from a temp worktree at `00a076d` into scratch.
  - Imperial labels.
- [ ] **Step 2:** Run them and see them fail.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run them and see them pass, plus lint.
- [ ] **Step 5: Commit** `feat(api): PDF inner block and vehicle page`.

### Task W7: Rank by units per vehicle, wiring, isCurrent (frontend-engineer)

**Files:**
- Create `web/src/components/vehicle/RankByVehicleSwitch.tsx`.
- Modify `web/src/components/SolutionTable.tsx`, `CandidateTable.tsx` (the rank columns only, after W5), `App.tsx`, `TopBar.tsx` and the case actions (Share, PDF, Save and Duplicate carry `vehicle_load`).
- Tests go in `web/src/App.vehicle.test.tsx` and the component tests.

**Interfaces:** consumes W2 (`useVehicleLoad`), W4, W6 and A2's endpoints.

Requirements:
- The switch appears only when a vehicle is selected. When on, it sends one `/api/vehicle-load` with every visible row's unit load, deduped by key. Keys:
  - the pallet tool uses the slice 1 `solution_key`;
  - the Case Designer uses the `candidate_key`.
- It adds the "pallets/vehicle" and "units/vehicle" columns and sorts by units/vehicle ↓, then the existing order. Count-0 rows go last, with the reason as the tooltip and `aria-description`.
- A 422 on `["loads"]` shows the §9.1 message and turns the switch off.
- The PDF request includes `vehicle_load` when a vehicle is set; Share writes it; Save sends it; Duplicate keeps it.

Steps:
- [ ] **Step 1: Write the failing tests:**
  - an App-level integration test of `isCurrent` through the parent: TopBar Share, PDF and Save are disabled while the vehicle load is stale (the Phase 2 lesson: test through `App`, not the component alone);
  - the sort order on a fixture;
  - a 422 turns the switch off with the message;
  - Duplicate keeps `vehicle_load`;
  - a v1 share with a vehicle reopens On vehicle in the pallet tool.
- [ ] **Step 2:** Run them and see them fail.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run them and see them pass, plus all web tests, lint and tsc.
- [ ] **Step 5: Commit** `feat(web): rank by units per vehicle and vehicle wiring`.

### Task E1: End to end and README (test-writer)

**Files:** Create `e2e/tests/phase3.spec.ts`. Modify `README.md` (Inner carton, On vehicle, rank; add the My cases mention, a Phase 2 deferred minor).

- [ ] **Step 1:** Criterion 11 exactly as written, step by step, with `data-testid`s added where needed. Adding them is the only allowed product change; list them in the report.
- [ ] **Step 2:** Criterion 12:
  - the Designed cap message: units per inner `2-12`, inners `2-12`, all uprights on → the inline message containing "30,000";
  - `DOOR_TOO_NARROW` with a custom vehicle whose door is 1,000 mm;
  - the On vehicle empty state.
- [ ] **Step 3:** `make e2e` runs all three specs green, twice in a row. Then **commit** `test(e2e): phase 3 inner cartons and vehicles; README`.

### Task D1: Visual design pass (frontend-engineer, impeccable reference files)

**Files:** CSS and className changes only, in `web/src/App.css` and the new components. Behaviour changes aren't allowed; return BLOCKED if one seems needed.

- [ ] **Step 1:** Take real-GPU screenshots (Playwright on metal, the Phase 2 `preview-shot.mjs` pattern, ports 5177/8769) at 1440 and 1024 px of:
  - the stepper and the Inner section, both Fixed and Designed;
  - the table with inner columns and badges;
  - every §9.1 state;
  - In case with inners;
  - On vehicle in both tools;
  - the vehicle picker and dialog with errors;
  - the ranked table.
- [ ] **Step 2:** DOM-measure that nothing overflows at 1024 px and that no header breaks mid-word. Check AA contrast for any new tokens. Read the WebGL canvas and confirm 0 clipped pixels on the 3D views.
- [ ] **Step 3:** All web tests, lint, tsc and e2e pass. **Commit** `style(web): phase 3 visual pass`. Put the screenshot paths in the report for the controller's check.

### Task F: Final verification (controller only)

- [ ] Run `make setup && make lint && make test && make bench && make e2e` from clean: EXIT 0. Log to scratch `p3-final-gate.log`.
- [ ] **Frozen checks:**
  - `git diff 00a076d -- docs/contract/*.v1.* docs/contract/*.v2.* solver/src/palletopt_solver/{pipeline,raster,guillotine,fiveblock,exact,stacking,limits,models,units}.py` is empty;
  - `casedesign/` diff is S0 only;
  - `grep -rn "TOPS" solver api web/src e2e scripts` is empty.
- [ ] **Controller visual check** of the D1 screenshots, the vehicle PDF page and a live run of criterion 11.
- [ ] **Whole-branch reviews in parallel** (solver, API, web), base `00a076d`. Fix rounds are capped at 5.
- [ ] **Report** to Tyler and ask the merge question.

---

## Not in this plan

Everything in spec §2 "Not in this phase", especially:
- mixed case sizes on one pallet (Phase 4);
- double-stacking and axle loads (Phase 5, which needs a vehicle-load v2);
- corrugated inners and bundles.
