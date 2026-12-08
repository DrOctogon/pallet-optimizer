# Phase 4 Mixed Pallets — Implementation Plan

> **Status: done.** Merged to `main` on 2026-10-27 (`736e7b3`). Phase 4.1 (load balance) followed on 2026-10-29 (`5315a30`); its plan is in its spec, §4.

Spec: `docs/superpowers/specs/2026-10-26-mixed-pallet-design.md` (reviewed; triage §14). Binding rules: `.superpowers/sdd/2026-10-26-mixed-sku/global-constraints.md` and `implementer-contract.md`.
Executed subagent-driven: the Opus controller dispatches one Sonnet implementer per task and a separate Sonnet reviewer per task; fixes come back to the same implementer (resume) until approved. Implementers read **only their task section** below plus the spec sections it cites.

## Interfaces fixed up front (all lanes code against these)

### Solver internal types — `solver/src/palletopt_solver/mixed/geom.py` (Task C1)

All integers: lengths µm, weights mg. Frozen, slotted dataclasses; no pydantic inside the hot path.

```python
@dataclass(frozen=True, slots=True)
class Rect:            # deck coordinates, origin at a deck corner
    x: int; y: int; dx: int; dy: int
    def area(self) -> int: ...
    def overlap(self, other: "Rect") -> int: ...   # intersection area, 0 if disjoint

@dataclass(frozen=True, slots=True)
class Item:            # one case to place
    key: int           # unique within one build_mixed_pallets call (stable: assigned in SKU input order, then case order)
    sku_index: int     # index into inputs.skus
    dx: int; dy: int   # footprint in the SKU's harvested orientation (Placed may swap them = 90° in-plane turn)
    dz: int            # height in the SKU's chosen upright
    weight: int        # mg
    top_only: bool

@dataclass(frozen=True, slots=True)
class Placed:
    item: Item
    rect: Rect         # rect.dx/dy equal (item.dx, item.dy) or swapped

LayerKind = Literal["full", "partial", "mixed", "top"]

@dataclass(frozen=True, slots=True)
class LayerPlan:
    kind: LayerKind
    height: int                       # max placed dz (C3)
    placements: tuple[Placed, ...]    # EMISSION ORDER (becomes build_order); never re-sorted geometrically
    def weight(self) -> int: ...
    def footprint_area(self) -> int: ...
    def flush(self) -> tuple[Placed, ...]: ...   # placements with item.dz == height

@dataclass(frozen=True, slots=True)
class SkuLayer:        # skulayer.py output for a placeable SKU
    sku_index: int
    upright: str       # "H" | "W" | "L"
    n: int             # cases per full layer
    rects: tuple[Rect, ...]   # slice 1 layer_a in µm, in solve()'s order
    dz: int; weight: int      # per case
    family: str; proven_optimal: bool

@dataclass(frozen=True, slots=True)
class Unplaceable:
    sku_index: int
    reason: Literal["TOO_TALL", "TOO_HEAVY", "FOOTPRINT_TOO_LARGE", "FOOTPRINT_TOO_FINE"]
    qty: int
    detail: str        # metric sentence, spec §8.1

@dataclass(frozen=True, slots=True)
class Budget:          # per-request pallet limits, integers
    deck_l: int; deck_w: int
    usable_h: int            # max_load_height − pallet height
    payload: int             # max gross − pallet weight (mg)
    min_support_ppm: int     # round(min_support_frac × 1e6)
    crush_limit: tuple[int | None, ...]   # mg per sku_index; None = no limit
```

A pallet under construction is `list[LayerPlan]` bottom-up (z is the cumulative height). Pallets are `list[list[LayerPlan]]`.

### Module functions (owner task in brackets)

```python
# placers.py [S1]   pure; items placed in the given order; both in-plane rotations tried (unrotated first) unless dx == dy
def extreme_point(deck_l: int, deck_w: int, items: Sequence[Item]) -> tuple[list[Placed], list[Item]]
def max_rects(deck_l: int, deck_w: int, items: Sequence[Item]) -> tuple[list[Placed], list[Item]]
PLACERS: dict[str, Callable] = {"extreme_point": extreme_point, "max_rects": max_rects}

# skulayer.py [S2]
def classify_and_harvest(inputs: MixedPalletInputs, *, executor: Executor | None = None
                         ) -> tuple[list[SkuLayer | Unplaceable], bool]   # one entry per SKU in input order; bool = pool_degraded
def harvest_job(payload_json: str) -> str    # top-level, picklable; JSON in/out (pool job)

# stacking.py [S3]
def support_ok(lower: LayerPlan, upper: LayerPlan, min_support_ppm: int) -> bool
def crush_loads(layers: Sequence[LayerPlan]) -> list[list[int]]      # mg resting on each placement, same shape as layers/placements
def can_add(pallet: Sequence[LayerPlan], layer: LayerPlan, budget: Budget) -> bool   # height, payload, support, crush, top-only-closed
def density(layer: LayerPlan) -> Fraction                            # weight / footprint_area

# layers.py [S4]
def full_layer(sku: SkuLayer, deck_l: int, deck_w: int) -> LayerPlan          # kind "full", rects as harvested
def partial_layer(sku: SkuLayer, rem: int, deck_l: int, deck_w: int) -> LayerPlan   # spec §5.4 compound key
def height_bands(items: Sequence[Item], tol_ppm: int) -> list[list[Item]]
def pack_bands(bands, placer: str, budget: Budget, *, kind: LayerKind) -> list[LayerPlan]   # centred (C6)
def centre(layer: LayerPlan, deck_l: int, deck_w: int) -> LayerPlan

# plans.py [S4]
PLAN_ORDER = ("separate", "mixed/extreme_point/0.15", "mixed/max_rects/0.15", "mixed/extreme_point/0", "mixed/max_rects/0")
def separate_plan(skus: Sequence[SkuLayer], qty: Sequence[int], budget: Budget, *, top_only: Sequence[bool]) -> list[list[LayerPlan]] | None   # None = abandoned (MAX_PALLETS); top_only per R10
def mixed_plan(skus, qty, budget, *, placer: str, tol_ppm: int, top_only: Sequence[bool]) -> list[list[LayerPlan]] | None
def assign_first_fit(layers: Sequence[LayerPlan], budget: Budget) -> list[list[LayerPlan]] | None
def run_portfolio(skus, qty, budget, *, top_only: Sequence[bool]) -> tuple[str, list[list[LayerPlan]], list[dict]]   # (plan name, pallets, plans_tried)

# builds.py [S5] / build.py [S5]
def build_mixed_pallets(inputs: MixedPalletInputs, *, executor: Executor | None = None) -> MixedPalletResult
```

Implementers may add private helpers; changing any signature above needs NEEDS_CONTEXT to the controller.

### Wire format

Spec §4.1/§4.2 verbatim. Web code validates with zod mirrors. The real contract files `docs/contract/mixed-pallet-{request,result}.v4.example.json` are generated in Task A1 from the solver (criterion 11's three SKUs); until then the web lane uses the hand fixture from W1, which A1 replaces with the generated file in the same commit that adds a zod-parse test of it.

## Waves and tasks

| Wave | Tasks (parallel within a wave) | Depends on |
|---|---|---|
| 1 | C1 solver models/limits/geom · W1 web schema/store/hook · W2 CSV parser | — |
| 2 | S1 placers · S2 skulayer · S3 stacking · T1 oracle · W3 order grid · W4 mixed viewer | C1 (S*, T1); W1 (W3, W4); W2 (W3) |
| 3 | S4 layers + plans · W5 results panel | S1–S3; W1 |
| 4 | S5 builds + build_mixed_pallets · W6 integration (dispatch, share, projects, exports) | S4; W3–W5 |
| 5 | A1 API route + projects + contracts · M-bench | S5 (+T1 green) |
| 6 | A2 PDF · W7 wire to real API (contract swap, App tests) | A1 |
| 7 | E1 e2e · D1 visual pass | all |
| 8 | Final gate · whole-branch reviews (solver, API, web) · merge question | all |

Each task: implementer → reviewer (code-reviewer profile, reads the task section, the spec sections and the diff; runs the tests and lint) → fix rounds until APPROVED. Reports go to `.superpowers/sdd/2026-10-26-mixed-sku/task-<ID>-{report,review}.md`.

---

## C1 — Mixed wire models, limits, internal types (backend-engineer)

**Files (create):** `solver/src/palletopt_solver/mixed/{__init__,models,limits,geom}.py`, `solver/tests/mixed/{__init__,test_models,test_geom}.py`.
**Spec:** §4.1, §4.2, §4.4, C9.
- `models.py`: `MixedSku`, `MixedConstraints`, `MixedPalletInputs`, `MixedPalletResult` and every nested result model exactly as §4.2 (names: `MixedSummary`, `LowerBound`, `PalletBuild`, `SkuCount`, `MixedLayer`, `MixedPlacement`, `SkuTotal`, `UnplaceableSku`, `PlanTried`, `MixedMeta`). Own `_Wire` base (`extra="forbid", frozen=True`), reuse slice 1 `Pallet` and `Upright`.
- Validators per §4.1 with explicit `loc`s via `ValidationError.from_exception_data` (copy the pattern from slice 1 `models.py`); `sku_id` regex `^[A-Za-z0-9 ._/-]{1,40}$`; duplicate ids; `allowed_upright` non-empty, no duplicates; Σ qty ≤ `MAX_TOTAL_CASES`; raw bound (§4.4) ≤ `MAX_PALLETS`; load height > pallet height; max gross > pallet weight. Bounds read from `limits.py` constants (A-M4).
- `limits.py`: `MAX_SKUS = 150`, `MAX_TOTAL_CASES = 20_000`, `MAX_PALLETS = 2_000`, `POOL_MIN_SKUS = 8`, `raw_lower_bound(inputs) -> int` (pure, O(SKUs), integer µm/mg with exact ceil). Docstring: "initial values from research 4; M-bench confirms".
- `geom.py`: the dataclasses above with `area`, `overlap`, `weight`, `footprint_area`, `flush`.
- `__init__.py` re-exports the public models, `limits`, and (later) `build_mixed_pallets` — leave a `# build_mixed_pallets added by S5` comment, do not stub it.
- Tests: every validator path and its `loc`; raw bound worked numbers (criterion 1 order: volume 60 × 0.03 m³ = 1.8 m³ ÷ (1.2192 × 1.016 × 1.374 = 1.70201 m³) → 2; weight 720 ÷ 1475 → 1; raw = 2); `Rect.overlap` cases (disjoint, edge-touching = 0, contained, partial); `flush` with a 15%-shorter case.
- **Do not** touch `palletopt_solver/__init__.py` or any frozen module.

## W1 — Web schema, store, API client, hook (frontend-engineer)

**Files (create):** `web/src/lib/mixedSchema.ts` (+test), `web/src/lib/mixedApi.ts` (+test), `web/src/lib/mixedDefaults.ts`, `web/src/state/mixedStore.ts` (+test), `web/src/lib/useMixedPallet.ts` (+test), `web/src/test/mixedFixtures.ts` (hand-written request + result fixture for criterion 11's three SKUs: X 400×300×250 10 kg ×4, Y 400×300×250 8 kg ×4, T 300×200×150 1 kg ×2 top-only → 1 pallet, build B1 × 1, layer 0 mixed 8 cases, layer 1 top 2 cases; geometry plausible, totals consistent).
**Spec:** §4.1, §4.2, §8 (tool switch bullet), §7.
- zod mirrors of the v4 request/result (strict objects), types exported via `z.infer`.
- `mixedApi.ts`: `postMixedPallet(inputs, signal)` and `postMixedReport(inputs, unitSystem, buildIds|null)` following `caseApi.ts` (ApiError, 4xx no retry, 422 detail passthrough).
- `mixedStore.ts` (zustand, like `caseStore.ts`): rows (UI strings per cell + parsed values), pallet, constraints, unit-system-independent canonical values in mm/kg, selected build id, visible layer count, `toInputs()` returning `MixedPalletInputs | {errors}`.
- `useMixedPallet()` copies `useCaseDesign`'s debounce/isCurrent/abort/placeholder and `useLongRunning`; it must accept an `enabled` flag (criterion 8's Build-button fallback).
- `mixedDefaults.ts`: starter order (criterion 11's three SKUs), GMA pallet, 1524 mm / 1500 kg / 0.75.
- Do **not** edit App.tsx, TopBar.tsx, share.ts, projectDispatch.ts (W6 owns them).

## W2 — CSV/TSV parser and writer (frontend-engineer)

**Files (create):** `web/src/lib/orderCsv.ts` (+ `orderCsv.test.ts`). Pure TS, no DOM, no dependency.
**Spec:** §8 "Paste and import" (all five bullets), P-C1/P-C2 triage.
- `parseOrderText(text, {unitSystem}) -> {rows: ParsedRow[], unknownColumns: string[], missingColumns: string[], bareUnits: boolean, errors: CellError[]}` where each `CellError = {row: number (1-based data row), column: string, message: string}`; numeric values returned canonical (mm, kg); `ParsedRow` carries raw strings for the grid too.
- `writeOrderCsv(rows, unitSystem) -> string` (BOM, CRLF, explicit-unit headers, RFC 4180 quoting); `templateCsv(unitSystem)` with the header and two sample rows.
- Orientation cell accepts `this side up`/`H`, `any`/`any side up`/`HWL`, or a list like `H,W` (quoted) / `H W`; top_only accepts `yes/no/true/false/1/0/y/n/x/blank`.
- Tests (each a named case): quotes with embedded comma and doubled quotes, CRLF, LF, BOM, trailing empty lines, `;` + decimal comma, tab + decimal comma, `,`-delimited with `12,5` in an unquoted cell → becomes an extra column → reported, `1.234,5` rejected, bare headers → `bareUnits`, `_in`/`_lb` conversion (exact: 1 in = 25.4 mm, 1 lb = 0.45359237 kg), missing `qty` column, unknown column listed, writer→parser round trip for metric and imperial.

## S1 — Placers (backend-engineer)

**Files (create):** `solver/src/palletopt_solver/mixed/placers.py`, `solver/tests/mixed/test_placers.py`. **Spec:** §5.2; interfaces above.
- Extreme point and max-rects (best short side fit, Jylänki 2010) exactly per §5.2; deterministic tie-breaks stated in docstrings (extreme point: lowest y, then lowest x, then unrotated before rotated; max-rects: best short-side fit, then best long-side fit, then lowest y, then lowest x, then unrotated).
- Tests: no overlap and inside the deck for 500 seeded random item lists per placer (overlap checked with `Rect.overlap`, never trusted); criterion 3's 8 cases fit one layer with both placers; rotation used only when needed; square items never duplicated as rotated candidates; a named max-rects split regression (a free rect fully containing another after a split is pruned; a placement that intersects two free rects splits both); emission order equals placement order. Sabotage: break the pruning, show the overlap test fails.

## S2 — Per-SKU harvest and classification (backend-engineer)

**Files (create):** `solver/src/palletopt_solver/mixed/skulayer.py`, `solver/tests/mixed/test_skulayer.py`. **Spec:** §5.1 step 2 (all four bullets), §4.4 per-SKU bullet, criterion 6; reference pattern `solver/src/palletopt_solver/vehicle/load.py` (`_floor_inputs`, `_passes_problem_size`, `_dispatch_solve_jobs`).
- Exactly the spec's per-upright check → one `solve()` over surviving uprights → classification order `TOO_HEAVY`, `FOOTPRINT_TOO_FINE`, then `solve()` reasons. Budget formula with the largest side. Drop solutions whose upright height > usable height.
- `detail` sentences: metric versions of §8.1 (the web rebuilds its own).
- Pool: when distinct SKUs ≥ `POOL_MIN_SKUS` and `executor` given: ordered `executor.map(harvest_job, payloads)` + `zip(strict=True)`; `BrokenProcessPool` → serial, degraded flag True.
- Tests: criterion 1 SKU A → n = 10, two_block, proven, rects equal a direct `solve()` `layer_a`; criterion 6 four reasons (1300 × 1100 × 200 → FOOTPRINT_TOO_LARGE; 300 × 200 × 1500 H-only → TOO_TALL; 1,600 kg case → TOO_HEAVY; 10 × 10 × 10 mm H → FOOTPRINT_TOO_FINE); **1000 × 1 × 500 H+W placeable with upright W, n = 2**; **500 × 500 × 100 H+L → upright L, n = 24**; pool vs serial equal (use a real `ProcessPoolExecutor(2)` in the test, created by the test); broken pool fallback (fake executor raising `BrokenProcessPool`). Sabotage: switch to the `height × 1.5` budget, show the n = 24 test fails.

## S3 — Stacking rules (backend-engineer)

**Files (create):** `solver/src/palletopt_solver/mixed/stacking.py`, `solver/tests/mixed/test_mixed_stacking.py`. **Spec:** C3, C4, C5, §5.3.
- `support_ok`: for every placement in `upper`, `Σ overlap with lower.flush()` × 1e6 ≥ `min_support_ppm` × area (exact integers).
- `crush_loads`: top-down transfer exactly per §5.3, integer mg; largest-remainder rule (remainder to the largest overlap, ties lowest rect.y then rect.x); per-layer totals conserved exactly.
- `can_add(pallet, layer, budget)`: cumulative height ≤ usable_h; total weight ≤ payload; `support_ok` against the current top (deck if empty); crush on the would-be stack (each placement's load ≤ its SKU limit); refuses if the current top layer has kind "top".
- `density` as a `Fraction`.
- Tests: hand-drawn layouts — exactly 75% passes, 74.99…% fails; a short case below gives no support; rotated rects; column stack of 5 identical full layers → bottom case load = 4 × case weight; **S-I1 counterexample** (one upper case over flush A of A,B → A gets all, B 0); a three-layer stack with uneven loads conserves mg; top-only top refuses another layer. Sabotage: count non-flush cases as support, show a test fails.

## T1 — Independent result oracle (test-writer)

**Files (create):** `solver/tests/mixed/oracle.py`, `solver/tests/mixed/test_oracle_selfcheck.py`. **Spec:** criterion 5 only (plus §4.2 for field meanings, C3, C4, §5.3 crush formula). **Do not read** `mixed/stacking.py`, `layers.py`, `plans.py` or `builds.py` — write from the spec.
- `check_result(inputs: MixedPalletInputs, result: MixedPalletResult) -> list[str]` returning human-readable violations (empty = valid), working on the **wire** result (mm floats → re-quantize with `units.q`/`qw`), checking every item of criterion 5 including conservation and `build_order`. Crush recomputed independently with the §5.3 transfer using exact `Fraction`s (not integer mg) and allowing ≤ 1 mg per case of rounding.
- `test_oracle_selfcheck.py`: hand-built `MixedPalletResult`s — one valid (criterion 11), and one per violation type (overlap, out of deck, support 70%, non-flush support, crush, top-only below top, height, gross, density order, lost case, invented case, build_order out of order) — each must be reported. The property test over ≥ 200 seeded instances is added in S5 using this oracle.

## W3 — Order grid and paste/import dialog (frontend-engineer)

**Files (create):** `web/src/components/mixed/{OrderGrid,OrderImportDialog,OrderTotals}.tsx` (+ tests). **Spec:** §8 "Order grid", "Paste and import", "Accessibility"; P-I3, P-I4, P-I8 triage. Uses `mixedStore` (W1) and `orderCsv` (W2).
- Real `<table>`; one labelled input per cell (`aria-label="Row 3 Length (mm)"`); Orientation as a native select (This side up / Any side up / Custom… opening the three checkboxes); Max weight on top header with the tooltip text verbatim; Top only checkbox; row actions (duplicate, delete) as labelled buttons; Add row; count "N of 150 SKUs"; sticky header; blur validation; one polite live region "N rows have errors" + "Go to first".
- Dialog: Paste textarea and file input; Replace/Append radio; the in-dialog Replace confirm sentence verbatim; unknown-columns note; bare-units banner sentence verbatim (metric and imperial variants); missing-column stop message; focus trap and return focus to the opener.
- Buttons: Download template, Export CSV (use a local `downloadText` helper in the component; W6 moves it to `lib/download.ts`).
- Tests: Testing Library roles for every control; keyboard add/delete; blur-only validation (typing an invalid value announces nothing until blur); replace confirm cancel keeps rows; append adds; 150-row cap disables Add with the reason.

## W4 — Mixed 3D viewer (frontend-engineer)

**Files (create):** `web/src/three/mixedScene.ts` (+test), `web/src/components/mixed/{MixedViewer3D,MixedLegend}.tsx` (+tests). **Spec:** §8 "3D". Seam: `docs/research/mixed-sku/5-integration-seams.md` §3.5 (instances.ts/edges.ts signatures).
- `buildMixedScene(build, skuOrder, visibleLayers) -> {meshes: {skuId, colorIndex, matrices: Float32Array, count}[], edges, bounds}` pure (testable without WebGL): one instanced mesh per SKU in the build; per-instance scale = dx/dy/dz, translation = rect centre + z; colours per build (palette index by the SKU's position among the build's SKUs in input order, mod 12).
- `MixedViewer3D`: root `id="viewer3d"`; deck as the existing viewers draw it; layer slider (1..layers) driven by the store's visible-layer count; `topView` prop/state for build-list layer selection; hover tooltip SKU, name, dims, layer.
- `MixedLegend`: build's SKUs only, text SKU · name · cases, scroll above 12, the repeat note verbatim when > 12, selecting an entry highlights (others dimmed).
- Tests: scene counts/dims/z for the W1 fixture; 13-SKU build gives colour index 0 twice and the note; visible-layer slicing; cap respected; legend roles.

## S4 — Layers and plans (backend-engineer)

**Files (create):** `solver/src/palletopt_solver/mixed/{layers,plans}.py`, `solver/tests/mixed/{test_layers,test_plans}.py`. **Spec:** §5.1 steps 3–5, §5.3, §5.4, C2, C5, C6, C7; criteria 1–4.
- Exactly the interfaces above. Height bands per §5.1 step 4 (tol as ppm: 0 and 150_000); band items sorted area ↓, weight ↓, sku_index ↑, key ↑ before the placer; a mixed layer additionally weight-capped to `budget.payload`; normal vs top-only streams; centring rounds the offset down to whole µm.
- Layer ordering: density ↓, kind (full, partial, mixed), first placement's sku_index; first-fit per §5.3 (top-only layers second pass; pallet with a top layer closed).
- Separate plan: §5.4 k formula (k_h, k_w, k_c), partial layer by the compound key, placed on the SKU's last pallet when `can_add`, else new pallet; top-only SKUs k = 1.
- `run_portfolio` in `PLAN_ORDER`, abandoning any plan that would exceed `MAX_PALLETS`; selection per C2 (fewest pallets, fewest mixed layers, highest volume use, plan order); plans_tried entries `{"plan", "pallets", "abandoned"}`.
- Tests: criterion 1 (2 pallets: 5 full + 1 full; separate wins the tie), criterion 2 (exact 5 rects incl. the tie), criterion 3 (1 pallet, mixed), criterion 4 (pallets ≤ separate on 50 seeded orders), k with a crush-bound SKU (12 kg case, max on top 30 kg → k_c = 3), top-only SKU never under another layer, abandonment path (lower `MAX_PALLETS` via monkeypatch).

## W5 — Results panel (frontend-engineer)

**Files (create):** `web/src/components/mixed/{MixedSummary,BuildTable,BuildList,UnplaceableBanner,MixedNotices}.tsx` (+tests), `web/src/lib/mixedText.ts` (+test: every sentence builder). **Spec:** §8 "Results", "Build list", §8.1 (all), criterion 12.
- Summary line and the separate-strategy sentence verbatim; build table with the SKUs cell (top 3 + "+N") and a "PDF of this build" row action (calls a prop; W6 wires it); build list lines verbatim format, each a button that sets the store's selected layer + top view; unplaceable banner with §8.1 sentences rebuilt from numbers in the current unit system; over-cap 422 messages under the grid (driven by the hook's error, locs `["body","skus"]`); top-only pallets note; empty state with Paste/Template buttons.
- Tests against the W1 fixture and hand variants; imperial versions of every sentence.

## S5 — Builds and the public entry point (backend-engineer)

**Files (create):** `solver/src/palletopt_solver/mixed/{builds,build}.py`, `solver/tests/mixed/{test_builds,test_build_properties}.py`; edit `mixed/__init__.py` to export `build_mixed_pallets`.
**Spec:** §4.2 (all), §5.1 steps 1 and 6, §5.5, C8, C10; criteria 1–6, 9.
- `build_mixed_pallets`: validate → `classify_and_harvest` → units → `run_portfolio` → group into builds on integer values (canonical order z, y, x, sku_index) → B1… order (copies ↓, first pallet index ↑) → wire result (µm/1000, mg/1e6; ratios 6 dp) → `sku_totals`, `unplaceable` in input order, bounds §5.5, `summary`, `meta.timings_ms` (`harvest`, `plans`, `assemble`, `total`).
- `build_order` per §4.2.
- Tests: criteria 1, 2, 3, 6 end-to-end values; grouping identity; JSON-equality determinism pool vs serial (excluding timings); **property test**: ≥ 200 seeded instances (generator in `solver/tests/mixed/instances.py`, includes crush limits, top-only SKUs, multi-upright SKUs, tiny and huge SKUs) each checked with T1's `oracle.check_result` and criterion 4 (`pallets ≤` the separate plan's count from `meta.plans_tried`). Sabotage: drop the crush check in `can_add`, show the property test catches it; revert.

## W6 — Integration: dispatch, share, projects, exports (frontend-engineer)

**Files (edit):** `web/src/App.tsx`, `web/src/components/{ModeSwitch,TopBar}.tsx`, `web/src/lib/{share,projectDispatch,api}.ts` (as needed), create `web/src/lib/download.ts`, `web/src/components/mixed/MixedTool.tsx`, tests incl. `web/src/App.mixed.test.tsx`. **Spec:** §7, §8 (tool switch, exports), A-C2 triage; seams §3.1–§3.4.
- ModeSwitch third option "Mixed pallet"; AppBody third arm renders `MixedTool` (grid + pallet/limits + results + viewer + legend + build list); TopBar third arm: Share (v4 payload §7, 8,000 guard with the existing fallback copy), Save/Load/Duplicate (v4 project inputs), PDF (whole order) and per-build PDF, PNG — all gated by `isCurrent`.
- **handleHash exhaustive map** with a `never` check; unknown version → malformed-link banner.
- `download.ts`: extract the duplicated `triggerDownload`; update its existing callers in the same commit (TopBar, CaseActions) with no behaviour change (their tests stay green).
- Report lists the five dispatch points: touched / not needed.
- Tests: App-level open of v1, v2, v3, v4 share hashes and an unknown version; isCurrent through the parent (Phase 2 lesson); share v4 round trip and a 150-row payload length recorded in the report; Duplicate keeps v4 inputs.

## A1 — API route, projects, contracts (backend-engineer)

**Files:** create `api/src/palletopt_api/routes_mixed.py`, `api/tests/test_mixed_api.py`, `api/tests/test_contract_v4.py`; edit `api/src/palletopt_api/{main,models,routes_projects}.py`, `scripts/gen_contract.py`; generate `docs/contract/mixed-pallet-{request,result}.v4.example.json`; replace W1's hand fixture use in `web/src/lib/mixedSchema.test.ts` with a zod parse of the generated files (one web test file edit, coordinate in report).
**Spec:** §6, §7, A-I1.
- `POST /api/mixed-pallet` through one shared helper `run_mixed(app, inputs)` (pool + degraded swap as `routes_casedesign.py`), used later by A2.
- 422 shape: FastAPI default for pydantic errors; custom limit errors at `["body","skus"]`.
- Projects: union + `(4, "mixed_pallet")` dispatch; `vehicle_load` non-null with v4 → 422.
- Contract files generated by `gen_contract.py`; v1/v2/v3 files byte-identical (test asserts with git hashes as existing tests do).
- Tests: round trip; 422 locs (duplicate id, raw bound, Σ qty); project save/load/duplicate v4; old v1–v3 projects still load (existing tests green); degraded pool.

## M-bench — Measure and pin (backend-engineer)

**Files:** create `solver/tests/bench/mixed_instances.py`, `solver/tests/bench/test_bench_mixed.py`; may edit `mixed/limits.py` constants **only** with measured justification in the report (controller rules before commit if any limit drops).
**Spec:** criteria 7, 8; §4.4; §11; A-I2, A-I3, A-I5.
- Port the spike's six instances (generator from `~/.hermes/cache/scratch/p4-spike/`, seeds 1, 2, 3, 4, 777, 4242), plus: crush-limited instance, 150-SKU instance near 20,000 cases, a near-2,000-pallet low-repeat instance, and the worst legal request found by a short search (report how).
- Measure (warm, 4-worker pool like the API, and serial): solver wall time, pallets, bound ratio, mixed-layer count, result JSON bytes; and for the worst instance the end-to-end time via the running API (uvicorn on 8769) plus `JSON.parse` time in node.
- Pin ceilings: `pallets ≤ measured` per instance as regression ceilings (criterion 7); time ceilings 1.0 s / 5.0 s (criterion 8). `POOL_MIN_SKUS` from the measured serial-vs-pool crossover.
- If any target misses: stop, report NEEDS_CONTEXT with numbers (controller rules, as R11).

## A2 — Mixed PDF (backend-engineer)

**Files:** create `api/src/palletopt_api/report_mixed.py`, `api/tests/test_report_mixed.py`; edit `routes_mixed.py` for the report route. **Spec:** §9, §6 report row, P-I6, A-I7.
- Reuse `report.py` formatting helpers (`fmt_length`, `fmt_weight`, `_sanitize_text`, layer drawing style); page 1 inputs + summary + unplaceable; SKU table continues past 30 rows; one page per build up to 60, then the summary table of all builds and the note verbatim; per-layer top views with SKU ids, flush vs short shading; side elevation; the approximation footer verbatim; `build_ids` filter and 422.
- Tests: page counts (1-build order, 61-build synthetic order), text extraction for key sentences metric and imperial, `build_ids` filtering, unknown id 422, degraded pool. The controller renders sample PDFs with `pdftoppm` and checks them visually after review.

## W7 — Real-API wiring checks (frontend-engineer)

**Files:** tests and small fixes only. **Spec:** criterion 10, §8.
- Run the web against the real API (8769/5177), fix field mismatches found (zod strict parse of real responses), add a contract-parse test of the generated v4 result, add the Build-button fallback only if M-bench ruled it necessary.

## E1 — End-to-end (test-writer)

**Files:** create `e2e/tests/phase4.spec.ts` and fixtures `e2e/fixtures/order-8.csv` (BOM, CRLF, quoted comma, `_mm`/`_kg`), `e2e/fixtures/order-40.csv`. **Spec:** criteria 11, 12.
- Exactly criterion 11's journey and criterion 12's unplaceable-banner step; ports 8769/5177; run twice green; report product bugs found (don't work around them — report and stop).

## D1 — Visual pass (frontend-engineer)

Real-GPU screenshots at 1440 and 1024 px of: empty state, criterion 11 order, a 40-SKU order (legend scroll + repeat note), build-list layer selection top view, unplaceable banner, import dialog with bare-units banner. Fix layout issues in `App.css`/mixed components only; before/after shots to `~/.hermes/cache/scratch/p4-d1/`. The controller checks the shots.

## Final gate (controller)

`make setup lint test bench e2e` on 8769/5177, then frozen checks: v1/v2/v3 contract diff vs `b942b8a` = 0, frozen solver modules diff = 0, `SOLVER_VERSION` unchanged, clean-room competitor-name grep (same command as the Phase 3 gate, excluding `docs/research/`) = 0 hits. Then whole-branch reviews (solver, API, web) and the merge question to Tyler.
