# Pallet Optimizer — Phase 4 Design Spec: Mixed Pallets

Status: reviewed draft (2026-10-26). Tyler's scope questions timed out, so the defaults in §0.1 are adopted ("default, not your decision yet"). Three independent reviews (`.superpowers/sdd/2026-10-26-mixed-sku/reviews/p4-{architect,product,solver}-review.md`) are triaged in §14; awaiting Tyler's written-spec review. **Shipped: merged to `main` on 2026-10-27 (Phase 4). The §0.1 defaults stand as built; load balance was added in Phase 4.1 (`2026-10-27-mixed-balance-design.md`).**
Builds on: the slice 1 spec (`2026-10-21-pallet-optimizer-design.md`), the Phase 2 spec (`2026-10-22-case-designer-design.md`) and the Phase 3 spec (`2026-10-22-inner-cartons-vehicles-design.md`). Everything there still holds unless this spec says otherwise: the clean-room rule, units and quantization (integer µm/mg inside the solver), the one shared worker pool, the lint gate and the execution model.
Branch: `feat/phase-4-mixed-sku` (worktree `../pallet-optimizer-phase4`), cut from `feat/phase-3-inner-vehicles` at `b942b8a` (Phase 3 passed its final gate and awaits Tyler's merge decision; Phase 4 rebases onto `main` if Phase 3 merges first).
Research (internal): `docs/research/mixed-sku/1-algorithms.md`, `2-competitors.md`, `3-integration-spike.md`, `4-layer-builder-spike.md` (measured builder), `5-integration-seams.md` (file:line seam map). Spike code (throwaway, not committed): `~/.hermes/cache/scratch/p4-spike/`.

---

## 0. Decisions

### 0.1 Defaults adopted when the scope questions timed out (2026-10-26)

| # | Default |
|---|---|
| O1 | **Job:** an *order* (a list of SKUs with quantities) → the fewest pallets that hold it, and how to build each one. A third tool, **"Mixed pallet"**, next to "Pallet" and "Case design". |
| O2 | **Build style: flat layers.** Each SKU's best full single-SKU layers first; leftovers go into mixed layers. Every layer is flat; no free 3D placement. |
| O3 | **Rules enforced:** heavy layers lower (ordering), a per-SKU **max load on top** (crush limit), **top-only** SKUs, and a minimum **base support** (default 75%). "Keep a SKU together" is a natural result of full layers, not a separate rule. |
| O4 | **Ships in Phase 4:** solver + 3D, step-by-step **build list** (screen and PDF), **CSV paste and file import**, **share link** and **saved projects**. |
| O5 | **Later:** a manual drag-and-drop editor, mixed pallets on vehicles, several pallet types in one order, delivery-stop sequencing. |

### 0.2 Controller decisions (from research and spikes; reversible)

| # | Decision | Why |
|---|---|---|
| C1 | **Per-SKU full layer = slice 1 `solve()` unchanged** with `max_layers=1` and a one-case-height budget; take `solutions[0]`. | Same seam as Phase 3's vehicle floor (seams §1.3); proven-optimal layers for free; one solve per distinct SKU. |
| C2 | **Portfolio of candidate plans, best one returned:** mixed plans with the *extreme-point* and *max-rects* placers × height-band tolerance {0, 0.15}, plus a **"separate" plan** (each SKU on its own pallets), plus two support-aware **"stack" plans** (extreme-point and max-rects; R25, R28) that continue each pallet bottom-up by packing remainder cases only into the largest rectangle fully covered by the flush cases below, trying at most 6 case heights per layer. The stack plans run only when the order's remainder pool (cases left after full layers) is at most `STACK_MAX_REMAINDER_CASES` = 1,500; above that they are left out of `meta.plans_tried`. They are last in the fixed plan order, so they win only on a strictly better score. Pick fewest pallets, then fewest mixed layers, then highest volume use, then a fixed plan order. | No clean winner on either axis: placers split 3/6 vs 2/6 (spike), and with flush-only support (C3) tolerance 0 is better or tied on 10 of 12 placer × instance runs while 0.15 still wins on `random_20` (solver review S-C1, measured). Each plan costs ≤ 0.15 s at 60 SKUs, so running all is cheaper than guessing. The separate plan makes **"never worse than building each SKU on its own pallets"** a guarantee, not a hope. |
| C3 | **Support counts only flush tops.** A case on layer L+1 is supported only by the cases of layer L whose top is at layer L's top: the case's quantized height (µm) is exactly equal to the layer height, which is defined as the max quantized case height in the layer. Exact integer equality; no epsilon. | Correction to the spike, which counted every rect below. A shorter case in a 15%-tolerance band leaves an air gap and supports nothing. Measured effect: tol-0 plans unchanged, tol-0.15 plans +1.5% to +86% pallets (S-C1). |
| C4 | **Crush model: overlap-proportional load transfer.** Top-down, each case c carries `load(c)` (weight resting on it) and passes `T(c) = weight(c) + load(c)` to the flush cases f of the layer below in proportion to `area(c ∩ f)`, normalised over c's flush overlaps; non-flush cases carry 0. Every case's `load` must be ≤ its SKU's `max_load_on_top_kg`. (Exact definition §5.3.) | Replaces the draft's uniform-pressure average, which could report a false pass when an upper case sits over only one of several flush cases (S-I1, worked counterexample). Still O(overlapping pairs) per layer; equals the exact column-stack load `(layers above) × case weight` for identical full layers. It assumes rigid cases; the PDF and UI call it an approximation. |
| C5 | **Layer order = heavy first** by layer density (layer weight ÷ occupied footprint area), ties by SKU order; **assignment first-fit** in that order; top-only layers last. | Measured better than unit-weight ordering on 4/5 instances and better than best-fit on the two largest (spike §4). First-fit only appends to a pallet's top while walking one globally density-sorted list, so each pallet's density is non-increasing *by construction* (S-I2 proof). Switching to best-fit (spike: better on `warehouse_12`) breaks that proof and needs a ruling. |
| C6 | **Mixed layers are centred** on the pallet (bounding box of the layer's placements, rounded to whole µm), like slice 1's full layers. | Keeps the centre of gravity near the middle and lines up support between layers. Translation never changes a layer's fit. |
| C7 | **No overhang in mixed mode** (every case inside the pallet deck). Underhang is unconstrained. | A mixed overhang rule needs per-case edge checks; no research source asks for it in v1. |
| C8 | **Identical pallets are grouped** into *builds* with a copy count. | 60-SKU orders give hundreds of pallets, mostly identical full-layer pallets; grouping keeps the result, UI and PDF readable. |
| C9 | New wire format **mixed-pallet v4** (`schema_version: 4`, `mode: "mixed_pallet"`), a separate `_Wire` model tree in `palletopt_solver.mixed`. v1, v2 and v3 contract files stay byte-identical. | `schema_version` is the project union's discriminator; the next free value is 4 (seams §2.2). |
| C10 | A SKU that can't go on the pallet at all (too tall, too heavy, too big, too fine) is **reported as unplaceable with a reason**; the rest of the order is still built. | Same as Phase 3's per-load vehicle outcomes: one bad row never fails the request. |

### 0.3 Out of scope (Phase 5+)

Manual editing; custom-pallet create/delete inside the Mixed pallet tool (presets plus in-place pallet dimension edits only, ruling R19); mixed pallets on vehicles (C8 builds make this a clean follow-up via `UnitLoad`); several pallet types per order; delivery-stop or aisle sequencing; interlocked mixed layers; label-out orientation; overhang; column/super-item pairing for fragmented leftovers (spike risk 2); robot-specific build constraints.

---

## 1. Goal, users, success

**Users:** warehouse and logistics planners building multi-SKU orders; packaging engineers checking a rainbow pallet. **Goal:** paste an order, get the fewest stable, rule-abiding pallets and a build list a person can follow.

### Acceptance criteria

All geometry below uses the **GMA pallet** (1219.2 × 1016 × 150 mm, 25 kg), `max_load_height_mm = 1524` (1374 mm of load), `max_gross_weight_kg = 1500`, `min_support_frac = 0.75`, unless stated.

1. **Single SKU equals slice 1.** SKU A 400 × 300 × 250 mm, 12 kg, upright H, qty 60. Slice 1 gives 10 per layer (two-block, proven optimal; measured 2026-10-26), 5 layers per pallet. Result: **2 pallets**: build P1 = 5 full layers (50 cases, load height 1400 mm, gross 625 kg), build P2 = 1 full layer (10 cases, 400 mm, 145 kg); strategy `separate` (mixed plans tie, C2 tie-break). Every full layer's placements equal slice 1's `layer_a`.
2. **Remainder.** SKU A qty 55 → **2 pallets**: P1 as criterion 1, P2 = one partial layer of 5 A cases. The partial layer is the 5 placements of A's full layer nearest the pallet centre (C2 separate plan, §5.4), so it is 100% supported by the deck. This example is the **required tie-break regression**: the 5th and 6th nearest cases tie exactly (centre distance² 162,500 mm², both at y = 408 mm, x = 9.6 vs 809.6 mm), and the §5.4 key `(distance², y, x)` picks x = 9.6. The test pins the exact 5 rects, not just their count.
3. **Mixing saves a pallet.** SKU X 400 × 300 × 250 mm, 10 kg, qty 4 and SKU Y 400 × 300 × 250 mm, 8 kg, qty 4 (both upright H) → **1 pallet**, 1 mixed layer, 8 cases; strategy is a mixed plan; the separate plan would need 2.
4. **Never worse than separate.** For every request, `pallets ≤ pallets of the separate plan` (property test over the seeded bench generator, every instance).
5. **Rules hold on every result** (an independent oracle rebuilds the checks from the result alone; property test over ≥ 200 seeded instances including crush and top-only SKUs): no two placements overlap; every case is inside the deck; every case on layer ≥ 1 has ≥ `min_support_frac` of its footprint over flush-topped cases of the layer below (C3); every case's crush load ≤ its limit (C4); a top-only SKU appears only in the top layer of its pallet; load height ≤ limit; gross ≤ limit; within a pallet, layer density is non-increasing from the bottom except top-only layers (C5); **requested = placed + unplaceable per SKU** (no case lost or invented); placements' `build_order` is strictly increasing bottom-up and every supporting case precedes the cases it supports.
6. **Unplaceable SKUs.** A SKU 1300 × 1100 × 200 mm in an otherwise normal order → that SKU is listed with `FOOTPRINT_TOO_LARGE` and its qty; all other SKUs are built. Same for `TOO_TALL`, `TOO_HEAVY` (one case + pallet weight > max gross) and `FOOTPRINT_TOO_FINE`. Every reason except `TOO_HEAVY` applies only when **every** allowed upright fails (§5.1 step 2). Pinned case: SKU 1000 × 1 × 500 mm with uprights H and W is *placeable* (H is too fine, W gives 2 per layer; measured), so it must not be reported as unplaceable.
7. **Quality** (bench, `-m bench`): on the spike's six seeded instances (`random_8/20/40/60`, `warehouse_12`, `many_small_50`, generator moved into `solver/tests/bench/mixed_instances.py`), each instance's pallet count is **≤ the ceiling pinned by the measuring task** (§11, M-bench), which measures the shipped portfolio with flush support (C3) and the C4 crush model; the spike's §3 table is *not* a baseline (it predates C3). M-bench also adds a crush-limited instance where crush, not height or weight, sets a SKU's layers per pallet (S-I3). Bound ratio (pallets ÷ `lower_bound.value`) is reported per instance.
8. **Speed** (Tyler's Mac, warm process, shipped 4-worker pool): the 60-SKU / 3,684-case instance **≤ 1.0 s**; the worst legal request found by measurement (§4.4 limits, including a 150-SKU instance and a near-2,000-pallet low-repeat instance) **≤ 5.0 s**. These are solver times (`build_mixed_pallets` wall time). M-bench also records the end-to-end time (request → JSON parsed in the browser → first 3D frame) and result size in bytes for the worst instance; if end-to-end exceeds 3 s, the web switches from auto-run to an explicit "Build pallets" button above a measured case count (§8). **Measured 2026-10-27 (rulings R21, R23):** after the R21 speed-up (identical output, golden hashes) the worst legal request takes 3.41–3.52 s in the solver and 3.49–3.65 s end to end, so orders above 4,000 cases use the Build pallets button; smaller orders auto-run. If the worst legal request misses 5 s, the controller rules (as R11 in Phase 3) before the speed gate passes.
9. **Determinism.** Same request → JSON-equal result (excluding `meta.timings_ms`), with or without the pool, and across SKU-row order *only where the spec says order matters* (SKU order is a tie-breaker, so reordering rows may change ties — documented, tested once).
10. **Back-compat.** v1, v2, v3 contract files byte-identical; every earlier test green; old share links and projects open.
11. **End to end** (Playwright): switch to Mixed pallet → paste 3 rows (criterion 3's X, Y plus a top-only SKU T 300 × 200 × 150 mm, 1 kg, qty 2) → summary says **1 pallet** → the 3D shows three colours with a legend → the build list names layer 1 and layer 2 (T on top) → the build-list line for layer 2 selects that layer in the 3D → import a CSV file of 8 rows shaped like a real spreadsheet export (UTF-8 BOM, CRLF, a quoted name containing a comma, `_mm`/`_kg` headers) → results update → import a 40-row file → legend and build list render, and every SKU past the 12th is identifiable by its text label → share link opens the same view in a new page → save project, reload it → PDF downloads with a summary page and one page per build.
12. **Failure states are legible.** Invalid cells show inline errors (row and column named); an over-cap order shows the cap sentence (§9.1); unplaceable SKUs show a banner with the reason in words and the numbers; a CSV with unknown columns names them. Component tests for each; the e2e step is the **unplaceable-SKU banner** (a dropped SKU must be loud).

---

## 2. Scope

**In:** the mixed-pallet solver (`palletopt_solver.mixed`), `POST /api/mixed-pallet`, `POST /api/mixed-pallet/report.pdf`, mixed-pallet projects (v4) and share links (v4), the Mixed pallet tool in the web app (SKU grid with paste/CSV import, pallet and limits, results summary, build table, 3D with per-SKU colours and layer slider, build list), PDF, contracts, tests, bench, e2e.
**Out:** §0.3.

## 3. Clean-room rule

Unchanged from slice 1: no competitor code, data files, file formats or UI copy; names of competitors never appear in code, tests, docs, commits or UI. Algorithms come from the public literature cited in research 1.

---

## 4. Domain model (mixed-pallet v4)

### 4.1 Entities (`palletopt_solver/mixed/models.py`, own `_Wire`: `extra="forbid", frozen=True`)

```
MixedSku:
  sku_id: str               # 1–40 chars, [A-Za-z0-9 ._/-], unique in the order (case-sensitive)
  name: str | None          # ≤ 80 chars, display only
  length_mm, width_mm, height_mm: float   # 1–20000, as slice 1 Case
  weight_kg: float          # > 0, ≤ 10000
  qty: int                  # 1–20000
  allowed_upright: list[Upright]          # as slice 1 Case (default ["H"], no duplicates)
  max_load_on_top_kg: float | None        # ≥ 0; None = no limit
  top_only: bool = False

MixedConstraints:
  max_load_height_mm: float  # > 0, ≤ 20000 (slice 1 meaning: from floor, deck included)
  max_gross_weight_kg: float # > 0 (pallet weight included)
  min_support_frac: float = 0.75   # 0.5–1.0

MixedPalletInputs:
  schema_version: Literal[4]
  mode: Literal["mixed_pallet"]
  skus: list[MixedSku]       # 1–limits.MAX_SKUS (bound read from limits.py, not a literal)
  pallet: Pallet             # slice 1 model, reused
  constraints: MixedConstraints
```

Cross-field errors use `ValidationError.from_exception_data` with an explicit `loc` (seams §1.1): duplicate `sku_id` → `["skus", i, "sku_id"]` (the second occurrence); total qty over the cap → `["skus"]`; raw bound over the cap (§4.4) → `["skus"]`; load height ≤ deck height → `["constraints", "max_load_height_mm"]`; max gross ≤ pallet weight → `["constraints", "max_gross_weight_kg"]`.

### 4.2 Result

```
MixedPalletResult:
  schema_version: 4, mode: "mixed_pallet"
  summary:
    pallets: int                 # Σ copies
    builds: int                  # distinct builds
    cases: int                   # placed
    lower_bound: {volume: int, weight: int, value: int}   # value = max
    volume_used_frac: float      # Σ case volume ÷ (pallets × deck area × usable height)
    full_layers, mixed_layers: int    # counted per pallet (copies included)
    strategy: "separate" | "mixed"
    plan: str                    # e.g. "separate", "mixed/extreme_point/0.15"
    top_only_pallets: int        # pallets whose only layer is a top-only layer
  builds: list[PalletBuild]      # sorted: copies ↓, then first pallet index ↑
  sku_totals: list[{sku_id, requested, placed, unplaceable}]   # in input order
  unplaceable: list[{sku_id, qty, reason, detail}]   # input order
  meta: {timings_ms: dict[str, float], pool_degraded: bool,
         plans_tried: list[{plan: str, pallets: int | None, abandoned: bool}]}   # fixed plan order; abandoned plans have pallets null

PalletBuild:
  build_id: str          # "B1", "B2", … in the sorted order above
  copies: int            # ≥ 1
  load_height_mm, gross_weight_kg: float
  sku_counts: list[{sku_id, cases}]          # per pallet, input order
  layers: list[Layer]    # bottom-up

Layer:
  index: int             # 0 = on the deck
  kind: "full" | "partial" | "mixed" | "top"   # top = a top-only layer
  z_mm, height_mm, weight_kg: float
  placements: list[MixedPlacement]

MixedPlacement:
  sku_id: str
  x_mm, y_mm, z_mm, dx_mm, dy_mm, dz_mm: float   # deck origin at its corner; z from the deck top
  upright: Upright
  build_order: int       # 1-based within the build: layer index, then the placer's emission order within the layer (never a geometric re-sort)
```

Two pallets are the same build iff their layer sequences are equal placement-for-placement (sku, rect, upright, in canonical order: z, y, x, sku), compared on the internal integer µm/mg values before rounding to the wire shape. Reasons: `TOO_TALL`, `TOO_HEAVY`, `FOOTPRINT_TOO_LARGE`, `FOOTPRINT_TOO_FINE`; `detail` is the metric sentence of §8.1 (the web rebuilds the sentence from the result's numbers in the current unit system; `detail` is for the API and logs).

### 4.3 Orientation

A SKU's cases keep **one upright and one in-plane layout per SKU**: the one slice 1 picked for its full layer (C1). Mixed-layer placers may still turn a case 90° in plane (rotation about the vertical axis) — that never changes the upright. Remainder re-optimization is a later refinement (spike risk 3).

### 4.4 Problem-size limits (`mixed/limits.py`, measured constants with a "how measured" docstring)

- `MAX_SKUS = 150`, `MAX_TOTAL_CASES = 20_000`, `MAX_PALLETS = 2_000`.
- **Before search (model validator, O(SKUs), no solves):** SKU count and Σ qty; the **raw bound** `max(ceil(Σ all requested case volume ÷ (deck area × usable height)), ceil(Σ all requested case weight ÷ (max gross − pallet weight)))` over *every* SKU (placeable or not; deliberately pessimistic) > `MAX_PALLETS` → 422 at `["skus"]`. This is not `summary.lower_bound` (§5.5), which counts placeable cases only and is computed in the pipeline.
- **Per SKU and upright:** slice 1's `check_problem_size` on a padded single-layer `Inputs` built with **one upright at a time** (the `vehicle/load.py` `_passes_problem_size` pattern; seams risk 4). An upright that fails is dropped; the SKU is unplaceable (`FOOTPRINT_TOO_FINE`) only when every allowed upright fails. Never a 422.
- **During search:** a plan that reaches `MAX_PALLETS` is abandoned; if every plan does, 422 at `["skus"]`.
- The measuring task (§11) confirms the three values against criterion 8 and records the worst legal request; it may lower them (a spec amendment).

---

## 5. Solver design (`palletopt_solver/mixed/`)

```
mixed/
  __init__.py      # re-exports: MixedPalletInputs, MixedPalletResult, build_mixed_pallets, limits
  models.py  limits.py
  skulayer.py      # C1: per-SKU best layer via slice 1 solve(); unplaceable classification; JSON job fn
  placers.py       # extreme_point(), max_rects(): pure 2D, integer µm
  layers.py        # height bands, mixed-layer packing, centring (C6), partial layers
  stacking.py      # support (C3), crush (C4), density, can_add(pallet, layer)
  plans.py         # separate plan, mixed plans, assignment (C5), plan selection (C2)
  builds.py        # grouping into builds (C8), build_order, result assembly
  build.py         # build_mixed_pallets(inputs, *, executor=None) -> MixedPalletResult
```

Depends on slice 1 only (not casedesign, innerdesign or vehicle). No pools are created; `executor=None` runs serially (seams §1.2).

### 5.1 Pipeline

1. **Validate** (pydantic + §4.4).
2. **Per-SKU layers** (`skulayer.py`): for each SKU:
   - For each allowed upright u, build `Case(... allowed_upright=[u])` and padded `Inputs.model_construct(schema_version=1, mode="single_sku_case", case, pallet=request pallet, constraints=Constraints(max_load_height_mm = pallet.height_mm + 1.5 × max(length_mm, width_mm, height_mm), max_gross_weight_kg = 1e9, max_overhang 0/0, max_layers = 1))`. The budget uses the SKU's **largest side**, so no upright is cut by the padding (S-C3: `height_mm × 1.5` drops upright L for a 500 × 500 × 100 mm SKU and harvests 4 per layer instead of 24). Run `check_problem_size` on it; drop uprights that fail.
   - If none survive → `FOOTPRINT_TOO_FINE`. Otherwise one `solve(inputs, exact_phase=True)` with `allowed_upright` = the surviving uprights; take `solutions[0]` (`layer_a`, `upright`, `cases_per_layer` = n), after dropping solutions whose chosen upright's height exceeds the usable height (`max_load_height − pallet height`).
   - No solution left → reason from `meta.infeasible`, which `solve()` reports per upright: `FOOTPRINT_TOO_LARGE` if every surviving upright is `NO_FIT`, else `TOO_TALL`. `TOO_HEAVY` (one case + pallet weight > max gross) is checked first and is independent of upright. Classification order: `TOO_HEAVY`, `FOOTPRINT_TOO_FINE`, then the `solve()` reasons.
   - Through the pool when the number of distinct SKUs is ≥ `POOL_MIN_SKUS` (initial 8; M-bench measures the crossover and may change it), as a JSON-in/JSON-out top-level job fn dispatched with ordered `executor.map` and zipped back with `zip(..., strict=True)` (exactly `vehicle/load.py`'s seam; never `as_completed`). `BrokenProcessPool` → serial + `pool_degraded`.
3. **Units:** for each placeable SKU, `full = qty // n`, `rem = qty % n`. A full layer is `layer_a` (already centred by slice 1). Remainder cases carry the SKU's upright and the layer's case rect (dx, dy) plus in-plane rotation if allowed.
4. **Plans** (each pure, deterministic):
   - **separate** (§5.4).
   - **mixed/{extreme_point, max_rects}/{0, 0.15}**: full layers as slabs; remainders pooled, split into *normal* and *top-only* streams; each stream height-banded (sort by height ↓ then SKU order; a case joins the open band while `height ≥ anchor × (1 − tol)`); each band packed into successive layers by the placer (items sorted area ↓, weight ↓, SKU order, both in-plane rotations if allowed; a layer is weight-capped so it alone fits the pallet budget); layer height = tallest case in it; layer centred (C6). Then order and assign (§5.3).
   - **stack/{extreme_point, max_rects}** (R25, R28): full layers assigned as in the mixed plans; then each pallet is continued bottom-up, packing remainder cases into the largest rectangle fully covered by the current top layer's flush cases (deck for an empty pallet). At most 6 case heights are tried per layer, chosen by the largest total remaining footprint. Each layer passes `can_add` and keeps density non-increasing. Top-only remainders go last as one closing `top` layer per pallet.
5. **Select** (C2): fewest pallets → fewest mixed layers → highest `volume_used_frac` → plan order `separate, ep/0.15, mr/0.15, ep/0, mr/0, stack/ep, stack/mr` (the two stack plans only when the remainder pool ≤ `STACK_MAX_REMAINDER_CASES`, C2). Record every plan's pallet count in `meta.plans_tried`.
6. **Assemble** (`builds.py`): group pallets into builds, compute `build_order`, metrics, `sku_totals`.

### 5.2 Placers (`placers.py`)

Inputs: deck L × W (µm), items (id, dx, dy, may_rotate), output placed rects + unplaced ids; integer µm throughout; no overlap is an assertion in tests, not trusted.
- **Extreme point (bottom-left):** candidate points = deck corner + the top-left and bottom-right corners of every placed rect; for each item in order, the lowest-y then lowest-x candidate where it fits (either rotation, unrotated first); points deduplicated with a set.
- **Max-rects, best short side fit** (Jylänki 2010): free list of maximal rectangles; split and prune after each placement. The spike's split-formula bug (§1 item 2b) gets a named regression test.

### 5.3 Stacking, ordering and assignment

- **Support** (C3): for a case c on layer L+1, `supported(c) = Σ area(c ∩ f) / area(c)` over flush cases f of layer L (rects never overlap within a layer, so the sum is exact); must be ≥ `min_support_frac`. The deck supports layer 0 fully.
- **Crush** (C4): after a candidate layer is added on top, recompute loads top-down: the top layer's cases have `load = 0`; for each case c in layer L+1 with flush overlaps `o(c,f) = area(c ∩ f)` over flush cases f of layer L, each f receives `T(c) × o(c,f) / Σ_f' o(c,f')`, where `T(c) = weight(c) + load(c)`. Non-flush cases receive nothing (they are not touching). Fail if any case's `load > max_load_on_top_kg` (mg integers; the division is done in exact rationals or as integer mg with the remainder given to the f with the largest overlap, ties lowest y then x, so the total is conserved exactly). Support ≥ 50% guarantees `Σ o > 0`.
- **Density** = layer weight ÷ Σ footprint area of its cases. Normal layers (full, partial, mixed) are sorted by density ↓, then kind (full, partial, mixed), then SKU order of the first case; top-only layers are sorted the same way among themselves.
- **First-fit** (density non-increasing per pallet is a structural consequence; keep it — C5): each normal layer goes on the first open pallet (in opening order) where it passes height, gross, support and crush; else a new pallet. Then each top-only layer goes on the first open pallet whose top is not already a top-only layer and where it passes; else a new pallet. A pallet that has received a top-only layer is closed.

### 5.4 Separate plan

Per placeable SKU, in input order: `k = min(k_h, k_w, k_c)` with `k_h = floor(usable height ÷ layer height)`, `k_w = floor((max gross − pallet weight) ÷ (n × case weight))`, `k_c = floor(max_load_on_top_kg ÷ case weight) + 1` (∞ without a limit) — identical full layers stack in columns, so the bottom case carries `(k−1) × case weight`, which is what C4 gives; all integer µm/mg. `k = 1` for top-only SKUs. Worked: SKU A in criterion 1 has `k_h = floor(1374 ÷ 250) = 5`, `k_w = floor(1475 ÷ 120) = 12`, so k = 5. `full // k` pallets of k full layers, then one pallet with the rest of the full layers; the remainder becomes a **partial layer** — the `rem` placements of `layer_a` nearest the deck centre, sorted by the compound key `(squared distance of rect centre to deck centre in µm², y, x)` — a single stable key, not `sorted(key=dist)` (criterion 2 is the regression) — placed on that last pallet if it passes the checks, else on a new pallet. Support of a partial layer on the same SKU's full layer is 100% by construction.

### 5.5 Bounds

`volume = ceil(Σ placeable case volume / (deck area × usable height))`; `weight = ceil(Σ placeable case weight / (max gross − pallet weight))`; `value = max`. Computed after step 2 over placeable cases only (the §4.4 raw bound is a different, pre-search number). Shown as "at least N pallets".

### 5.6 Measured feasibility (spike, 2026-10-26, single process)

See research 4 §3–§6: 60 SKUs / 3,684 cases in 0.15 s per plan, 11,456 cases in 0.22 s, 0 violations, 0 unplaced, pallets 1.3–1.7× the volume bound on random orders, 3.5× on the adversarial many-small case. The solver review re-ran the six instances with C3 flush support (S-C1): tol-0 rows unchanged, tol-0.15 rows +1.5% to +86% (`many_small_50` extreme-point 14 → 26; `warehouse_12` max-rects 12 → 14). C4's overlap model and C6 centring are not yet measured; M-bench (§11) measures the shipped code before any ceiling is pinned.

---

## 6. API (`api/src/palletopt_api/routes_mixed.py`)

| Method & path | Body → response |
|---|---|
| `POST /api/mixed-pallet` | `MixedPalletInputs` → `MixedPalletResult`; uses `app.state.case_executor`; degraded-pool swap as `routes_casedesign.py` |
| `POST /api/mixed-pallet/report.pdf` | `{inputs: MixedPalletInputs, unit_system: "metric"\|"imperial", build_ids: list[str] \| null}` → PDF; re-builds server-side (never trusts client geometry) through the same `app.state.case_executor` and degraded-pool swap as the solve route (one shared helper used by both routes, with its own pool-degraded test). `build_ids` set → only those builds' pages (unknown id → 422 at `["body","build_ids",i]`) |

422s: pydantic paths pass through; limit failures at `["body", "skus"]` with the §9.1 sentence. Projects: `ProjectInputs` union gains `MixedPalletInputs`; `_INPUTS_MODELS_BY_SCHEMA_AND_MODE` gains `(4, "mixed_pallet")`; no DB migration (`inputs_json` is schema-agnostic). `project_vehicle` stays unused for v4 projects (vehicle_load must be null; 422 otherwise).

**Contracts:** `docs/contract/mixed-pallet-request.v4.example.json` / `mixed-pallet-result.v4.example.json` (criterion 11's three SKUs), generated by `scripts/gen_contract.py`; API round-trip and web zod parse tests. v1/v2/v3 files never edited.

## 7. Persistence and sharing

- Projects as above; Duplicate from a shared view sends the v4 inputs.
- **Share v4:** `{schema_version: 4, inputs, unit_system, view: {selected_build, visible_layers}}` in the existing lz-string `#s=` fragment; `SharePayloadV4` added to the union. The 8,000-character guard stays; measured 4,897 chars for 60 realistic rows (seams §3.3); the contract task re-measures the final shape at 150 rows and records the row count where the guard trips (the UI already falls back to "save the project instead").

## 8. Web app

- **Tool switch:** `ModeSwitch` gains "Mixed pallet"; `AppBody` and `TopBar` gain a third arm; own `useMixedStore`; `useMixedPallet()` copies `useSolve`'s debounce, `isCurrent`, abort and placeholder behaviour, plus `isLongRunning` → `LongSearchNotice`. **Every one of the five dispatch points** (App, TopBar, share union, projects dict, ProjectInputs union) is a checklist item in the plan (seams risk 10). **Dispatch point 1 is `AppBody.handleHash`'s `schema_version` `if`/`else`** (the code that already once ignored v2): it is rewritten as an exhaustive map `{1: 'pallet', 2: 'case', 3: 'case', 4: 'mixed'}` with a TypeScript `never` check, and an unknown version shows the existing malformed-link banner instead of falling into the pallet tool. App-level tests open a v1, v2, v3 and v4 hash.
- **Order grid** (new component): columns SKU, Name, Length, Width, Height, Weight, Qty, Orientation ("This side up" = H only / "Any side up" = H, W, L / custom under Advanced), **Max weight on top** (header tooltip: "The heaviest total weight this SKU's cases can safely carry stacked above them. Leave blank if there is no limit."), Top only. Add row, delete row, duplicate row; 150-row cap with the count shown. Sticky header row; the grid scrolls inside its panel. Cells validate **on blur**, not per keystroke; inline errors with `aria-describedby`, the row number and column in the message; one polite live region above the grid summarises "N rows have errors" with a "Go to first" button and updates at most once per blur. Totals line: SKUs, cases, total weight. "Export CSV" downloads the current order in the template format.
- **Paste and import:** "Paste rows" dialog (text as copied from a spreadsheet) and "Import CSV" (file). Parser is a small pure module with its own tests; no new dependency.
  - **Delimiter** detected from the header row: tab, then `;`, then `,` (first one present). **Decimals:** with `,` as the delimiter, numbers use `.`; with `;` or tab, a number may use `.` or `,` as its decimal separator (European spreadsheets write `;` files and paste tab text with `12,5`). A numeric cell containing both `.` and `,`, or any thousands separator, is an inline error ("Use a plain number like 12.5"), never guessed.
  - **Headers** matched case-insensitively against `sku, name, length, width, height, weight, qty, orientation, max_weight_on_top, top_only`; length headers may carry `_mm`/`_in`, weight headers `_kg`/`_lb`. Bare headers are read in the current unit system **and** show a banner: "No units in the header — read as millimetres and kilograms. Add _mm / _in and _kg / _lb to be explicit." Unknown columns are listed in a note and ignored; a missing required column (sku, length, width, height, weight, qty) stops the import with a message naming it; bad cells keep the row with inline errors.
  - **Replace or append** (choice in the dialog). Replace on a non-empty grid asks in the dialog: "Replace N existing rows with M rows from this file?"; Cancel leaves the grid untouched.
  - "Download template" and "Export CSV" always write explicit-unit headers in the current unit system (`length_mm`/`weight_kg` or `length_in`/`weight_lb`), comma-delimited, UTF-8 with a BOM, CRLF, and quoting where needed, so the app's own files always round-trip.
- **Pallet and limits:** the existing pallet picker; max load height, max gross; min support under Advanced.
- **Results:** summary line, e.g. "7 pallets (3 builds) · 1,240 cases · at least 5 pallets · 71% of usable volume · 2 mixed layers"; when `strategy = separate` and more than one SKU: "Each SKU on its own pallets — mixing didn't save a pallet." Build table: Build, Copies, Layers, Height, Gross, SKUs (top 3 + "+N"). Selecting a build drives the 3D and the build list. Each build row has a "PDF of this build" action (needed when an order has more than 60 builds, §9).
- **3D:** one `InstancedMesh` per SKU (seams §3.5), per-placement dims and z, the existing edge builder, deck drawn as today, layer slider over the build's layers. The viewer root keeps `id="viewer3d"` (only one tool's viewer is mounted at a time) so `captureCanvasPng` works unchanged. **Colours are per build:** the selected build's SKUs (in input order) take the fixed 12-colour palette in turn; a build with more than 12 SKUs repeats colours and the legend says "Colours repeat after 12 SKUs — use the labels or hover". **Legend** lists only the selected build's SKUs with text (SKU, name, case count), scrolls above 12 entries, and selecting a legend entry highlights that SKU's cases. Hover shows SKU, name, dims and layer. Instance cap = 50,000 per build (always met: one pallet ≤ 20,000 cases).
- **Build list:** per build, bottom-up: "Layer 1 · Full · 10 × A (400 × 300 × 250 mm)", "Layer 6 · Mixed · 3 × B, 1 × C", "Layer 7 · Top only · 2 × T"; copies noted ("Build B1 × 12 pallets"). **Each layer line is a button:** it sets the layer slider to that layer and shows it from above with the layers above it hidden, so the line is the checklist and the 3D is the placement guide. Printable via the PDF, which has a top view per layer.
- **Exports:** Share, Save, PDF, PNG (`captureCanvasPng` with the viewer at `#viewer3d`); all gated by `isCurrent`. The duplicated `triggerDownload` helper is extracted to `lib/download.ts` (seams §3.4).
- **Units:** imperial shows in/lb in the grid, summary, build list, every §8.1 sentence and the PDF.
- **Accessibility:** the grid is a real `<table>` with labelled inputs per cell; keyboard add/delete; dialog focus trap and return; errors linked; the legend never relies on colour alone (text labels).
- **Design:** existing tokens and type scale; the visual pass covers the new tool at 1440 and 1024 px.

### 8.1 Empty, no-fit and too-large states (§9.1 sentences)

- **Empty order:** "Add SKUs or paste rows from a spreadsheet to build pallets" with the Paste and Template buttons.
- **Unplaceable SKUs:** banner above the results: `TOO_TALL` "SKU K is 1,500 mm tall in its allowed orientations; the pallet allows 1,374 mm of load."; `FOOTPRINT_TOO_LARGE` "SKU K is 1,300 × 1,100 mm; the pallet deck is 1,219 × 1,016 mm and mixed pallets don't overhang."; `TOO_HEAVY` "One case of SKU K weighs 1,600 kg; the pallet allows 1,475 kg of load."; `FOOTPRINT_TOO_FINE` "SKU K is very small for this pallet (more than 1,200 would fit in one layer). Pack it into a larger case first — the Case design tool can size one." Each with "N cases not placed".
- **Over the caps (422 at `["skus"]`):** inline above the grid: "This order has N SKUs (limit 150)" / "N cases (limit 20,000)" / "needs at least N pallets (limit 2,000). Remove rows or reduce quantities and build the rest as a second order."
- **Top-only pallets:** when `top_only_pallets > 0`: "N pallets carry only top-only items (SKUs …). Unmark Top only to let them go lower."

## 9. Report (PDF, `report_mixed.py`, reusing `report.py` formatting helpers)

Page 1: inputs summary (pallet, limits, SKU table: id, name, dims, weight, qty, orientation, max on top, top only — continues on extra pages above 30 rows), results summary, unplaceable list. Then one page per build (at most 60 builds; beyond that the summary page lists every build in a table and a note says "Builds B61–B<n> are listed above; download a single build's PDF from the build table"): build id × copies, height, gross, SKU counts, the build list table, and a top-view drawing per layer (rects labelled with SKU id, flush vs short cases shaded differently), side elevation of the stack. A footer note on every build page: "Support and crush limits are checked with an approximate load model (rigid cases, weight shared by contact area). Centre of gravity and wrap/strapping are not assessed." Imperial/metric labels throughout.

## 10. Testing strategy

- **placers:** no overlap and in-deck on random items (seeded); max-rects split regression; extreme-point candidate set; rotation respects `may_rotate`; integer µm.
- **stacking:** support on hand-drawn layouts (flush vs short, exactly 75%, rotated cases); crush: column-stack identity, the S-I1 counterexample (one upper case over one of two flush cases must load only that one), mg conservation, non-flush cases unloaded; density ordering.
- **skulayer:** equals a direct slice 1 `solve()`; unplaceable classification for each reason; the multi-upright cases of criterion 6 (1000 × 1 × 500 mm H+W placeable) and S-C3 (500 × 500 × 100 mm H+L harvests 24, not 4); per-upright problem-size check always runs first (sabotage check); pool vs serial order.
- **plans:** criteria 1–4 and 6 by hand; separate plan's `k` vs brute force over k, including a crush-bound case; partial-layer selection with criterion 2's exact tie.
- **oracle:** criterion 5, written by the test-writer from the spec only (not from the implementation), ≥ 200 seeded instances; sabotage checks (break support, crush, top-only, conservation one at a time; the oracle must fail each).
- **builds:** grouping identity; `build_order` invariants; determinism pool vs serial.
- **bench (`-m bench`):** criterion 7 and 8 instances, worst legal request.
- **API:** contract round trip, 422 locs (raw bound, duplicate sku_id, unknown build_id), PDF page count incl. the >60-builds summary table and note (a synthetic order with 61 distinct builds), `build_ids` filtering, project save/load v4, Duplicate, old v1–v3 projects still load, pool degraded path for both routes.
- **Web:** zod parse of the v4 examples; CSV/TSV parser cases (quotes, commas in names, CRLF, BOM, empty lines, `;` delimiter with decimal commas, tab paste with decimal commas, mixed `.`/`,` rejected, bare-header banner, missing required column, template and Export CSV round trip); Replace confirm; grid validation and keyboard; paste/import replace vs append; store and hook (`isCurrent` through an App-level test); share v4 round trip + 150-row guard; viewer instancing per SKU (counts, dims, z, cap); per-build colours and the >12 legend note; build list text and layer-line selection; every §8.1 state; accessibility roles.
- **e2e:** `e2e/tests/phase4.spec.ts` for criteria 11 and 12.
- **Lint gate** at every commit; **TDD** with RED → GREEN and an edit-based sabotage check per task.

## 11. Execution model

As Phase 3: the Opus controller owns the spec, plan, reviews and rulings; Sonnet subagents (`claude-sonnet-5`) implement and review, each briefed with a role profile (backend-engineer for solver/API, frontend-engineer for web, test-writer for the oracle/e2e, code-reviewer for reviews). Order: contract task first (v4 models + example files + zod), then two lanes in parallel (solver → API; web against the contract), then **M-bench** (measure the shipped portfolio on the six instances plus a crush-limited, a 150-SKU and a near-2,000-pallet instance; pin criterion 7 ceilings; confirm §4.4 limits and `POOL_MIN_SKUS`; record end-to-end time and result bytes — controller rules if a target misses), integration, e2e, visual pass (real-GPU screenshots the controller checks), final gate (`make setup lint test bench e2e` + frozen checks), whole-branch reviews, merge question. Nothing touches a remote; git stays local.

## 12. Frozen files

Slice 1 solver modules, `casedesign/`, `innerdesign/`, `vehicle/`, and the v1/v2/v3 contract files are read-only for Phase 4. Reusing them is fine; editing them needs a controller ruling.

## 13. Risks

1. **Fragmented leftovers pack poorly** (spike: 3.5× bound on many-small). Mitigation: the separate-plan floor (C2), honest bound display; super-item pairing later.
2. **C3 flush support raises tol-0.15 pallet counts** (measured +1.5% to +86%). Mitigation: tolerance 0 is in the portfolio and unaffected; M-bench pins ceilings on the shipped code.
10. **Large results** (estimated 4–5 MB JSON for a near-cap low-repeat order). Mitigation: M-bench measures bytes and end-to-end time; explicit Build button above a measured size (criterion 8).
3. **Bulk top-only SKUs inflate pallets.** Mitigation: the §8.1 message with the count.
4. **Crush model is an approximation** (rigid cases, contact-area sharing). Mitigation: overlap-proportional transfer (C4) instead of a layer average, labelled "approximate" in the PDF and UI, never called conservative.
5. **Worst-case per-SKU solves** (150 tiny SKUs near slice 1's limits) could exceed 5 s. Mitigation: pool, measured in M-bench, R11-style ruling if needed.
6. **New SKU-grid UX has no precedent in the codebase.** Mitigation: its own tasks and tests; parser is pure and separately tested.
7. **Five dispatch points** can drift. Mitigation: plan checklist per task; App-level test opens a v4 share link and a v4 project.
8. **Share-link length at 150 rows** may exceed 8,000. Mitigation: measured in the contract task; the existing fallback copy.
9. **Stability beyond support and crush** (centre of gravity, tall narrow stacks) isn't assessed. Mitigation: centring (C6); stated in the PDF. **Update (Phase 4.1):** each build now reports its load centre-of-gravity offset, and an optional max off-centre limit is enforced at every layer (`2026-10-27-mixed-balance-design.md`). Tall narrow stacks are still not assessed.

## 14. Review triage (2026-10-26)

Reviews: `.superpowers/sdd/2026-10-26-mixed-sku/reviews/p4-{architect,product,solver}-review.md`. All three reviewers verified claims against the real code; the solver reviewer re-measured with real `solve()`.

| Source | Finding | Outcome |
|---|---|---|
| Solver (verification) | Criteria 1–3 numbers | **Confirmed exact** with real `solve()` and both placers. |
| Solver S-C1 | Flush support flips the spike's "tol 0.15 always wins"; fixed +10% ceiling already breached | **Accepted, measured.** Ceiling comes only from M-bench on shipped code (criterion 7); C2 rationale rewritten; §5.6 and risk 2 carry the numbers. |
| Solver S-C2 | Multi-upright problem-size check rejects placeable SKUs | **Accepted, measured.** Per-upright check, unplaceable only when every upright fails (§4.4, §5.1, criterion 6, tests). |
| Solver S-C3 | Harvest budget ambiguous; spike formula 6× worse | **Accepted, measured.** Exact formula with the largest side (§5.1). |
| Solver S-I1 | Uniform-pressure crush not conservative | **Accepted:** overlap-proportional load transfer (C4, §5.3) plus the counterexample test; labelled approximate. |
| Solver S-I2 | Density invariant is structural | Accepted: documented (C5, §5.3). |
| Solver S-I3 | Separate-plan `k` crush formula missing | Accepted (§5.4 formula, M-bench crush instance). |
| Solver S-I4 | Criterion 2 is a tie-break case | Accepted (criterion 2, §5.4 compound key). |
| Solver S-M1–M3 | Exact flush equality; build_order ties; ordered pool map | Accepted (C3, §4.2, §5.1). |
| Architect A-C1 | Pre-search bound needs placeability | **Accepted:** separate raw bound in the validator (§4.4); `summary.lower_bound` stays post-classification (§5.5). |
| Architect A-C2 | v4 share hash would fall into the pallet branch | **Accepted:** exhaustive version map with a `never` check, unknown → malformed banner, App tests for v1–v4 (§8). |
| Architect A-I1 | PDF route pool wiring unstated | Accepted: one shared helper for both routes, degraded test each (§6). |
| Architect A-I2 | No 150-SKU / 2,000-pallet bench | Accepted (criterion 8, M-bench). |
| Architect A-I3 | 4–5 MB results, no end-to-end budget | Accepted: criterion 8 is solver time; M-bench records bytes and end-to-end; Build button fallback (criterion 8, risk 10). |
| Architect A-I4 | Build identity unit domain | Accepted: integer µm/mg (§4.2). |
| Architect A-I5 | Pool threshold unverified | Accepted: `POOL_MIN_SKUS` measured in M-bench (§5.1). |
| Architect A-I6 | PNG `#viewer3d` dependency | Accepted: viewer keeps the id (§8). |
| Architect A-I7 | >60-builds PDF note untested | Accepted (§10 API tests). |
| Architect A-I8 | `plans_tried` for abandoned plans | Accepted: `{plan, pallets|null, abandoned}` (§4.2). |
| Architect A-M1 | Palette decorative at high SKU counts | Accepted with P-I1/P-I7: per-build colours and legend (§8). |
| Architect A-M2–M4 | Formula, unplaceable order, MAX_SKUS literal | Accepted (§5.1, §4.2, §4.1). |
| Product P-C1 | Decimal-comma / `;` files | **Accepted** with a stricter rule: no thousands separators, mixed styles are errors (§8). |
| Product P-C2 | Bare headers silently unit-dependent | **Accepted:** explicit-unit template/export plus a banner for bare headers (§8). |
| Product P-C3 | Build list not followable for mixed layers | **Accepted:** each layer line selects the layer in the 3D (§8, criterion 11). |
| Product P-C4 | E2E only covers the happy path | **Accepted:** spreadsheet-shaped CSV, a 40-row import, and the unplaceable banner as the e2e failure step (criteria 11–12). |
| Product P-I1, P-I7 | Colours and legend at scale | Accepted: per-build colours, text legend, repeat note (§8). |
| Product P-I2 | "Max on top" ambiguous | Accepted: "Max weight on top" plus tooltip (§8). |
| Product P-I3 | 150-row grid usability | Accepted: sticky header, error summary with "Go to first" (§8). Search **declined** for Phase 4 (150 rows, browser find works). |
| Product P-I4 | Destructive Replace | Accepted: in-dialog confirm (§8). |
| Product P-I5 | `FOOTPRINT_TOO_FINE` copy | Accepted: actionable sentence (§8.1). |
| Product P-I6 | PDF drops builds above 60 | Accepted: summary table lists all, plus per-build PDF (`build_ids`) (§6, §9). |
| Product P-I8 | Announcement flooding | Accepted: validate on blur, one throttled live region (§8). |
| Product P-M1 | Sentences follow the unit toggle | Accepted (§4.2, §8). |
| Product P-M2 | Export the entered order | Accepted: Export CSV (§8). |
| Product P-M3 | Browser-print fallback | **Declined:** the PDF is the printable path; avoids a second layout to maintain. |
| Product P-M4 | Show achieved support margin | **Declined** for Phase 4 (the rule is pass/fail; a margin display needs its own design). |
| Product P-M5 | "Split the order" not an action | Accepted: reworded (§8.1). |
| Product P-M6 | File import as a cut candidate | Noted; kept (it shares the parser with paste). |
