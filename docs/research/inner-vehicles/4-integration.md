# Lane 4: Codebase Integration + Measured Spike

Scope note (owner, mid-task): inner packs = folding carton only, either
**FIXED** (user-entered dims) or **DESIGNED** (units-per-inner x inners-per-case,
via `design_cases`). Vehicles hold **identical pallet loads only, single-high**,
plus a payload-weight check and a door-opening (W/H) check. Loose-case floor
loading is out of scope for this phase (§2c is one line only). Priority order
below follows the owner's: (2) vehicle floor-loading timings/counts, (3)
two-level sweep timing + pruning, then (1) integration and (4) UI/API, briefer.

All numbers below are real measured output from
`env -u PYTHONPATH uv run python <script>` in this repo, scripts under
`/Users/tylerkrebs/.hermes/cache/scratch/p3iv-research/spike/`. Machine: this
Mac, single run each (not median-of-3; see caveats inline).

---

## (2) Pallet footprints into vehicle floors via slice-1 `solve()`, unchanged

**Yes — works unmodified.** `solve()` (`solver/src/palletopt_solver/pipeline.py:358`)
only cares about `Inputs{case, pallet, constraints}`; nothing in it assumes the
"case" is a corrugated case or the "pallet" is a wood pallet. Mapping used:

| Vehicle role | slice-1 field |
|---|---|
| Vehicle floor L x W | `Pallet.length_mm / width_mm` |
| Vehicle floor (negligible height) | `Pallet.height_mm = 1.0` (model floor is `ge=1`, can't be 0) |
| Vehicle interior clear height | `Constraints.max_load_height_mm = interior_h + 1.0` (so `avail_h = max_load_height - pallet.height` = interior height) |
| Payload weight ceiling | `Constraints.max_gross_weight_kg` |
| Single-high only (owner scope) | `Constraints.max_layers = 1` |
| Pallet unit load footprint | `Case.length_mm / width_mm` |
| Unit load height | `Case.height_mm` (assumed 1500 mm single-tier) |
| Unit load weight | `Case.weight_kg` (assumed 500 kg) |
| Door-opening check | **not a solver field** — a post-hoc check (see below), since `solve()` has no concept of a loading door distinct from the overall envelope |

Script: `spike/vehicle_spike.py`. All 4 vehicles x 3 pallet footprints x
single-high, `allowed_upright=["H"]` only (no need for "W"/"L" — footprint
90-degree rotation within the floor is already explored by `two_block_layout`/
`five_block`/`GuillotineTable` inside one upright's layer search, not by
trying a different upright).

### Measured counts, timings, `check_problem_size` verdict

| Vehicle | Pallet | count/vehicle | time (ms) | proven_optimal | door_ok | `limits.py` |
|---|---|---:|---:|---|---|---|
| 20ft ISO (5898x2352, h2393) | GMA 1219.2x1016 | **10** | 3.3 | True | True | legal |
| 20ft ISO | EUR 1200x800 | **11** | 1.7 | True | True | legal |
| 20ft ISO | EUR 1200x1000 | **10** | 2.4 | True | True | legal |
| 40ft ISO (12032x2352, h2393) | GMA | **21** | 5.6 | True | True | legal |
| 40ft ISO | EUR 1200x800 | **25** | 3.4 | True | True | legal |
| 40ft ISO | EUR 1200x1000 | **22** | 5.4 | True | True | legal |
| 40ft HC (12032x2352, h2698) | GMA | **21** | 5.6 | True | True | legal |
| 40ft HC | EUR 1200x800 | **25** | 3.0 | True | True | legal |
| 40ft HC | EUR 1200x1000 | **22** | 5.0 | True | True | legal |
| US 53' trailer (16154x2489, h2743) | GMA | **30** | 35.8 | True | True | legal |
| US 53' trailer | EUR 1200x800 | **40** | 4.2 | True | True | legal |
| US 53' trailer | EUR 1200x1000 | **32** | 7.3 | True | True | legal |

Total solve time for all 12: **82.7 ms**. `check_problem_size`
(`solver/src/palletopt_solver/limits.py:186`) never rejects any of these —
estimated cases/layer tops out around 40, far under `MAX_CASES_PER_LAYER=1200`
(`limits.py:121`), so vehicle x pallet floor-loading is nowhere near the
problem-size ceilings built for single-SKU-case-on-pallet.

### Industry comparison and a real discrepancy found

- 20' container: got GMA=10, EUR-800=**11**, EUR-1000=**10** — matches the
  commonly cited "11 EUR / 10 1200x1000 in 20'" and a reasonable 10 GMA.
- 40' container: EUR-800=**25** matches "23-25 EUR in 40'" at the top of that
  range.
- **US 53' trailer: solver found GMA=30, not the textbook "26 GMA in 53'."**
  The industry number assumes a conventional single-orientation column load
  (`floor(636in/48in) x 2 = 26`); our solver's `two_block`/`five_block`/
  `guillotine` families search mixed-orientation layouts and found a genuine
  30-pallet packing (2489mm width fits 2x1219.2mm length-wise with headroom,
  16154mm length fits more rows than the naive 48"-pitch count assumes). This
  is not a bug — it is slice-1 solving the real combinatorial problem rather
  than reproducing a fixed convention — but it means the vehicle feature's
  output may read as "optimistic" vs. operator intuition and **should surface
  a plain-English note when the found count exceeds the simple-grid count**,
  or offer a "conventional column load only" option, so ops users aren't
  surprised the real floor plan looks different from habit.
- The reference "33 EUR in a 13.6m floor" is for a **different** (EU articulated
  trailer, ~13.6 m) vehicle not in the requested set of 4 — not tested here;
  flag to product as a 5th vehicle preset candidate if EU loads matter.

### (2c) Loose-case floor loading — one line (out of scope per owner)

A quick check (406.4x304.8x254mm case, H-only, single-high) against 40'HC and
53' trailer: `check_problem_size` estimates ~230-325 cases/layer, both legal
(`<1200`); not pursued further — out of scope this phase.

### Door-opening check — not solver math, needs new validation code

None of these candidates are solver-rejected on door width/height because
`solve()` has no such concept; door width/height (assumed 2340x2280mm for
20'/40' dry, 2340x2580mm for 40'HC, 2490x2590mm for the 53' trailer swing
door — repo has no canonical source for these, treat as placeholders to
confirm with product) must be checked **after** `solve()` returns, comparing
the unit load's two horizontal dims (either can go through first) and height
against the door clearance. This is new, small, pure code — a few lines next
to the vehicle request builder, not a solver change.

---

## (3) Two-level sweep timing (product -> inner carton -> shipping case)

Script: `spike/sweep_spike.py` (unbatched, 1 `design_cases()` call per
`(inner_count, case_count)` combo) and `spike/sweep_batched_spike.py` /
`spike/sweep_executor_spike.py` (batched + pooled variants). Product
100x50x200mm, inner counts `{2,3,4,6}`, case counts `{2..12}` (11 values).
E-flute board, GMA pallet, generic constraints throughout.

### Baseline: unbatched, reusing the inner design across case_counts (the
obvious first prune — the inner carton doesn't depend on case_count)

- 4 inner `design_cases()` calls (one per inner_count) + 44 outer calls
  (4 x 11) = **48 calls total** (not 88 — the naive "call per combo" count).
- **Total wall time: 23,434.5 ms** (~23.4 s) for all 48, single process, no
  executor.
- Inner-level calls alone: 9,835.6 ms for 4 calls (~2.0-3.1 s each).
- Outer-level calls: 13,596.4 ms for 44 calls; **huge variance per call**
  (2.1 ms to 1,205.3 ms) correlated with `case_count`'s divisor richness:
  primes (7, 11) -> 1 candidate, ~2-30 ms; highly composite (8, 12) -> up to
  14 candidates, 450-1200 ms. This mirrors `ordered_factorizations_count`
  (`casedesign/limits.py:23`) directly — more ways to factor `n` into
  `nx*ny*nz` means more raw candidates means more pallet solves.

### Where the time actually goes (meta.timings_ms)

`design_cases()` already reports a `solve` and `exact` phase split
(`casedesign/sweep.py:741` writes `timings["exact"]`). Two follow-up spikes
isolated the bottleneck:

1. **Batching `counts=[2,3,4,6]` into one call (`executor=None`) was SLOWER,
   not faster**: 14,389.5 ms vs. the sum of the 4 separate calls (9,835.6 ms).
   Why: batching exposes the full search space (42 raw -> 19 solved
   candidates) to the solve stage in one request; without a pool, `solve()`
   for ~19 candidates runs serially (`solve` phase alone: 11,056.7 ms) —
   `_solve_all` (`casedesign/sweep.py:534`) only dispatches to the executor
   when `len(jobs) > _POOL_MIN_JOBS=8` **and an executor was actually
   passed** (`casedesign/sweep.py:543`). `design_cases(..., executor=None)`
   (as both unbatched spike scripts called it) never gets that speed-up.
2. **Same batched call WITH a real `ProcessPoolExecutor(4)` (as production's
   `main._build_case_executor()`, `api/src/palletopt_api/main.py:38`,
   actually builds)**: **3,283.6 ms**, a 4.4x speedup overall — `solve`
   phase dropped from 11,056.7 ms to 1,679.2 ms (matches the 4 workers).
   **`exact` phase did NOT speed up (1,601.2 ms unchanged)** — confirmed by
   reading `_run_exact_phase` (`casedesign/sweep.py:581-600`): it always
   calls `_solve_all(jobs, exact=True, executor=None)` — **the exact phase
   is hard-coded serial, regardless of what executor the caller passed to
   `design_cases()`.** For a sweep feature that fires many requests, this
   serial `EXACT_TOP_K=10`-candidate exact phase is the floor on any single
   request's latency no matter how much parallelism you throw at the
   approximate phase.

### Pruning recommendations for a real two-level sweep feature

1. **Reuse the inner-carton design across all case_counts** (already applied
   above): cuts call count from `inner_counts x case_counts` to
   `inner_counts + inner_counts*case_counts` only if each level is a separate
   call — see #2 for the bigger win.
2. **Batch `case_counts` into one `SearchSizing.counts=[2..12]` request per
   inner level, and always pass a real `ProcessPoolExecutor`** (never
   `executor=None`) for sweep-triggered calls — this is the single biggest
   lever measured (14.4s -> 3.3s on the inner level alone, same work).
   Production's case-design endpoint already does this
   (`routes_casedesign.py:39`); a sweep feature should reuse `app.state.case_executor`,
   not build its own pool per request.
3. **The exact phase is the hard floor.** `EXACT_ROUNDS=3` x `EXACT_TOP_K=10`
   (`casedesign/limits.py:15-16`) is spent entirely serially regardless of
   executor. For a sweep across many inner x case combos, consider either
   (a) running the *approximate* phase only (`design_cases` has no public
   "skip exact" flag today — would need a new parameter) for the scan pass,
   doing exact-phase refinement only on the combo(s) the user actually opens,
   or (b) parallelizing the sweep's *outer loop* (one process per
   inner_count, each running its own `design_cases()` with its own smaller
   executor) since the combos are fully independent of each other — note
   this fights for the same CPU cores as #2's within-call pool, so pick one
   or the other, not both, or cap total worker count.
4. **Pre-estimate cost before running**: `climits.raw_candidate_count()` and
   `ordered_factorizations_count()` (`casedesign/limits.py:23,50`) are O(1)
   and already used to reject huge requests — the same numbers predict which
   `case_count`s will be expensive (highly composite counts) *before*
   calling `design_cases()`, so a sweep UI could show "estimated N seconds"
   or deprioritize composite counts in a time-boxed scan.
5. With pruning #2 applied, the full 4-inner x 11-case sweep is in the
   single-digit seconds (4 batched outer calls measured at 2.95-7.21 s each
   with `executor=None`; expect ~1-2 s each with a real 4-worker pool, by the
   measured ~4.4x factor above) — i.e. plausible for an async job with a
   progress bar, not for a synchronous request/response.

---

## (1) Where inner-carton integrates into Case Designer (briefer, per owner priority)

Treating an inner carton as the "product" of the existing Case Designer is
exactly what the spikes above do, and it works because every public
`design_cases()` input (`CaseDesignInputs.product`, `casedesign/models.py:169`)
is a plain `Product{length_mm, width_mm, height_mm, weight_kg, allowed_upright}`
— nothing upstream of it cares whether those dims came from a real SKU or
from a previous `Candidate.outside_mm`/`gross_weight_kg` (`casedesign/models.py:288-296`).

**Reusable as-is:**
- `models.py` Sizing variants (`FixedSizing`/`SearchSizing`/`LibrarySizing`,
  `casedesign/models.py:130-146`) — a FIXED inner carton is `FixedSizing`,
  a DESIGNED inner carton is `SearchSizing`, matching the owner's two modes
  exactly with zero new wire types.
- `sweep.py`'s whole `design_cases()` pipeline — enumerate/dedup/filter/bound/
  solve/exact/rank — called twice (inner, then outer) as the spikes do.
- `board.py` (`derive_case`), `arrange.py`, `metrics.py`, `catalog.py` boards
  and presets — style-agnostic; nothing assumes corrugated vs. folding
  carton board properties beyond `Board.caliper_mm/grammage_gsm`, which a
  lighter folding-carton board entry can populate the same way.

**What must change:**
- `CaseDesignInputs` has exactly one `case: CaseSpec` level
  (`casedesign/models.py:174`) — a two-level request needs either (a) two
  sequential `CaseDesignInputs` requests (what the spikes do — no schema
  change, just an orchestration layer on top) or (b) a genuinely new
  "InnerPackInputs" wrapping `product -> inner_case -> outer_case -> pallet`
  in one request/response if the product wants one-shot nested sweeps with
  shared `candidate_key`s across levels. (a) is far less risky.
- `Candidate.pallet_case`/`pallet` (`casedesign/models.py:295-296`) assume
  the candidate *is* what goes on the pallet; an inner-carton candidate's
  "pallet" fields would be meaningless/misleading if reused unchanged for a
  level that doesn't touch a pallet at all — these should be `None`/omitted
  for inner-level results, which is a `Candidate` schema change (new optional
  fields or a separate `InnerCandidate` model), not purely additive.

**Risky coupling:** `sweep.py:444-475`'s `pallet_case_violation` and
`_build_pallet_stage` assume every candidate will be pallet-solved — an
inner-carton-only pass must skip these steps entirely (straightforward: just
don't call them when the level has no pallet), but a careless reuse of
`design_cases()` as a black box would always try to pallet-solve the inner
carton against *some* pallet even when the caller only wants its outside
dims, wasting the whole `solve`+`exact` budget on a throwaway stage — this is
exactly why the spike's inner-level calls above cost 2-3 s each even though
only `outside_mm`/`gross_weight_kg` were used from the result. A v3 contract
should let the inner-level call opt out of the pallet stage.

**v2 vs. v3 contract:** Keep v2 untouched (orchestration-only, two chained
`POST /api/case-design` calls) for a first cut; only invest in a v3 wire
format if product wants single-request two-level sweeps with cross-level
Pareto ranking (units-per-pallet across *all* inner x outer combos at once) —
that needs a new result shape, not a bigger `CaseDesignResult`.

---

## (4) UI/API integration points (briefer)

- **New endpoint, not an extension of `/api/case-design`**: `routes_casedesign.py:37`'s
  handler is a single-level `design_cases()` call; a vehicle-loading endpoint
  (`POST /api/vehicle-load` or similar) should be new, calling `solve()`
  directly (as in §2) with its own small request/response model in
  `api/src/palletopt_api/models.py`, following `routes_solve.py:21`'s plain
  `def` + threadpool pattern (CPU-bound, no `async def`).
- **Web mode switch**: `ModeSwitch.tsx:5` already toggles a `mode: 'pallet'|'case'`
  Zustand store value (`state/store.ts`); adding a third `'vehicle'` mode is
  the same pattern — `dispatchProjectLoad` (`lib/projectDispatch.ts:12`) would
  need a third branch keyed on a new `mode` discriminator value in the stored
  `inputs.mode`, and `share.ts`'s `SharePayload` union
  (`lib/share.ts:16-26`) would need a `SharePayloadV3` member, mirroring how
  V2 was added alongside V1 without touching V1's shape.
- **3D viewer reuse**: `CaseViewer3D.tsx:12,170` already demonstrates the
  exact pattern needed — it imports and renders slice-1's `Viewer3D`
  component unchanged for its "On pallet" tab, feeding it a `palletInputs`/
  `palletSolution` pair assembled from the case-design candidate. A vehicle
  view is the same composition one level up: build `Inputs{case: unit_load,
  pallet: vehicle_floor, ...}`, call `/api/solve`, feed the result straight
  into `<Viewer3D>` — `LayerMesh`'s `InstancedMesh` (`Viewer3D.tsx:64-95`)
  already scales to thousands of instances, so a 10-40-count vehicle load is
  trivial for it. No new 3D code needed for the vehicle floor view itself;
  only a door-opening overlay/cutaway would be new rendering work.

---

## Scripts (all under `spike/`, reusable)

- `vehicle_spike.py` — §2 counts/timings/door-check/`check_problem_size`.
- `sweep_spike.py` — §3 baseline, 48 unbatched calls.
- `sweep_batched_spike.py` — §3 batched counts, `executor=None` (slower).
- `sweep_executor_spike.py` — §3 batched counts, real `ProcessPoolExecutor(4)`
  (4.4x faster on the `solve` phase, `exact` phase unaffected).
