# Solver Design Review — §5 (and supporting §4.1, §11.1, §13)

**Verdict: Request changes.** The core geometry (raster points, five-block tiling,
guillotine DP, centring) is correct and matches established cutting-stock
literature. One testing claim in §11.1 is **mathematically false** as written and
will produce a flaky/misleading test once real fixture data lands. Three other
gaps carry real crash/determinism risk.

## Critical

**§11.1, oracle test "exact phase disabled" — false equality claim.**
The spec asserts the solver's heuristic-only count (five-block + guillotine, no
CP-SAT) must equal the independent exact count on *every* committed oracle
instance. This is not true in general. Empirically, on 110 new random instances
(seed 4242, container ≤45×45, items ≤14 — exactly the fixture's size class),
`L=42,W=26,l=9,w=4`: guillotine=28, five-block=29, **heuristic=29 but true
optimum=30** (CP-SAT OPTIMAL, UB=30). The exact phase *would* fix this in the
full pipeline (480 candidate placements ≤ 2500, best(29) < UB(30), so §5.3
triggers and corrects it) — but with `exact_phase=False` the assertion
`solver_count == exact_count` fails for this instance class. Rate observed:
1/110 ≈ 0.9%, so a 60-instance fixture has a non-trivial chance of silently
including such a case (or of being hand-curated to avoid them, which defeats
the fixture's purpose). **Fix:** scope the "exact phase disabled" assertion to
`heuristic_count <= exact_count` (always true, we found 0 counterexamples in
110 trials) and keep strict `==` only for the "exact phase enabled" run.

## Important

**§5.2 pinwheel/five-block degenerates to 0 for square/narrow-raster
footprints — unguarded edge case.** The partition requires two *distinct*
interior raster points on each axis (`0<x1<x2<Lc`, `0<y1<y2<Wc`); "centre may
be empty" does not relax this. For `L=13,W=8,l=w=4` (square item), `R(8)` has
only one point strictly between 0 and 8, so no `(y1,y2)` pair exists — the
spike's own code returns `five=0` (vs. guillotine's correct 6=UB). This is
harmless *if* the final pipeline always takes the best across all families and
the empty-sequence path is handled (spike guards via `mask.any()`), but §5.2
never states this, and a naive implementation of "iterate x1 asc, x2 asc, y1
asc, y2 asc" over an empty candidate set will raise on `max()` of an empty
sequence rather than returning 0. **Fix:** state explicitly in §5.2 that the
pinwheel/five-block family returns an empty result (not an error) when either
axis has fewer than 2 strictly-interior raster points, and add this as a
required Hypothesis/unit case (square footprints, small containers — both are
already in your benchmark classes).

**§11.1 oracle fixture builder — must verify `OPTIMAL`, not just run CP-SAT.**
Over the same 110 trials, 4/110 (3.6%) of similarly-sized instances (≤45×45,
small items) did **not** reach `OPTIMAL` within 8s even with 8 workers —
CP-SAT returned `FEASIBLE` with a value below the true optimum in at least one
case (26×23/5×2: feasible=57, actual UB-matching value=59). `build_fixture.py`
must assert `status == OPTIMAL` per instance (retry with a larger time budget
or discard) before committing a value as "the" exact answer — otherwise the
fixture can bake in a wrong ground truth that the real solver (which may find
the raster-correct value) will then be judged against incorrectly.

**§10, no `ortools` version pin — breaks the determinism story.** §5.3 and
§14 rely on `num_workers=1`, `random_seed=0`, `max_deterministic_time=2.0` for
reproducible share links, but OR-Tools CP-SAT's search behavior (and therefore
which feasible/optimal solution is returned, and exact timing of the
deterministic-time cutoff) is only guaranteed stable within one build/version.
`solver/pyproject.toml` lists `ortools` with no version constraint (§10); a
routine dependency bump can silently change solver output for existing share
links without any `solver_version` bump to warn users. **Fix:** pin an exact
`ortools==` version and bump `solver_version` whenever it changes.

**§5.6 dedup scope is ambiguous between layer-only and full-stack placement
sets.** "Layouts with identical normalized placement sets... keep the
simplest family" is stated with only a *family* tie-break, not a *stack_mode*
tie-break, suggesting dedup compares bare layer layouts before the
column/interlock fork (§5.1 step 2 vs step 3). But §5.6 is listed as a
post-metrics step (step 4+), operating on final solutions. If implemented by
comparing only the layer-A placement set (ignoring stack_mode), two materially
different final results — same layer, `column` vs `interlock` (different
`cube_efficiency`, `bridging_ratio`) — would collapse into one, silently
dropping a legitimate alternative from the ranked list. **Fix:** state
explicitly that dedup compares the full multi-layer placement set (including
stack_mode's effect), or run dedup only at the pre-stacking layer-selection
stage, before step 3.

## Minor

**§5.2 raster-point theorem — correct but uncited.** The claim that an
optimal solution always has item corners on raster points, *including for
non-guillotine patterns* (needed for the UB, the pinwheel family, and the
§5.3 "OPTIMAL implies proof over ALL packings" claim) is a real, published
result — not folklore. It traces to Herz (1972) and Christofides & Whitlock
(1977) for normal patterns, and specifically for identical-rectangle,
non-guillotine packing to Scheithauer & Terno (1996) and the proof in Birgin,
Lobato & Morabito (2010, *Generating unconstrained two-dimensional
non-guillotine cutting patterns*) — the same paper the five-block/"L-Algorithm"
design in §5.2/§5.3 is evidently drawn from. Given how much correctness rests
on this one theorem, add a one-line citation; a future reviewer without OR
background will otherwise flag it as an unproven assumption (as this review
initially did, before confirming it in the literature).

**§5.2/§13 throughput number is a single-machine spike estimate.**
Reproducing the spike directly: `1219×1016/61×41` gave `t_guill=0.566s`,
`t_total=15.994s` (spec: 557ms/15.8s) — good reproducibility. Back-computing
cell throughput from the actual five-block loop structure gives ≈160M
cells/s, not 140M (≈15% high) — within normal noise for a NumPy/BLAS-dependent
microbenchmark, not a real discrepancy, but `BUDGET_CELLS=120_000_000` and the
"≈0.9s worst case" claim should be re-measured on the actual CI/production
hardware before being treated as a committed benchmark target rather than a
rough feasibility number.

## Verified-correct

- **UB** `floor(Lc*·Wc*/(ab))`: valid given the raster theorem — any
  raster-point packing's right/top edges are themselves raster points ≤ Lc/Wc,
  so the whole packing fits in `Lc*×Wc*`. Checked algebraically.
- **Five-block tiling (B1..B5)**: decomposed the partition onto the 3×3 grid
  induced by `(0,x1,x2,Lc)×(0,y1,y2,Wc)`; the 5 blocks cover each of the 9
  cells exactly once — no overlap, no gap. Confirmed by direct enumeration.
- **"No symmetry reduction" claim**: confirmed with a concrete counterexample
  — `a=3,b=5,D=10` gives `R(10)={0,3,5,6,8,9,10}`, and mirroring under `x↦10−x`
  does **not** map this set to itself (e.g. 3↦7, not in R(10)). Raster sets
  are genuinely not centre-symmetric in general, so the claim is correct.
- **Guillotine DP** (`G[i,j]`, cuts restricted to `x'≤x/2`): correct by the
  standard symmetric-split argument (`G[x']+G[x−x']` is commutative), and the
  row-major, i-then-j evaluation order ensures referenced sub-results are
  always fully resolved (both vertical and horizontal splits) before use —
  verified by induction on the computation order, matches spike output on all
  13 reference cases.
- **Floor-to-raster valuation** (`G(v)=G(floor_idx(v))`): exact, not an
  approximation — raster points ≤ a non-raster `v` are identical to raster
  points ≤ `floor_idx(v)` by definition of "largest raster point ≤ v."
- **Centring/overhang** `offset_x=(L−bbox_L)//2`, `max(left,right)≤oh`:
  verified algebraically for both Python floor-division branch (`d` even/odd
  overhang) — produces `max(left,right)=ceil((bbox_L−L)/2)` exactly as
  claimed, and the bound holds since layouts are searched only within
  `[0,Lc]×[0,Wc]`.
- **Rank/dedup total order**: the 5 sort keys (count, height, family, stack
  mode, upright) reproduce every component of `solution_key`, so after dedup
  no residual ties are possible — final order is fully deterministic.
- **layers k / limiting_factor** in integer µm/mg: verified exactly on the
  spec's own example (10×2.2kg vs 22.0kg allowance ⇒ k=1, no float drift,
  since `qw()` makes both sides exactly 22,000,000 mg).
- **CP-SAT determinism mechanism**: `num_workers=1` + fixed `random_seed` +
  `max_deterministic_time` is OR-Tools' documented recipe for reproducible
  results (deterministic time counts internal work, not wall clock) —
  correct in principle, contingent on the version-pin fix above.

## Empirical results (heuristic vs. CP-SAT exact, 110 new instances, seed 4242)

| Metric | Value |
|---|---|
| Instances generated (general / square-ish / a=k·b) | 110 (70 / 22 / 18) |
| CP-SAT reached OPTIMAL | 106 / 110 (96.4%) |
| `heuristic_count < exact_count` | **1** (`L42,W26,l9,w4`: 29 vs 30 — caught by §5.3 exact phase in the real pipeline) |
| `heuristic_count > exact_count` (would be a bug) | 0 |
| `five_block < guillotine` (expected, non-bug) | 9 |
| `five_block` returns 0 on a valid instance (square footprint, 1 interior raster point) | 1 (`L13,W8,l4,w4`) |

Not independently verifiable from the spec alone: actual CI/production
hardware throughput for `BUDGET_CELLS`, and whether the real
`build_fixture.py`/implementation will include the `OPTIMAL`-status guard and
the empty-candidate guard called out above — both are implementation details
not yet written.
