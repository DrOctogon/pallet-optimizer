### 2.1 What the spike does

`spike/spike.py` (throwaway, not committed to the repo):

1. **Per-SKU full layers** — for each SKU, builds `Inputs(mode="single_sku_case", ...)`
   with `max_load_height_mm` forced just above one case height (so only one layer's
   worth of search runs) and calls the real `palletopt_solver.solve()`
   (`pipeline.py`), reusing slice 1's column/two-block/five-block/guillotine/exact
   families unchanged. Takes `solutions[0]`'s `layer_a` rects and `cases_per_layer`
   as that SKU's best homogeneous layer; `full_layers = quantity // n`,
   `remainder = quantity % n`.
2. **Mixed layers** — leftover (remainder) cases, heavy-first, greedy shelf
   placement (`shelf_pack`) gated by a live ≥75% base-support check against the
   rects of whatever slab is directly below; layers are built sequentially
   bottom-up so the support surface for layer *k+1* is always layer *k*'s actual
   footprint (never assumed).
3. **Stacking** — full-layer slabs are grouped per SKU (heaviest-unit-weight SKU's
   full layers first/bottom), stacked respecting `avail_h`/`avail_mg`; a support
   check gates every full→full transition between *different* SKUs, forcing a new
   pallet rather than ever accepting <75% support. Mixed layers are built last, on
   top of whichever pallet has spare height/weight capacity (support-checked the
   same way), opening new pallets when none do.

### 2.2 Instances & measured results

GMA 1219×1016 mm pallet, 150 mm pallet height, 1524 mm max load height, 1500 kg max
gross weight, cases 150-600 mm/1-40 kg, quantities 3-120 (seeded RNG, deterministic).

| n_skus | total qty | runtime (s) | pallets used | lower-bound pallets | volume util. | support violations | unplaced cases |
|---|---|---|---|---|---|---|---|
| 8  | 495  | 0.048 | 20  | 14 | 0.699 | **0** | 0 |
| 20 | 1407 | 0.017 | 98  | 61 | 0.597 | **0** | 64 / 70 leftover |
| 40 | 2662 | 0.113 | 116 | 78 | 0.633 | **0** | 188 / 195 leftover |

Lower bound = `ceil(sum(SKU volumes) / (pallet footprint × avail load height))` —
a trivial, non-achievable-in-practice packing-efficiency-1.0 bound.

### 2.3 Reading the numbers

- **Runtime is not the bottleneck.** <0.12 s for 40 SKUs (×1 `solve()` call per SKU
  plus O(leftover²)-ish shelf packing) — the per-SKU homogeneous-layer reuse is cheap;
  this heuristic's cost is dominated by `solve()`'s existing per-upright search, which
  is already budgeted/limited (`limits.py`).
- **Support violations: 0 across all three instances**, by construction — every
  placement that would've landed below 75% support was rejected and pushed to a new
  pallet/layer instead of silently violating. This validates the *mechanism*
  (support-gated placement is cheap and effective) but **at a real cost in pallet
  count** (see next point) — it is not free.
- **Pallet count is 1.3-1.6× the trivial lower bound** (20/14, 98/61, 116/78) — expected
  for any first-fit-style heuristic against a volume-only bound that ignores geometry
  entirely; a real benchmark needs a tighter (geometric) lower bound, not just volume.
- **The mixed-layer shelf placer is the weak link.** A large, growing fraction of
  leftover cases go **unplaced** as SKU count grows (0/33 at 8 SKUs, 64/70 at 20 SKUs,
  188/195 at 40 SKUs). Root cause, confirmed by code inspection: `shelf_pack` only
  tries exactly one candidate position per case per shelf row (current cursor, or a
  fresh row at x=0) — it does **not** search alternate x-positions within a row. Full
  layers are **centred** on the container (`stacking.center_on_pallet`), so a mixed
  layer's cases starting at `(0, 0)` frequently land over the full layer's uncovered
  margin and fail the 75% support test on both the current-row and new-row candidate,
  with no fallback search — the case is abandoned rather than tried at a supported
  x-offset that likely exists just a few mm away. This is a **real placement-algorithm
  gap**, not a fundamental infeasibility: a true skyline/extreme-point placer (trying
  every existing skyline corner as a candidate, not just one cursor position) would
  very plausibly place most of these. The spike intentionally did not fix this further
  given the throwaway/time-boxed scope — it is the clearest concrete argument for why
  "simple shelf packing" is **not** sufficient for an MVP and a proper extreme-point /
  skyline search is required, confirming the task brief's instinct.

## 3. MVP scope recommendation

- **Phase 3 MVP should keep the full/mixed split** the spike validates: call the
  existing `solve()` once per SKU to harvest full homogeneous layers (near-zero
  marginal cost, reuses 100% of slice 1's layer search) — this alone likely captures
  most of the achievable volume for inventories with a few large-quantity SKUs, which
  is the common real case.
- **Do not ship the shelf-packer as-is.** Implement a genuine extreme-point/skyline
  placer (candidate points = corners of already-placed rects + container corners,
  standard approach for 2D irregular bin packing) for the leftover/mixed-layer phase
  before claiming mixed-SKU support; budget real engineering time here, not a
  spike-grade shim.
- **New wire format v3** (§1.3): additive `mode: "mixed_sku_pallet"`, flat per-case
  placements with `z_mm`/`dz_mm`/`sku_id`, pallets as a list — do not try to retrofit
  `Solution`/`Placement`/`layer_a`/`layer_b`.
- **3D viewer**: extend `toInstances`'s signature to take per-placement height/z and a
  SKU-keyed colour map; the underlying instancing/edges/overhang-tint mechanics need no
  rewrite (§1.1).
- **New, separate problem-size limiter** for mixed mode (§1.2) before any placement
  search runs, mirroring `limits.check_problem_size`'s cheap-closed-form philosophy but
  keyed on aggregate SKU volume/count, not a single upright.
- **Support-gated placement (≥75%) should be a hard invariant** enforced at placement
  time everywhere (both full→full transitions between SKUs and every mixed layer),
  exactly as the spike does — it is cheap (O(cases × surface rects) per check) and
  measurably achievable at 0 violations.

### Riskiest unknowns

1. **Placement-algorithm quality dominates volume utilization.** The spike's 0.60-0.73
   volume utilization and 1.3-1.6× pallet-count-over-lower-bound are *heuristic
   artifacts* (naive shelf packer), not a ceiling on what's achievable — but we don't
   yet know how much a real skyline/extreme-point search (or ILP/CP-SAT for small
   leftover pools) would close that gap, nor its runtime at 40-60 SKUs.
2. **Whether to interleave mixed layers among full layers by weight, or always stack
   mixed layers on top of full layers (the spike's simplification).** Real pallets
   often want the mixed/irregular layer buried, not on top, for stability — this needs
   input from an actual packing/logistics practitioner, not just an engineering guess.
3. **Share-link size at 40-60 SKUs was only proxy-estimated** (zlib, not the actual
   `lz-string` library) — needs a real browser-side measurement before committing to
   "whole SKU list in the URL fragment."
4. **Support-check granularity**: the spike checks 75% of a case's *own* footprint
   overlapping the slab below, case-by-case — real-world case stacking stability also
   cares about *where* on the case the support is (centred vs. all on one edge), which
   this metric doesn't capture and a production solver likely needs.
5. **CP-SAT viability for the mixed-layer phase.** Slice 1's `exact.py` CP-SAT path is
   per-upright/single-footprint; whether an exact or near-exact solver for *mixed*
   leftover placement is tractable at the sizes that matter (dozens to ~200 leftover
   cases per pallet) is untested — the spike only used a greedy heuristic for that
   phase, per its scope.
