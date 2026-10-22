# Architect review — Phase 3 spec (inner cartons + vehicles)

Reviewer: architect (independent review, per spec §12 execution model)
Spec reviewed: `docs/superpowers/specs/2026-10-22-inner-cartons-vehicles-design.md`
Parent specs: `2026-10-21-pallet-optimizer-design.md` (slice 1), `2026-10-22-case-designer-design.md` (Phase 2)
Code inspected: `solver/src/palletopt_solver/casedesign/sweep.py` (current implementation, pre-refactor)

## Summary verdict

The domain model, determinism discipline (static solve sets, closed-form caps, pinned
enumeration order) and the reuse of slice 1's `solve()` for the vehicle floor are sound
and consistent with how slice 1 and Phase 2 were built. The spec is **not yet ready to
plan from**, for four reasons: (1) the one genuinely load-bearing refactor in the spec —
the `casedesign/sweep.py` seam that both v2 and v3 must share — is specified at a level
too thin to guarantee it's actually reusable or behaviour-neutral; (2) two real gaps in
back-compat/versioning (an unnamed v3 Inputs class colliding with the existing v2 class
name, and an unspecified schema_version choice for non-inner Case Designer sessions that
still want vehicles) would surface as implementation forks; (3) the vehicle floor-solve
path has no aggregate time budget across the request's up to 50 distinct footprints,
and criterion 8's own "worst legal vehicle request ≤ 3.0 s" target has no measurement
behind it, unlike every other limit in this spec and its parents; (4) the Duplicate-from-
share-link flow silently drops vehicle state because it lives outside `inputs`. None of
these require a different architecture — all four are closeable with the replacement
wording below — but they should be fixed before the plan is written, not discovered mid-build.

**Severity counts: 4 Critical, 6 Important, 4 Minor.**

---

## Critical findings

### C1 — Vehicle floor-solve time is unbounded across the request; §6.4/§6.5 give no aggregate budget and no `exact_phase` setting

**Where:** §6.4 step 3 ("Both orientations allowed → slice 1 `solve()` with case = ...");
§6.5 ("distinct floor footprints per request ≤ 50 ... each floor solve also passes slice
1's `check_problem_size`"); criterion 8 ("Vehicle: ... worst legal vehicle request (§6.5)
≤ 3.0 s").

**Problem:** §6.4 step 3 doesn't say whether the `solve()` call runs with
`exact_phase=True` (slice 1's default) or `False`. §6.6's measured 1.3–61.7 ms figures are
for 24 *specific* presets × pallet combinations (8 vehicles × 3 pallets), all comfortably
pallet-sized footprints, with exact phase evidently on (the table requires
`proven_optimal`). §6.5 then allows **up to 50 distinct footprints in one request**, each
individually screened only by slice 1's `check_problem_size` — a per-call bound that was
tuned (parent spec §4.3 amendment) so that *one* solve stays inside the slice-1
pathological target of ≤ 3.0 s. Fifty such solves, even pooled across 4 workers, do not
automatically land inside the vehicle-load endpoint's own ≤ 3.0 s target (criterion 8):
worst case is roughly `50/4 × (per-call budget)`, i.e. potentially tens of seconds, not
~3 s. Every other limit in this spec and its parents (`MAX_JOINT_RAW`, the slice-1 raster
cap, `MAX_PALLET_SOLVES`) is grounded in an actual spike measurement recorded in the spec
(§5.6, §6.6, parent §13). This one isn't: there is no "worst legal vehicle request, 50
distinct footprints, measured" row anywhere.

**Fix (replacement wording for §6.4 step 3 and §6.5):**
- §6.4 step 3, first bullet: append *"with `exact_phase=False`; vehicle floor counts don't
  need slice 1's CP-SAT proof — §6.6's `proven_optimal=true` figures come from the
  heuristic alone matching the layer upper bound on those specific inputs, which the plan
  re-verifies when it measures this section."*
- §6.5: append a new sentence and a new subsection: *"§6.5a Measured worst case (to be
  filled in by the plan before this limit ships): the worst legal vehicle request (50
  distinct footprints at the smallest legal dims, 100 mm, on the largest preset, gap 0,
  both orientations, pool on) is measured end to end; if it misses criterion 8's 3.0 s
  target, `distinct floor footprints per request` is lowered (not the target) until it
  passes, and the final value is recorded here."* This matches the pattern slice 1 and
  Phase 2 already use for their own caps and keeps the "stop and report, don't loosen the
  target silently" rule (criterion 8, bullet 4) honest for the vehicle endpoint too.

---

### C2 — The v3 Inputs model's name collides with the existing v2 `CaseDesignInputs` class

**Where:** §4.1 ("`CaseDesignInputs v3 = v2 fields with schema_version 3, plus inner: ...`")
vs. the existing Phase 2 model in `solver/src/palletopt_solver/casedesign/models.py`,
already named `CaseDesignInputs` (no version suffix) — confirmed by reading that file.
The spec itself gives the *other* two v3 wire types explicit suffixes:
`CaseDesignResultV3` (§5.4) and `CandidateV3` (§5.4).

**Problem:** §4.1's naming is the odd one out. Left as written, an implementer either (a)
creates a second Python class literally named `CaseDesignInputs` in `innerdesign/models.py`
— a real collision risk for imports, contract-generation scripts (`scripts/gen_contract.py`
presumably dispatches by class name) and the discriminated union's error messages — or (b)
mutates the existing v2 class in place, which breaks the explicit promise that "the v1 and
v2 contract files stay byte-identical" (C7) the moment any v3-only field leaks into v2's
schema.

**Fix:** replace §4.1's header line with: *"`CaseDesignInputsV3 = v2 fields (unchanged
class `CaseDesignInputs` in `casedesign/models.py`, imported, not modified) with
`schema_version: Literal[3]`, plus `inner: InnerSpec | null`"* and rename every other
occurrence of "CaseDesignInputs v3" in the spec (§4.1, §7, §8, §9) to `CaseDesignInputsV3`,
matching `CaseDesignResultV3` / `CandidateV3`.

---

### C3 — Unclear which schema_version the Case Designer emits when there's no inner but the user wants vehicles

**Where:** §9 Share link ("the v3 Case Designer payload = v2 payload with
`schema_version: 3` plus `vehicle_load: {...} | null`...; the v1 pallet-tool payload gains
the same optional `vehicle_load`...") and §2 Scope (vehicles are in scope for both tools,
not gated on inner cartons being used).

**Problem:** §9 only describes what the **v3** payload and the **v1** (pallet-tool)
payload look like with vehicle_load attached. It never says whether the Case Designer's
web client now **always** sends `schema_version: 3` (inner nullable, the common case), or
keeps sending plain v2 payloads whenever no inner is configured — in which case a
Case-Designer-without-inner + On-Vehicle + Share-link combination has nowhere to carry
`vehicle_load`, `view: "vehicle"` or `rank_by_vehicle`, and that feature combination is
unimplementable as written. Acceptance criterion 11 (the one E2E test) only exercises the
inner-carton path, so this gap would not be caught by the stated test plan.

**Fix:** add to §9, under Share link: *"Going forward the Case Designer always builds and
sends `schema_version: 3` requests and share payloads (`inner: null` is simply the common
case); the server's discriminated union keeps `schema_version: 2` as a legal, accepted —
but no longer client-emitted — variant, so every pre-existing v2 project and share link
still decodes and solves exactly as before (criterion 10)."* Add a non-inner + On-Vehicle +
share-link-round-trip case to criterion 11 or §10 of the testing strategy so this path has
coverage.

---

### C4 — Duplicate-from-share-link silently drops vehicle settings

**Where:** §8 Persistence ("`project_vehicle` ... Written and read with the project;
deleted with it.") vs. the slice-1 spec's Duplicate flow (slice-1 §8: "**Duplicate** POSTs
the decoded inputs as a new project ... and opens the new project in edit mode").

**Problem:** this spec deliberately keeps vehicle state (`vehicle_json`, `gap_mm`,
`allow_rotation`, `rank_by_vehicle`) **outside** `CaseDesignInputs`/`Inputs`, in its own
`project_vehicle` table keyed by `project_id` — a reasonable choice so existing project
persistence code doesn't need to change. But the Duplicate flow it's layered on top of only
knows how to POST `inputs` to create a new project. Nothing in §8 or §9 says the Duplicate
action also creates a `project_vehicle` row from the share payload's `vehicle_load`/`view`
fields. As written, duplicating any shared link that has a vehicle configured produces a
new project that has silently lost its vehicle/gap/rotation/ranking state — a real,
user-visible regression, not just an edge case.

**Fix:** add to §8: *"Duplicating a shared view (slice-1 §8) that carries `vehicle_load`
also creates the new project's `project_vehicle` row from the payload's `vehicle_load` and
`rank_by_vehicle`, in the same request that creates the project (both writes succeed or
both fail)."*

---

## Important findings

### I1 — The `casedesign/sweep.py` seam (`case_stage(inputs, product_like)`) doesn't specify how `product_like` relates to `inputs.product`

**Where:** §5, "Seam in `casedesign`" paragraph.

**Problem:** the real `sweep.py` (read for this review) has no single `case_stage`
function — enumeration is split across `_enumerate_search` / `_enumerate_fixed` /
`_enumerate_library`, each of which takes **only** `inputs: CaseDesignInputs` and reads
`inputs.product` internally; derive/filter/bound are three more separate functions
(`_derive_all`, `_apply_filters`, `_add_bounds`). The spec's one-line description —
`case_stage(inputs, product_like) -> list[Candidate-internal]` — doesn't say what
`product_like` is *for* once `inputs` is already present. Two readings are both
plausible and behave differently: (a) `product_like` is redundant with `inputs.product`
(the caller must build a full synthetic `inputs_with_inner_as_product` first, as §5.1
step 3's prose literally says, making the second argument pointless); or (b)
`inputs.product` is ignored inside `case_stage` and `product_like` is the sole source of
product geometry (requiring every internal function that currently reads `inputs.product`
to be rewired). This is the single most consequential refactor in the spec — it's the only
thing standing between "Phase 2 stays correct" and "Phase 2 silently regresses," guarded
only by the identity-gate test — and it shouldn't be left to whichever reading an
implementer picks first.

**Fix:** replace the seam description with an explicit, primitive-based signature,
consistent with `sweep.py`'s own documented convention ("P2-P4 take primitive tuples ...
the P1 <-> primitive conversion lives here"):
```
case_stage(product_dims_um: tuple[int,int,int], product_weight_mg: int,
           product_allowed_upright: tuple[str, ...], clearance_um: tuple[int,int,int],
           case: CaseSpec, sizing: Sizing, limits: SearchLimits,
           pallet: Pallet, constraints: Constraints,
           ) -> list[tuple[str, _Candidate]]
```
`design_cases()` (v2) calls it with `inputs.product`'s fields unpacked; `design_inner_cases()`
calls it once per inner shape with the inner's own outside dims, gross weight and allowed
uprights in place of a product — `inputs.product` is never read inside `case_stage` at all.
This removes the ambiguity by construction and matches the module's own stated design rule.

### I2 — §4.6 doesn't state whether Phase 2's `MAX_RAW_CANDIDATES` is also enforced per inner shape in a Designed-inner sweep

**Where:** §4.6 ("The Phase 2 cap (`MAX_RAW_CANDIDATES = 20,000`) still applies to the
case level of a **Fixed** inner.")

**Problem:** this sentence only covers the Fixed-inner path. It's silent on the Designed-
inner path, where each inner shape runs its own `case_stage` (per §5.1 step 3). It happens
to be mathematically guaranteed that a single inner shape's case-level raw count can never
exceed 20,000 while the joint cap (`MAX_JOINT_RAW = 30,000`) is satisfied — because
`inner_raw = Σ F(u)·O_p ≥ 2` always (one inner shape, `O_p = 2·|allowed_upright| ≥ 2`), so
`case_raw ≤ joint_raw / inner_raw ≤ 15,000 < 20,000`. But the spec doesn't say this, so an
implementer is left wondering whether to add a second, independent 20,000-candidate check
inside `design_inner_cases`'s per-shape loop (duplicate work) or trust the joint cap alone
(correct, but undocumented).

**Fix:** add to §4.6: *"This bound is inherited for free in the Designed-inner path: since
`inner_raw ≥ 2` always (every inner shape has at least the identity factorization and at
least two product orientations), `joint_raw ≤ 30,000` guarantees each inner shape's own
case-level raw count stays `≤ 15,000`, under Phase 2's 20,000 cap — no second,
per-inner-shape enforcement of `MAX_RAW_CANDIDATES` is needed."*

### I3 — Vehicle-load fails the whole request on one oversized footprint; casedesign degrades gracefully instead

**Where:** §6.5 ("each floor solve also passes slice 1's `check_problem_size` (a
vehicle-and-footprint pair failing it gets 422 with the slice 1 message)") vs. Phase 2's
own lazy per-candidate checks (parent spec §4.4: a failing candidate goes to `excluded`
with `PALLET_PROBLEM_TOO_LARGE`, the sweep never fails outright).

**Problem:** `loads` is explicit user input (up to 200 distinct, user-picked unit loads),
not a system-enumerated candidate set. Failing the **entire** `/api/vehicle-load` request
because one of several loads has a pathological footprint is a worse failure mode than
casedesign's own pattern for the structurally identical situation, and it means a user
comparing 5 vehicle loads loses all 5 results because of 1 bad one.

**Fix:** give oversized loads a per-load outcome instead of a request-level 422: add
`"PROBLEM_TOO_LARGE"` to the `reason` enum in §6.2, set that load's `count = 0`,
`limiting = null`, and let every other load in the request solve normally. Reserve the
422-on-`["loads"]` path for the already-specified structural caps (`loads` > 200, distinct
footprints > 50), which are O(1) to check before any solving starts.

### I4 — Vehicle's pool usage has no `BrokenProcessPool` fallback or `pool_degraded` flag, unlike its siblings

**Where:** §6.2 (`VehicleLoadResult.meta {distinct_footprints, timings_ms}`) and §6.5
("Floor solves use the shared pool when there are more than 8 distinct footprints") vs.
§5.2/§5.5, which spell out the fallback explicitly for case/inner design ("if a
`BrokenProcessPool` occurs mid-request, the remaining solves fall back to serial,
`meta.pool_degraded = true` is set...").

**Problem:** criterion 9 requires identical results "with or without the pool" for
**both** new endpoints, including vehicle-load. A crashed worker mid-vehicle-request with
no documented fallback either leaves the request to error out ungracefully or silently
relies on unstated behaviour — at minimum an observability gap versus its sibling modules.

**Fix:** state that `palletopt_solver.vehicle.load_vehicle` uses the same
BrokenProcessPool → serial-fallback pattern as §5.2, and add `pool_degraded: bool` to
`VehicleLoadResult.meta` in §6.2.

### I5 — `innerdesign/inner.py` doesn't say it reuses `casedesign/arrange.py`'s factorization/orientation code

**Where:** §5, module tree (`inner.py "inner enumeration (designed), fixed-inner fit,
inner orientation rules, inner canonical key"`).

**Problem:** ordered 3-factorizations of an integer and permutations of 3 axes filtered by
an allowed-upright set are exactly what `casedesign/arrange.py`'s `ordered_factorizations`
and `product_orientations` already do (confirmed by reading `sweep.py`'s imports from
`casedesign.arrange`). The spec doesn't direct `innerdesign/inner.py` to import and reuse
those functions rather than re-deriving equivalent logic, which risks the two
implementations silently diverging over time (e.g. a future off-by-one fix applied to one
copy and not the other) — exactly the kind of module-boundary leak the architect lens is
meant to catch.

**Fix:** add to §5's module tree entry for `inner.py`: *"imports `ordered_factorizations`
and the orientation-permutation helper from `casedesign.arrange` rather than
reimplementing them; `inner.py` adds only the inner-specific canonical key and the
upright-composition rule (§4.3)."*

### I6 — No explicit formula for `paperboard_*_per_unit` / `corrugated_*_per_unit`; their sum is only valid by a non-obvious cancellation

**Where:** §5.3 ("Per unit: `paperboard_area_per_unit_m2`, `paperboard_weight_per_unit_g`,
... `board_weight_per_unit_g` (the sum)").

**Problem:** the spec names the fields but not their denominators. The sum is only
dimensionally valid if both halves are expressed per the *same* unit of "unit" (the base
product, counted through the whole pallet). It happens to work out —
`paperboard_weight_per_unit_g = inner.board_weight_kg·1000 / units_per_inner` equals the
same figure you'd get dividing the case-level total paperboard
(`inner.board_weight_kg · inners_per_case`) by `units_per_case`, because `inners_per_case`
cancels — but that cancellation is non-obvious, and an implementer who instead divides the
inner's own board weight by `inners_per_case` (a natural-looking but wrong "spread across
the case" mistake) would silently produce numbers that don't sum correctly, with no stated
test to catch it.

**Fix:** add explicit formulas to §5.3: *"`paperboard_weight_per_unit_g = inner.board_weight_kg
× 1000 / units_per_inner` (equivalently, the case-level total `inner.board_weight_kg ×
inners_per_case`, divided by `units_per_case`); `corrugated_weight_per_unit_g =
case.board_weight_kg × 1000 / units_per_case`; `board_weight_per_unit_g` is their sum,
expressed per product unit throughout."* Add a unit test asserting
`board_weight_per_unit_g == paperboard_weight_per_unit_g + corrugated_weight_per_unit_g`
on the §4.4 worked example once it's carried through a full case.

---

## Minor findings

### M1 — No explicit string format for the vehicle `layout_key`'s footprint component or the innerdesign composite key's inner-key substring

**Where:** §6.2 (`layout_key` is `"<footprint key>:<count>"`) and §5.1 step 3 (`"<inner
key>#<case key>"`) vs. Phase 2's explicit, test-pinnable format (`candidate_key =
"<style>|<board>|<caliper_um>|..."`, Phase 2 spec §5.3).

**Fix:** define both "footprint key" and "inner key" as explicit, stable string formats
the same way Phase 2 does for `candidate_key`, so the identity/oracle tests this spec
calls for (§11) have something precise to pin.

### M2 — No module-layout tree for the new `vehicle/` package

**Where:** §6, which gives `palletopt_solver.vehicle.load_vehicle(...)` as a dotted path
but never a file tree, unlike `innerdesign/`'s explicit five-file breakdown in §5.

**Fix:** add a short tree, e.g. `vehicle/ {models.py (wire types), presets.py (§6.3 table),
load.py (load_vehicle, §6.4), limits.py (§6.5)}`, so the plan doesn't have to invent file
boundaries mid-build.

### M3 — "Placements are shrunk back by the gap" doesn't give the exact transform

**Where:** §6.4 step 3.

**Fix:** state the precise rule, e.g. *"packing uses pitch `(length + gap) × (width +
gap)`; each reported placement keeps its true `length_mm × width_mm` footprint (gap is
pitch-only, never added to a placement's own dims), so placements end up exactly
`gap_mm` apart with no further adjustment."*

### M4 — `VehicleLoadResult`'s placement schema has no room for a future stacking layer

**Where:** §6.2 (`placements: list[{x_mm, y_mm, dx_mm, dy_mm}]`) vs. Phase 5's roadmap
scope (double-stacking + axle/CoG, slice-1 spec §2).

**Fix:** not a blocker — D5 explicitly excludes double-stacking from this phase, and the
project already has a clean pattern for additive version bumps (v1→v2 files, never edited
in place) — but add one sentence to §13 Risks acknowledging that Phase 5 will need a
`vehicle-load v2` contract bump (a new `layer` field can't be added to v1's `placements`
without breaking the "v1 files never edited" rule), so that isn't a surprise when Phase 5
is scoped.

---

## What's solid (not re-litigated above)

- The closed-form `MAX_JOINT_RAW` cap (§4.6) is correctly derived and, per I2's check,
  already protects the per-inner-shape case stage without extra enforcement.
- The static global solve set (§5.1 step 5) correctly generalizes Phase 2's own
  `_select_solve_set` pattern (merge, sort by bound desc / key asc, apply lazy limits,
  take first 200) — reusing it, including `pallet_case_violation`, against `inputs.pallet`
  / `inputs.constraints` only, works unchanged for a v3-shaped request.
- The vehicle module's dependency direction (only on slice-1's `solve()`, never on
  `casedesign`/`innerdesign`) is clean and matches C2's stated rationale.
- Inner-shape dedup ordering (§5.1 step 2) and case-level dedup ordering (Phase 2 §5.1
  step 4, reused) are both fully deterministic and consistently specified.
- The identity-gate discipline for the `casedesign` refactor (pinned pre-refactor output,
  running "alone, first") is the right mitigation *in principle* for I1 — it just needs a
  precise target signature to pin against.

---

**Review file:** `docs/superpowers/specs/reviews/p3-architect-review.md`
**Severity counts:** Critical 4, Important 6, Minor 4.
