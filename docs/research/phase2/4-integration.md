# Phase 2 (Product-in-case design) — Integration Analysis + Performance Spike

Read-only analysis against `pallet-optimizer-slice1` @ `1a6ae8c` (feat/slice-1). No repo files modified.

## Part 1 — Integration analysis

### 1.1 What Phase 2 actually adds, in solver terms

Phase 2 is a **two-stage optimization composed on top of the existing single-SKU solve**:

1. **Packing stage (new):** pack N primary packages (cuboid or cylinder, as a bounding box) into a
   candidate case interior, for a sweep of candidate case sizes (inside dims), each with a
   wall-allowance → outside dims.
2. **Pallet stage (existing, reused as-is):** for each candidate case (now itself a "Case" in slice-1
   terms, with outside L×W×H and total weight = tare + N×product weight), run the *existing*
   `solve()` to rank cases-per-pallet. This is the loop the "case-size sweep ranked by resulting
   pallet efficiency" language in the roadmap (spec §2) describes.

So the pallet half of Phase 2 does **not** need a new solver algorithm — it's `pipeline.solve()`
called once per candidate case. The new work is almost entirely the *product-into-case* packing
and the *sweep/ranking* orchestration around repeated solver calls.

### 1.2 New solver module(s) vs. changes to existing ones

**New module(s), under `solver/src/palletopt_solver/`:**
- `caseopt.py` (or `productpack.py`) — product→case packing. For cuboid products this is the same
  layer-search machinery as `pipeline.py`'s layer search (raster points, `column`/`two_block`/
  `pinwheel`/`guillotine`), but on a 3D box (product footprint × case interior, with layering by
  interior height) rather than a pallet footprint. **Strong reuse opportunity:** `raster.py`,
  `basic.py` (column/two_block), `fiveblock.py`, `guillotine.py` are all footprint-agnostic (they
  take `Lc, Wc, a, b` ints, no pallet-specific concept) — Phase 2 should call them directly for the
  case-interior packing rather than duplicating. This argues for **generalizing the name/location**
  of the layer-search primitives (today implicitly "pallet layer search") into a container-packing
  module that both the pallet stage and the case stage import identically. Concretely: extract the
  upright/footprint/container helpers already shared via `limits.py` (`container_dims`,
  `upright_footprint`) and `pipeline._layer_search` into a reusable `layer_search(Lc, Wc, a, b, ub,
  share, exact_phase) -> (layouts, proven_optimum, complete)` free function, used by both
  `pipeline.solve` (pallet) and the new case-packing module (product-in-case). Right now
  `_layer_search` is a private function in `pipeline.py` (pipeline.py:87-157) — making it public/
  reusable is a small, low-risk refactor.
- `staggered.py` — the new "staggered pattern for round containers" family (roadmap line, spec's
  not-in-slice-1 list §15 explicitly excludes "staggered patterns" from slice 1, confirming it's new
  in Phase 2). This is a genuinely new geometric family: for circular/cylindrical product footprints,
  offset alternate rows by half pitch. It is not expressible by the existing rectangle-only families
  (`basic.py`, `fiveblock.py`, `guillotine.py` all assume axis-aligned rectangles / raster points for
  rectangles). It needs its own raster/placement logic (hex-ish packing of circles in a rectangle) —
  genuinely new math, can't reuse `raster.py`'s rectangle raster points.
- `caseallowance.py` or extend `units.py` — inside↔outside dimension conversion given a wall
  allowance (e.g. "3 mm wall" per side, or per-panel allowances for corrugated case styles). Small,
  pure arithmetic module.

**Changes to existing modules:**
- `models.py` (today: solver/src/palletopt_solver/models.py) needs new entities: `Product` (cuboid/
  cylinder, dims, weight), `CaseStyle`/`WallAllowance`, and a new `Inputs.mode` value (e.g.
  `"product_in_case"`) alongside the existing `"single_sku_case"` (models.py:78, `mode:
  Literal["single_sku_case"]` — this literal must become a union, which is itself the contract
  versioning question, see 1.4). `Case` (models.py:30-43) currently has no "derived from a product
  packing" provenance; Phase 2 either reuses `Case` as the pallet-stage input unchanged (good — it's
  already decoupled from where the case geometry came from) or adds an optional nested field
  recording the chosen case-style sweep result for round-tripping in the UI/report. Favor the
  former: keep `Case` exactly as-is for the pallet stage, and introduce a new top-level `Inputs`
  variant whose solve path produces a `Case` before invoking the same pallet logic. This is the
  cleanest seam.
- `limits.py` (problem-size guards) must generalize: today `check_problem_size` (limits.py:186-230)
  assumes one `Case`/`Pallet` pair. Phase 2 needs analogous bounds for (a) products-per-case
  (`MAX_PRODUCTS_PER_CASE_LAYER`/`..._PER_CASE`, mirroring `MAX_CASES_PER_LAYER`/`_PER_PALLET`) and
  (b) the *sweep* itself needs a cap on candidate case count (see Part 2) to avoid an unbounded
  N×solve. `container_dims`/`upright_footprint` (limits.py:132-158) are already generic over "a box
  inside a box" — reusable verbatim for product-in-case (container = case interior, item = product).
- `pipeline.py` — `solve()` (pipeline.py:358-463) itself should **not** need to change for the
  product-in-case *pallet* stage, since it already takes a `Case` (outside dims + weight). It would
  gain a sibling entry point, e.g. `solve_case_sweep(request: ProductInCaseInputs) -> CaseSweepResult`
  in a new `sweep.py`, that (1) packs the product into each candidate case interior size, (2) builds
  a `Case` per candidate, (3) calls `solve()` (or a cheaper bound — see Part 2) per candidate, (4)
  ranks candidates by resulting pallet efficiency.
- `version.py` (`SOLVER_VERSION`) bumps when the new families/modules land, per the existing
  convention (spec §10's ortools-pin rule and pipeline.py:38 import of `SOLVER_VERSION`).

### 1.3 Risky couplings / files that will grow too large

- **`pipeline.py` (463 lines already, dense)** is the highest risk of becoming a 1,000+ line file if
  Phase 2 logic is bolted directly into `solve()` instead of a separate sweep module. Keep `solve()`
  untouched and put sweep orchestration in a new file that *calls* `solve()`.
- **`models.py` (204 lines)** risk: `Family` (models.py:17) is a closed `Literal` with 5 values; adding
  `staggered` means every consumer with an exhaustive `match`/`_FAMILY_ORDER` dict must be updated
  (`pipeline.py:44-50 _FAMILY_ORDER`, web's `schema.ts:8 familyEnum`, `store.ts` filters). This is a
  three-place fan-out (solver, API/contract, web) that's easy to miss one of — worth a repo-wide grep
  gate in the Phase 2 plan's review checklist.
- **`Upright` is case-specific today** (models.py:16, `Literal["H","W","L"]` driven off one case's own
  L/W/H). For *products* inside a case, the same upright concept is needed but for the product's
  geometry, and for *cylinders* "upright" partially collapses (a cylinder has rotational symmetry
  about its axis, so only axis-vertical-vs-axis-horizontal matters, not all 3 — a real simplification,
  but it means the product-upright enum can't just reuse `Upright` unchanged; it's closer to a
  2-valued orientation for cylinders and 3-valued for cuboids). This needs a distinct type rather than
  overloading `Upright`.
- **`schema-version`/`mode` coupling (models.py:76-139, `Inputs.mode: Literal["single_sku_case"]`)**:
  this is exactly the extension point the spec's whole-branch review anticipated (§16 "Architect C1"
  accepted: `schema_version` + `mode`, strict rejection). Good news: the mechanism already exists and
  is designed for this. The risk is *behavioral*, not structural — `models.Inputs._cross_field_rules`
  (models.py:83-139) is written assuming exactly one `case`/`pallet` pair; a `mode="product_in_case"`
  variant's cross-field rules (e.g. wall-allowance > 0, product fits inside case interior) must live
  in a sibling validator, not be grafted onto the existing one with branching `if self.mode ==
  ...` spaghetti. Cleanest: a `Union[SingleSkuInputs, ProductInCaseInputs]` discriminated on `mode`,
  matching how the contract files are versioned per-mode rather than per-schema-version-only.
- **Share-link fragment size (web/src/lib/share.ts:27-29, `encodeShare`)**: today the payload is one
  `Case` + one `Pallet` + `Constraints`, lz-string-compressed into a URL hash. Phase 2's
  product-in-case payload is bigger: `Product` + `CaseStyle`/wall-allowance + the sweep's selected
  candidate case + all the existing pallet/constraints fields, and potentially the *chosen* candidate
  index. This roughly doubles the JSON size pre-compression. lz-string gets ~50-60% compression on
  this kind of repetitive numeric JSON, and browsers cap URL length around 2000-32000 chars depending
  on browser (Chrome: ~32k, some proxies/older IE: ~2k safe limit). The existing single-SKU payload is
  small (a few hundred bytes compressed) so this hasn't mattered yet; Phase 2 should NOT also inline
  the full sweep *results* (tens-to-hundreds of candidates) into the share link — only the *inputs*
  (product, case-style/allowance, pallet, constraints) and the *selected* candidate index, then
  re-run the sweep server/client-side on load, exactly mirroring how `report.pdf` already re-solves
  rather than trusting client state (routes_solve.py:31-37, "never trusts client geometry"). This
  constraint should be made explicit in the Phase 2 spec's share-link section.
- **`api/src/palletopt_api/db.py` projects table** (`inputs_json TEXT NOT NULL`, db.py:22-31) stores
  the whole `Inputs` blob opaquely and is `mode`-agnostic already — this is good, no schema migration
  needed for new `mode` values; `_row_to_project` (routes_projects.py:25-30) already re-validates via
  `Inputs.model_validate_json` and 500s on an unrecognized schema, which is exactly the desired
  behavior for a mixed-version projects table. No ALTER TABLE needed for the inputs payload itself.
  A new nullable column would only be needed if Phase 2 wants to store sweep results separately from
  inputs (e.g. for fast reload without re-running the sweep) — if so, follow the spec's own
  precedent (§7: "Phase 5 adds nullable owner_id/org_id columns via ALTER TABLE ... ADD COLUMN") with
  e.g. a nullable `cached_sweep_json` column, invalidated whenever `inputs_json` changes.

### 1.4 Contract v2

Per spec §12, "a later phase adds `vN` files and never edits a committed earlier version." Phase 2
should add `docs/contract/solve-request.v2.example.json` + `solve-result.v2.example.json` (or more
precisely, `product-in-case-request.v1.example.json` since this is a new `mode`, not a bump of the
existing `schema_version=1` single-SKU contract — the existing files stay untouched, satisfied
automatically because `mode` is already the discriminator). The `api/tests/test_contract.py` pattern
(solve the example request ⇒ exactly the example result, excluding timings) extends straightforwardly
to a second example pair under a second `mode`. Web's `schema.ts` needs the mirrored zod schema; the
"either side drifting fails CI" contract test needs a matching contract test for the new mode.

### 1.5 API endpoints

Natural extension: `POST /api/solve` (routes_solve.py:21-28) already dispatches purely on the
pydantic `Inputs` model: since `mode` would become a discriminated union, the *same* endpoint can
accept either mode with zero route changes — FastAPI/pydantic do the dispatch. The sweep (many
candidate solves) is heavier than one solve, so consider a dedicated endpoint
`POST /api/solve/case-sweep` (or `/api/sweep`) returning a `CaseSweepResult` (ranked candidates list),
rather than overloading `/api/solve`'s single-`SolveResult` response shape — the response shapes
genuinely differ (one ranked list of cases × their best pallet solution, vs. one ranked list of pallet
solutions for one fixed case). `report.pdf` (routes_solve.py:31-63) would need a sibling for
product-in-case reports (new PDF content: product-in-case view + case-on-pallet view) — `report.py`
should gain a second builder function, not branch deeply inside `build_report`.

### 1.6 Web UI

- New top-level **mode tab** ("Single case" vs "Product in case") driving which input panel and
  which result view render — `App.tsx`/`state/store.ts` need a `mode` field in client state mirroring
  `Inputs.mode`, and the solve hook (`lib/useSolve.ts`) needs to call the right endpoint based on it.
- New **inputs panel**: product dims/shape (cuboid vs cylinder — a shape selector changes which
  fields show), case-style wall allowance (possibly per-panel, or one scalar), count of products per
  case (fixed) vs. "sweep" toggle (search many case sizes).
- New **candidate-case list**: a second table above/beside the existing solution table — candidates
  ranked by pallet efficiency, each expandable to its own cases-per-pallet detail (today's existing
  solution table, reused for the row once a candidate is selected).
- New **3D views**: (a) products packed inside one case (new `InstancedMesh` scene, reusing
  `three/instances.ts`'s instancing approach but at the product-in-case scale) and (b) case-on-pallet
  (nearly identical to the existing pallet 3D view, just swap "case footprint/height" source). The
  existing pallet 3D view code should be refactored into a mode-agnostic "boxes in a container" R3F
  component parameterized by box dims + container dims + placements, then reused for both levels
  (case interior and pallet) instead of writing a second bespoke 3D view.
- **Staggered pattern rendering**: circles, not rectangles — the existing `Rect`-based
  `three/instances.ts`/`three/edges.ts` likely assume rectangular footprints; cylindrical product
  rendering needs a cylinder mesh and non-rectangular placement data (center + radius, not x,y,dx,dy).

### 1.7 Risky coupling summary (ranked)

1. **`Family`/`Upright` closed literals fan out across 3 layers** (solver/contract/web) — highest
   risk of silent drift when adding `staggered`/product-orientation types.
2. **Share-link size** — must exclude sweep results, include only inputs + selection, or it will blow
   past safe URL-fragment limits once product-in-case payloads are in play.
3. **`pipeline.solve()` must stay a stable, unmodified seam** — the sweep's hundreds of calls into it
   per request are the Part 2 performance question; any change to `solve()`'s internal cost for
   Phase 2 reasons risks regressing the Phase 1 bench targets (§1 criterion 4) that are presumably
   still gated in CI.
4. **`Inputs.mode` becoming a discriminated union** touches every `Inputs.model_validate` call site
   (API, db row loader, web zod parse) — must be done once, consistently, not per-call-site branching.

---

## Part 2 — Performance spike (measured)

All runs: `cd .../pallet-optimizer-slice1 && timeout 120 env -u PYTHONPATH uv run python <script>`,
scripts under `.hermes/cache/scratch/phase2-research/spike/`, no repo files touched. Warm process
(solver import + one throwaway call before timed loop in effect, since each script runs dozens of
calls back-to-back). Tyler's Mac, single process unless noted.

### Setup
Product: 65×65×120 mm box (cylinder-as-bounding-box), two distinct orientations ("upright"
footprint 65×65 h=120; "on its side" footprint 65×120 h=65 — the square cross-section means a third
orientation is redundant, mirroring `pipeline._quantized_uprights`'s own dedup logic). Counts 6/12/24
products per case. For each count, every ordered 3D grid factorization `(nx, ny, nz)` with
`nx*ny*nz == count` (both orientations) → candidate case **interior** dims; +3 mm wall allowance per
side on each axis (+6 mm total) → outer case dims; case weight = 0.35 kg tare + count×0.5 kg product.
Pallets: GMA 48×40 (1219.2×1016×152.4 mm) and EUR‑1 (1200×800×144 mm). Each candidate case became a
full `palletopt_solver.Inputs` (`mode="single_sku_case"`, `allowed_upright=["H","W","L"]`,
`max_load_height_mm=1524`, `max_gross_weight_kg=1000`, zero overhang, no underhang/layer cap) and was
run through the **unmodified** `solve()`.

### Result 1 — raw candidate generation and full-solve timing (`spike_full_solve.py`)
- 114 distinct candidate case shapes generated (38 grid factorizations × 3 counts... actually counted
  directly: 6→10 factor-triples, 12→24, 24→36, ×2 orientations = 2×(10+24+36) = 140 before dedup by
  outer-dims key, 114 after — i.e. ~19% of raw grid×orientation combos already collapse to the same
  outer box even before cross-count/cross-pallet dedup). × 2 pallets = **228 (case, pallet) full-solve
  calls**, all accepted by the problem-size validator (0 rejected — these case sizes are well inside
  `MAX_CASES_PER_LAYER`/`_PER_PALLET`/raster limits).
- Full `solve()` time distribution over 228 calls: **min 0.01 ms, p10 0.06 ms, median 33.6 ms, mean
  78.3 ms, p90 282.5 ms, max 534.0 ms**. Grouped by product count: count=6 mean 157.0 ms (max 525.0
  ms, n=36), count=12 mean 91.4 ms (max 534.0 ms, n=72), count=24 mean 46.8 ms (max 514.9 ms, n=120).
  Lower counts skew slower per-call because fewer, larger cases per layer → fewer raster points →
  more of the budget goes to the (relatively) more expensive guillotine/five-block/exact phases
  relative to a trivial column count; many very-low-ms results are column-only layouts that hit an
  early `NO_FIT`/few-raster-point short-circuit.
- Sum over all 228 calls = **17.84 s** wall, single process, no dedup/caching applied.

### Result 2 — dedup: how many distinct pallet instances are there really?
Deduping on `(pallet, sorted(outer_l, outer_w, outer_h))` — the key that actually drives `solve()`'s
cost (it tries all 3 uprights regardless of which axis permutation the grid factorization happened
to produce) — the 228 raw calls collapse to **62 distinct (pallet, case-shape) instances** (73%
duplicate rate). Ignoring pallet entirely, there are only **31 distinct case shapes** shared across
both pallets. This confirms the task's premise: a case-size sweep's grid-factorization/orientation
enumeration produces heavy duplication at the footprint level, and `solve()` itself already dedupes
layer *layouts* for a single call (`pipeline._dedup_layouts`, pipeline.py:74-84) — but it has no
visibility across *separate* `solve()` calls, so that saving is currently unavailable to a sweep
unless the sweep layer does its own cross-candidate memoization.

### Result 3 — cheap bound vs. no-exact-phase vs. full solve (`spike_bound_vs_full.py`, n=62 deduped)
| Stage | Mechanism | Mean | Max | Sum (62) |
|---|---|---|---|---|
| Cheap bound | `raster.upper_bound()` summed over 3 uprights, closed-form, **no** raster-point generation, no layer search (limits.py-style O(1) arithmetic) | **0.030 ms** | 0.062 ms | 1.8 ms |
| No-exact solve | `solve(inputs, exact_phase=False)` — skips CP-SAT proof phase only | **23.45 ms** | 170.55 ms | 1,454.0 ms |
| Full solve | `solve(inputs)` (default, exact_phase=True) | **79.08 ms** | 548.69 ms | 4,903.0 ms |

- The cheap closed-form bound is **~2,600× cheaper** than full solve and **~780× cheaper** than
  no-exact solve. It cannot rank candidates on `cases_per_pallet` with full accuracy (it's a loose
  area bound before raster refinement, exactly as `limits.py`'s own docstring describes it), but it
  *is* monotonic enough to prune obviously-dominated candidates (e.g. a case shape whose bound is
  below another candidate's *achieved* count can be dropped without ever running `solve()` on it).
- No-exact solve (skip CP-SAT) matched full solve's `best cases_per_pallet` on **62/62 (100%)** of
  this sample — i.e. for this product/pallet combination, the CP-SAT proof phase changed zero
  rankings, only the `proven_optimal` flag. This matches the spec's own finding (§13: "the heuristic
  exceeded the exact optimum on 0 instances" and it under-shoots only on specific hard aspect-ratio
  instances like 42×26/9×4) — case-size-sweep candidates landing on "nice" dims (grid-factored boxes)
  are exactly the kind of instance where the heuristic alone is already optimal.

### Result 4 — process-pool parallelism (`spike_pool.py`, ≤4 workers)
- Serial baseline: 62 full-solve candidates, wall = 4.87 s (matches Result 3's sum closely once
  process-start overhead amortizes).
- 4-worker `ProcessPoolExecutor` on 124 candidates (the 62 deduped repeated twice, to get a sample
  large enough to amortize pool startup): wall = 3.84 s for 124 calls (sum of per-call CPU time =
  12.91 s, confirming real parallel overlap, not serialization).
- Implied speedup vs. naive serial-of-same-count extrapolation: **~2.5×** with 4 workers — well
  below the naive 4× because of (a) pydantic/NumPy/OR-Tools import cost paid once per worker process
  (not amortized across only 124 short calls) and (b) OR-Tools' CP-SAT phase itself using
  `num_workers=1` internally but still allocating threads/locks under contention. Expect speedup to
  improve toward ~3-3.5× for sweep sizes in the 100s (import cost amortizes further) but not to scale
  linearly past ~4 workers on a machine with contended cores.

### Result 5 — projected totals for 50/100/200-candidate sweeps
Using the **deduped-instance cost** (median ≈ 33.6 ms single-process from Result 1's full
distribution; mean 79.1 ms from the matched dedup sample in Result 3) and the measured dedup rate
(~62 distinct instances per ~228 raw grid×orientation×pallet candidates, i.e. **~27% distinct**):

| Sweep size (raw candidates) | Distinct after dedup (~27%) | Naive serial, full solve (mean 79 ms) | Naive serial, no-exact (mean 23 ms) | With dedup + 4-worker pool (~2.5×) |
|---|---|---|---|---|
| 50 | ~14 | 1.1 s | 0.3 s | ~0.44 s |
| 100 | ~27 | 2.1 s | 0.6 s | ~0.85 s |
| 200 | ~54 | 4.3 s | 1.2 s | ~1.7 s |

(These are linear extrapolations of the measured per-call means; real sweeps will vary with how
"nice" the grid factorizations are — count=6-style low-count/large-footprint candidates ran ~2× the
mean, so a worst-case sweep dominated by low counts could run ~1.5-2× these numbers.)

### Recommended strategy (measured, not speculative)
1. **Dedup first, always** — collapse candidates to distinct `(pallet, sorted case outer dims)`
   before calling `solve()` at all. This alone is the single biggest win (~3.7× fewer solver calls
   measured: 228→62) and costs nothing (pure Python dict/set dedup on floats rounded to the
   quantization grid).
2. **Cheap-bound prune second** — compute `raster.upper_bound()` summed over the case's allowed
   uprights (0.03 ms/call measured) for every deduped candidate; sort candidates by that bound
   descending; this is a valid upper bound on achievable `cases_per_pallet` so candidates whose bound
   is below the current best *achieved* count from cheaper/earlier candidates can be dropped without
   a full solve (branch-and-bound style). Given the 0.03 ms cost, run this for literally every raw
   candidate (not just the deduped ones) — it's too cheap to bother deduping first.
3. **No-exact-phase for the full ranking pass** — use `solve(inputs, exact_phase=False)` (23.45 ms
   mean, 3.4× cheaper than full) to rank *all* surviving deduped candidates; this matched full
   solve's top count on 100% of this measured sample. Reserve the exact CP-SAT phase (`exact_phase=
   True`, the extra ~56 ms mean) for only the **top-k** (e.g. k=5-10) candidates the user will
   actually see/select, to get `proven_optimal` flags on the ones that matter.
4. **4-worker process pool for the no-exact ranking pass** — measured ~2.5× wall-clock speedup; use
   it for the no-exact pass over all deduped candidates (where the per-call cost is high enough,
   ~23 ms, to be worth the IPC overhead) rather than for the top-k exact-phase pass (few enough calls
   that serial is simpler and the pool startup cost wouldn't pay for itself).
5. **Putting it together for a 200-raw-candidate sweep:** dedup → ~54 instances; cheap bound over all
   200 raw (≈6 ms total, negligible) to presort; no-exact solve over the ~54 deduped instances on a
   4-worker pool (≈54×23ms/2.5 ≈ 0.5 s); full exact-phase solve on the top 10 only (serial, ≈10×79ms
   ≈ 0.8 s). **Total ≈ 1.3-1.5 s** for a 200-candidate sweep — comfortably inside a "feels instant"
   budget and using the *existing*, unmodified `solve()`/`upper_bound()` entry points with zero new
   solver algorithm work for the pallet stage of Phase 2.
6. **Caching across requests**: because the dedup key is purely geometric (pallet dims + case outer
   dims, independent of which product/grid produced it), a process-lifetime LRU cache keyed on
   `(pallet_key_or_dims, case_l, case_w, case_h, case_weight)` would let repeat sweeps (e.g. the user
   tweaking the wall allowance slightly, which shifts the sweep's candidate set) reuse prior solves
   for any case-outer-dims that recur — likely a large win in the web app's debounced auto-solve UX
   pattern (§8), though not measured here (would need a running API process to exercise request-level
   caching; out of scope for a read-only solver-level spike).

---
