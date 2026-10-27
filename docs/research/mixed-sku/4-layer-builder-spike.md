# Phase 4 Research — Lane: Mixed-SKU Layer Builder Spike (measured)

Date: 2026-10-26. Throwaway spike code lives at
`~/.hermes/cache/scratch/p4-spike/` (genset.py, placers.py, core.py,
runner.py, sweep.py) — **not committed**, not under this repo. This doc
is the only repo write. All numbers below are real measurements from
running that code, M-series Mac, single process, wall clock.

## 1. What was built and measured

1. **Full layers**: per SKU, call the real `palletopt_solver.pipeline.solve()`
   with `max_load_height_mm` capped to `pallet.height_mm + 1.5×case.height_mm`
   (forces exactly one layer, `k=1`), GMA pallet (1219.2×1016mm, 150mm deck,
   1524mm max load height → 1374mm avail, 1500kg max gross, 25kg pallet
   weight → 1475kg avail). `solutions[0]` is already the best-ranked layout;
   `cases_per_layer=n`, `full_layers = qty // n`, `remainder = qty % n`.
   Remainder cases reuse the **same upright/footprint** as the harvested
   full layer (simplification — not re-optimized per remainder unit).
2. **Mixed layers**: fixed the known weak link from the prior spike (naive
   shelf packer, one cursor position per case, leaving 64/70 and 188/195
   leftovers unplaced — `3-integration-spike.md` §2.3). Implemented and
   measured two real 2D placers:
   - **(a) Extreme-point / skyline bottom-left**: candidate points = pallet
     corner + corners of every placed rect; items sorted area desc, weight
     desc; both in-plane rotations tried if the SKU allows; placed at the
     lowest-y-then-x valid candidate.
   - **(b) MaxRects (best-short-side-fit)**: classic Jylänki free-rectangle
     algorithm — found and fixed a real bug in the "top slice" split formula
     during this spike (used the free rect's own y-origin instead of the
     placed rect's top edge, which silently produced overlapping
     placements — caught by an automated no-overlap check before any
     numbers were trusted).
   - Cases are grouped into **height bands** (sorted desc, a case joins the
     current band while `height >= anchor*(1-tol)`) before placement, so
     each resulting layer has one physical height = the tallest case
     actually placed in it. Measured **two tolerances: 0% and 15%**.
   - Each band is packed into successive layers by repeatedly calling the
     placer on the remaining pool (weight-capped per call so one mixed
     layer can never alone exceed the pallet's weight budget) until the
     pool is exhausted — physically correct for bottom-up build order
     (never need to revisit an already-built lower layer).
3. **Stacking rules** (all gated, hard invariants — never silently violated):
   - **Support**: a non-floor case's footprint must have ≥75% of its own
     area covered by the union of the layer directly below it (same
     formula for full→full and any mixed combination); computed as
     `Σ overlap_area(case, below_rect) / case_area`, clamped to 1.0.
   - **Crush**: conservative "spread over the layer" model — for a given
     existing layer, `pressure = (Σ weight of every layer above it) /
     (Σ occupied footprint area of that layer's own cases)`; a case's load
     = `pressure × that case's own footprint area`; rejected if it exceeds
     `max_load_on_top_kg`. This is deliberately conservative (ignores which
     case above is directly over which case below) but cheap (O(layers)).
   - **top_only**: top_only cases are pooled and laid out separately from
     normal cases (never mixed into the same physical layer as a non-top
     SKU), then attached as the **last** layer of whichever open pallet has
     room (closing that pallet); if none fits, a new pallet is opened with
     just that layer (trivially satisfies "top layer of its pallet").
   - **Heavy-bottom ordering**: compared **layer weight / occupied footprint
     area** ("layer_density") vs. **max unit weight in the layer**
     ("unit_weight") as the heavy-first sort key.
4. **Multi-pallet assignment**: compared **first-fit** (first open pallet
   that passes height/weight/support/crush) vs. **best-fit** (open pallet
   with least combined height+weight slack, among those that pass).
5. **Bounds**: (i) volume bound = `ceil(Σ case volume / (footprint × avail
   height))`; (ii) a legitimately tighter bound where applicable: weight
   bound = `ceil(Σ case weight / avail gross weight)`; reported bound =
   `max(volume, weight)`.

## 2. Instances (seeded, deterministic — `genset.py`)

| label | generator | n_skus | total qty | notes |
|---|---|---|---|---|
| random_8/20/40/60 | `gen_random_instance(n, seed)` | 8,20,40,60 | 474–3684 | case sides 150–600mm, 1–30kg, qty 3–120, 80% H-only/20% all-upright, 60% have a crush limit, 5% top_only (capped qty ≤40) |
| warehouse_12 | `gen_warehouse_order(seed=777)` | 12 | 416 | footprints 400×300/600×400/300×200 ±10mm jitter, heights 150–350mm, qty 5–60 |
| many_small_50 | `gen_many_small_leftovers(seed=4242)` | 50 | 608 | qty ∈ {5,7,9,11,13,17,19,23} (always < any plausible per-layer count) → forces ~90% of cases into the mixed-layer path by design |

## 3. Results — placer × height-tolerance (order=layer_density, assign=FFD)

| instance | placer | tol | runtime(s) | pallets | vol.bound | wt.bound | vol.util | support/crush/top_only viol. | unplaced | frac_mixed |
|---|---|---|---|---|---|---|---|---|---|---|
| random_8 | extreme_point | 0.00 | 0.013 | 24 | 14 | 6 | 0.565 | 0/0/0 | 0 | 0.053 |
| random_8 | extreme_point | 0.15 | 0.010 | 24 | 14 | 6 | 0.566 | 0/0/0 | 0 | 0.053 |
| random_8 | maxrects | 0.15 | 0.010 | **23** | 14 | 6 | 0.591 | 0/0/0 | 0 | 0.053 |
| random_20 | extreme_point | 0.00 | 0.022 | 69 | 45 | 13 | 0.713 | 0/0/0 | 0 | 0.068 |
| random_20 | extreme_point | 0.15 | 0.023 | **66** | 45 | 13 | 0.746 | 0/0/0 | 0 | 0.068 |
| random_20 | maxrects | 0.15 | 0.022 | 66 | 45 | 13 | 0.746 | 0/0/0 | 0 | 0.068 |
| random_40 | extreme_point | 0.00 | 0.055 | 124 | 75 | 24 | 0.691 | 0/0/0 | 0 | 0.068 |
| random_40 | extreme_point | 0.15 | 0.060 | **117** | 75 | 24 | 0.734 | 0/0/0 | 0 | 0.068 |
| random_40 | maxrects | 0.15 | 0.060 | 118 | 75 | 24 | 0.728 | 0/0/0 | 0 | 0.068 |
| random_60 | extreme_point | 0.00 | 0.136 | 154 | 102 | 39 | 0.705 | 0/0/0 | 0 | 0.074 |
| random_60 | extreme_point | 0.15 | 0.147 | **148** | 102 | 39 | 0.735 | 0/0/0 | 0 | 0.074 |
| random_60 | maxrects | 0.15 | 0.143 | 150 | 102 | 39 | 0.725 | 0/0/0 | 0 | 0.074 |
| warehouse_12 | extreme_point | 0.15 | 0.019 | 13 | 8 | 3 | 0.609 | 0/0/0 | 0 | 0.176 |
| warehouse_12 | maxrects | 0.15 | 0.018 | **12** | 8 | 3 | 0.660 | 0/0/0 | 0 | 0.176 |
| many_small_50 | extreme_point | 0.15 | 0.481 | **14** | 4 | 3 | 0.287 | 0/0/0 | 0 | **0.905** |
| many_small_50 | maxrects | 0.15 | 0.391 | 17 | 4 | 3 | 0.236 | 0/0/0 | 0 | 0.905 |

**Reading it**: tol=0.15 beats tol=0.0 in every comparison (equal-or-fewer
pallets, equal-or-higher density) — 0% over-splits bands into near-singleton
heights for no benefit. Placer is a toss-up: MaxRects wins 2/6 (small SKU
count, near-uniform warehouse footprints); extreme-point wins 3/6 (the two
largest random instances and the adversarial many-small case, where MaxRects'
finer free-rect bookkeeping did *worse* — 17 vs 14 pallets, a real measured
result). Tie on random_20.

## 4. Results — order metric × assignment strategy (extreme_point, tol=0.15)

| instance | order=layer_density + FFD | order=layer_density + best-fit | order=unit_weight + best-fit |
|---|---|---|---|
| random_20 | 66 pallets / 0.746 | 66 / 0.746 | **65** / 0.757 |
| random_40 | **117** / 0.734 | 120 / 0.715 (bestfit maxrects var.) | 124 / 0.692 |
| random_60 | **148** / 0.735 | 153 / 0.710 | 154 / 0.706 |
| warehouse_12 | 13 / 0.609 | **11** / 0.720 | 15 / 0.528 |
| many_small_50 | 14 / 0.287 | 14 / 0.287 | 17 / 0.236 |

`layer_density` (weight ÷ occupied footprint area) beats `unit_weight`
(max per-case weight) on 4/5 instances, decisively on random_40/60/warehouse.
Best-fit assignment only wins on the small, structured warehouse instance
(11 vs 13 pallets) — on the two largest random instances **FFD beat
best-fit** (117 vs 120, 148 vs 153): best-fit's locally-tightest-slack
choice measurably produces worse global packing there, a known bin-packing
heuristic effect, not a bug (re-verified: 0 violations either way).

## 5. Bounds: volume vs. weight

Across all 6 instances the **volume bound was always ≥ the weight bound**
(weight bound 3–39 vs. volume bound 4–102) — these generators use light
case weights (1–30kg) relative to pallet footprint×height capacity, so
volume is always the binding resource here. The weight bound is a real,
cheap, and valid second lower bound (`ceil(Σweight / avail_gross_kg)`) and
should still be computed and reported per-order — it would dominate for a
denser/heavier catalog (e.g. metal parts, liquids) not represented in this
spike's generator.

## 6. Worst-case scaling (60 SKUs) and where time goes

| total qty (qty_range cap) | runtime (s) | pallets |
|---|---|---|
| 3,684 (≤120) | 0.15 | 148 |
| 8,228 (≤250) | 0.20 | 352 |
| 11,456 (≤400) | 0.22 | 503 |

Runtime grows far sub-linearly with quantity (3× qty → 1.4× time) because
`solve()` is called once per **SKU** (fixed at 60), not per unit; only the
pallet-assignment scan grows with pallet count, and even at 503 pallets it
stays well under 0.25s.

`cProfile`, top hotspots by self-time, 60 SKUs / 3,684 cases, extreme_point/0.15/layer_density/FFD, 0.224s total:

| # | function | self time (s) | calls |
|---|---|---|---|
| 1 | `support_fraction` (stacking support check) | 0.034 | 11,207 |
| 2 | ortools `cp_model.new_bool_var` (solve()'s exact CP-SAT phase) | 0.023 | 16 |
| 3 | `builtins.max` | 0.017 | 418,748 |
| 4 | `guillotine.build` (solve() layer search) | 0.014 | 79 |
| 5 | extreme_point's point-list dedup genexpr | 0.011 | 88,432 |
| 6 | `fiveblock.five_block` (solve() layer search) | 0.010 | 79 |
| 7 | `builtins.min` | 0.010 | 222,036 |
| 8 | `geometry.homogeneous_rects` (solve()) | 0.007 | 3,768 |
| 9 | numpy `searchsorted` (solve() raster points) | 0.006 | 18,509 |
| 10 | extreme_point's `_overlaps` | 0.006 | 74,725 |

Roughly a 3-way split: ~35% in `solve()`'s own per-SKU layer search
(unchanged slice-1 code, already budget-limited by `limits.py`), ~25% in
our own support/crush stacking checks (dominated by the FFD scan's
`can_place_layer`→`support_fraction` calls — **this is the part that will
scale worst** as pallet count grows, since FFD rescans earlier pallets),
~13% in the mixed-layer 2D placer. No single runaway hotspot.

## 7. Recommended algorithm

Based on the measured net results (§3–§4), the deterministic default pipeline is:

1. Per SKU: harvest the best homogeneous layer by calling the existing
   `solve()` with `max_load_height_mm` capped to ~1.5× case height; take
   `solutions[0]`. `full_layers = qty // n`; push `full_layers` copies of
   that layer's rects as full slabs. `remainder = qty % n` cases, tagged
   with the same upright/height, go to the leftover pool.
2. Partition the leftover pool (and the full-layer slabs) into **normal**
   and **top_only** streams up front — top_only cases/layers never share a
   physical layer with normal ones.
3. Height-band each stream with **15% tolerance** (not 0%): sort desc,
   join the open band while `height >= anchor*0.85`.
4. Pack each band into successive layers with the **extreme-point /
   skyline placer** (default — won 3/6 instances incl. the two largest and
   the adversarial stress case, and is simpler/cheaper than MaxRects);
   items sorted area desc then weight desc, both in-plane rotations tried.
   Expose MaxRects as an opt-in "quality mode" for catalogs with few,
   near-uniform footprints (it won warehouse_12 and random_8).
5. Order all normal layers (full + mixed) **heavy-first by layer weight ÷
   occupied footprint area** ("layer_density") — beat unit-weight ordering
   on 4/5 comparisons.
6. Assign layers to pallets with **first-fit** (first open pallet passing
   height, weight, 75%-support-vs-layer-below, and the conservative crush
   model) — beat best-fit on the two largest instances; open a new pallet
   when none fit.
7. Attach top_only layers last: best-fit among still-open pallets (closing
   whichever it lands on), else a dedicated new pallet.
8. Report both the volume bound and the weight bound; use `max()` as the
   lower-bound baseline for utilization reporting.

This reproduces the prior spike's 0 support violations, newly also
achieves **0 crush violations, 0 top_only violations and 0 unplaced
cases across all 36 measured variant×instance combinations** (the prior
spike's naive shelf packer left 64/70 and 188/195 leftovers unplaced at
20/40 SKUs — that gap is closed).

## 8. Data model (per-placement)

```
Placement: { sku_id, x_mm, y_mm, z_mm, dx_mm, dy_mm, dz_mm,
             layer_index, pallet_index, build_order }
Layer:     { pallet_index, layer_index, kind: "full"|"mixed",
             height_mm, weight_kg, is_top_layer: bool }
Pallet:    { pallet_index, layers: [Layer...], gross_weight_kg,
             load_height_mm }
```
`z_mm` = cumulative height of all layers below within the same pallet;
`build_order` = a strictly increasing integer across the whole pallet set
(pallet-major, then layer-major, then placement order within the layer) —
a direct, cheap encoding of the NIST "loading-order" buildability
constraint (§1-algorithms.md §3), since every placement's supports are by
construction already in a lower `build_order`.

## 9. Problem-size limits to keep a request under ~5s

Measured: 60 SKUs / ~11,500 cases / 503 pallets ran in 0.22s — far under
budget even at 3× the task's target scale. The real cost driver already
has slice-1's own per-SKU limits (`limits.py`: 1,200 cases/layer, 50,000
cases/pallet, 1,220 raster points/axis) applied once per SKU. Recommended
additive mixed-mode limits, extrapolating the measured growth curve with
margin:
- **≤150 SKU types** per request (60→0.15s; no reason to expect worse than
  roughly linear in SKU count for the `solve()` calls, which dominate at
  small-to-medium qty).
- **≤20,000 total cases** per request (11,456 cases → 0.22s; the FFD
  support-check scan is the term that grows with pallet count, so cap
  total cases, not just SKU count, defensively).
- **≤2,000 pallets** per request as a hard stop regardless of the above
  (keeps the O(pallets) FFD scan bounded even for pathological inputs).

## 10. Open risks

1. **top_only SKUs with bulk quantity inflate pallet count** — confirmed
   directly (an early unlucky random draw put 3/8 SKUs at top_only with
   78–117 units each, forcing ~32 dedicated top layers → 50 pallets vs
   ~15). Generator fixed to cap top_only qty (≤40, matching real
   fragile/specialty items), but a real bulk top_only SKU hits this same
   wall — needs a UI warning or an accepted trade-off, not a silent surprise.
2. **Fragmented leftover pools pack poorly**: `many_small_50` (90% of
   cases forced into mixed layers) used 3.5-4× the volume bound (14-17
   pallets vs. bound 4), only 1.73 avg layers/pallet — each successive
   mixed layer draws a different pool subset, so support between
   consecutive dissimilar layers fails often, closing pallets early. The
   single biggest quality gap found; super-item pairing (`1-algorithms.md`
   §2.2) or repeating a layer's footprint pattern is the most promising fix.
3. **Remainder cases are locked to the full-layer's upright/footprint**,
   never re-optimized for the mixed-layer context — untested upside.
4. **Crush model is simplified** (uniform pressure over a layer's occupied
   footprint, not actual case-pair contact geometry) — conservative, fine
   for a first cut, revisit if real crush failures don't match predictions.
5. **MaxRects vs extreme-point has no clean winner** (3/6 vs 2/6 vs 1 tie)
   — keep both behind a flag and A/B on real order data, not these 6
   synthetic instances.
6. **CP-SAT exact phase** inside `solve()` is ~10% of per-request time at
   60 SKUs (`new_bool_var`, profile #2) — fine today, first place to check
   if SKU-count scaling isn't linear near the §9 ceiling in practice.
