# Case Designer (Phase 2) Implementation Plan

> **Status: done.** Merged to `main` on 2026-10-22 (`00a076d`). The unchecked boxes below are the original task list, kept as a record.

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add the Case Designer: given one box product, propose, rank and visualise shipping cases by how well they fill a pallet. Add standard case-size presets to both the pallet tool and the Case Designer.

**Architecture:** A new pure solver package `palletopt_solver.casedesign` does the work:
- **geometry:** board, allowances, blanks;
- **arrangements:** grid factorizations and orientations;
- **metrics:** fill, per-unit board, Pareto;
- **pipeline:** `design_cases()`.

`design_cases()` calls slice 1's `solve()` unchanged for each candidate's pallet stage, optionally on an injected process pool. The API adds `/api/case-design`, the case library, boards and presets. The web app adds a Case design mode next to the slice 1 Pallet mode, sharing the projects, share, PDF and 3D infrastructure.

**Tech Stack:** unchanged from slice 1: Python 3.13 / pydantic 2 / NumPy / OR-Tools 9.15.6755 / FastAPI / ReportLab / pytest + Hypothesis / ruff · React 19 / TS ~6.0.3 / Vite 8 / r3f 9 / drei 10 / zustand 5 / zod 4 / TanStack Query 5 / Vitest / Playwright. **No new dependencies.**

**Spec:** `docs/superpowers/specs/2026-10-22-case-designer-design.md` (the Phase 2 spec). Read it before any task; § references point there unless marked "slice 1 §". Parent: `docs/superpowers/specs/2026-10-21-pallet-optimizer-design.md`.

**Opusplan split:** the Opus controller wrote this plan. It owns rulings, per-task review gates, spec amendments (limit constants, share-size measurement) and Task F (final verification and whole-branch review), which it runs itself. All other tasks are sized for Sonnet subagents briefed with the named Hermes profile (`~/.hermes/profiles/<role>/SOUL.md`). Nothing touches a remote host.

---

## Global Constraints

- **Worktree:** `/Users/tylerkrebs/workspace/pallet-optimizer-phase2`, branch `feat/phase-2-case-design`. Stage explicit paths and commit with `git commit -m "<msg>" -- <paths>`. Never use `git add -A`, `.`, `-a`, `stash`, `reset`, `checkout -- <file>` or `clean`.
- **Python:** every command runs as `env -u PYTHONPATH uv run …`.
- **Lint gate:** `make lint-py` and `cd web && npm run lint && npx tsc -b` exit 0 **at every commit**. "Pre-existing" is not an excuse. Reviewers run lint and report a failure as Important.
- **Slice 1 is frozen behaviour:**
  - all slice 1 tests stay green;
  - `docs/contract/*.v1.*` and `SOLVER_VERSION = "0.1.0"` stay byte-identical;
  - slice 1 solver modules are imported, never edited, except that `palletopt_solver/__init__.py` may gain re-exports.
- **No new dependencies** (Python or npm). If one seems necessary, return BLOCKED.
- **Integer geometry** as in slice 1: lengths `q(mm)` µm, weights `qw(kg)` mg, quantized once on entry. Wire floats are µm/1000 mm and mg/1e6 kg. Ratios are rounded to 6 dp; board area m² to 6 dp.
- **Solver purity:** no I/O, no globals, no randomness. `design_cases` never creates a process pool; the API injects one.
- **Clean room** (slice 1 §3): no competitor text, constants or layouts; "TOPS" never appears in product code or UI. `docs/research/` is internal.
- **Ports:** API 8765, web 5173. Use 8766/5174 if busy during a check.
- **Scratch:** `/Users/tylerkrebs/.hermes/cache/scratch/` only. Subagents never dispatch subagents.
- **Sabotage check:** every new oracle or identity test must be shown to fail on a deliberate bug (state the bug in the task report) before it's committed.

## Wire Format v2 (cross-lane contract; field names exact)

`CaseDesignInputs` (also stored in projects and carried in share links):
```json
{"schema_version": 2, "mode": "case_design",
 "product": {"name": "", "length_mm": 100.0, "width_mm": 50.0, "height_mm": 200.0, "weight_kg": 0.5, "allowed_upright": ["H"]},
 "clearance": {"length_mm": 0.0, "width_mm": 0.0, "height_mm": 0.0},
 "case": {"style": "rsc", "board": {"key": "c", "name": "C flute single wall", "caliper_mm": 4.0, "grammage_gsm": 481.6},
          "allowances": null, "blank": {"joint_mm": 35.0, "flap_gap_mm": 3.0},
          "dividers": {"enabled": false, "thickness_mm": 2.0, "grammage_gsm": 400.0},
          "rounding_mm": 1.0, "allowed_upright": ["H"]},
 "sizing": {"kind": "search", "counts": [12]},
 "limits": {"max_inside_mm": {"length": null, "width": null, "height": null},
            "max_case_gross_kg": null, "warn_case_gross_kg": 23.0, "max_aspect_ratio": null},
 "library_cases": [],
 "pallet": {"name": "GMA 48×40 in", "length_mm": 1219.2, "width_mm": 1016.0, "height_mm": 152.4, "weight_kg": 21.8},
 "constraints": {"max_load_height_mm": 1524.0, "max_gross_weight_kg": 997.9032,
   "max_overhang_mm": {"length": 0.0, "width": 0.0}, "max_underhang_mm": {"length": null, "width": null}, "max_layers": null}}
```
- `allowances: null` means the style default: RSC {2,2,4}, FOL {2,2,6}, wrap {4,2,2}, shape `{"length_t","width_t","height_t"}`.
- Sizing variants:
  - `{"kind":"fixed","basis":"inside"|"outside","dims_mm":{"length","width","height"}}`;
  - `{"kind":"library","case_ids":[...]}`, with `library_cases` holding the resolved `LibraryCase`s `{id,name,basis,dims_mm,style,board,allowances,blank,dividers,rounding_mm}` in `case_ids` order.

`CaseDesignResult`:
```json
{"schema_version": 2, "solver_version": "0.1.0",
 "candidates": [{"candidate_key": "rsc|c|4000|2,2,4|0|408000x158000x216000|12|H", "rank": 1, "source": "search", "library_case_id": null,
   "arrangement": {"nx": 4, "ny": 3, "nz": 1, "product_axes": ["L", "W", "H"]}, "units_per_case": 12,
   "inside_mm": {"length": 400.0, "width": 150.0, "height": 200.0}, "outside_mm": {"length": 408.0, "width": 158.0, "height": 216.0},
   "blank_mm": {"length": 1151.0, "height": 355.0}, "board_area_m2": 0.408605, "board_weight_kg": 0.196784,
   "gross_weight_kg": 6.196784, "case_fill": 1.0,
   "pallet_case": {"id": null, "length_mm": 408.0, "width_mm": 158.0, "height_mm": 216.0, "weight_kg": 6.196784, "allowed_upright": ["H"]},
   "pallet": {"solution_key": "…", "family": "pinwheel", "cases_per_layer": 17, "layers": 6, "cases_per_pallet": 102, "upright": "H",
              "proven_optimal": true, "cube_efficiency": 0.0, "load_height_mm": 0.0, "gross_weight_kg": 0.0, "limiting_factor": "height"},
   "units_per_pallet": 1224, "upper_bound_units": 0, "board_area_per_unit_m2": 0.03405, "board_weight_per_unit_g": 16.398681,
   "best_tradeoff": true, "warnings": []}],
 "excluded": [],
 "meta": {"search_complete": true, "raw_candidates": 36, "distinct_candidates": 14, "duplicates": 22, "solved": 14, "excluded_total": 0,
          "not_solved": 0, "best_unsolved_bound": null, "pool_degraded": false, "filtered": {}, "reason": null, "timings_ms": {"total": 0.0}}}
```
- Numbers shown as `0.0` and `"…"` are placeholders. Task P8 generates the real committed example.
- Enums: style `rsc|fol|wrap`; source `search|fixed|library`; product_axes items `L|W|H`; warnings `HEAVY_CASE|DERIVED_BLANK|PALLET_NOT_PROVEN`; filtered keys `OVER_MAX_INSIDE|OVER_ASPECT_RATIO|OVER_MAX_GROSS|NO_ALLOWED_CASE_UPRIGHT`; excluded reason `PALLET_PROBLEM_TOO_LARGE`; meta.reason `PRODUCT_DOES_NOT_FIT|null`.
- Catalog `GET /api/boards` returns `{"boards": [Board...]}`.
- `GET /api/case-presets` returns `{"presets": [{"key","name","group":"iso_modular"|"us_stock","basis","length_mm","width_mm","height_mm"|null,"source"}]}`.
- Share v2 payload: `{"schema_version":2,"unit_system","inputs":CaseDesignInputs,"candidate_key","view":"case"|"pallet","pallet_solution_key"}`.

## Review Focus

1. **Square or cube products** (L = W, or all equal): orientations that are physically identical must not produce duplicate candidates or double counts. Pinned in P3 (`test_cube_product_no_duplicate_candidates`).
2. **Exact fits:** a Fixed case whose inside equals `n·p + (n−1)·d + c` exactly fits n, not n−1, with integer µm. Pinned in P3 (`test_fixed_exact_fit_counts_inclusive`).
3. **Pathological candidates:**
   - a search producing cases bigger than 20,000 mm, heavier than 10,000 kg, or tiny enough to exceed slice 1 limits must return `excluded` entries and never 500 or hang;
   - a 1-unit, 1 mm product must not hang the bound step.

   Pinned in P6 (`test_oversized_and_tiny_candidates_excluded_not_crash`).
4. **Imperial round trips:** entering 0.157 in caliper or 98.6 lb/MSF and toggling units must not drift the stored mm/gsm by more than display rounding on repeated toggles. Pinned in W1 (`caliper and basis weight survive 10 unit toggles`).
5. **Stale results:** changing inputs while a sweep is in flight must not let the user select, share or PDF the old result. This is slice 1's `isCurrent` rule. Pinned in W2 (`useCaseDesign isCurrent false during debounce and in-flight`).

## File Map

```
solver/src/palletopt_solver/casedesign/
  __init__.py      exports design_cases, models, catalog
  models.py        v2 wire models (P1)
  limits.py        request-size checks, constants (P1)
  catalog.py       BOARDS, CASE_PRESETS, default_allowances (P1)
  board.py         inside/outside, rounding, blank, board area/weight, gross (P2)
  arrange.py       orientations, factorizations, fixed counts, axis fixing, case uprights, keys (P3)
  metrics.py       fills, per-unit, sort key, Pareto, warnings (P4)
  sweep.py         design_cases pipeline (P6)
solver/tests/casedesign/  test_models.py test_limits.py test_catalog.py test_board.py test_arrange.py
                          test_metrics.py test_oracles.py test_sweep.py
solver/tests/bench/test_bench_casedesign.py (P7)
api/src/palletopt_api/
  routes_casedesign.py  POST /api/case-design, POST /api/case-design/report.pdf, GET /api/boards, GET /api/case-presets (P9, P11)
  routes_cases.py       /api/cases CRUD (P10)
  report_case.py        case-design PDF (P11)
  db.py                 + custom_cases table + CRUD fns (P10)
  models.py             + project inputs union, CustomCase*, CaseDesignReportRequest (P10, P11)
  main.py               + lifespan pool, routers (P9)
  routes_projects.py    _row_to_project dispatch (P10)
docs/contract/case-design-request.v2.example.json, case-design-result.v2.example.json, catalog.v2.json (P8)
scripts/gen_contract.py  + v2 generation (P8)
web/src/lib/caseSchema.ts caseDefaults.ts countParser.ts caseApi.ts useCaseDesign.ts  (+ tests)
web/src/lib/units.ts (+ caliper/basis-weight/ft²/oz), share.ts (union)
web/src/state/store.ts (+ mode), caseStore.ts (new)
web/src/components/CasePresetPicker.tsx (W3), ModeSwitch.tsx (W4)
web/src/components/case/CaseInputPanel.tsx CandidateTable.tsx CaseNotices.tsx CandidateCompare.tsx
                        CaseViewer3D.tsx MyCasesDialog.tsx CaseActions.tsx   (+ tests)
web/src/three/caseScene.ts (W6)
e2e/tests/phase2.spec.ts (E1)
```

## Execution Waves (for the controller)

| Wave | Tasks (parallel) |
|---|---|
| A | P1, P2, P3, P4, W1 |
| B | P5, P6, P10, W2, W3 |
| C | P7, P8, P9, W4, W5 |
| D | P11, W6, W7 |
| E | E1, V1 |
| F | F (controller) |

Each task gets its own review gate (spec and quality) before it counts as done. A task whose interfaces block names a not-yet-merged producer builds against the Interfaces text, and the controller re-runs its tests after the producer lands.

---

### Task P1: v2 wire models, request limits, catalog (backend-engineer)

**Files:** Create `solver/src/palletopt_solver/casedesign/{__init__,models,limits,catalog}.py`, `solver/tests/casedesign/{__init__,test_models,test_limits,test_catalog}.py`.

**Interfaces:**
- Produces, in `casedesign.models`, pydantic models (frozen, `extra="forbid"`, like slice 1 `_Wire`) with exactly the Wire Format v2 field names:
  - `Product`, `Clearance`, `Board`, `Allowances`, `BlankParams`, `Dividers`, `CaseSpec`, `Dims3`;
  - `FixedSizing`, `SearchSizing`, `LibrarySizing` (discriminated on `kind`), `SearchLimits`, `LibraryCase`, `CaseDesignInputs`;
  - `Arrangement`, `PalletSummary`, `Candidate`, `Excluded`, `CaseDesignMeta`, `CaseDesignResult`.

  `CaseStyle = Literal["rsc","fol","wrap"]`. `Pallet`, `Constraints` and `Upright` are imported from slice 1.
- `casedesign.catalog`:
  - `BOARDS: tuple[Board, ...]`;
  - `CASE_PRESETS: tuple[CasePreset, ...]`, where `CasePreset` is a pydantic model with the `/api/case-presets` fields;
  - `default_allowances(style) -> Allowances`;
  - `resolve_allowances(spec: CaseSpec) -> Allowances`.
- `casedesign.limits`: `MAX_RAW_CANDIDATES = 20_000`, `MAX_PALLET_SOLVES = 200`, `EXACT_TOP_K = 10`, `EXACT_ROUNDS = 3`, `EXCLUDED_LIST_MAX = 50`, `MAX_COUNTS = 60`, `MAX_COUNT = 500`, `MAX_LIBRARY = 200`; `ordered_factorizations_count(n: int) -> int`; `raw_candidate_count(inputs: CaseDesignInputs) -> int`.

- [ ] **Step 1: Write failing tests.**
  - **`test_models.py`:**
    - the Wire Format v2 request JSON above parses;
    - `case_design` with `schema_version` 1 → ValidationError;
    - each §4.4 bound is enforced: product dim 0.9 and 5000.1 rejected, 1 and 5000 accepted; weight 0 rejected; counts `[0]`, `[501]` and 61 entries rejected; caliper 0.05 rejected; grammage 49 rejected; allowances 10.5 rejected; rounding 26 rejected;
    - duplicate `allowed_upright` rejected; empty `allowed_upright` rejected;
    - library sizing whose `library_cases` ids ≠ `case_ids` (order or set) → ValidationError, loc `["library_cases"]`;
    - fixed with an outside basis parses;
    - `max_load_height_mm <= pallet.height_mm` rejected with loc `["constraints","max_load_height_mm"]`, as slice 1.
  - **`test_limits.py`:**
    - `ordered_factorizations_count(12) == 18`, `(480) == 189`, `(360) == 180`, `(1) == 1`, `(7) == 3`;
    - `raw_candidate_count` for counts `[12]` with product upright `["H"]` == 36, and with `["H","W","L"]` == 108;
    - a search whose raw count is 20,001 → ValidationError, loc `["sizing"]`, with the number in the message (build counts from the 60 most composite values ≤ 500 and all uprights: 30,678 > cap);
    - exactly 20,000 passes (construct by monkeypatching the cap to the computed value).
  - **`test_catalog.py`:**
    - `BOARDS` keys are `e, b, c, eb, bc`, with calipers 1.5, 3.0, 4.0, 4.5, 7.0 and grammages 462.4, 468.4, 481.6, 750.8, 770.0;
    - `default_allowances("rsc") == (2,2,4)`, `("fol") == (2,2,6)`, `("wrap") == (4,2,2)`;
    - `CASE_PRESETS` has the 6 ISO entries (height None, basis outside) and the 12 US entries (basis inside, mm = in × 25.4 exactly), with keys unique and every `source` non-empty.
- [ ] **Step 2: Run and see them fail.** `env -u PYTHONPATH uv run pytest solver/tests/casedesign -q` → errors (module missing).
- [ ] **Step 3: Implement.**
  - The request-size check runs in `CaseDesignInputs`' `model_validator(mode="after")` and raises with an explicit loc, using the slice 1 `pydantic_core.ValidationError.from_exception_data` pattern (`models.py` there).
  - Raw count = Σ over counts of `ordered_factorizations_count(n)` × (number of distinct product orientations allowed). Orientation count = 2 × |allowed_upright|; P3 dedups physically identical ones later. The cap uses this upper count.
  - Library candidates count 1 per case × orientations.
- [ ] **Step 4: Run them and see them pass.** Then `make lint-py`.
- [ ] **Step 5: Commit** `feat(solver): case-design v2 models, request limits, catalog`.

### Task P2: Case geometry: board, allowances, blanks (backend-engineer)

**Files:** Create `casedesign/board.py`, `solver/tests/casedesign/test_board.py`.

**Interfaces** (all integer µm/mg in and out):
- `outside_um(inside: tuple[int,int,int], allow: Allowances, caliper_um: int, rounding_um: int) -> tuple[int,int,int]`: adds `t × caliper` per axis, then rounds **up** to a multiple of `rounding_um` (0 = none). Allowance multiples may be fractional: compute `round(allow × caliper_um)` µm.
- `inside_from_outside_um(outside, allow, caliper_um) -> tuple[int,int,int]`: no rounding; may return ≤ 0 values, which the caller handles.
- `blank_um(style, inside, caliper_um, joint_um, gap_um) -> tuple[int,int]`, using the §4.3 formulas for rsc, fol and wrap (wrap height uses `min(W,H)`).
- `divider_area_um2(nx, ny, inside) -> int`: `(nx−1)·W·H + (ny−1)·L·H`.
- `board_weight_mg(blank, grammage_gsm, divider_area_um2, divider_gsm) -> int`: `round(area_m2 × gsm × 1000)` for each part, summed.
- `@dataclass(frozen=True) DerivedCase`: `inside, outside, blank: tuple; board_area_um2: int; board_mg: int; gross_mg: int`.
- `derive_case(inside, units, unit_mg, spec_params) -> DerivedCase`. `spec_params` is a frozen dataclass `CaseParams(style, caliper_um, grammage_gsm, allow, joint_um, gap_um, rounding_um, dividers_on, divider_um, divider_gsm, nx, ny)`, built by P6 from `CaseSpec`/`LibraryCase`.

- [ ] **Step 1: Write failing tests** (exact values from §1 criterion 1 and §4.3):
  - `test_criterion1_rsc`: inside (400,150,200) mm, C board, RSC, joint 35, gap 3, rounding 1 mm, no dividers, 12 units × 0.5 kg gives:
    - outside (408,158,216) mm;
    - blank (1151,355) mm;
    - board area 0.408605 m² (`board_area_um2 == 408_605_000_000`);
    - board 196.784 g (`board_mg == 196_784`);
    - gross `6_196_784` mg.
  - `test_fol_blank_cardboardshaper`: inside 300×200×150, t 3, g 35, s 3 → RSC blank (1047,353) and FOL blank (1047,553).
  - `test_wrap_outside_and_blank`: inside 400×150×200, t 4 → outside (416,158,208), blank (751,555).
  - `test_rounding_up_only_outside`: inside 400.2 mm with t 4 → outside 409 at 1 mm rounding, and 408.2 with rounding 0.
  - `test_imperial_rounding_1_16`: `rounding_um = q(1.5875) = 1588` (the slice 1 quantizer). Outside dims come out as multiples of 1588 µm. This is a documented approximation of 1/16 in, under 0.5 µm per step.
  - `test_dividers_area_and_weight`: nx 4, ny 3, inside L 400 W 150 H 200 → area 250,000 mm²; weight at 400 gsm = 100 g added.
  - `test_inside_from_outside_roundtrip`: outside(inside_from_outside(o)) == o when rounding 0.
- [ ] **Step 2: Run and see them fail.**
- [ ] **Step 3: Implement.** Pure integer arithmetic; rounding is `-(-x // r) * r`.
- [ ] **Step 4: Run them and see them pass**, plus lint.
- [ ] **Step 5: Commit** `feat(solver): case geometry — allowances, rounding, blanks, board weight`.

### Task P3: Arrangements (backend-engineer)

**Files:** Create `casedesign/arrange.py`, `solver/tests/casedesign/test_arrange.py`.

**Interfaces:**
- `Orientation = tuple[str,str,str]`: the product dims (`"L"|"W"|"H"`) along case (x,y,z).
- `product_orientations(dims_um: tuple[int,int,int], allowed_upright: Sequence[Upright]) -> list[Orientation]`:
  - order: uprights in H, W, L order filtered by allowed; for each, the slice 1 footprint order (H→(L,W), W→(L,H), L→(W,H)) then its swap;
  - an orientation is dropped if its (px,py,pz) µm triple equals an earlier one's.
- `ordered_factorizations(n: int) -> list[tuple[int,int,int]]`: lexicographic.
- `fixed_counts(inside_um, p_um: tuple[int,int,int], clearance_um, divider_um: int) -> tuple[int,int,int]`: §5.1 step 2 formula; dividers on x and y only; each ≥ 0.
- `inside_for(arr: tuple[int,int,int], p_um, clearance_um, divider_um) -> tuple[int,int,int]`.
- `fix_axes(nxyz, orientation, inside) -> tuple[nxyz, orientation, inside]`: swaps x↔y when `inside[1] > inside[0]`.
- `allowed_case_uprights(orientation, product_allowed, case_allowed) -> tuple[Upright,...]`: §4.2 in H, W, L order; case upright H→z, W→y, L→x.
- `canonical_key(style, board_key, caliper_um, allow, dividers_on, divider_um, outside_um, units, uprights) -> str`: format `"<style>|<board>|<caliper_um>|<lt>,<wt>,<ht>|<0 or divider_um>|<L>x<W>x<H>|<units>|<uprights joined>"`. Allowance multiples are printed with `repr`-free minimal formatting (`2`, `2.5`).

- [ ] **Step 1: Write failing tests:**
  - `test_factorizations_12`: len 18, first (1,1,12), last (12,1,1).
  - `test_orientations_H_only`: product 100×50×200, `["H"]` → `[("L","W","H"),("W","L","H")]`.
  - `test_cube_product_no_duplicate_candidates` (Review Focus 1): 100×100×100 with all uprights → exactly 1 orientation. 100×100×200 with `["H","W","L"]` → 3.
  - `test_fixed_exact_fit_counts_inclusive` (Review Focus 2): inside exactly 4·100 + 3·2 + 1 mm (µm ints), d 2 mm, c 1 mm → nx 4; one µm less → 3.
  - `test_fixed_counts_criterion4`: inside 400×150×200, product 100×50×200 H-only → best 12 (4,3,1) vs rotated (8,1,1) = 8.
  - `test_fix_axes_wrap_role`: arrangement (1,3,1) with orientation (L,W,H) on product 100×50 → inside (100,150,…) swaps to (150,100) with nx/ny and orientation swapped.
  - `test_allowed_case_uprights`: orientation (L,W,H), product allowed `["H"]`, case allowed `["H","W","L"]` → `("H",)`.
  - `test_canonical_key_format` on the criterion-1 case → `"rsc|c|4000|2,2,4|0|408000x158000x216000|12|H"`.
  - `test_criterion3_counts`, computed via a small helper in the test that runs arrange + board for count 12, RSC C, rounding 1 mm, H-only: product 97.3×53.7×211.1 → 18 distinct keys; 100×50×200 → 14.
- [ ] **Step 2: Run and see them fail.** Then **Step 3: implement**, **Step 4: pass and lint**, **Step 5: commit** `feat(solver): case arrangements, orientations, canonical keys`.

### Task P4: Metrics and ranking (backend-engineer)

**Files:** Create `casedesign/metrics.py`, `solver/tests/casedesign/test_metrics.py`.

**Interfaces:**
- `case_fill(units, p_um, inside_um) -> float` (6 dp).
- `per_unit_area_m2(board_area_um2, units) -> float` (6 dp).
- `per_unit_weight_g(board_mg, units) -> float` (6 dp).
- `sort_key(units_per_pallet: int, case_fill: float, area_per_unit: float, key: str) -> tuple`: §5.5 order.
- `pareto_flags(points: Sequence[tuple[int, float, float]]) -> list[bool]`: (units_per_pallet ↑, fill ↑, area/unit ↓).
- `warnings(gross_mg, warn_kg, style, proven) -> list[str]`, in the order `HEAVY_CASE, DERIVED_BLANK, PALLET_NOT_PROVEN`.

- [ ] **Step 1: Write failing tests:**
  - `test_case_fill_criterion1` == 1.0.
  - `test_per_unit` (0.034050, 16.398681).
  - `test_sort_key_order`: a list of 4 hand-made candidates sorts as specified, including a tie broken by key.
  - `test_pareto_simple`: points `[(100,0.9,0.03),(100,0.9,0.03),(90,0.95,0.02),(80,0.8,0.04)]` → `[True,True,True,False]` (equal points don't dominate each other).
  - `test_warnings`: 23.000001 kg → HEAVY_CASE; exactly 23.0 → none; wrap → DERIVED_BLANK.
- [ ] **Step 2: Run and see them fail.** Then **Steps 3–5**, committing `feat(solver): case-design metrics and Pareto badge`.

### Task P5: Independent oracles (test-writer)

The test-writer works from the spec and the Interfaces blocks of P2–P4 only, never reading their implementations.

**Files:** Create `solver/tests/casedesign/test_oracles.py`.

- [ ] **Step 1:** Write brute-force oracles in the test file, as plain loops with no imports from `arrange`/`metrics` internals beyond the public interfaces under test:
  - **Factorizations:** all `(a,b,c)` with a·b·c = n by triple loop; Hypothesis `n ∈ 1..500` must equal `ordered_factorizations(n)` as a set and in length.
  - **Fixed counts:** max n by incrementing n until it doesn't fit; Hypothesis over products 1–400 mm, inside 1–2000 mm, d 0–5 mm, c 0–5 mm (µm ints) must equal `fixed_counts`.
  - **Pareto:** an O(n²) domination check; Hypothesis lists of up to 30 points with ties must equal `pareto_flags`.
  - **Dedup:** for random products and count lists, the number of distinct physical outside boxes (sorted plan dims + height) per style/board must equal the number of distinct canonical keys from arrange + board (RSC and FOL only; wrap is excluded because its allowances aren't symmetric). Products are chosen to include L = 2W, L = 3W and rounding ties.
- [ ] **Step 2:** Run against the merged P2–P4 → pass. **Sabotage check:** flip `fixed_counts`'s `≤` to `<` locally, show the failure, then revert. Record both in the report.
- [ ] **Step 3: Commit** `test(solver): independent case-design oracles`.

### Task P6: `design_cases` pipeline (backend-engineer)

**Files:** Create `casedesign/sweep.py`, `solver/tests/casedesign/test_sweep.py`. Modify `casedesign/__init__.py` (export `design_cases`) and `palletopt_solver/__init__.py` (re-export `container_dims`, `upright_footprint`, `check_problem_size`; nothing else changes).

**Interfaces:**
- Consumes P1–P4.
- Produces `design_cases(inputs: CaseDesignInputs, *, executor: concurrent.futures.Executor | None = None) -> CaseDesignResult`.
- Produces `solve_job(inputs_json: str, exact: bool) -> str`, a top-level picklable function: `Inputs.model_validate_json` → `solve(..., exact_phase=exact)` → `model_dump_json`. P9 uses it.
- Produces `pallet_case_violation(derived: DerivedCase, uprights, inputs) -> str | None`: §4.4 lazy checks, returning `"PALLET_PROBLEM_TOO_LARGE"` or None.

- [ ] **Step 1: Write failing tests** (pool off unless stated):
  - `test_criterion2_worked_example`: Wire Format v2 request → the candidate with key `rsc|c|4000|2,2,4|0|408000x158000x216000|12|H` has `units_per_pallet == 1224`, `pallet.cases_per_layer == 17`, `layers == 6`, `family == "pinwheel"`, `proven_optimal is True`.
  - `test_candidates_equal_direct_solve`: for 3 sweeps (count 12 H-only on GMA; counts 6–8 all uprights on EUR-1; library of 3 fixed cases), every candidate's pallet fields equal `solve(Inputs(case=candidate.pallet_case, …), exact_phase=<what the pipeline used>)`'s first solution.
  - `test_criterion3_distinct_counts`: raw 36 and distinct 18 for 97.3×53.7×211.1; raw 36 and distinct 14 for 100×50×200. Also `duplicates == raw − distinct` (dedup runs before filtering).
  - `test_fixed_does_not_fit`: product 500 mm, inside 400 → candidates empty and `meta.reason == "PRODUCT_DOES_NOT_FIT"`.
  - `test_outside_basis`: fixed outside 408×158×216 → inside 400×150×200 → 12 units.
  - `test_oversized_and_tiny_candidates_excluded_not_crash` (Review Focus 3):
    - count `[500]` of a 4,000 mm product → `excluded` reasons `PALLET_PROBLEM_TOO_LARGE`, no exception;
    - a 1×1×1 mm product, count `[1]`, on GMA → excluded, finishing in < 1 s.
  - `test_static_solve_set_and_search_complete`: monkeypatch `MAX_PALLET_SOLVES = 3` on a sweep with more than 3 distinct candidates → `solved == 3`, and `search_complete` matches §5.1 step 9 computed by hand from the result.
  - `test_exact_top_k_rounds`: every candidate ranked ≤ 10 was solved with the exact phase. Spy on `solve` calls via monkeypatch to record the `exact_phase` per key.
  - `test_proven_passthrough_outside_top_k`: monkeypatch `EXACT_TOP_K = 1` → a candidate at rank 2 whose no-exact solve was proven keeps `proven_optimal True` and no `PALLET_NOT_PROVEN`.
  - `test_determinism_pool_vs_serial`: the same request with `executor=None` and `ProcessPoolExecutor(2, mp_context=spawn)` gives JSON equal after zeroing `timings_ms`.
  - `test_pool_degraded_fallback`: a fake executor whose `submit` raises `BrokenProcessPool` after 2 jobs gives the same result as serial and `meta.pool_degraded is True`.
- [ ] **Step 2: Run and see them fail.**
- [ ] **Step 3: Implement §5.1 steps 1–10 exactly:**
  - the bound is the **area** bound (`⌊Lc·Wc/(p·q)⌋`), never `raster.upper_bound`;
  - the solve set is static: bound ↓, key ↑, lazy limits applied while walking;
  - with an executor and more than 8 jobs, use `executor.map(solve_job, …)`. Serial uses the same `solve_job` so the bytes are identical;
  - exact rounds are serial;
  - `meta.timings_ms` keys are `enumerate`, `bound`, `solve`, `exact`, `total`.
- [ ] **Step 4: Run them and see them pass**, plus the slice 1 suite (`env -u PYTHONPATH uv run pytest -q`) and lint.
- [ ] **Step 5: Commit** `feat(solver): design_cases pipeline`.

### Task P7: Bench and limit measurement (backend-engineer)

**Files:** Create `solver/tests/bench/test_bench_casedesign.py`. The report contains a measurements table; the controller amends spec §4.4 and criterion 6.

- [ ] **Step 1:** Add bench cases (`@pytest.mark.bench`, min of 3 warm runs), all on GMA and serial. The pool timing goes in the report via a scratch script with a `ProcessPoolExecutor(4)`.
  - **typical:** product 100×50×200, count `[12]`, all six orientations ≤ 1.0 s;
  - **range:** counts 6–24, all orientations ≤ 2.0 s;
  - **worst legal:** the slowest request you can construct within the §4.4 caps: search counts and products chosen to maximise distinct candidates × pallet-solve time, e.g. the 60 most composite counts that keep raw ≤ 20,000, a small product, all uprights. Must be ≤ 5.0 s **with the pool**; record the serial time too.
- [ ] **Step 2:** If any target misses, stop and report the numbers and the dominant cost (profile with cProfile). Don't loosen targets and don't tune constants yourself; the controller rules.
- [ ] **Step 3: Commit** `test(solver): case-design benchmarks`.

### Task P8: Contract v2 both sides, plus share-size measurement (backend-engineer)

**Files:** Modify `scripts/gen_contract.py` (add v2; the v1 output must stay byte-identical). Create `docs/contract/case-design-request.v2.example.json`, `case-design-result.v2.example.json`, `catalog.v2.json` (`{"boards":…,"presets":…}`), `api/tests/test_contract_v2.py` and `web/src/lib/caseContract.test.ts`.

- [ ] **Step 1:** The generator writes the Wire Format v2 request exactly as above, plus its `design_cases` result with `timings_ms` zeroed, plus the catalog. It's idempotent (run twice; `git diff --exit-code`).
- [ ] **Step 2:** `test_contract_v2.py` asserts that `POST /api/case-design` with the example request equals the example result, excluding timings. `caseContract.test.ts` parses both v2 files with `caseSchema.ts`'s zod (from W1) and checks that `catalog.v2.json` equals `caseDefaults.ts`'s `BOARDS` and `CASE_PRESETS` deep-equal.
- [ ] **Step 3: Share-size measurement** (scratch script, in the report): build a My cases request with 20 library cases, then encode the share payload with `node -e` using `web/node_modules/lz-string`'s `compressToEncodedURIComponent`, exactly as `share.ts` does. Report the fragment length against 8,000.
- [ ] **Step 4:** Verify v1 contract files are unchanged (`git diff --exit-code docs/contract/*.v1.*`), then **commit** `feat(contract): case-design v2 examples and catalog`.

### Task P9: API case-design endpoints and pool (backend-engineer)

**Files:** Create `api/src/palletopt_api/routes_casedesign.py`, `api/tests/test_casedesign_api.py`. Modify `main.py`.

**Interfaces:**
- `POST /api/case-design` takes `CaseDesignInputs` and returns `CaseDesignResult`.
  - 422 for validation, with field locs, including `["sizing"]` for the candidate cap.
  - 500 `{"error":"case_design_failed"}` on unexpected errors, logged.
- `GET /api/boards` returns `{"boards":[…]}`; `GET /api/case-presets` returns `{"presets":[…]}`, both from `casedesign.catalog`.
- `main.create_app` gains a `lifespan`. When `PALLETOPT_CASEDESIGN_WORKERS` (read once in `create_app`) isn't `"0"`:
  - it creates `ProcessPoolExecutor(min(4, os.cpu_count() or 1), mp_context=multiprocessing.get_context("spawn"))`;
  - it warms it with one `solve_job` on the v1 contract request;
  - it stores it on `app.state.case_executor`;
  - it shuts it down with `wait=True`;
  - after a `meta.pool_degraded` result, it replaces the pool on the next request.
- `api/tests/conftest.py` sets `PALLETOPT_CASEDESIGN_WORKERS=0` for all tests except `test_pool_enabled_smoke`.

- [ ] **Step 1: Write failing tests:** contract round trip (the P8 fixture, or the plan's request if P8 isn't merged yet); a 422 loc for `counts: [0]` and for the cap; boards and presets shape; a pool-enabled smoke test where the app runs with workers 2 under `TestClient` as a context manager (lifespan runs) and gives the same result as the pool off.
- [ ] **Steps 2–4:** Fail, implement, then pass the full api suite and lint. Check that the slice 1 `/api/solve` tests are unchanged.
- [ ] **Step 5: Commit** `feat(api): case-design endpoint, catalog, worker pool lifespan`.

### Task P10: Case library, DB table, projects union (backend-engineer)

**Files:** Create `api/src/palletopt_api/routes_cases.py`, `api/tests/test_cases.py`, `api/tests/test_projects_v2.py`. Modify `db.py`, `models.py`, `routes_projects.py` and `main.py` (include the router only).

**Interfaces:**
- `CustomCaseIn {name (1..80), basis, dims_mm, style, board, allowances|null, blank, dividers, rounding_mm}`; `CustomCase = CustomCaseIn + {id, version, created_at, updated_at}`.
- Routes: `GET /api/cases` (list, name ascending then id), `POST /api/cases` (201), `PUT /api/cases/{id}` (body includes `version`; 409 `{"error":"version_conflict","current_version":n}` on mismatch, as projects do), `DELETE /api/cases/{id}` (204; 404 if missing).
- `db.py` gains `CREATE TABLE IF NOT EXISTS custom_cases (...)` (§7) plus `list_cases`, `create_case`, `get_case`, `update_case`, `delete_case`, mirroring the project functions, with an atomic versioned UPDATE.
- The project inputs union: `ProjectIn.inputs`, `ProjectUpdate.inputs` and `Project.inputs` become `Annotated[Inputs | CaseDesignInputs, Field(discriminator="mode")]`. `_row_to_project` peeks `(schema_version, mode)` and validates with the matching model; an unknown pair gives 500 `unsupported_project_schema`.

- [ ] **Step 1: Write failing tests:**
  - CRUD happy paths; 409 conflict; 404s; name length 81 → 422;
  - a v2 project create, get, put and list round trip;
  - the v1 project tests still pass unchanged;
  - `test_existing_slice1_db_opens`: copy `api/data/palletopt.db` into tmp if it exists, otherwise build a v1 db with slice 1's `init_db` and insert a v1 project, then open it with `create_app(tmp)` and check that v1 projects load and `/api/cases` works;
  - a stored row with `mode: "bogus"` → 500 `unsupported_project_schema`.
- [ ] **Steps 2–5:** Fail, implement, pass and lint, then commit `feat(api): case library and v2 projects`.

### Task P11: Case-design PDF (backend-engineer)

**Files:** Create `api/src/palletopt_api/report_case.py`, `api/tests/test_report_case.py`. Modify `routes_casedesign.py` to add `POST /api/case-design/report.pdf`, and `models.py` to add `CaseDesignReportRequest {inputs, candidate_key, pallet_solution_key: str|null, unit_system}`. `report.py` may only gain exported helper names (no behaviour change); report_case imports its drawing helpers.

- [ ] **Step 1: Write failing tests** with PDF text extracted by the same method slice 1's `test_report.py` uses:
  - page 1 contains the product dims, "4 × 3 × 1", inside/outside/blank dims, "RSC", "C flute", the board per unit, and "Box compression strength: not assessed (planned for a later phase)";
  - wrap style adds the derived note;
  - page 2 contains the slice 1 pallet page for `pallet_solution_key`, or the best solution when null;
  - an unknown `candidate_key` → 404 `{"error":"candidate_not_found"}`;
  - imperial labels in in/lb.
- [ ] **Steps 2–4:** Fail, then implement: re-run `design_cases`, pick the candidate, run `/api/solve` logic via `solve()` on `pallet_case`, and render. Then pass and lint.
- [ ] **Step 5: Controller visual check:** render both unit systems to scratch PNGs (`pdftoppm` if available, else report the PDF paths). Then **commit** `feat(api): case-design PDF report`.

### Task W1: Web lib: schemas, catalog, units, count parser (frontend-engineer)

**Files:** Create `web/src/lib/{caseSchema,caseDefaults,countParser}.ts` plus tests. Modify `web/src/lib/units.ts` plus its tests.

**Interfaces:**
- `caseSchema.ts`: `caseDesignInputsSchema`, `caseDesignResultSchema`, `boardSchema`, `casePresetSchema`, `customCaseSchema` (zod, strict, mirroring §4.4 bounds and the Wire Format v2), and the inferred types `CaseDesignInputs`, `CaseDesignResult`, `Candidate`, `Board`, `CasePreset`, `CustomCase`.
- `caseDefaults.ts`:
  - `BOARDS`, `CASE_PRESETS` (same values as P1's catalog);
  - `defaultAllowances(style)`;
  - `newCaseDesignInputs(unit: UnitSystem): CaseDesignInputs`. Metric: product 100×50×200 mm 0.5 kg, count [12], RSC C, rounding 1 mm, pallet `eur-1` and the slice 1 §4.5 metric constraints. Imperial: the same product, rounding 1.5875 mm, GMA and the slice 1 imperial constraints.
- `countParser.ts`: `parseCounts(text: string): {ok: true, counts: number[]} | {ok: false, message: string}`.
- `units.ts` adds `mmToIn3dp`, `inToMm`, `gsmToLbPerMsf` (÷ 4.882428), `lbPerMsfToGsm`, `m2ToFt2` (× 10.7639104), `gToOz` (÷ 28.349523125).

- [ ] **Step 1: Write failing tests:**
  - `parseCounts("12")` → [12]; `"6-24"` → 19 values 6..24; `"6, 12, 24"`; `"12, 12"` → [12]; `"6-8, 12"` → [6,7,8,12];
  - errors: `"24-6"` ("Range must go low to high"), `"0"`, `"501"`, `"abc"`, and 61 values ("At most 60 counts");
  - the units conversions on 4.0 mm ↔ 0.157 in, 481.6 gsm ↔ 98.6 lb/MSF (1 dp display), 0.408605 m² → 4.398 ft², 196.784 g → 6.94 oz;
  - `caliper and basis weight survive 10 unit toggles` (Review Focus 4): the stored value stays exact. Display conversions never write back unless the user edits;
  - schema: the Wire Format v2 request JSON from this plan parses; `counts:[0]` fails; `newCaseDesignInputs` parses for both unit systems.
- [ ] **Steps 2–5:** Fail, implement, pass, then lint/tsc and commit `feat(web): case-design schemas, catalog, units, count parser`.

### Task W2: Share union, store mode, API client, `useCaseDesign` (frontend-engineer)

**Files:** Modify `web/src/lib/share.ts` (+ test) and `web/src/state/store.ts` (+ test). Create `web/src/state/caseStore.ts`, `web/src/lib/caseApi.ts`, `web/src/lib/useCaseDesign.ts` (+ tests).

**Interfaces:**
- `share.ts`:
  - `SharePayload = SharePayloadV1 | SharePayloadV2` (zod discriminated union on `schema_version`); v1 is unchanged;
  - `encodeShare` and `decodeShare` handle both;
  - `shareTooLong(hash: string): boolean` (> 8000 chars).
- `store.ts` adds `mode: 'pallet' | 'case'` and `setMode(mode)`, default `'pallet'`.
- `caseStore.ts` (zustand): `inputs: CaseDesignInputs`, `selectedKey: string|null`, `view: 'case'|'pallet'`, `palletSolutionKey: string|null`, `compareKeys: string[]` (≤ 3), and actions `setInputs`, `patchInputs`, `select`, `setView`, `toggleCompare`, `loadFromShare(p: SharePayloadV2)`, `reset(unit)`. Selection and compare are cleared when inputs change.
- `caseApi.ts`: `designCases(inputs, signal)`, `getBoards()`, `getCasePresets()`, `listCases()`, `createCase()`, `updateCase()`, `deleteCase()`, `caseReportPdf(req)`. Errors use the slice 1 `ApiError` shape and 422 detail parsing.
- `useCaseDesign()`: TanStack Query with slice 1's debounce and `isCurrent = settled && data && !placeholder && stableKey(debounced) === stableKey(inputs)`. It returns `{data, error, isFetching, isCurrent}`.

- [ ] **Step 1: Write failing tests:**
  - a v1 share round trip still passes (existing tests untouched); a v2 round trip; a malformed v2 → `'malformed'`; `shareTooLong` at 8,001;
  - store: the mode default is pallet;
  - caseStore: select is cleared on `patchInputs`; compare is capped at 3;
  - `useCaseDesign isCurrent false during debounce and in-flight` (Review Focus 5), with a fake timer and a pending fetch.
- [ ] **Steps 2–5:** Fail, implement, pass, then lint/tsc and commit `feat(web): case-design state, API client, share v2`.

### Task W3: Standard case-size picker in the pallet tool (frontend-engineer)

**Files:** Create `web/src/components/CasePresetPicker.tsx` (+ test). Modify `web/src/components/InputPanel.tsx`, adding the picker above the case dims (≤ 15 lines changed).

**Interfaces:**
- `<CasePresetPicker target="outside" onApply={(dims: {length_mm, width_mm, height_mm|null}, note: string|null) => void} currentDims={…} unitSystem />`.
- Groups: "ISO modular", "Common US stock sizes" and "My cases" (from `listCases()`, labelled with its basis).
- When applying with `target="outside"`, an inside preset converts with RSC C defaults (+8, +8, +16 mm), **not rounded**. The note reads "Outside estimated from the nominal inside size (RSC, C flute); edit to match your box".
- A plan-only preset keeps the height, with the note "ISO sizes set length and width only; height kept".
- After any manual field edit, the picker shows "Custom".

- [ ] **Step 1: Write failing tests:**
  - picking "16×12×12 in" fills outside exactly 414.4 × 312.8 × 320.8 mm (406.4 + 8, 304.8 + 8, 304.8 + 16), which displays as 16.31 × 12.31 × 12.63 in in imperial;
  - picking ISO 600×400 keeps the height and shows the note;
  - editing a field shows "Custom";
  - My cases entries appear when `listCases` returns them (MSW or a fetch mock as slice 1 tests do);
  - keyboard access: a native `<select>` with an accessible label, like `PalletPicker`.
- [ ] **Steps 2–5:** Fail, implement, pass, lint/tsc, plus all slice 1 web tests. Commit `feat(web): standard case-size picker in pallet tool`.

### Task W4: Mode switch and Case design input panel (frontend-engineer)

**Files:** Create `web/src/components/ModeSwitch.tsx` and `web/src/components/case/CaseInputPanel.tsx` (+ tests). Modify `web/src/App.tsx` to route by mode: Pallet renders the slice 1 tree unchanged, Case renders the new layout shell with placeholders for W5–W7 slots.

**Interfaces:**
- `ModeSwitch` is a segmented control with the same component pattern as the unit toggle, labelled "Pallet" and "Case design".
- `CaseInputPanel` holds these sections:
  - **Product:** name, L/W/H, weight, upright checkboxes;
  - **Case:** a style select with "RSC (regular slotted)", "FOL (full overlap)" and "Wrap-around"; a board select from `getBoards()` falling back to `BOARDS`, with editable caliper and "Grammage (basis weight)"; dividers; case uprights;
  - **Advanced** (collapsed): allowances, joint and flap gap;
  - **Sizing tabs:** Search (count text field using `parseCounts`, with the inline error), Fixed (`CasePresetPicker target="inside"|"outside"` plus dims plus a basis toggle) and My cases (a checklist of saved cases and standard sizes);
  - **Limits** (collapsed);
  - **Pallet and constraints:** reuses slice 1's `PalletPicker` and the constraint fields.

  All numeric fields use slice 1's `useNumberField`. It writes to `caseStore`.

- [ ] **Step 1: Write failing tests:**
  - switching mode renders the case panel, and switching back renders the slice 1 panel with its state intact;
  - the count field error renders inline;
  - Advanced and Limits are collapsed by default;
  - an imperial caliper field shows 0.157 in;
  - selecting the BC board fills 7.0 mm / 770 gsm;
  - a 422 `sizing` error message from the API renders on the count field (spec §8 empty states).
- [ ] **Steps 2–5:** Fail, implement, pass, then lint/tsc and commit `feat(web): mode switch and case design inputs`.

### Task W5: Candidate table, badges, notes, empty states, compare (frontend-engineer)

**Files:** Create `web/src/components/case/{CandidateTable,CaseNotices,CandidateCompare}.tsx` (+ tests).

**Interfaces:**
- `CandidateTable({result, isCurrent})`:
  - columns per §8; default order is server rank; header click re-sorts as view-only;
  - roving tabindex and compare checkboxes as in slice 1 `SolutionTable`;
  - badges for best trade-off (★), Proven / Not proven (with the §8 tooltip text) and Heavy;
  - the "Sorted by units per pallet; the best trade-offs are marked" note when rank 1 isn't ★;
  - a "Save this case" row action (calls `createCase`);
  - selection is disabled when `!isCurrent`.
- `CaseNotices({result, error, mode})` renders the four §8 empty states with their buttons (switch to Search, open Limits).
- `CandidateCompare` shows up to 3 selected candidates side by side.

- [ ] **Step 1: Write failing tests** using the P8 result example, or the plan's example until P8 lands:
  - row text: "4 × 3 × 1", "1,224" units/pallet, outside 408 × 158 × 216 mm;
  - ★ on Pareto rows; the note appears only when rank 1 lacks ★;
  - the tooltip text;
  - each empty state's text and button;
  - keyboard: arrows move, and Space toggles compare without selecting (slice 1 regression);
  - `isCurrent=false` blocks selection.
- [ ] **Steps 2–5:** Fail, implement, pass, then lint/tsc and commit `feat(web): candidate table, badges, empty states, compare`.

### Task W6: Case 3D view (frontend-engineer)

**Files:** Create `web/src/three/caseScene.ts` (+ test) and `web/src/components/case/CaseViewer3D.tsx` (+ test).

**Interfaces:**
- `buildCaseScene(c: Candidate, product: Product, caseSpec: CaseSpec) -> {products: Placement3[], walls: Box3[], dividers: Box3[], bounds}`:
  - mm units; products at `nx × ny × nz` grid positions inside the inside box;
  - walls are 6 slabs of caliper thickness forming the outside box;
  - dividers appear when enabled.
- `CaseViewer3D` toggles between "In case" (instanced products, translucent walls, slice 1's edges module for outlines) and "On pallet" (runs slice 1 `solve` via the existing API client on `candidate.pallet_case`, then renders slice 1 `Viewer3D` with that result and the selected `palletSolutionKey`). It writes `view` and `palletSolutionKey` to `caseStore`.

- [ ] **Step 1: Write failing tests:**
  - scene: 12 product boxes for the criterion-1 candidate, the first at the inside origin and the last at (300, 100, 0) mm in inside coordinates; 6 walls of thickness 4; outside bounds 408 × 158 × 216; with dividers 4 × 3, 2 + 3 = 5 divider slabs;
  - the viewer renders a canvas in both views (mock r3f as slice 1 `Viewer3D.test.tsx` does); "On pallet" calls the solve API once per candidate key.
- [ ] **Steps 2–4:** Fail, implement and pass, then lint/tsc.
- [ ] **Step 5: Real-GPU screenshot** of both views at 1440 px with `~/.hermes/cache/scratch/shot.mjs` adapted (repo Playwright Chromium, `--use-angle=metal`). Paths go in the report. **Commit** `feat(web): case 3D view`.

### Task W7: My cases dialog, case actions, projects (frontend-engineer)

**Files:** Create `web/src/components/case/{MyCasesDialog,CaseActions}.tsx` (+ tests). Modify `web/src/components/TopBar.tsx` (render `<CaseActions/>` when mode is case; ≤ 20 lines) and `web/src/components/ProjectsDialog.tsx` (open v2 projects into case mode; save case-mode projects as v2).

**Interfaces:**
- `MyCasesDialog`: list, add, edit and delete with optimistic version (409 → reload with the message "This case changed elsewhere; reloaded"). It has a focus trap and restores focus, as slice 1's ProjectsDialog does.
- `CaseActions`:
  - **Share:** v2 payload; if `shareTooLong`, an inline "Link too long; save the project instead" with a Save button;
  - **PDF:** `caseReportPdf`;
  - **Save/Open:** via the existing projects flow.

  Disabled when `!isCurrent` or there's no selection.
- App load: a v2 share hash sets `mode='case'`, calls `caseStore.loadFromShare`, and restores the view per the §8 share rules.

- [ ] **Step 1: Write failing tests:**
  - CRUD flows with a mocked API, including 409;
  - share encodes v2 and shows the too-long message at 8,001 chars;
  - opening a v2 project switches mode;
  - opening a v1 project in case mode switches to pallet mode;
  - a share load with `view: 'pallet'` and a `pallet_solution_key` selects that pallet solution after both fetches;
  - focus returns to the opener on dialog close.
- [ ] **Steps 2–5:** Fail, implement, pass, then lint/tsc and commit `feat(web): my cases, case actions, v2 projects and share`.

### Task E1: End-to-end and README (test-writer)

**Files:** Create `e2e/tests/phase2.spec.ts`. Modify `README.md` (a Case Designer section of at most 20 lines).

- [ ] **Step 1:** Write the §1 criterion 8 flow:
  - switch to Case design; enter product 100×50×200 mm, 0.5 kg; count 12;
  - wait for the table; assert row "4 × 3 × 1" with 1,224 units/pallet;
  - select it and assert the canvas appears; switch to On pallet and assert the slice 1 table shows 102 cases;
  - share: copy, open the link in a new page, and assert the same selection;
  - download the PDF (non-empty, `%PDF`);
  - My cases: save the candidate, switch to the My cases tab, tick it plus "16×12×12 in", and assert 2+ rows;
  - pallet mode: pick "16×12×12 in" and assert the outside field shows 16.31 in (414.4 mm in imperial display) and a result appears.
- [ ] **Step 2:** `make e2e` passes 3 times in a row. **Commit** `test(e2e): case designer flow; docs`.

### Task V1: Visual design pass (frontend-engineer, impeccable reference files)

**Files:** CSS and className changes only, in `web/src/App.css` and the new case components. Behaviour changes are not allowed (return BLOCKED if one seems needed).

- [ ] **Step 1:** Real-GPU screenshots at 1440 and 1024 px of:
  - case mode starter;
  - search results with badges;
  - each empty state;
  - In case 3D;
  - On pallet;
  - the My cases dialog;
  - the pallet tool with the preset picker.

  Apply the Task 25 tokens and type scale; the visuals must be consistent with the slice 1 UI.
- [ ] **Step 2:** DOM-measure that no element overflows its frame at 1024 px (the slice 1 D1 lesson), and check AA contrast for any new text tokens.
- [ ] **Step 3:** All web tests, lint and tsc pass, plus e2e. **Commit** `style(web): case designer visual pass`. The screenshot paths go in the report for the controller's visual check.

### Task F: Final verification (controller only)

- [ ] Run `make setup && make lint && make test && make bench && make e2e` from clean: EXIT 0.
- [ ] Check slice 1 is untouched: `git diff feat/slice-1 -- docs/contract/*.v1.* solver/src/palletopt_solver/{pipeline,raster,guillotine,fiveblock,exact,stacking,limits,models}.py` must be empty.
- [ ] Controller visual check of the V1 screenshots and the PDF.
- [ ] Whole-branch reviews in parallel (solver, API, web), with base `feat/slice-1` HEAD. Fix rounds follow the slice 1 rules.
- [ ] Report to Tyler and ask the merge question.

---

## Not in this plan

Everything in spec §2 "Not in Phase 2", especially mixed case sizes on one pallet (Phase 3; research running, own spec and plan next), cylinders, CO₂ and box compression.
