#  Phase 2 Case Designer — Design-Spec Review (math / domain / solver correctness)

**Reviewer role:** operations-research + corrugated-packaging engineering review, pre-implementation.
**Scope:** `docs/superpowers/specs/2026-10-22-case-designer-design.md` against
`docs/research/phase2/2-public-engineering.md`, `3-algorithms.md`, and the slice‑1 solver
(`solver/src/palletopt_solver/{raster,pipeline,limits,models}.py`).
**Method:** every criterion‑1–3 number was re‑derived independently with scratch scripts
(`~/.hermes/cache/scratch/p2-review/*.py`); criterion 2 was re‑derived by calling the real
slice‑1 `solve()`, not by re‑implementing it.

**Verdict:** Request changes before implementation planning. Criteria 1 and 2 are solid —
every number checks out exactly against an independent re‑derivation and against a live
`solve()` call. Criterion 3's worked number does not, the WRAP allowance/canonicalization
interaction is physically unsound as specified, and the §5.1.7 skip‑rule wording is ambiguous
enough that two reasonable implementations would behave differently (one of them incorrectly).

---

## Critical

### C1 — Criterion 3's "14 distinct" cases is unverifiable, and the generic math says 18, not 14

**Section:** §1 criterion 3 (line 49), cross-checked against §5.3 canonicalization (lines 226–230).

**Problem:** The worked example gives no product dimensions, yet asserts a specific number
(14 distinct cases from 36 raw candidates). I re-derived the canonicalization rule exactly as
specified — ordered `nx·ny·nz=12` factorizations × 2 in-plane rotations, outside dims via RSC
allowances (2t/2t/4t), rounded, then the §5.3 "swap x,y so length ≥ width" merge — using generic
(non-coincidental) product dimensions, since the oracle test described ("a brute-force
enumerator in the tests checks this on random products and counts") implies the result should
hold for a typical/random product, not one specific numeric coincidence.

**Evidence** (`crit3.py`, product L=97.3 W=53.7 H=211.1 mm, count 12, RSC/board‑C defaults):
18 ordered factorizations confirmed; 36 raw candidates confirmed; **18 distinct keys**, not 14.
Every raw candidate pairs with exactly one partner — `(nx,ny,nz)` with orientation `(L,W)` and
`(ny,nx,nz)` with orientation `(W,L)` always produce the same outside L/W after the length≥width
swap, because RSC's `length_t == width_t == 2`. This 2‑for‑1 collapse is forced by the
canonicalization rule itself and holds for *any* L≠W with no special ratio — so 36/2 = 18 is a
mathematical floor for a generic product, not just this one. Getting down to 14 would require
*additional*, coincidental ties (e.g. a product/rounding combination where two unrelated
`(nx,ny)` pairs happen to land on the same mm after rounding) — plausible for some specific
product, but then the worked example must *state* that product so the number is checkable, and
the "random products" oracle framing would no longer be the right test (a random product will
almost surely give 18, not 14).

**Fix:** Either (a) change the worked number to 18 and verify it's not a typo, or (b) if 14 is
intentional, give the exact product L/W/H used so the number is reproducible, and change "random
products" in the oracle test description to "a battery of products chosen to include at least
one rounding/ratio coincidence," since a genuinely random product will not reproduce 14.

---

### C2 — §5.1.7's skip rule is ambiguous between a sound and an unsound pruning criterion

**Section:** §5.1 step 7 (line 215).

**Problem:** "Skip any candidate whose upper bound is below the best units already achieved by
at least `MAX_RESULTS = 200` candidates" parses two different ways:

- **(a) Sound top‑K threshold:** once ≥200 candidates have been solved, track the 200th‑highest
  `units_per_pallet` achieved so far; skip any later candidate (processed in descending
  `upper_bound_units` order) whose bound is below *that* threshold. This never discards a
  candidate that could still land in the top 200 — it's the standard branch‑and‑bound top‑K
  pruning rule, and it's consistent with `meta.not_solved` / `MAX_RESULTS` elsewhere in the spec.
- **(b) Unsound single-best comparison:** once ≥200 candidates have been seen, skip any candidate
  whose bound is below the single *best* units achieved so far. This would wrongly drop
  candidates that are legitimately rank 50–200 (anything below the current #1 but still
  comfortably inside the top 200), silently shrinking the result list and violating criterion 3's
  "no candidate is lost" promise and criterion 5's ranking guarantee.

Both readings are grammatically defensible from the sentence as written. This is exactly the kind
of ambiguity that produces a plausible-looking but wrong implementation that passes a small test
suite (which likely won't have >200 close-scoring candidates) and only fails on a large sweep.

**Fix:** Rewrite as: "Maintain the lowest `units_per_pallet` among the 200 best candidates solved
so far (once at least 200 have been solved); skip any later candidate (in descending
`upper_bound_units` order) whose `upper_bound_units` is below that running threshold." Add a unit
test with >200 candidates clustered near the cutoff to pin the behavior.

---

### C3 — WRAP's asymmetric allowances (length_t=4 ≠ width_t=2) conflict with the magnitude-based length≥width canonicalization

**Section:** §4.3 allowance table (lines 147–151) and blank table (lines 157–163) vs §5.1 step 3→4
ordering (lines 208–211) and §5.3 (lines 226–230).

**Problem:** RSC and FOL have `length_t == width_t` (2,2 and 2,2), so "swap x,y so length ≥
width" is a pure relabeling with zero numeric effect — safe. WRAP is the only style with
`length_t=4 ≠ width_t=2`, and the spec itself ties that asymmetry to a specific physical
construction ("the wrap runs round W and H, and the closing end flaps sit at the L ends") — i.e.
for WRAP, "which axis is L" is a *manufacturing* fact (which panel wraps, which panel closes with
flaps), not a size-ordering convention. The pipeline (§5.1) computes outside dims and the blank
*before* canonicalizing (step 3 "Derive", step 4 "Canonicalize and dedup"), using a provisional
x/y assignment. If the arrangement's provisional "length" axis (the one assigned `length_t=4`
during Derive) turns out to be numerically *smaller* than the provisional "width" axis, nothing
in §5.1/§5.3 says the allowance gets re-derived with the roles swapped — only "swap x,y... also
swaps nx and ny, and the arrangement record's product orientation" is specified, with no mention
of re-applying allowances consistently with the new labels.

**Evidence** (`wrap_bug.py`): for a WRAP case whose end-flap axis (physical length, allowance 4t)
has inside dim 100mm and whose wrap axis (physical width, allowance 2t) has inside dim 300mm,
caliper 4mm:
- Applying allowances by **physical role** (end-flap axis always 4t, wrap axis always 2t):
  outside = 116mm (end-flap) × 308mm (wrap).
- Applying allowances by **provisional x/y slot** (i.e. whichever the raw enumeration happened to
  call "x" gets `length_t`, independent of which one later turns out bigger): outside =
  316mm × 108mm.

These are two different, non-trivially-different outside footprints (8mm off on each axis — not
rounding noise) for the *same physical case*, purely depending on enumeration order / which axis
the raw factorization happened to assign to x vs y. Both the blank formula (`Blank length =
2W+2H+4t+g`, `Blank height = L+min(W,H)+2t−s`) and the outside-dims step use L/W with *fixed
physical meaning* (W = the wrap axis, L = the end-flap axis) — but §5.3's canonicalization defines
L/W by *magnitude* ("the case's length is the larger horizontal outside dimension"). These are two
different definitions of "L" sharing one symbol, and the spec never reconciles them for the one
style where it matters.

**Fix:** For WRAP specifically, decide and state explicitly which axis is physically "L"
(end-flap/closing axis) *before* applying allowances — independent of which raw dimension is
numerically bigger — then apply the length≥width swap only for the canonical *key* (dedup/display
sort), never re-deriving or re-attaching allowances after the swap. Add a unit test with a WRAP
arrangement where the wrap axis is numerically larger than the end-flap axis, asserting the
allowance stays bound to the physical role, not the magnitude label. (RSC/FOL need no fix since
their allowances are symmetric — the problem is scoped to WRAP only, but any future style with
`length_t != width_t` will hit the same bug.)

---

## Important

### I1 — §5.1.6's upper-bound formula uses a self-contradictory "Σ_best-upright" notation

**Section:** §5.1 step 6 (line 213).

**Problem:** `upper_bound_units = units × Σ_best-upright (raster.upper_bound(container, footprint)
× layers_by_height)` pairs a sum symbol (Σ) with "best-upright", then separately says
`layers_by_height` is "maximized over the allowed uprights." A candidate can only be stacked in
*one* upright per pallet solution (slice‑1's `solve()` never mixes uprights within one Solution —
confirmed by reading `pipeline.solve`, which loops uprights and builds independent `Solution`s).
Summing `raster.upper_bound(...) × layers_by_height` *across* uprights would add together
mutually-exclusive stacking strategies, producing a number with no physical meaning (and far
looser than intended) whenever more than one upright is allowed. Taking the max of
`raster.upper_bound` and the max of `layers_by_height` *independently* (as "maximized over the
allowed uprights" suggests when read in isolation) is still a valid upper bound algebraically (if
`a≤A` and `b≤B` then `ab≤AB`), but it's not what you'd get by maximizing the *product* per upright,
and is needlessly loose if the best footprint-bound and the best layer-count come from different
uprights.

**Fix:** State plainly: `upper_bound_units = units × max over u in allowed_case_uprights of
(raster.upper_bound(container, footprint(u)) × layers_by_height(u))` — same `u` for both factors,
no Σ.

### I2 — §5.1.6's bound ignores weight, `max_layers`, and underhang, weakening §5.1.7's pruning

**Section:** §5.1 step 6 (line 213) vs §4.1 `Constraints`/`SearchLimits` and `pipeline._stack_upright`.

**Problem:** `layers_by_height = ⌊(max_load_height − pallet.height) / h⌋` only bounds layers by
height. The real achievable layer count in `solve()` is also capped by `max_gross_weight_kg`
(weight) and `constraints.max_layers`, and some layouts get dropped later by the underhang filter
(`ALL_HIDDEN_BY_UNDERHANG`). None of this makes the bound *unsound* (ignoring a constraint that
can only shrink the true count keeps it a valid upper bound), but for heavy cases or a tight
`max_layers`, the bound can be far looser than achievable, which directly weakens the §5.1.7 skip
rule's ability to prune — exactly the mechanism the spec is relying on to stay inside the §4.4
candidate caps and the ≤5s worst-case budget (criterion 6).

**Fix:** `layers_by_height(u) = min(⌊avail_h/h⌋, ⌊avail_mg / case_mg⌋, max_layers or ∞)`, mirroring
`pipeline.layer_count`'s own three limiting factors.

### I3 — §5.1 step 2's fixed-case formula doesn't exempt the height axis from divider thickness, contradicting §4.3

**Section:** §5.1 step 2 (line 206) vs §4.3 inside-dims formulas (lines 165–166) and §4.1 Dividers
("cell dividers along both horizontal axes", line 106).

**Problem:** Step 2 states the per-axis max-count rule as `n_axis = max n with n·p + (n−1)·d + c ≤
inside_axis` **"on each axis"** with no height exception. But §4.3's own arrangement formulas are
explicit that dividers only apply to the two horizontal axes: `H_in = nz·pz + cz` has no `d` term
at all, while `L_in`/`W_in` do. If step 2 is implemented literally "on each axis" including height,
dividers would wrongly reduce the max vertical stack count — a different (and wrong) answer from
what §4.3 computes for the same arrangement elsewhere in the same spec.

**Fix:** Restate step 2 to explicitly apply `d` only to the length/width axes and omit it for
height, matching §4.3 verbatim, e.g.: *"for length/width axes: `n = max n with n·p+(n−1)·d+c ≤
inside_axis`; for the height axis: `n = max n with n·p+c ≤ inside_axis` (no divider term)."*

### I4 — §5.5 doesn't define `best_tradeoff` / sort order for candidates with `units_per_pallet = null`

**Section:** §5.5 (lines 240–252) vs §5.1 steps 7–8 ("not solved" / skipped candidates) and §4.4
(excluded candidates).

**Problem:** The Pareto badge is defined over `(units per pallet ↑, case fill ↑, board area per
unit ↓)`, and the sort key leads with `units per pallet ↓`. Both are undefined for candidates
whose `pallet` is `null` because §5.1.7 skipped the pallet solve, or whose `units_per_pallet` is
otherwise absent. Nothing says whether such candidates (a) are excluded from the dominance check
entirely, (b) use `upper_bound_units` as a stand-in for the Pareto/sort comparison, or (c) sort
after/before solved candidates. Different choices give different `candidates` list contents and
different oracle-test outcomes for criterion 5.

**Fix:** State explicitly, e.g.: "`best_tradeoff` is only evaluated over candidates with a
non-null `units_per_pallet`; a not-solved candidate is never `best_tradeoff=true`. In the sort
order, not-solved candidates sort after all solved candidates, ordered among themselves by
`upper_bound_units` descending."

### I5 — §5.1 step 8 forces `proven_optimal=false` on every candidate outside the top 10, even when the non-exact solve already matched the layer upper bound

**Section:** §5.1 step 8 (line 217) vs slice‑1 `pipeline._layer_search`/`_build_solution`
(`proven_optimum = ub` whenever the heuristic search reaches `ub` without needing the exact phase
at all).

**Problem:** Slice‑1's own `solve(exact_phase=False)` can already return `proven_optimal=True`
for a layout whose count equals the raster/area upper bound `ub` — no CP-SAT needed, true
regardless of exact phase. Step 8 says "candidates outside the top 10 show `proven_optimal=false`
with 'not proven (outside top 10)'" unconditionally, which discards that already-correct
information and tells the user something false ("not proven") about a result that is, in fact,
already proven by the simpler argument used throughout slice 1.

**Fix:** Only override to "not proven (outside top 10)" when the non-exact solve's own
`proven_optimal` was `False`; pass through `proven_optimal=True` results unchanged regardless of
rank.

---

## Minor

### M1 — Fixed-case `n_axis` formula should floor at 0 explicitly

**Section:** §5.1 step 2 (line 206).

`n_axis = max n with n·p + (n−1)·d + c ≤ inside_axis` is unspecified for `n=0`/negative results
when `c` (clearance) alone exceeds `inside_axis`, or when even one unit doesn't fit. State `n_axis
= max(0, …)` and that an orientation reaching `n_axis=0` on any axis is dropped from "every
orientation reaching the maximum product `nx·ny·nz` (≥1)" rather than producing a 0-count
candidate.

---

## What checked out (no issues found)

- **Criterion 1** (case geometry): every number — inside 400×150×200, outside 408×158×216, blank
  1151×355mm, board area 0.408605 m²/case (0.034050/unit), board weight 196.78g/case (16.40g/unit),
  case fill 100%, gross 6.197kg — reproduced exactly by independent script (`crit1.py`), matching
  the RSC allowance table, blank formulas, and grammage figures as specified.
- **Criterion 2** (case→pallet): re-derived by calling the actual slice‑1 `solve()` directly
  (`crit2.py`) on the criterion‑1 case against the GMA 48×40 preset — got 17/layer × 6 layers =
  102 cases = 1,224 units, pinwheel, `proven_optimal=True`, exactly matching the spec's claim.
- **§4.4 candidate-cap arithmetic**: the 189-at-480, 180-at-360, and 30,678-raw-candidate figures
  all reproduce exactly by brute force (`crit4_cap.py`); the `MAX_RAW_CANDIDATES=20,000` cap
  correctly rejects that example.
- **§4.2 orientation rules**: the 6-orientations-per-product combinatorics (3 upright choices × 2
  in-plane rotations) and the case-upright/product-upright intersection logic are complete and
  non-redundant; no double-counting or loss found, and the logic is physically sound (tipping a
  case onto a different upright genuinely reorients whatever product dimension was along that
  case axis).
- **Canonicalization safety** (beyond the WRAP issue in C3): merging candidates by canonical key
  is physically safe for every *other* case — the pallet-stage input (§5.4) and all per-candidate
  metrics depend only on fields already present in the key (style/board/caliper/allowances/
  dividers/outside dims/units/allowed uprights), so merged arrangements are provably metric-
  identical, and dedup only merges, never splits, a case.
- **Case fill / pallet cube efficiency** (§5.5): `case_fill = units·product_vol/inside_vol`
  correctly yields <100% whenever clearance or dividers consume inside volume (verified against
  criterion 1's clearance=0 case giving exactly 100%); `pallet_cube_efficiency` is a straight
  pass-through of slice‑1's own `cube_efficiency`, introducing no new correctness surface.
- **Pareto badge definition** itself (ignoring the null-handling gap in I4) is a textbook-correct
  non-domination check matching criterion 5's own description.

## Could not verify

- Whether 14 (criterion 3) is a typo for 18, or intentional for some unstated specific product —
  needs the controller/spec author to clarify (see C1).
- Real-world physical accuracy of the FOL height allowance (6t) and WRAP's "derived" basis beyond
  internal self-consistency — research 2 flags these as genuinely unresolved in public sources
  (FCBM/FBA don't publish a single universal H-allowance), so the spec's own "Derived" labels are
  the right call; I did not find a citable source to confirm or refute the exact multiples (4t
  vs 6t), only that the *reasoning given* (layer-count-per-flap-set) is internally consistent.
