# Pallet Optimizer — Slice 1 Implementation Plan

> **Status: done.** Merged to `main` on 2026-10-22 (`043b56f`). The unchecked boxes below are the original task list, kept as a record.

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build slice 1 of the pallet optimizer: a deterministic single-SKU case-to-pallet solver, a FastAPI service with projects and PDF reports, and a React/Three.js web app with ranked solutions, 3D view, compare, and share links.

**Architecture:** Three packages in one repo, each with one job. `solver/` (`palletopt_solver`) is a pure, integer-geometry library: raster points → five layer-pattern families (column, two-block, pinwheel, guillotine DP, optimized five-block + CP-SAT proof) → stacking → ranked `SolveResult`. `api/` (`palletopt_api`) wraps it with FastAPI and SQLite and renders PDFs. `web/` is a Vite React app talking to `/api` through the dev proxy.

**Tech Stack:** Python 3.13 (uv workspace), NumPy 2.5, OR-Tools 9.15.6755 (pinned), pydantic 2, FastAPI, uvicorn, ReportLab, pytest, Hypothesis, ruff · React 19, TypeScript ~6.0.3, Vite 8, oxlint, @react-three/fiber 9, @react-three/drei 10, three 0.186, TanStack Query 5, zustand 5, zod 4, lz-string, Vitest 5, Testing Library, Playwright.

**Spec:** `docs/superpowers/specs/2026-10-21-pallet-optimizer-design.md` (Approved v2). Read it before any task. Every § reference below points there.

**Opusplan split:** the Opus main session wrote this plan. It owns rulings, per-task review gates, Task 16 (contract) dispatch decisions and Task 24 (final verification + whole-branch review), and it runs Task 24 itself. Tasks 0–23 are sized for Sonnet subagents, each briefed with the Hermes profile charter named on the task (`~/.hermes/profiles/<role>/SOUL.md`). No task touches a remote host, DNS, deploys, live services or secrets.

---

## Global Constraints

- Work only in the worktree the controller names. Stage explicit paths; never `git add -A`, `git add .`, `git commit -a`, `stash`, `reset` or `checkout` of files.
- **Every Python command runs with `PYTHONPATH` unset:** prefix with `env -u PYTHONPATH` (e.g. `env -u PYTHONPATH uv run pytest`). The host exports a Python 3.14 `PYTHONPATH` that breaks the venv. The Makefile does `unexport PYTHONPATH`.
- Python 3.13 exactly (`.python-version` = `3.13`). Dependencies are added **only in Task 0 / Task 1**. Any later dependency change → return BLOCKED.
- `ortools==9.15.6755` exact pin. Changing it requires bumping `SOLVER_VERSION`.
- `SOLVER_VERSION = "0.1.0"`.
- Solver: pure library. No I/O, no imports from `palletopt_api`/web, no global mutable state, no randomness, and no wall-clock-dependent results (`time.perf_counter` only feeds `meta.timings_ms`).
- Solver geometry is integer: lengths `q(mm) = int(round(mm * 1000))` µm, weights `qw(kg) = int(round(kg * 1_000_000))` mg, quantized once at entry. **Never allocate an array indexed by a raw length.**
- Web: keep the template's pinned TypeScript (~6.0.3), Vite 8 and oxlint. No ESLint, no upgrades.
- Clean-room (§3): no text, layouts, icons or constants copied from TOPS Pro; the word "TOPS" never appears in product UI, code identifiers or user-facing strings. `docs/research/` is internal reference only.
- Ports: API `127.0.0.1:8765`, web dev `5173` (strictPort). If a port is busy during a check, use 8766/5174 for that check only.
- Commit messages: conventional (`feat(solver): …`, `test(api): …`). Commit with `--no-verify` is not needed (no hooks). Commit only your task's files: `git commit -m "<msg>" -- <paths>`.
- Scratch files go in `/Users/tylerkrebs/.hermes/cache/scratch/`, never in the repo.
- Subagents never dispatch subagents.

## Wire Format (cross-lane contract; field names are exact)

`Inputs` (= `SolveRequest`; also stored in projects and share links):
```json
{"schema_version": 1, "mode": "single_sku_case",
 "case": {"id": null, "length_mm": 406.4, "width_mm": 304.8, "height_mm": 254.0, "weight_kg": 9.97903214, "allowed_upright": ["H"]},
 "pallet": {"name": "GMA 48×40 in", "length_mm": 1219.2, "width_mm": 1016.0, "height_mm": 152.4, "weight_kg": 21.8},
 "constraints": {"max_load_height_mm": 1524.0, "max_gross_weight_kg": 997.9032,
   "max_overhang_mm": {"length": 0.0, "width": 0.0}, "max_underhang_mm": {"length": null, "width": null}, "max_layers": null}}
```
`SolveResult`:
```json
{"schema_version": 1, "solver_version": "0.1.0",
 "solutions": [{
   "solution_key": "H|two_block|column", "upright": "H", "family": "two_block", "stack_mode": "column",
   "interlock_transform": null, "cases_per_layer": 10, "layers": 5, "cases_per_pallet": 50,
   "load_length_mm": 1219.2, "load_width_mm": 1016.0, "load_height_mm": 1422.4, "gross_weight_kg": 520.7516,
   "overhang_mm": {"length": 0.0, "width": 0.0}, "underhang_mm": {"length": 0.0, "width": 0.0},
   "area_efficiency": 1.0, "cube_efficiency": 0.92593, "bridging_ratio": 0.0,
   "limiting_factor": "height", "layer_upper_bound": 10, "proven_optimal": true,
   "layer_a": [{"x_mm": 0.0, "y_mm": 0.0, "dx_mm": 304.8, "dy_mm": 406.4}],
   "layer_b": null, "layer_sequence": ["A", "A", "A", "A", "A"]}],
 "meta": {"search_complete": true, "hidden_by_underhang": 0, "infeasible": [], "timings_ms": {"total": 12.3}}}
```
(The numbers above are illustrative of types and shape only; Task 16 generates the real committed example.)
Rules: `layer_b` is `null` for `stack_mode == "column"`; `layer_sequence` has length `layers`. `bridging_ratio` is `0.0` for column. Floats: lengths = µm/1000, weights = mg/1e6, efficiencies and bridging rounded to 6 dp. `overhang_mm.*` may be negative (load inside pallet edge); `underhang_mm.*` ≥ 0. Enum values: upright `H|W|L`; family `column|two_block|pinwheel|guillotine|optimized`; stack_mode `column|interlock`; transform `rotate_180|mirror_length|mirror_width`; limiting `height|weight|max_layers`; infeasible reason `NO_FIT|CASE_TOO_TALL|LAYER_TOO_HEAVY|ALL_HIDDEN_BY_UNDERHANG`.

## Review Focus

1. **Imperial fractions round-trip:** typing `16 1/4` in imperial stores 412.75 mm and redisplays `16.25` on blur (never `16.2499…`); `22` lb redisplays `22`. → Task 17 test `parse/format round-trip`.
2. **Overhang allowed:** a case footprint that only fits with overhang yields placements with negative `x_mm`/`y_mm`, reported `overhang_mm` ≤ the limit, and renders in 3D/PDF without clipping. → Task 10 test `test_overhang_extends_container`, Task 21 test `toInstances handles negative coords`, Task 15 test `test_report_with_overhang`.
3. **Cube / square footprint:** a cube case with all three uprights allowed runs once (no duplicate solutions), and pinwheel on a container with too few raster points returns nothing instead of crashing. → Task 6 `test_square_footprint_too_few_points`, Task 10 `test_cube_uprights_deduped`.
4. **Nothing fits:** too-tall or too-heavy cases return HTTP 200 with zero solutions and reasons, and the UI shows plain-language reasons, not an empty table. → Task 10 `test_infeasible_reasons`, Task 14 `test_solve_zero_solutions_is_200`, Task 20 `shows infeasible reasons`.
5. **Stale or broken share links:** a malformed `#s=` hash, a link whose selected key no longer exists, or a different `solver_version` falls back with a visible notice and never a blank screen. → Task 18 codec tests, Task 22 `share link fallbacks`.

---

## File Map

```
pallet-optimizer/
  .python-version  pyproject.toml  uv.lock  Makefile  README.md  .gitignore
  scripts/gen_contract.py                                   (Task 16)
  docs/contract/solve-request.v1.example.json               (Task 16)
  docs/contract/solve-result.v1.example.json                (Task 16)
  solver/pyproject.toml
  solver/src/palletopt_solver/
    __init__.py      exports solve, SOLVER_VERSION, BUDGET_CELLS, models       (T2, T10)
    version.py       SOLVER_VERSION                                            (T2)
    models.py        pydantic wire models                                      (T2)
    units.py         q, qw, mm, kg                                             (T2)
    geometry.py      Rect, Layout, normalize, overlap helpers                  (T3)
    raster.py        raster_points, floor_index, upper_bound, homogeneous_*    (T3)
    basic.py         column_layout, two_block_layout                           (T4)
    guillotine.py    GuillotineTable                                           (T5)
    fiveblock.py     five_block, FiveBlockResult                               (T6)
    exact.py         exact_layer, ExactResult                                  (T7)
    stacking.py      center_on_pallet, protrusions, layer_count, transforms, bridging, choose_interlock (T8)
    pipeline.py      solve()                                                   (T10)
  solver/tests/ test_units.py test_models.py test_raster.py test_geometry.py test_basic.py
                test_guillotine.py test_fiveblock.py test_exact.py test_stacking.py test_pipeline.py
                test_acceptance.py test_oracle.py test_properties.py bench/test_bench.py
                oracle/build_fixture.py  fixtures/oracle_instances.json  conftest.py
  api/pyproject.toml
  api/src/palletopt_api/ __init__.py main.py db.py models.py presets.py routes_pallets.py
                         routes_projects.py routes_solve.py report.py
  api/tests/ conftest.py test_health.py test_pallets.py test_projects.py test_solve.py test_report.py test_contract.py
  web/ (Vite react-ts template) + src/lib/{units.ts,schema.ts,defaults.ts,share.ts,api.ts,useSolve.ts,stableKey.ts}
       src/state/store.ts  src/components/{InputPanel,PalletPicker,SolutionTable,CompareStrip,Notices,Viewer3D,TopBar,ProjectsDialog}.tsx
       src/three/instances.ts  src/test/{setup.ts,factories.ts,contract.ts}
  e2e/ package.json playwright.config.ts tests/slice1.spec.ts
```

## Execution Waves (for the controller)

| Wave | Tasks (parallel within a wave; file sets disjoint) |
|---|---|
| 1 | T0 (Python scaffold), T1 (web scaffold) |
| 2 | T2 (models), T17 (web lib) |
| 3 | T3, T9 (oracle builder), T13 (API pallets/projects), T18 (web share/api/store) |
| 4 | T4 → T5 → T6 → T7 → T8 (solver chain, sequential); T19 (input panel) alongside |
| 5 | T10 (pipeline); T20 (table) alongside |
| 6 | T11 (correctness suite), T14 (API solve); T21 (3D) alongside |
| 7 | T12 (bench; may touch solver files, so it runs after T11 is committed), T15 (PDF), T16 (contract), T22 (top bar) |
| 8 | T23 (e2e + Makefile dev + README) |
| 9 | T24 (main session: manual FPS check, full gate, whole-branch review) |

Implementers working in parallel in one worktree: different top-level dirs only (`solver/`, `api/`, `web/`, `e2e/`). If `.git/index.lock` exists, wait 5 s and retry. A failing test in another lane's files is not yours to fix; report it.

---

### Task 0: Python workspace scaffold

**Role:** backend-engineer
**Files:**
- Create: `.python-version`, `pyproject.toml`, `solver/pyproject.toml`, `solver/src/palletopt_solver/__init__.py`, `solver/tests/test_smoke.py`, `api/pyproject.toml`, `api/src/palletopt_api/__init__.py`, `api/tests/test_smoke.py`, `Makefile`
- Modify: `.gitignore` (append `.venv/` already present; add `solver/tests/.hypothesis/`, `.hypothesis/`)

**Interfaces:**
- Produces: `env -u PYTHONPATH uv run pytest` runs both test trees; `make test-py`, `make lint-py`.

- [ ] **Step 1: Write the config files exactly**

`.python-version`: `3.13`

`pyproject.toml` (virtual workspace root, no `[project]`):
```toml
[tool.uv.workspace]
members = ["solver", "api"]

[dependency-groups]
dev = ["pytest>=9.1", "hypothesis>=6.170", "ruff>=0.14", "httpx>=0.28"]

[tool.pytest.ini_options]
testpaths = ["solver/tests", "api/tests"]
markers = ["bench: performance benchmarks (run with -m bench)"]
addopts = "-m 'not bench' --import-mode=importlib"

[tool.ruff]
line-length = 110
target-version = "py313"

[tool.ruff.lint]
select = ["E", "F", "I", "B", "UP"]
```
`solver/pyproject.toml`:
```toml
[project]
name = "palletopt-solver"
version = "0.1.0"
requires-python = ">=3.13,<3.14"
dependencies = ["numpy>=2.3", "ortools==9.15.6755", "pydantic>=2.12"]

[build-system]
requires = ["uv_build>=0.11,<0.12"]
build-backend = "uv_build"
```
`api/pyproject.toml`:
```toml
[project]
name = "palletopt-api"
version = "0.1.0"
requires-python = ">=3.13,<3.14"
dependencies = ["palletopt-solver", "fastapi>=0.120", "uvicorn>=0.38", "reportlab>=4.4"]

[tool.uv.sources]
palletopt-solver = { workspace = true }

[build-system]
requires = ["uv_build>=0.11,<0.12"]
build-backend = "uv_build"
```

- [ ] **Step 2: Smoke tests**

`solver/tests/test_smoke.py`: `def test_imports(): import numpy, pydantic; from ortools.sat.python import cp_model; import palletopt_solver`
`api/tests/test_smoke.py`: `def test_imports(): import fastapi, reportlab, palletopt_api, palletopt_solver`

- [ ] **Step 3: Makefile** (this task owns it; T1 must not edit it) with `unexport PYTHONPATH` at the top and targets: `setup-py` (`uv sync --all-packages`), `test-py` (`uv run pytest`), `lint-py` (`uv run ruff check . && uv run ruff format --check .`), `bench` (`uv run pytest -m bench solver/tests/bench -s`), `setup-web` (`cd web && npm ci`), `test-web` (`cd web && npm test`), `lint-web` (`cd web && npm run lint && npx tsc -b`), and aggregates `setup: setup-py setup-web`, `test: test-py test-web`, `lint: lint-py lint-web`. (Web targets work once T1 lands; e2e/dev targets are added in T23.)

- [ ] **Step 4: Run**

Run: `env -u PYTHONPATH uv sync --all-packages && env -u PYTHONPATH uv run pytest -q && make lint-py`
Expected: `2 passed`; ruff clean. `uv run python -c "import ortools; print(ortools.__version__)"` prints `9.15.6755`.

- [ ] **Step 5: Commit** `.python-version pyproject.toml uv.lock solver/ api/ Makefile .gitignore` — `chore: python uv workspace scaffold`

---

### Task 1: Web scaffold

**Role:** frontend-engineer
**Files:**
- Create: `web/**` via template; `web/src/test/setup.ts`; `web/src/smoke.test.tsx`
- Modify: `web/vite.config.ts`, `web/tsconfig.app.json`, `web/package.json`, `web/src/App.tsx` (replace template demo with `<h1>Pallet Optimizer</h1>`), delete template demo assets/CSS content you replace. Do **not** edit `Makefile` (T0 owns it, running in parallel).

**Interfaces:**
- Produces: `npm test` (= `vitest run`), `npm run lint` (oxlint), `npx tsc -b` typecheck; `@/`-free relative imports; test setup with jest-dom matchers.

- [ ] **Step 1:** From repo root: `npx --yes create-vite@latest web --template react-ts --no-interactive`. Do not change the generated `typescript`, `vite`, `oxlint` versions.
- [ ] **Step 2:** In `web/`: `npm install` then `npm install three @react-three/fiber@^9 @react-three/drei@^10 @tanstack/react-query@^5 zustand@^5 zod@^4 lz-string` then `npm install -D vitest@^5 jsdom @testing-library/react @testing-library/user-event @testing-library/jest-dom @types/three`. (These were verified together on 2026-10-21 with no peer conflicts.)
- [ ] **Step 3:** `web/vite.config.ts`:
```ts
/// <reference types="vitest/config" />
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
export default defineConfig({
  plugins: [react()],
  server: { port: 5173, strictPort: true, proxy: { '/api': 'http://127.0.0.1:8765' } },
  test: { environment: 'jsdom', setupFiles: ['src/test/setup.ts'] },
})
```
`web/src/test/setup.ts`: `import '@testing-library/jest-dom/vitest'`. In `tsconfig.app.json` add `"resolveJsonModule": true` under compilerOptions. Add script `"test": "vitest run"`.
- [ ] **Step 4:** `web/src/smoke.test.tsx` renders `<App />` and asserts `screen.getByRole('heading', { name: 'Pallet Optimizer' })` is in the document. Tests import `describe/it/expect` from `vitest` explicitly (no globals).
- [ ] **Step 5: Run** `cd web && npm test && npm run lint && npx tsc -b` — Expected: 1 passed, lint clean, tsc exit 0.
- [ ] **Step 6: Commit** `web/` only (`web/node_modules` is gitignored) — `chore: web scaffold (vite react-ts, vitest, r3f deps)`

---

### Task 2: Solver wire models and units

**Role:** backend-engineer
**Files:**
- Create: `solver/src/palletopt_solver/version.py`, `models.py`, `units.py`; `solver/tests/test_units.py`, `solver/tests/test_models.py`
- Modify: `solver/src/palletopt_solver/__init__.py`

**Interfaces:**
- Produces: `SOLVER_VERSION: str = "0.1.0"`; `q(mm: float) -> int`; `qw(kg: float) -> int`; `mm(um: int) -> float` (= um/1000); `kg(mg: int) -> float` (= mg/1e6); pydantic models `Case, Pallet, AxisPair, OptAxisPair, Constraints, Inputs, SolveRequest (= Inputs alias), Placement, Solution, Infeasible, Meta, SolveResult`, and `Literal` aliases `Upright, Family, StackMode, Transform, Limiting, Reason` — every field exactly as in **Wire Format**. All models `ConfigDict(extra="forbid", frozen=True)`.

- [ ] **Step 1: Write failing tests**

```python
# test_units.py
from palletopt_solver.units import q, qw, mm, kg
def test_q_inch_exact(): assert q(25.4) == 25_400 and q(1219.2) == 1_219_200 and q(0.254) == 254
def test_qw_exact_multiples(): assert qw(2.2) == 2_200_000 and qw(22.0) == 22_000_000 and 10 * qw(2.2) == qw(22.0)
def test_back(): assert mm(406_400) == 406.4 and kg(9_979_032) == 9.979032

# test_models.py  (build a valid dict `ok()` matching the Wire Format Inputs example)
def test_valid_inputs_roundtrip(): assert Inputs.model_validate(ok()).model_dump(mode="json") == ok()
def test_rejects_unknown_schema_version(): with pytest.raises(ValidationError): Inputs.model_validate(ok() | {"schema_version": 2})
def test_rejects_unknown_mode(): ... mode="mixed"
def test_rejects_extra_field(): ... ok()["case"] | {"colour": "red"}
@pytest.mark.parametrize("path,value", [("case.length_mm", 0), ("case.length_mm", 20000.001), ("case.weight_kg", 0),
   ("case.weight_kg", 10000.1), ("pallet.weight_kg", -1), ("constraints.max_overhang_mm.length", -0.1),
   ("constraints.max_underhang_mm.width", -1), ("constraints.max_layers", 0), ("case.allowed_upright", []),
   ("case.allowed_upright", ["H", "H"])])
def test_field_validation(path, value): ...expect ValidationError whose error loc matches the path
def test_height_must_exceed_pallet(): max_load_height_mm == pallet.height_mm → ValidationError
def test_gross_must_exceed_pallet_weight(): max_gross_weight_kg == pallet.weight_kg → ValidationError
def test_defaults(): constraints without overhang/underhang/max_layers → {0,0}, {None,None}, None; case without allowed_upright → ["H"]
```

- [ ] **Step 2:** Run `env -u PYTHONPATH uv run pytest solver/tests/test_units.py solver/tests/test_models.py -q` — Expected: FAIL (ImportError).
- [ ] **Step 3: Implement.** Validation bounds exactly per §4.3: all lengths `gt=0, le=20000` except overhang/underhang which are `ge=0, le=20000` (underhang nullable); case weight `gt=0, le=10000`; pallet weight `ge=0, le=10000`; `max_gross_weight_kg gt=0`; `max_layers ge=1 | None`; `allowed_upright` min length 1, no duplicates; pallet `name` 1–80 chars; `Inputs` `model_validator(mode="after")` enforces the two cross-field rules. `Solution`/`SolveResult` mirror Wire Format (no extra validation). `__init__.py` re-exports `SOLVER_VERSION` and models.
- [ ] **Step 4:** Run the same command — Expected: all pass. `make lint-py` clean.
- [ ] **Step 5: Commit** — `feat(solver): wire models, validation, unit quantization`

---

### Task 3: Geometry and raster primitives

**Role:** backend-engineer
**Files:** Create `solver/src/palletopt_solver/geometry.py`, `raster.py`; tests `test_geometry.py`, `test_raster.py`

**Interfaces:**
- Produces:
  - `Rect = tuple[int, int, int, int]` (x, y, dx, dy), integer units.
  - `@dataclass(frozen=True) class Layout: family: Family; rects: tuple[Rect, ...]` with `count -> int`, `bbox() -> tuple[int, int, int, int]` (xmin, ymin, xmax, ymax), `normalized() -> tuple[Rect, ...]` (translated so bbox min is (0,0), sorted), `translated(ox, oy) -> Layout`.
  - `rects_overlap(r: Rect, s: Rect) -> bool` (positive-area overlap); `overlap_area(r, s) -> int`; `assert_valid_layout(rects, Lc, Wc) -> None` (raises `AssertionError` on overlap or out-of-bounds; used by tests across tasks).
  - `raster_points(D: int, a: int, b: int) -> np.ndarray` (int64, sorted unique `{r·a + s·b ≤ D}`; one generator if a == b).
  - `floor_index(R: np.ndarray, v: int) -> int` (= `np.searchsorted(R, v, side="right") - 1`).
  - `upper_bound(Lc: int, Wc: int, a: int, b: int) -> int` (§5.2).
  - `homogeneous_count(x: int, y: int, a: int, b: int) -> int` (§5.2 g0).
  - `homogeneous_rects(x: int, y: int, a: int, b: int, ox: int = 0, oy: int = 0) -> list[Rect]` (grid from (ox, oy); `a` along x on ties; row-major x then y order).

- [ ] **Step 1: Failing tests** (key assertions):
```python
assert raster_points(10, 3, 5).tolist() == [0, 3, 5, 6, 8, 9, 10]
assert raster_points(13, 4, 4).tolist() == [0, 4, 8, 12]
R = raster_points(10, 3, 5); assert floor_index(R, 7) == 3 and floor_index(R, 10) == 6 and floor_index(R, 0) == 0
assert upper_bound(13, 8, 4, 4) == 6
assert upper_bound(48, 40, 16, 12) == 10
assert homogeneous_count(48, 40, 16, 12) == 9 and homogeneous_count(3, 3, 2, 1) == 3
rs = homogeneous_rects(24, 24, 12, 6); assert len(rs) == 8 and all(r[2] == 12 for r in rs)   # tie → a along x
rs = homogeneous_rects(48, 40, 16, 12, ox=5, oy=7); assert len(rs) == 9 and min(r[0] for r in rs) == 5
assert_valid_layout(rs, 53, 47)
with pytest.raises(AssertionError): assert_valid_layout([(0,0,2,2),(1,1,2,2)], 10, 10)
L = Layout("column", ((5,5,2,1),(7,5,2,1))); assert L.normalized() == ((0,0,2,1),(2,0,2,1)) and L.bbox() == (5,5,9,6)
assert raster_points(1_219_200, 61_000, 41_000).size < 1000   # no length-indexed arrays
```
- [ ] **Step 2:** Run `env -u PYTHONPATH uv run pytest solver/tests/test_raster.py solver/tests/test_geometry.py -q` → FAIL.
- [ ] **Step 3:** Implement. `raster_points`: loop r over `0..D//a`, s over `0..(D - r·a)//b`, collect into a set, return sorted int64 array.
- [ ] **Step 4:** Re-run → PASS. Lint.
- [ ] **Step 5: Commit** — `feat(solver): raster points, bounds, homogeneous fill, layout geometry`

---

### Task 4: Column and two-block families

**Role:** backend-engineer
**Files:** Create `solver/src/palletopt_solver/basic.py`, `solver/tests/test_basic.py`

**Interfaces:**
- Consumes: T3 primitives.
- Produces: `column_layout(Lc, Wc, a, b) -> Layout | None` (None if count 0); `two_block_layout(Lc, Wc, a, b, Rx: np.ndarray, Ry: np.ndarray) -> Layout | None` (§5.2 family 2; best total over vertical cuts at interior `Rx` ascending, then horizontal cuts at interior `Ry` ascending; first-found max wins (strict `>`); each side `homogeneous_rects`; None if best total is 0).

- [ ] **Step 1: Failing tests:**
```python
c = column_layout(48, 40, 16, 12); assert c.count == 9 and c.family == "column"; assert_valid_layout(c.rects, 48, 40)
Rx, Ry = raster_points(48, 16, 12), raster_points(40, 16, 12)
t = two_block_layout(48, 40, 16, 12, Rx, Ry); assert t.count == 10 and t.family == "two_block"; assert_valid_layout(t.rects, 48, 40)
assert column_layout(10, 10, 11, 3) is None              # footprint doesn't fit
assert two_block_layout(16, 12, 16, 12, raster_points(16,16,12), raster_points(12,16,12)) is None   # every cut leaves a side empty or the total is 0
```
- [ ] **Step 2:** Run → FAIL. **Step 3:** Implement. **Step 4:** Run → PASS.
- [ ] **Step 5: Commit** — `feat(solver): column and two-block layer families`

---

### Task 5: Guillotine DP

**Role:** backend-engineer
**Files:** Create `solver/src/palletopt_solver/guillotine.py`, `solver/tests/test_guillotine.py`

**Interfaces:**
- Produces: `class GuillotineTable` with `@classmethod build(cls, Lc, Wc, a, b) -> GuillotineTable`; attributes `Rx, Ry: np.ndarray`; `value(x: int, y: int) -> int` (floor-to-raster lookup; 0 if x < min footprint dim etc.); `rects(x: int, y: int, ox: int = 0, oy: int = 0) -> list[Rect]` (reconstruction, iterative stack, no recursion); `best() -> int` (= `value(Lc, Wc)`).

Algorithm (§5.2 family 4, as the spike `docs/research/spike_layer.py`): `G` int32 shape (len Rx, len Ry), init `g0` vectorized; choice arrays `kind` int8 (0 homogeneous, 1 vertical cut, 2 horizontal cut) and `pos` int32 (raster index of the cut). Process rows i ascending: vertical cuts `x' = Rx[k] ≤ Rx[i]/2`, k ≥ 1, partner `floor_index(Rx, Rx[i] − x')`, vectorized over all j with `argmax` over k (first max wins), replace only when strictly greater. Then within the row, j ascending, horizontal cuts likewise. Tie order: homogeneous, then vertical, then horizontal.

- [ ] **Step 1: Failing tests:**
```python
@pytest.mark.parametrize("L,W,a,b,v", [(48,40,16,12,10),(1200,1000,250,160,28),(1219,1016,152,102,77),
    (41,41,13,7,17),(42,26,9,4,28),(45,34,12,3,39),(41,31,13,3,31),(3,3,2,1,4),(13,8,4,4,6)])
def test_value(L,W,a,b,v):
    t = GuillotineTable.build(L,W,a,b); assert t.best() == v
    rs = t.rects(L, W); assert len(rs) == v; assert_valid_layout(rs, L, W)
def test_value_at_non_raster_size(): t = GuillotineTable.build(48,40,16,12); assert t.value(47, 40) == t.value(44, 40)   # 44 = largest raster ≤ 47
def test_rects_offset(): rs = GuillotineTable.build(48,40,16,12).rects(48,40,ox=100,oy=200); assert min(r[0] for r in rs) == 100
def test_deterministic(): assert GuillotineTable.build(42,26,9,4).rects(42,26) == GuillotineTable.build(42,26,9,4).rects(42,26)
```
- [ ] **Step 2:** Run → FAIL. **Step 3:** Implement. **Step 4:** Run → PASS.
- [ ] **Step 5: Commit** — `feat(solver): exact guillotine DP over raster points with reconstruction`

---

### Task 6: Five-block search (pinwheel + optimized candidate i)

**Role:** backend-engineer
**Files:** Create `solver/src/palletopt_solver/fiveblock.py`, `solver/tests/test_fiveblock.py`

**Interfaces:**
- Consumes: T3, T5.
- Produces: `@dataclass(frozen=True) class FiveBlockResult: pinwheel: Layout | None; optimized: Layout | None; cells_evaluated: int; complete: bool`; `five_block(Lc, Wc, a, b, Rx, Ry, table: GuillotineTable | None, budget: int) -> FiveBlockResult`.

Rules (§5.2 families 3 and 5): partition B1..B5 exactly as §5.2; x1 < x2 from interior `Rx` (0 < x < Lc), y1 < y2 from interior `Ry`. If either axis has < 2 interior points → both None, `cells_evaluated = 0`, `complete = True`. Iterate x1 asc, x2 asc; for each (x1, x2) row evaluate all (y1 < y2) pairs vectorized (meshgrid with `Y1 < Y2` mask), first-found maximum in row-major (y1, y2) order. **Budget:** before a row, `row_cells = m·(m−1)//2` (m = interior y count); if `cells_evaluated + row_cells > budget` → stop, `complete = False`. Pinwheel values blocks with `homogeneous_count`; optimized with `table.value` (skip when `table is None` → `optimized = None`). Both computed in the same pass. Keep the best total and its (x1,x2,y1,y2) for each valuation; strict `>` across rows. Reconstruct: pinwheel blocks via `homogeneous_rects` at origins B1 (0,0), B2 (x1,0), B3 (x2,y1), B4 (0,y2), B5 (x1,y1); optimized blocks via `table.rects(w, h, ox, oy)`. A best total of 0 → None.

- [ ] **Step 1: Failing tests:**
```python
def run(L,W,a,b, budget=10**12, with_table=True):
    Rx, Ry = raster_points(L,a,b), raster_points(W,a,b)
    return five_block(L,W,a,b,Rx,Ry, GuillotineTable.build(L,W,a,b) if with_table else None, budget)
def test_classic_pinwheel(): r = run(3,3,2,1); assert r.pinwheel.count == 4 and r.complete   # 4 around an empty centre; column gets 3
@pytest.mark.parametrize("L,W,a,b,v", [(41,41,13,7,18),(45,34,12,3,41),(41,31,13,3,32),(42,26,9,4,29)])
def test_optimized_counts(L,W,a,b,v): r = run(L,W,a,b); assert r.optimized.count == v; assert_valid_layout(r.optimized.rects, L, W)
def test_square_footprint_too_few_points(): r = run(13,8,4,4); assert r.pinwheel is None and r.optimized is None and r.complete and r.cells_evaluated == 0
def test_budget_stops(): r = run(1219,1016,61,41, budget=1000); assert r.complete is False and r.cells_evaluated <= 1000
def test_no_table_no_optimized(): assert run(41,41,13,7, with_table=False).optimized is None
def test_layouts_valid(): r = run(48,40,16,12); assert_valid_layout(r.pinwheel.rects, 48, 40)
```
- [ ] **Step 2:** Run → FAIL. **Step 3:** Implement. **Step 4:** Run → PASS.
- [ ] **Step 5: Commit** — `feat(solver): five-block pinwheel/optimized search with deterministic budget`

---

### Task 7: Exact phase (CP-SAT)

**Role:** backend-engineer
**Files:** Create `solver/src/palletopt_solver/exact.py`, `solver/tests/test_exact.py`

**Interfaces:**
- Produces: `@dataclass(frozen=True) class ExactResult: status: Literal["OPTIMAL", "FEASIBLE", "SKIPPED_TOO_LARGE", "UNKNOWN"]; count: int; layout: Layout | None` and `exact_layer(Lc, Wc, a, b, Rx, Ry, ub: int, hint: Layout | None, max_candidates: int = 2500, deterministic_time: float = 2.0) -> ExactResult`.

Model (§5.3): candidates = every (x, y) with x ∈ Rx, y ∈ Ry, x + w ≤ Lc, y + h ≤ Wc for orientations (a, b) and (b, a) (one orientation if a == b). If candidates > `max_candidates` → `SKIPPED_TOO_LARGE`, count 0, layout None. One BoolVar per candidate, `NewOptionalFixedSizeIntervalVar` pairs, `AddNoOverlap2D`, `sum ≤ ub`, maximize sum. Hint: `AddHint(var, 1)` for candidates matching a hint rect (ignore hint rects without a matching candidate), 0 for others. Solver parameters exactly: `num_workers = 1`, `random_seed = 0`, `max_deterministic_time = deterministic_time`. Layout family `"optimized"`; rects sorted. Status mapping: OPTIMAL → "OPTIMAL", FEASIBLE → "FEASIBLE", anything else → "UNKNOWN" with layout None.

- [ ] **Step 1: Failing tests:**
```python
def test_closes_gap(): # 42x26 / 9x4: heuristic 29, optimum 30
    Rx, Ry = raster_points(42,9,4), raster_points(26,9,4)
    hint = five_block(42,26,9,4,Rx,Ry,GuillotineTable.build(42,26,9,4),10**12).optimized
    r = exact_layer(42,26,9,4,Rx,Ry, ub=upper_bound(42,26,9,4), hint=hint)
    assert r.status == "OPTIMAL" and r.count == 30; assert_valid_layout(r.layout.rects, 42, 26)
def test_skips_large(): Rx, Ry = raster_points(1219,1016,61,41)... ; assert exact_layer(...).status == "SKIPPED_TOO_LARGE"
def test_deterministic(): two calls with identical args → identical ExactResult
def test_square(): 13x8/4x4 → OPTIMAL, count 6
```
- [ ] **Step 2:** Run → FAIL. **Step 3:** Implement. **Step 4:** Run → PASS.
- [ ] **Step 5: Commit** — `feat(solver): deterministic CP-SAT exact layer phase`

---

### Task 8: Stacking, protrusion, interlock

**Role:** backend-engineer
**Files:** Create `solver/src/palletopt_solver/stacking.py`, `solver/tests/test_stacking.py`

**Interfaces:**
- Produces (all integer µm / mg):
  - `center_on_pallet(rects: Sequence[Rect], L: int, W: int) -> tuple[Rect, ...]` — translate so the bbox is centred: `offset = (L − bbox_len) // 2` minus bbox xmin (likewise y).
  - `@dataclass(frozen=True) class Protrusion: overhang_length: int; overhang_width: int; underhang_length: int; underhang_width: int` and `protrusions(rects, L, W) -> Protrusion` (§5.4 formulas).
  - `layer_count(h: int, case_mg: int, n: int, avail_h: int, avail_mg: int, max_layers: int | None) -> tuple[int, Limiting]` (§5.4; tie priority height > weight > max_layers).
  - `transform(rects, kind: Transform) -> tuple[Rect, ...]` about the rects' bbox centre: mirror_length `x' = xmin + xmax − (x + dx)`; mirror_width likewise in y; rotate_180 both. Result sorted.
  - `bridging_ratio(layer_a, layer_b) -> float` (fraction of `layer_b` rects overlapping ≥ 2 `layer_a` rects by positive area; `round(·, 6)`).
  - `choose_interlock(rects) -> tuple[Transform, tuple[Rect, ...], float] | None` (§5.4 rule; order rotate_180, mirror_length, mirror_width; exclude transforms whose set equals the original; max bridging, first-found on ties; None if all identical).

- [ ] **Step 1: Failing tests** (use the explicit 48×40 two-block layer: strip y∈[0,16] with four 12×16 rects at x=0,12,24,36; six 16×12 rects at x∈{0,16,32}, y∈{16,28}):
```python
TB = (...10 rects as described...)
def test_center_exact_fit(): assert center_on_pallet(TB, 48, 40) == tuple(sorted(TB))
def test_center_odd(): rs = center_on_pallet([(0,0,10,10)], 15, 15); assert rs[0][:2] == (2, 2)
def test_protrusion_inside(): p = protrusions([(2,2,10,10)], 15, 15); assert (p.overhang_length, p.underhang_length) == (-2, 3)   # left −2, right −3
def test_protrusion_overhang(): p = protrusions([(-1,0,17,10)], 15, 15); assert p.overhang_length == 1 and p.underhang_length == 0
def test_criterion1_layers(): # 48x40 GMA in µm/mg: h=254_000, avail_h=1_524_000-152_400, case 9_979_032 mg, n=10
    assert layer_count(254_000, 9_979_032, 10, 1_371_600, qw(997.9032) - qw(21.77243376), None) == (5, "height")
def test_weight_exact_multiple(): assert layer_count(100, 2_200_000, 10, 10_000, 22_000_000, None) == (1, "weight")
def test_max_layers(): assert layer_count(100, 1, 1, 10_000, 10**9, 3) == (3, "max_layers")
def test_tie_prefers_height(): assert layer_count(100, 1, 1, 300, 3, None) == (3, "height")
def test_zero_layers(): assert layer_count(500, 1, 1, 400, 10, None)[0] == 0
def test_interlock_two_block():
    t, b, br = choose_interlock(TB); assert t == "rotate_180" and br == 1.0 and set(b) != set(TB)
def test_no_interlock_for_symmetric_column(): assert choose_interlock(homogeneous_rects(48, 36, 16, 12)) is None
def test_transform_preserves_bbox(): for k in ("rotate_180","mirror_length","mirror_width"): assert Layout("column", transform(TB, k)).bbox() == Layout("column", TB).bbox()
```
- [ ] **Step 2:** Run → FAIL. **Step 3:** Implement. **Step 4:** Run → PASS.
- [ ] **Step 5: Commit** — `feat(solver): centring, protrusion, layer count, interlock selection`

---

### Task 9: Independent oracle fixture builder

**Role:** test-writer
**Files:** Create `solver/tests/oracle/build_fixture.py`, `solver/tests/fixtures/oracle_instances.json`, `solver/tests/test_oracle_fixture.py`

**Interfaces:**
- Produces: `oracle_instances.json` = `{"generator": "unit-cell CP-SAT", "seed": 20261021, "instances": [{"L": int, "W": int, "a": int, "b": int, "optimum": int}, ...]}` with ≥ 60 random + the 5 pinned instances. Consumed by T11.

Rules (§11.1): must **not** import `palletopt_solver`. Model: integer grid; one BoolVar per (orientation, i, j) placement with i + w ≤ L, j + h ≤ W; for each unit cell, sum of placements covering it ≤ 1; maximize count. CP-SAT `num_workers=8`, `max_time_in_seconds=8`; keep only `OPTIMAL`; on non-OPTIMAL retry once at 32 s, else discard and draw another. Random draw (seeded `random.Random(20261021)`): `b ∈ [2, 9]`, `a ∈ [b, 14]` (a ≥ b, include a == b and a = k·b cases), `L ∈ [3a, 45]`, `W ∈ [2a, L]`, skip if `L·W // (a·b) > 80`. Pinned (always included, must come out OPTIMAL): (42,26,9,4)→30, (41,41,13,7)→18, (45,34,12,3)→41, (41,31,13,3)→32, (13,8,4,4)→6. Script entry: `env -u PYTHONPATH uv run python solver/tests/oracle/build_fixture.py` writes the JSON (sorted keys, indent 1). It may take several minutes.

- [ ] **Step 1:** Write `test_oracle_fixture.py` asserting: file loads; ≥ 65 instances; the 5 pinned present with those optima; every `optimum ≤ (L*W)//(a*b)`; no duplicate (L,W,a,b); all `a ≥ b`.
- [ ] **Step 2:** Run it → FAIL (no file).
- [ ] **Step 3:** Implement the builder; run it; commit-ready JSON produced.
- [ ] **Step 4:** Run `env -u PYTHONPATH uv run pytest solver/tests/test_oracle_fixture.py -q` → PASS.
- [ ] **Step 5: Commit** — `test(solver): independent CP-SAT oracle fixture`

---

### Task 10: Pipeline `solve()`

**Role:** backend-engineer
**Files:** Create `solver/src/palletopt_solver/pipeline.py`, `solver/tests/test_pipeline.py`, `solver/tests/test_acceptance.py`, `solver/tests/conftest.py`; Modify `solver/src/palletopt_solver/__init__.py`

**Interfaces:**
- Consumes: T2–T8.
- Produces: `BUDGET_CELLS = 120_000_000`; `solve(request: Inputs, *, exact_phase: bool = True, budget_cells: int = BUDGET_CELLS) -> SolveResult` exported from the package. `conftest.py` provides `make_inputs(**overrides) -> Inputs` (criterion-1 defaults below; overrides by dotted path, e.g. `make_inputs(**{"case.allowed_upright": ["H","W","L"]})`).

Pipeline (implement exactly §5.1–§5.7):
1. Quantize. For uprights in order H, W, L that are in `allowed_upright`: footprint `(a, b)`, vertical `h` per §4.2 mapping; skip an upright whose `(sorted((a,b)), h)` equals an earlier one's.
2. Container `Lc = q(L) + 2·q(oh.length)`, `Wc = q(W) + 2·q(oh.width)`. `avail_h = q(max_load_height) − q(pallet.height)`, `avail_mg = qw(max_gross) − qw(pallet.weight)`.
3. Infeasibility pre-checks per upright: footprint fits neither rotation → `NO_FIT`; `h > avail_h` → `CASE_TOO_TALL`. These uprights skip layer search.
4. `n_running` = remaining uprights; `share = budget_cells // n_running`.
5. Per running upright: `Rx, Ry`; `ub`; families: column, two_block; guillotine table only if `len(Rx)·len(Ry) ≤ 60_000` (else table None, `search_complete = False`); `five_block(..., table, share)` (`complete False` → `search_complete = False`); guillotine layout = `Layout("guillotine", table.rects(Lc, Wc))` if table. `best = max count so far`. Exact phase if `exact_phase and table is not None and best < ub` → `exact_layer(..., hint=<best layout>)`. Optimized = best of five-block-optimized and exact layout (prefer five-block on equal counts); keep only if strictly greater than every family 1–4 count. Proven: `best_final == ub` or exact status OPTIMAL.
6. Dedup at layer stage (§5.6) by `normalized()`; keep the simplest family.
7. For each surviving layout: centre on pallet; protrusions; `layer_count`; k == 0 → skip (remember weight-limited for `LAYER_TOO_HEAVY`). Build column solution; if `k ≥ 2` and `choose_interlock` returns a transform, build interlock solution (layer_b = transformed centred rects; sequence A,B,A,B…).
8. Metrics §5.5; underhang filter §5.6 (count `hidden_by_underhang`); per upright with zero solutions after all this → `Infeasible` with first applicable reason (`NO_FIT`, `CASE_TOO_TALL`, `LAYER_TOO_HEAVY`, `ALL_HIDDEN_BY_UNDERHANG`).
9. Rank §5.6 (cases_per_pallet desc, load_height asc, family simplicity, column before interlock, upright H<W<L); truncate 50. `timings_ms = {"total": round(ms, 1)}`.

`conftest.py` also provides `c2(L, W, a, b) -> Inputs` = the criterion-2 construction used in `test_criterion2` (so T10 and T11 share it).

`make_inputs()` default (criterion 1): pallet 1219.2 × 1016 × 152.4 mm, 21.77243376 kg ("GMA 48×40 in"); case 406.4 × 304.8 × 254 mm, 9.97903214 kg, `["H"]`; max height 1524 mm; max gross 997.9032 kg; overhang 0; underhang null; max_layers null.

- [ ] **Step 1: Failing acceptance tests** (`test_acceptance.py`):
```python
def test_criterion1():
    r = solve(make_inputs()); top = r.solutions[0]
    assert (top.cases_per_layer, top.layers, top.cases_per_pallet) == (10, 5, 50)
    assert top.family == "two_block" and top.stack_mode == "column" and top.proven_optimal and top.limiting_factor == "height"
    assert top.load_height_mm == 1422.4 and abs(top.gross_weight_kg / 0.45359237 - 1148) < 0.01
def test_criterion3a_interlock():
    s = next(s for s in solve(make_inputs()).solutions if s.solution_key == "H|two_block|interlock")
    assert s.cases_per_pallet == 50 and s.layer_b is not None and s.layer_b != s.layer_a and s.bridging_ratio > 0
    assert s.layer_sequence == ["A","B","A","B","A"]
@pytest.mark.parametrize("L,W,a,b,v", [(41,41,13,7,18),(45,34,12,3,41),(41,31,13,3,32),(42,26,9,4,30)])
def test_criterion2(L,W,a,b,v):   # mm; pallet = container, height/weight non-binding (pallet h 1, case h 1, max h 10_000, light case)
    r = solve(make_inputs(**{"pallet.length_mm": L, "pallet.width_mm": W, "case.length_mm": a, "case.width_mm": b, "case.height_mm": 1,
       "pallet.height_mm": 1, "constraints.max_load_height_mm": 2, "case.weight_kg": 0.001}))
    assert r.solutions[0].cases_per_layer == v and r.solutions[0].proven_optimal
```
`test_pipeline.py` (unit behaviour):
```python
def test_determinism(): a = solve(make_inputs()).model_dump(); b = solve(make_inputs()).model_dump(); a["meta"].pop("timings_ms"); b["meta"].pop("timings_ms"); assert a == b
def test_solution_keys_unique(): keys = [s.solution_key for s in solve(make_inputs(**{"case.allowed_upright": ["H","W","L"]})).solutions]; assert len(keys) == len(set(keys))
def test_cube_uprights_deduped(): r = solve(make_inputs(**{"case.length_mm": 300, "case.width_mm": 300, "case.height_mm": 300, "case.allowed_upright": ["H","W","L"]})); assert {s.upright for s in r.solutions} == {"H"}
def test_infeasible_reasons():
    tall = solve(make_inputs(**{"case.height_mm": 2000})); assert tall.solutions == [] and tall.meta.infeasible[0].reason == "CASE_TOO_TALL"
    heavy = solve(make_inputs(**{"case.weight_kg": 5000})); assert heavy.solutions == [] and heavy.meta.infeasible[0].reason == "LAYER_TOO_HEAVY"
    nofit = solve(make_inputs(**{"case.length_mm": 1500})); assert nofit.meta.infeasible[0].reason == "NO_FIT"
def test_overhang_extends_container():
    r = solve(make_inputs(**{"case.length_mm": 620, "case.width_mm": 510, "constraints.max_overhang_mm.length": 12, "constraints.max_overhang_mm.width": 5}))
    top = r.solutions[0]; assert top.cases_per_layer == 4 and min(p.x_mm for p in top.layer_a) < 0 and top.overhang_mm.length <= 12
def test_underhang_filter_counts():
    r = solve(make_inputs(**{"constraints.max_underhang_mm.length": 0, "constraints.max_underhang_mm.width": 0})); assert r.meta.hidden_by_underhang > 0
    assert all(s.underhang_mm.length == 0 and s.underhang_mm.width == 0 for s in r.solutions)
def test_ranking_order(): r = solve(make_inputs(**{"case.allowed_upright": ["H","W","L"]})); keys = [(-s.cases_per_pallet, s.load_height_mm) for s in r.solutions]; assert keys == sorted(keys)
def test_max_50(): r = solve(make_inputs(**{"case.allowed_upright": ["H","W","L"], "case.length_mm": 120, "case.width_mm": 80, "case.height_mm": 60})); assert 0 < len(r.solutions) <= 50
def test_exact_phase_flag():   # criterion-2 construction for 42x26 / 9x4
    off, on = solve(c2(42,26,9,4), exact_phase=False).solutions[0], solve(c2(42,26,9,4)).solutions[0]
    assert (off.cases_per_layer, off.proven_optimal) == (29, False) and (on.cases_per_layer, on.proven_optimal) == (30, True)
def test_placements_valid():
    for s in solve(make_inputs(**{"case.allowed_upright": ["H","W","L"]})).solutions:
        rs = [(q(p.x_mm), q(p.y_mm), q(p.dx_mm), q(p.dy_mm)) for p in s.layer_a]
        assert not any(rects_overlap(r, t) for i, r in enumerate(rs) for t in rs[i+1:])
        assert min(r[0] for r in rs) >= 0 and max(r[0] + r[2] for r in rs) <= q(1219.2)   # zero overhang
def test_search_incomplete_flag(): r = solve(make_inputs(), budget_cells=1); assert r.meta.search_complete is False and r.solutions
```
(620×510 on 1219.2×1016: 2×620 = 1240 needs 20.8 mm overhang total = 10.4 per side ≤ 12; 2×510 = 1020 needs 2 per side ≤ 5 → 4 per layer; without overhang only 1×1 or rotated 2×1 fits.)
- [ ] **Step 2:** Run `env -u PYTHONPATH uv run pytest solver/tests/test_acceptance.py solver/tests/test_pipeline.py -q` → FAIL.
- [ ] **Step 3:** Implement `pipeline.py`; export `solve`, `BUDGET_CELLS` from `__init__`.
- [ ] **Step 4:** Run → all PASS; then the whole solver suite `env -u PYTHONPATH uv run pytest solver -q` → PASS. Lint.
- [ ] **Step 5: Commit** — `feat(solver): solve() pipeline with dedup, stacking, metrics, ranking`

---

### Task 11: Solver correctness suite

**Role:** test-writer
**Files:** Create `solver/tests/test_oracle.py`, `solver/tests/test_properties.py`

**Interfaces:**
- Consumes: `solve`, `make_inputs` (T10 conftest), the T9 fixture.

- [ ] **Step 1: Oracle tests.** For each fixture instance, call `solve(c2(L, W, a, b), ...)` (T10 conftest). Assert `solutions[0].cases_per_layer <= optimum` with `exact_phase=False`, and `== optimum` with `exact_phase=True`. Parametrize with ids `f"{L}x{W}_{a}x{b}"`.
- [ ] **Step 2: Property tests (Hypothesis,** `@settings(max_examples=60, deadline=None, derandomize=True)`). Strategy: pallet L 300–1300 mm, W 300–L, height 100–200; case dims 100–600 mm, weight 0.5–40 kg; random non-empty subset of uprights; max height pallet+300…pallet+2500; max gross pallet+50…pallet+2000; overhang 0–30; underhang null or 0–200. For every solution: placements pairwise non-overlapping and inside `[−oh, L+oh] × [−oh, W+oh]` (in µm via `q`); `cases_per_layer == len(layer_a)` (and `len(layer_b)` for interlock); `cases_per_layer ≤ layer_upper_bound`; `load_height_mm ≤ max_load_height_mm`; `gross_weight_kg ≤ max_gross_weight_kg`; `cases_per_pallet == cases_per_layer * layers`; overhang ≤ limit; proven ⇒ no other solution of the same upright has more cases per layer. Determinism property: two solves equal excluding timings. Best count ≥ column count for every upright present.
- [ ] **Step 3:** Run `env -u PYTHONPATH uv run pytest solver/tests/test_oracle.py solver/tests/test_properties.py -q` → PASS (these are new tests over finished code; if one fails, report the failing case and return BLOCKED; do not change solver code).
- [ ] **Step 4: Commit** — `test(solver): oracle equality and property suite`

---

### Task 12: Benchmarks

**Role:** performance-optimizer charter (`~/.hermes/profiles/performance-optimizer/SOUL.md`), backend-engineer rules
**Files:** Create `solver/tests/bench/test_bench.py`; Modify solver modules **only** if a target is missed.

- [ ] **Step 1:** Write `@pytest.mark.bench` tests per §1 criterion 4, measuring `min` of 3 timed runs after 1 warm-up with all three uprights allowed: **standard** = cases (400×300×250), (304.8×228.6×152.4), (250×200×160), (600×400×300), (152×152×152) on each of the 8 presets (§4.4) — every dimension ≥ 150 mm so every upright's footprint qualifies — each ≤ 1.0 s; **small** = 101×76×80 on GMA ≤ 2.0 s; **pathological** = 61×41×30 on GMA ≤ 3.0 s. Print a timing table with `-s`.
- [ ] **Step 2:** Run `make bench`. Record the table in the report.
- [ ] **Step 3:** If all pass → commit. If any fails: profile (`cProfile`), optimize **without changing outputs**. Gate: the full default suite passes AND `solve()` JSON (excluding timings) is identical before/after on the bench inputs (save before-JSON to scratch). If still failing after one optimization round → return BLOCKED with the table; do not loosen targets.
- [ ] **Step 4: Commit** — `test(solver): benchmarks` (+ `perf(solver): …` if optimized)

---

### Task 13: API foundation, pallets, projects

**Role:** backend-engineer
**Files:** Create `api/src/palletopt_api/{main.py,db.py,models.py,presets.py,routes_pallets.py,routes_projects.py}`, `api/tests/{conftest.py,test_health.py,test_pallets.py,test_projects.py}`

**Interfaces:**
- Consumes: `Inputs`, `Pallet`, `SOLVER_VERSION` from `palletopt_solver` (T2).
- Produces: `create_app(db_path: str | os.PathLike | None = None) -> FastAPI` (db path precedence: argument, `$PALLETOPT_DB`, `api/data/palletopt.db` resolved as `Path(__file__).resolve().parents[2] / "data" / "palletopt.db"`; parent dir created); module-level `app = create_app()` for `uvicorn palletopt_api.main:app`. Models in `models.py`: `PresetPallet(Pallet) + key: str`; `CustomPallet(Pallet) + id: str, created_at: str`; `ProjectIn {name: str (1–120), unit_system: Literal["imperial","metric"], inputs: Inputs, selected_solution_key: str | None = None}`; `ProjectUpdate(ProjectIn) + version: int`; `Project(ProjectIn) + id, version, created_at, updated_at`; `ProjectSummary {id, name, updated_at}`. `api/tests/conftest.py`: fixture `client` = `TestClient(create_app(tmp_path / "t.db"), raise_server_exceptions=False)` and `valid_inputs()` (Wire Format example dict).

Behaviour: §6 table rows for health, pallets, projects; §7 schema exactly (`projects` incl. `version`, `custom_pallets`, `schema_version` table with one row `1`); presets exactly §4.4 (8 rows, keys as listed); `GET /api/projects` newest `updated_at` first; timestamps `datetime.now(UTC).isoformat()`; ids `uuid4().hex`; each request its own `sqlite3` connection; writes in a transaction; PUT 409 body `{"error": "version_conflict", "current_version": n}`; stored row whose `inputs_json` fails `Inputs` validation → 500 `{"error": "unsupported_project_schema"}` (logged); generic `@app.exception_handler(Exception)` → 500 `{"error": "internal_error"}`, traceback logged via `logging.getLogger("palletopt_api")`, never in the body.

- [ ] **Step 1: Failing tests:**
```python
def test_health(client): assert client.get("/api/health").json() == {"status": "ok", "solver_version": "0.1.0"}
def test_presets(client): p = client.get("/api/pallets").json(); assert [x["key"] for x in p["presets"]] == ["gma-48x40","eur-1","iso-1200x1000","au-1165","us-half-48x20","us-quarter-24x20","eur-6","eur-quarter"]; assert p["custom"] == []
def test_custom_pallet_crud(client): create (201, has id) → listed → DELETE 204 → DELETE again 404
def test_custom_pallet_422(client): length_mm 0 → 422
def test_project_create_get(client): POST → 201, version 1; GET equals
def test_project_list_newest_first(client): ...
def test_project_put_increments_version(client): PUT with version 1 → 200 version 2
def test_project_put_conflict(client): PUT with version 1 twice → second 409 {"error":"version_conflict","current_version":2}
def test_project_unknown_404(client): GET/PUT/DELETE unknown → 404
def test_project_rejects_schema_version_2(client): POST inputs.schema_version=2 → 422
def test_stored_unsupported_schema_500(client, tmp_path): insert a row directly with schema_version 2 JSON → GET → 500 {"error":"unsupported_project_schema"}
def test_internal_error_hides_traceback(client, monkeypatch): force db.list_projects to raise → 500 {"error":"internal_error"} and "Traceback" not in text
def test_persists_across_apps(tmp_path): create with app A, read with new app B on same file
```
- [ ] **Step 2:** Run `env -u PYTHONPATH uv run pytest api -q` → FAIL. **Step 3:** Implement. **Step 4:** Run → PASS; lint.
- [ ] **Step 5: Commit** — `feat(api): app factory, sqlite projects with optimistic concurrency, pallets`

---

### Task 14: API solve endpoint

**Role:** backend-engineer
**Files:** Create `api/src/palletopt_api/routes_solve.py`, `api/tests/test_solve.py`; Modify `main.py` (include router)

**Interfaces:**
- Consumes: `solve`, `Inputs`, `SolveResult`.
- Produces: `POST /api/solve` body `Inputs` → `SolveResult` JSON. Solver exceptions → log + 500 `{"error": "solve_failed"}` (route-level `try/except Exception`). Route is a plain `def` (FastAPI runs it in the threadpool).

- [ ] **Step 1: Failing tests:** criterion-1 inputs → 200, `solutions[0]["cases_per_pallet"] == 50`; `test_solve_zero_solutions_is_200` (case height 2000 → 200, `solutions == []`, reason `CASE_TOO_TALL`); 422 on unknown mode and on `max_load_height_mm <= pallet.height_mm` with `detail[*].loc` containing the field; `test_solve_failure_500` (monkeypatch `palletopt_api.routes_solve.solve` to raise → 500 `{"error":"solve_failed"}`, no traceback).
- [ ] **Step 2–4:** Run → FAIL → implement → PASS.
- [ ] **Step 5: Commit** — `feat(api): solve endpoint`

---

### Task 15: PDF report

**Role:** backend-engineer
**Files:** Create `api/src/palletopt_api/report.py`, `api/tests/test_report.py`; Modify `routes_solve.py` (add route)

**Interfaces:**
- Produces: `ReportRequest {project_name: str | None, unit_system: Literal["imperial","metric"], inputs: Inputs, solution_key: str, snapshot_png_base64: str | None}` in `models.py`; `build_report(req: ReportRequest, result: SolveResult, solution: Solution, snapshot_png: bytes | None) -> bytes`; `POST /api/report.pdf` → `application/pdf`, header `Content-Disposition: attachment; filename="pallet-report.pdf"`.

Behaviour: §9 PDF contents and page size (letter imperial, A4 metric); re-solve server-side; unknown key → 404 `{"error":"unknown_solution_key"}`; snapshot: strip optional `data:image/png;base64,` prefix, base64-decode (`validate=True`), decoded ≤ 5 MB, starts with `b"\x89PNG\r\n\x1a\n"`, else 422 `{"error":"invalid_snapshot"}`. Lengths displayed per unit system (in 2 dp / mm 1 dp; lb 1 dp / kg 1 dp). Drawings use ReportLab `Drawing`/`Rect`/`Line`/`String` scaled to fit, pallet outline dashed, cases outlined; overhang visible (negative coordinates drawn outside the outline). Footer `Generated by Pallet Optimizer · solver v0.1.0`. Solver exceptions → 500 `{"error":"solve_failed"}`.

- [ ] **Step 1: Failing tests:** valid → 200, `content-type` `application/pdf`, body starts `b"%PDF-"`, contains `b"/Type /Page"`; page size via `re.search(rb"/MediaBox \[\s*0 0 ([\d.]+) ([\d.]+)\s*\]", body)` — metric ≈ (595.28, 841.89) (A4), imperial == (612, 792) (letter) — ReportLab writes `[ 0 0 612 792 ]` with inner spaces; unknown key → 404; bad snapshot (not PNG / bad base64 / > 5 MB) → 422 each; valid tiny PNG snapshot (generate 1×1 PNG bytes with `zlib`+`struct` in the test) → 200; `test_report_with_overhang` (620×510 overhang inputs from T10) → 200.
- [ ] **Step 2–4:** Run → FAIL → implement → PASS.
- [ ] **Step 5: Commit** — `feat(api): server-side PDF report`

---

### Task 16: Contract v1 (both sides)

**Role:** backend-engineer (writes both test files; web test uses T17's schema)
**Files:** Create `scripts/gen_contract.py`, `docs/contract/solve-request.v1.example.json`, `docs/contract/solve-result.v1.example.json`, `api/tests/test_contract.py`, `web/src/test/contract.ts`, `web/src/lib/contract.test.ts`

**Interfaces:**
- Consumes: `solve` (T10), `/api/solve` (T14), `solveResultSchema` / `inputsSchema` (T17).

- [ ] **Step 1:** `scripts/gen_contract.py`: request = Wire Format `Inputs` example (GMA preset, starter case, imperial defaults); result = `solve(request).model_dump(mode="json")` with `meta.timings_ms` replaced by `{"total": 0.0}`; write both files (`indent=2`, `ensure_ascii=False`, trailing newline). Run `env -u PYTHONPATH uv run python scripts/gen_contract.py`.
- [ ] **Step 2:** `api/tests/test_contract.py`: POST the request file to `/api/solve`; drop `meta.timings_ms` from both; assert equal to the result file.
- [ ] **Step 3:** `web/src/test/contract.ts` imports both JSON files (`../../../docs/contract/...`) and re-exports them; `web/src/lib/contract.test.ts` asserts `inputsSchema.parse(request)` and `solveResultSchema.parse(result)` succeed and `result.solutions[0].cases_per_pallet === 50`.
- [ ] **Step 4:** Run `env -u PYTHONPATH uv run pytest api/tests/test_contract.py -q` and `cd web && npm test` → PASS.
- [ ] **Step 5: Commit** — `test: v1 solve contract shared by api and web`

---

### Task 17: Web lib — units, parsing, schemas, defaults, factories

**Role:** frontend-engineer
**Files:** Create `web/src/lib/units.ts`, `web/src/lib/schema.ts`, `web/src/lib/defaults.ts`, `web/src/lib/stableKey.ts`, `web/src/test/factories.ts`, tests `web/src/lib/units.test.ts`, `web/src/lib/schema.test.ts`, `web/src/lib/defaults.test.ts`

**Interfaces:**
- Produces:
  - `type UnitSystem = 'imperial' | 'metric'`
  - `parseLength(text: string, u: UnitSystem): number | null` (mm; imperial accepts `17.25`, `17 1/4`, `17-1/4`, `1/2`; trims; rejects ≤ 0, empty, non-numeric, zero denominator); `parseWeight(text, u): number | null` (kg); `parseOptionalLength(text, u): number | null | 'invalid'` (blank → null).
  - `formatInputLength(mm: number, u): string` (in: ≤ 2 dp, trailing zeros trimmed; mm: ≤ 1 dp trimmed); `formatInputWeight(kg, u): string` (lb: ≤ 2 dp trimmed; kg: ≤ 3 dp trimmed); `formatLength(mm, u): string` with unit suffix and fixed dp per §4.1 (`"56.00 in"`, `"1422.4 mm"`); `formatWeight(kg, u)` (`"1148.0 lb"`, `"520.8 kg"`); `formatPercent(x): string` (1 dp, `"92.6%"`). `parseLength`/`parseWeight` return values already passed through `canonicalMm`/`canonicalKg` (so `16 1/4` in → exactly `412.75`, `22` lb → `9.97903214`).
  - `canonicalMm(x: number): number` (round to 3 dp), `canonicalKg(x: number): number` (round to 8 dp).
  - `schema.ts`: zod `inputsSchema` mirroring §4.3 exactly (incl. cross-field refinements with `path` on `constraints.max_load_height_mm` / `constraints.max_gross_weight_kg`) and `solveResultSchema` mirroring **Wire Format**; inferred types `Inputs`, `SolveResult`, `Solution`, `Family`, `Upright`.
  - `defaults.ts`: `PRESET_KEYS_DEFAULT = { imperial: 'gma-48x40', metric: 'eur-1' }`; `starterInputs(u: UnitSystem, pallet: PalletLike): Inputs` (§4.5: imperial 1524 mm / 997.9032 kg; metric 1500 / 1000; starter case 406.4 × 304.8 × 254 mm, 9.97903214 kg, `['H']`, `id: crypto.randomUUID()`; overhang 0/0; underhang null/null; max_layers null; schema_version 1; mode `single_sku_case`); `FALLBACK_PALLETS` (GMA and EUR-1 rows from §4.4, used only when `/api/pallets` fails).
  - `stableKey(value: unknown): string` (JSON with object keys sorted recursively).
  - `factories.ts`: `makeSolution(overrides?: Partial<Solution>): Solution` (valid per schema, 2-case column layer), `makeResult(solutions?: Solution[], meta?: Partial<SolveResult['meta']>): SolveResult`.

- [ ] **Step 1: Failing tests** including **parse/format round-trip**:
```ts
expect(parseLength('16 1/4', 'imperial')).toBe(412.75); expect(formatInputLength(412.75, 'imperial')).toBe('16.25')
expect(parseLength('17-1/4', 'imperial')).toBe(438.15); expect(parseLength('1/2', 'imperial')).toBe(12.7)
expect(parseLength('1/0', 'imperial')).toBeNull(); expect(parseLength('-3', 'metric')).toBeNull(); expect(parseLength('abc', 'metric')).toBeNull()
expect(formatInputWeight(parseWeight('22', 'imperial')!, 'imperial')).toBe('22')
expect(formatLength(1422.4, 'imperial')).toBe('56.00 in'); expect(formatWeight(520.7516, 'metric')).toBe('520.8 kg')
expect(parseOptionalLength('', 'metric')).toBeNull(); expect(parseOptionalLength('x', 'metric')).toBe('invalid')
expect(inputsSchema.safeParse(starterInputs('imperial', gma)).success).toBe(true)
// cross-field: max height == pallet height → error path ['constraints','max_load_height_mm']
expect(solveResultSchema.safeParse(makeResult([makeSolution()])).success).toBe(true)
expect(stableKey({ b: 1, a: { d: 1, c: 2 } })).toBe('{"a":{"c":2,"d":1},"b":1}')
```
- [ ] **Step 2–4:** `cd web && npm test` → FAIL → implement → PASS; `npm run lint && npx tsc -b` clean.
- [ ] **Step 5: Commit** — `feat(web): units, parsing, zod schemas, defaults, test factories`

---

### Task 18: Web share codec, API client, store

**Role:** frontend-engineer
**Files:** Create `web/src/lib/share.ts`, `web/src/lib/api.ts`, `web/src/state/store.ts`, tests `share.test.ts`, `api.test.ts`, `store.test.ts`

**Interfaces:**
- Consumes: T17.
- Produces:
  - `type SharePayload = { schema_version: 1; solver_version: string; unit_system: UnitSystem; inputs: Inputs; sel: string | null }`; `encodeShare(p: SharePayload): string` (returns `#s=<lz-string encodedURIComponent of JSON>`); `decodeShare(hash: string): { ok: true; payload: SharePayload } | { ok: false; error: 'missing' | 'malformed' }` (zod-validated; any exception → malformed).
  - `api.ts`: `class ApiError extends Error { status: number; body: unknown }`; `solveRequest(inputs, signal?): Promise<SolveResult>` (validates with `solveResultSchema`); `getPallets(): Promise<{presets: PresetPallet[]; custom: CustomPallet[]}>`; `createPallet(p)`, `deletePallet(id)`; `listProjects()`, `getProject(id)`, `createProject(p)`, `updateProject(id, p & {version})` (409 → `ApiError` status 409 with `body.current_version`), `deleteProject(id)`; `downloadReport(req): Promise<Blob>`. Base path `/api`.
  - `store.ts`: `useAppStore` (zustand) with state `{ unitSystem, inputs: Inputs, project: {id: string; name: string; version: number} | null, projectName: string, selectedKey: string | null, compareKeys: string[], familyFilter: Family[], readOnly: boolean, shared: { solverVersion: string; requestedSel: string | null } | null, fieldErrors: Record<string, string> }` and actions `setInputs(fn: (i: Inputs) => Inputs)`, `setUnitSystem(u)`, `setFieldError(path, msg | null)`, `select(key | null)`, `toggleCompare(key)` (max 3; 4th ignored), `setFamilyFilter(f: Family[])`, `loadProject(p: Project)`, `newProject(u: UnitSystem, pallet)`, `enterShared(payload)`, `exitShared()`, `setProjectName(name)`. Initial state = `newProject('imperial', FALLBACK gma)` with name "Untitled project".

- [ ] **Step 1: Failing tests:** share round-trip equals input payload; `decodeShare('#s=garbage')` → malformed; `decodeShare('')` → missing; payload with `schema_version: 2` → malformed; `solveRequest` with mocked `fetch` returning the factory result parses; 422 → `ApiError(422)`; 409 → `ApiError(409)` with `current_version`; store `toggleCompare` caps at 3; `newProject('metric', eur)` gives 1500 mm / 1000 kg and name "Untitled project"; `enterShared` sets `readOnly` true and inputs from the payload.
- [ ] **Step 2–4:** FAIL → implement → PASS; lint/tsc clean.
- [ ] **Step 5: Commit** — `feat(web): share codec, typed api client, app store`

---

### Task 19: Input panel and auto-solve

**Role:** frontend-engineer
**Files:** Create `web/src/lib/useSolve.ts`, `web/src/components/InputPanel.tsx`, `web/src/components/PalletPicker.tsx`, tests `InputPanel.test.tsx`, `useSolve.test.tsx`; Modify `web/src/App.tsx` (QueryClientProvider + layout grid: top bar slot, left panel, centre, bottom), `web/src/main.tsx` if needed

**Interfaces:**
- Consumes: T17, T18.
- Produces: `useSolve(): { data?: SolveResult; isFetching: boolean; error: ApiError | null; enabled: boolean }` — debounced 300 ms over `stableKey(inputs)`; enabled only when `inputsSchema.safeParse(inputs).success` and `fieldErrors` empty; TanStack `useQuery({ queryKey: ['solve', key], queryFn: ({signal}) => solveRequest(inputs, signal), placeholderData: keepPreviousData, staleTime: Infinity })`. `<InputPanel />` (no props; reads/writes the store).

Behaviour (§8): sections Case (L, W, H, weight, three upright checkboxes labelled "Height vertical (this side up)", "Width vertical", "Length vertical"), Pallet (`PalletPicker`: select of presets + custom from `getPallets()` with `FALLBACK_PALLETS` on error; L/W/H/weight fields; editing a dimension after choosing renames the pallet to "Custom"; buttons "Save as custom pallet" (prompt-free: uses the current name or "Custom WxL"), "Delete" for custom), Limits (max load height, max gross weight, overhang length/width per side, underhang length/width per side — blank means no limit, max layers — blank means none). Each field keeps its own text; on change parse → valid: `setInputs` with canonical value and clear field error; invalid: `setFieldError` with a message, linked by `aria-describedby`. Reformat text only on blur. Cross-field zod errors render under the referenced field. Unit toggle (rendered by T22's top bar; this panel reacts to `unitSystem`) re-renders texts from canonical values. All inputs `disabled` when `readOnly`. Field ids are fixed for later tasks and e2e: `case-length`, `case-width`, `case-height`, `case-weight`, `pallet-select`, `pallet-length`, `pallet-width`, `pallet-height`, `pallet-weight`, `limit-max-height`, `limit-max-weight`, `limit-overhang-length`, `limit-overhang-width`, `limit-underhang-length`, `limit-underhang-width`, `limit-max-layers`.

- [ ] **Step 1: Failing tests** (`@testing-library/user-event`, fetch mocked): typing `16 1/4` in Case length updates store to 412.75 and the field still shows `16 1/4` until blur, then `16.25`; typing `abc` shows an error and `useSolve().enabled === false`; max height ≤ pallet height shows the cross-field error; **stale responses**: two rapid input changes where the first fetch resolves after the second → rendered/returned data corresponds to the second inputs (use deferred promises in the mock); unit toggle to metric shows `406.4` for the starter length; readOnly disables inputs.
- [ ] **Step 2–4:** FAIL → implement → PASS; lint/tsc.
- [ ] **Step 5: Browser check:** run `make dev` equivalents in background (API on 8765 from repo root: `env -u PYTHONPATH uv run uvicorn palletopt_api.main:app --port 8765`; `cd web && npm run dev`), open http://127.0.0.1:5173 with the browser tool, confirm the starter inputs render and a `POST /api/solve` returns 200 (network or DOM evidence). If T14 hasn't landed, mark "pending browser check" and return DONE_WITH_CONCERNS. Kill servers.
- [ ] **Step 6: Commit** — `feat(web): input panel with debounced auto-solve`

---

### Task 20: Solution table, pattern filter, compare, notices

**Role:** frontend-engineer
**Files:** Create `web/src/components/SolutionTable.tsx`, `CompareStrip.tsx`, `Notices.tsx`, tests for each; Modify `App.tsx` (mount them)

**Interfaces:**
- Consumes: `useSolve`, store, formatters, factories.
- Produces: `<SolutionTable result={SolveResult} />`, `<CompareStrip result={SolveResult} />`, `<Notices result={SolveResult | undefined} error={ApiError | null} />`.

Behaviour (§8): columns and badges exactly as §8; display labels: family `column→Column`, `two_block→Two-block`, `pinwheel→Pinwheel`, `guillotine→Guillotine`, `optimized→Optimized`; stack `Column`/`Interlock`; upright `H→Upright`, `W→On side`, `L→On end`. Clicking a header sorts (toggle asc/desc, `aria-sort`); default = solver order. Rows are `<tr aria-selected>`; ArrowUp/ArrowDown move selection when the table has focus; Enter/click selects. Pattern filter chips (toggle buttons with `aria-pressed`), view-only; if selected row is filtered out select the first visible. Compare checkbox per row, max 3, 4th disabled with `title="Compare up to 3 solutions"`. Notices: `hidden_by_underhang > 0` → "N solutions hidden by the underhang limit" + button "Adjust underhang" that focuses `#limit-underhang-length` (id fixed by T19); `search_complete === false` → "Some patterns hit the search limit, so a better arrangement may exist."; zero solutions → list each infeasible reason in plain words: NO_FIT "The case doesn't fit on the pallet in this orientation (even with the allowed overhang).", CASE_TOO_TALL "The case is taller than the space allowed above the pallet.", LAYER_TOO_HEAVY "A single full layer would exceed the weight limit.", ALL_HIDDEN_BY_UNDERHANG "Every arrangement was hidden by the underhang limit." prefixed with the orientation label. API error → "Couldn't calculate: <message>". When results change and `selectedKey` is not present, select `solutions[0].solution_key`.

- [ ] **Step 1: Failing tests** with factories: sort by cube % desc then asc; keyboard ArrowDown moves `aria-selected`; filter hides Pinwheel rows and reselects; 4th compare disabled; hidden-by-underhang notice + button focuses `#limit-underhang-length`; **shows infeasible reasons** (CASE_TOO_TALL text present, table absent); selection defaults to first row.
- [ ] **Step 2–4:** FAIL → implement → PASS; lint/tsc.
- [ ] **Step 5: Commit** — `feat(web): solution table, filters, compare strip, notices`

---

### Task 21: 3D viewer and PNG

**Role:** frontend-engineer
**Files:** Create `web/src/three/instances.ts`, `web/src/components/Viewer3D.tsx`, tests `instances.test.ts`, `Viewer3D.test.tsx`; Modify `App.tsx`

**Interfaces:**
- Consumes: store (`selectedKey`), `useSolve` data, `Inputs`.
- Produces: `toInstances(solution: Solution, pallet: {length_mm; width_mm; height_mm}, caseHeightMm: number, visibleLayers: number): { a: Float32Array; b: Float32Array }` — column-major 4×4 matrices (16 floats per case) in metres, three.js axes: X = pallet length (centred: `x_mm + dx_mm/2 − L/2`), Z = pallet width (`y_mm + dy_mm/2 − W/2`), Y = up (`pallet.height + (layer − 0.5)·h`); scale (dx, h, dy)/1000; layer i uses `layer_sequence[i]`. `captureCanvasPng(): string | null` (data URL of the viewer canvas, `null` if absent), exported from `Viewer3D.tsx`. `<Viewer3D solution inputs />`.

Behaviour (§8): `<Canvas gl={{ preserveDrawingBuffer: true }}>`; one `InstancedMesh` per layer type (unit box geometry, `instanceMatrix` from `toInstances`; edges via `Edges` from drei or a line-segments instanced outline); pallet = box at `y ∈ [0, pallet.height]`; overhanging cases tinted (any case extending past the pallet edge); `OrbitControls`; view buttons 3D/Top/Front/Side (Top/Front/Side switch to an orthographic camera); layer slider `1..layers` (`aria-label="Visible layers"`); WebGL unavailable (`!window.WebGLRenderingContext` or canvas `getContext('webgl2')` null) → message "3D view needs WebGL, which isn't available in this browser."; `?debug=1` mounts drei `<Stats />`.

- [ ] **Step 1: Failing tests:** `toInstances` count = `cases_per_layer × visibleLayers` split by layer type; a known placement maps to the exact translation; **`toInstances handles negative coords`** (placement x −10 mm → translation x = (−10 + dx/2 − L/2)/1000); jsdom render shows the WebGL fallback message.
- [ ] **Step 2–4:** FAIL → implement → PASS; lint/tsc.
- [ ] **Step 5: Browser check:** dev servers as in T19, browser tool at 1280×800: canvas present, layer slider changes the instance count (read via a `data-instances` attribute on the canvas wrapper), screenshot saved to scratch and referenced in the report. Fallback ruling as T19.
- [ ] **Step 6: Commit** — `feat(web): instanced 3D pallet viewer with view presets and layer slider`

---

### Task 22: Top bar — projects, share links, PDF/PNG

**Role:** frontend-engineer
**Files:** Create `web/src/components/TopBar.tsx`, `web/src/components/ProjectsDialog.tsx`, tests `TopBar.test.tsx`, `share-flow.test.tsx`; Modify `App.tsx` (startup: read `location.hash`)

**Interfaces:**
- Consumes: T17–T21 (`captureCanvasPng`, api, store, share).

Behaviour (§8, §6): editable project name; **New** (`newProject(current unit)`; clears hash); **Open** (dialog listing `listProjects()`, newest first; click loads via `getProject` → `loadProject`); **Save** (no project → `createProject`; else `updateProject` with `version`; 409 → banner "This project was changed in another tab." with buttons "Reload" (getProject) and "Save as copy" (createProject with name + " (copy)")); **Share link** (`encodeShare({schema_version:1, solver_version: result.solver_version, unit_system, inputs, sel: selectedKey})` → `navigator.clipboard.writeText(location.origin + location.pathname + hash)` → toast "Link copied"); **PDF** (`downloadReport({project_name, unit_system, inputs, solution_key: selectedKey, snapshot_png_base64: captureCanvasPng()})` → download `pallet-report.pdf`); **PNG** (download `captureCanvasPng()` as `pallet.png`); **unit toggle** (`imperial`/`metric` segmented control, `aria-pressed`). Startup with `#s=`: `decodeShare` → ok: `enterShared` + banner "Shared view — Duplicate to edit" with **Duplicate** (createProject {name: "Copy of shared view", unit_system, inputs} → `exitShared` → `history.replaceState` without hash → `loadProject`); malformed → banner "This share link couldn't be read, so a new project was opened." and `newProject`. After first result in shared mode: `shared.solverVersion !== result.solver_version` → notice "This link was made with solver vX; results may differ slightly."; `requestedSel` absent from solutions → select top + notice "The shared arrangement is no longer available, so the best arrangement is shown." Save/inputs disabled in read-only; Share/PDF/PNG stay enabled.

- [ ] **Step 1: Failing tests:** Save create → update → 409 banner; Open lists and loads; Share copies a URL whose hash decodes to current state (mock clipboard); **share link fallbacks** (malformed hash → new project + banner; different solver_version → notice; missing `sel` → top selected + notice); Duplicate posts project and clears read-only; PDF calls `downloadReport` with the selected key.
- [ ] **Step 2–4:** FAIL → implement → PASS; lint/tsc.
- [ ] **Step 5: Commit** — `feat(web): projects, share links with read-only mode, PDF/PNG export`

---

### Task 23: End-to-end test, dev runner, README

**Role:** test-writer
**Files:** Create `e2e/package.json`, `e2e/playwright.config.ts`, `e2e/tests/slice1.spec.ts`, `README.md`; Modify `Makefile` (`dev`, `setup-e2e`, `e2e`), `.gitignore` (`e2e/node_modules/`, `e2e/test-results/`, `e2e/playwright-report/`)

- [ ] **Step 1:** `e2e/package.json` with `@playwright/test@^1.64` devDependency; `npm install` there; `npx playwright install chromium`.
- [ ] **Step 2:** `playwright.config.ts`: chromium only, `baseURL: 'http://127.0.0.1:5173'`, `webServer: [{ command: 'cd .. && env -u PYTHONPATH PALLETOPT_DB=$(mktemp -d)/e2e.db uv run uvicorn palletopt_api.main:app --host 127.0.0.1 --port 8765', url: 'http://127.0.0.1:8765/api/health', reuseExistingServer: false, timeout: 120_000 }, { command: 'cd ../web && npm run dev -- --host 127.0.0.1', url: 'http://127.0.0.1:5173', reuseExistingServer: false, timeout: 120_000 }]`, `use: { trace: 'retain-on-failure' }`.
- [ ] **Step 3:** `slice1.spec.ts` (criterion 7): load `/` → starter result table shows a first row with `50` cases/pallet and a "Proven optimal" badge; change case length to `15` (imperial) → table updates (wait for response); select the second row → `aria-selected`; canvas element visible; click Share → read clipboard (grant `clipboard-read`/`clipboard-write`) → open the URL in a new page → banner "Shared view" visible, inputs disabled, the same row key selected (`aria-selected` row text matches); click PDF → `page.waitForEvent('download')` → suggested filename `pallet-report.pdf` and file starts with `%PDF-`. Assert zero console errors across the test (collect `page.on('console')` errors and `pageerror`).
- [ ] **Step 4:** Makefile: `setup-e2e` (`cd e2e && npm ci && npx playwright install chromium`), `e2e` (`cd e2e && npx playwright test`), `dev` (runs uvicorn with `--reload` on 8765 and `npm run dev` in `web/` together; stops both on Ctrl-C, e.g. `trap 'kill 0' INT; ... & ... & wait`); `setup` also runs `setup-e2e`.
- [ ] **Step 5:** `README.md`: what it is (one paragraph), prerequisites (uv, Node 22+), `make setup`, `make dev` → http://localhost:5173, `make test`, `make lint`, `make e2e`, `make bench`, the `PYTHONPATH` note, repo layout, link to the spec and plan.
- [ ] **Step 6:** Run `make e2e` → 1 passed. Run `make test && make lint` → all green.
- [ ] **Step 7: Commit** — `test(e2e): slice 1 end-to-end flow; dev runner and README`

---

### Task 24: Final verification (main session only)

- [ ] **Step 1:** Fresh gate in the worktree: `make setup && make lint && make test && make bench && make e2e`; record outputs in the ledger.
- [ ] **Step 2:** Manual FPS check (§1 criterion 6): `make dev`, open `http://localhost:5173/?debug=1`, case 61 × 41 × 30 mm on GMA 48×40 (≥ 10,000 cases), orbit for 10 s, read the Stats panel; record fps and a screenshot. < 30 fps → open a fix task (instancing/edges) before sign-off.
- [ ] **Step 3:** Clean-room check: `grep -rni "tops" solver api web/src e2e README.md` returns nothing product-facing.
- [ ] **Step 4:** Whole-branch review (requesting-code-review skill) against the spec; resolve Critical/Important findings via fix tasks.
- [ ] **Step 5:** Report to Tyler: what shipped, verification evidence, rulings list, and the merge question (merge `feat/slice-1` into `main` only on Tyler's "merge").

---

## Not in this plan

- **Spec §15 items** (partial top layers, multi-dimension/soldiered/diagonal/staggered patterns, pads/slipsheets/caps, clampability, double-stack views): deliberately out of slice 1.
- **Product review "automated FPS assertion"**: declined in spec §16 (headless WebGL is software-rendered); manual check in Task 24.
- **Owner gates:** none for slice 1 (local only). Merge to `main` waits for Tyler.
- **Next plans** (one spec → plan → build cycle each, §2):
  - Phase 2 — Product-in-case: primary packages into shipcases, case-style wall allowances, case-size sweep ranked by pallet efficiency, staggered round-container patterns.
  - Phase 3 — Mixed-SKU pallets: automatic layer/column builder with quantities and crush/heavy-bottom rules, manual 3D editor.
  - Phase 4 — Vehicles + stacking strength: trailers/containers, double-stacking, optimize-to-vehicle, McKee BCT with environmental derating and safety factor.
  - Phase 5 — SaaS platform: auth, orgs, Stripe billing, hosted short share links, deployment, telemetry (adds nullable `owner_id`/`org_id`).
  - Phase 6 — Integrations: API keys, CSV/Excel import, robotic palletizer export, ERP/WMS connectors.
