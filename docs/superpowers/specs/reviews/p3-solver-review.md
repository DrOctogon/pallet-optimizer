# Phase 3 design spec — maths/algorithms review

Reviewer: code-reviewer subagent (maths/algorithms pass only; no implementation code to review yet — `innerdesign/` doesn't exist in the repo).
Spec reviewed: `docs/superpowers/specs/2026-10-22-inner-cartons-vehicles-design.md` (commit `9a18b1c`).
Method: re-derived every cited number with exact (`Fraction`) arithmetic and/or the real slice-1 solver (`solver/src/palletopt_solver`), via throwaway scripts under
`~/.hermes/cache/scratch/p3-spec-review/` (and the existing `p3iv-research` spikes). All script output quoted below is from actual runs, not hand calculation.

**Verdict: Approve with comments.** The combinatorics and geometry are sound and every number I could independently recompute matches exactly (§4.2, §4.4, §4.6, §5.6, §6.3, §6.6, criterion 11). The one Critical finding is a real gap between a stated acceptance range (§6.5's "100 mm" floor) and the reused slice-1 limit module's actual behaviour at vehicle scale — worth fixing or explicitly disclaiming before the plan locks `MAX_CASES_PER_LAYER` etc. as "unchanged for vehicles."

---

## Critical (1)

### C1 — §6.5's "footprint dims 100–5,000 mm" is dead on arrival for *every* shipped vehicle, because `check_problem_size` is reused unmodified at vehicle scale

**Spec text (§6.5):** *"...each floor solve also passes slice 1's `check_problem_size` (a vehicle-and-footprint pair failing it gets 422 with the slice 1 message). Footprint dims 100–5,000 mm."*

`check_problem_size`'s `MAX_CASES_PER_LAYER = 1,200` was calibrated against slice‑1 **pallets** (≤ ~1.22 m × 1.02 m, per `limits.py`'s own docstring probe table). Vehicle floors are 6–16 m. Reusing the same constant means the *cases-per-layer* estimate `(Lc·Wc)//(a·b)` blows past 1,200 for small footprints long before the vehicle floor is actually a hard problem to solve (it's one layer, closed-form `floor(L/a)*floor(W/b)` — never slow). I measured the actual rejection boundary on all 8 presets, binary-searching the smallest square footprint that still validates (script: `check_problem_size_vehicle.py`):

```
iso-20:           min passing footprint = 108 mm   (container 5898.0 x 2352.0 mm)
iso-40:           min passing footprint = 154 mm   (container 12032.0 x 2352.0 mm)
iso-40hc:         min passing footprint = 154 mm   (container 12032.0 x 2352.0 mm)
iso-45hc:         min passing footprint = 163 mm   (container 13556.0 x 2352.0 mm)
us-53-van:        min passing footprint = 183 mm   (container 16002.0 x 2489.2 mm)
us-48-van:        min passing footprint = 174 mm   (container 14478.0 x 2489.2 mm)
eu-136-curtain:   min passing footprint = 167 mm   (container 13600.0 x 2450.0 mm)
eu-136-mega:      min passing footprint = 168 mm   (container 13600.0 x 2480.0 mm)
```

At the spec's own stated floor (100 mm × 100 mm, H-only, 1,500 mm tall, gap 0), **all eight built-in vehicles reject with a 422** before any floor solve runs:

```
=== footprint 100x100 mm, height 1500mm, H-only ===
  iso-20:    per_layer_est=1,387 -> REJECTED (limit 1,200)
  iso-40:    per_layer_est=2,829 -> REJECTED
  iso-40hc:  per_layer_est=2,829 -> REJECTED
  iso-45hc:  per_layer_est=3,188 -> REJECTED
  us-53-van: per_layer_est=3,983 -> REJECTED
  us-48-van: per_layer_est=3,603 -> REJECTED
  eu-136-curtain: per_layer_est=3,332 -> REJECTED
  eu-136-mega:    per_layer_est=3,372 -> REJECTED
```

So up to 83 mm (45% of the documented 100–183 mm span, vehicle-dependent) of the §6.5 legal range is unreachable with every shipped preset — only custom (user-entered) vehicles smaller than the presets could ever exercise the low end of the validator's own stated range. This isn't a slowness problem (the vehicle floor solve is O(1)/closed-form for one layer); it's an over-tight reused constant. It will also surface a confusing error: `check_problem_size`'s message is hardcoded to slice‑1's case/pallet wording ("*Case is too small for this pallet: about 3,983 cases per layer upright — the limit is 1,200...*"), which §6.5 says is reused verbatim ("422 with the slice 1 message") — a user loading a small footprint onto a vehicle will see "pallet"/"case" language in a context that has neither.

**Fix (exact replacement wording), §6.5:**

> Replace:
> `each floor solve also passes slice 1's check_problem_size (a vehicle-and-footprint pair failing it gets 422 with the slice 1 message). Footprint dims 100–5,000 mm.`
>
> With:
> `each floor solve also passes a vehicle-scale problem-size check: the same per-layer/per-pallet/raster-point formulas as slice 1's check_problem_size, but with constants re-measured against vehicle-floor containers (up to 16,002 x 2,489.2 mm), not pallet-sized ones — reusing slice 1's MAX_CASES_PER_LAYER = 1,200 unchanged rejects every built-in preset below roughly 110-185 mm (vehicle-dependent; see plan bench), leaving most of the declared 100-5,000 mm footprint range unusable. The violation message is reworded for the vehicle context ("Unit load is too small for this vehicle: about N positions per floor...") rather than reusing slice 1's case/pallet wording. Footprint dims 100-5,000 mm, down-scoped per vehicle by the measured constant.`

The plan should add a bench task to re-derive `MAX_CASES_PER_LAYER`/`MAX_CASES_PER_PALLET`/`MAX_RASTER_POINTS_PER_AXIS` (or a vehicle-specific variant) against the 8 preset floors the same way `limits.py`'s existing docstring documents the pallet-scale derivation, rather than assuming "unchanged" is safe.

---

## Important (3)

### I1 — §4.6's `MAX_JOINT_RAW` closed-form cap overestimates the true enumeration size by an inconsistent, orientation-dependent margin, so the rejection threshold (and the error message's reported count) is misleading

The formula (`joint_raw = (Σ F(u)·O_p) × (Σ F(c)·O_i)`) is correctly derived and I confirmed both headline examples exactly:

```
sum F(2..12) = 73  (expect 73);  side upright-only = 146 -> joint_raw 21,316  (matches spec)
sum F(2..8)  = 37  (expect 37);  side all-orientation = 222 -> joint_raw 49,284  (matches spec)
```

But it bounds the *raw inner-shape count* (pre inner-dedup) times the *raw case count per inner shape*, not the true total (`distinct inner shapes × case-stage raw per inner`), because step 2 dedups inner shapes *before* step 3 ever runs `case_stage` on them (§5.1). Running the actual joint sweep (`joint_sweep.py`, reusing the existing `p3iv-research` spike) reproduces every count in §5.6's table exactly:

```
units 2-12 x inners 2-12, upright:        raw_inner=146 distinct_inner=121 raw_case=17,155 (spec: 17,155 ✓)
units 2-8  x inners 2-8,  all orient.:    raw_inner=222 distinct_inner=145 raw_case=29,341 (spec: 29,341 ✓)
```

Comparing the closed-form cap to the true measured `raw_case`:

| Request | closed-form `joint_raw` | true `raw_case` | overestimate |
|---|---|---|---|
| units 2–12 × inners 2–12, upright | 21,316 | 17,155 | **+24%** |
| units 2–8 × inners 2–8, all orientations | 49,284 | 29,341 | **+68%** |

The spec's own named rejection example is the clearest symptom: it is presented as "222 × 222 = 49,284 (**rejected**; measured 4.0 s)" against `MAX_JOINT_RAW = 30,000` — but the *actual* number of case candidates that request would enumerate is 29,341, **under** the 30,000 cap. The rejection is really doing double duty as a speed gate (4.0 s already misses the ≤ 3.0 s "range" target in criterion 8), which is a legitimate reason to reject, but the 422 body (modelled on `casedesign/limits.py`'s existing `raw_candidate_count` message pattern: `"this request would produce {count:,} candidate case sizes..."`) would show **49,284**, overstating the true number by 68% and giving implementers/testers the wrong intuition for where the real boundary is. Because the overestimate ratio varies with `O_p`/`O_i` (2× for upright-only vs 6× for all-orientation), the *same* nominal cap corresponds to a materially different real-candidate ceiling depending on `allowed_upright` — upright-only requests get more real headroom than all-orientation ones for the same `joint_raw` score.

**Fix (exact replacement wording), §4.6:** after the existing cap paragraph, add:

> `joint_raw is a loose upper bound on the true pre-filter candidate count (it uses raw, pre-dedup inner-shape count rather than distinct inner shapes), by design — like Phase 2's raw_candidate_count. Because the looseness factor varies with the number of allowed uprights (measured: ~1.24x for upright-only ranges, ~1.68x for all-orientation ranges, see plan bench), the 422 body's reported count is an upper bound, not the number of candidates that would actually be enumerated; the message says so explicitly ("up to {count:,} candidate case sizes, over the limit of {MAX_JOINT_RAW:,}").`

### I2 — The vehicle-floor 422 message text is unreviewable as written because it's borrowed verbatim from a different domain

Covered in C1's fix above (reword the message for the vehicle context); listed separately here because it's a distinct, independently-fixable defect from the numeric-range gap: even once/if the constants are recalibrated, *any* vehicle-and-footprint pair that is legitimately too fine-grained for a given vehicle (e.g. someone genuinely does pick a 150 mm case on a 20' container) will still 422 with "Case is too small for this pallet," which names neither a case nor a pallet in the vehicle-load UI.

### I3 — §9's worked summary line's numbers aren't independently re-derivable from this spec

> *"30 pallets · 50 cases each · 1,500 cases · payload 86% · limited by floor" ... (every number comes from the result; 30 × 520.72 kg = 15,622 kg of 18,144 kg)*

I confirmed `30 × 520.72 = 15,621.6 kg`, rounds to the stated `15,622 kg`; and `15,621.6 / 18,143.69 = 0.8611` → the stated `86%`. These are internally consistent, so no arithmetic error. But `520.72 kg` is the gross weight of "the pallet tool's starter case" on GMA — a value defined in an earlier spec (`2026-10-21-pallet-optimizer-design.md`) that isn't quoted or pinpoint-cited here, so a reviewer (or the test author who has to pin this exact sentence per §11's test list) cannot re-derive `520.72` from this document alone, unlike the §4.4 worked check which is fully self-contained.

**Fix (exact replacement wording), §9:** after the sentence, add a parenthetical citing the source: `(the starter case and its 520.72 kg/50-case GMA solution come from <doc>, <section/example id>; restated here only for the UI copy, not recomputed)` — or inline the starter case's `length_mm/width_mm/height_mm/weight_kg` so the example is self-checking like §4.4.

---

## Minor (3)

### M1 — The single-orientation-grid optimality claim (§6.4 step 3) is asserted without justification

> *"One orientation → the single-orientation grid `⌊(L+g)/(a+g)⌋ × ⌊(W+g)/(b+g)⌋`, which is optimal for a fixed orientation..."*

This is true, but it is a correctness-critical claim (criteria 4/5/7 all depend on it), and it is easy to conflate with the *different* fact that `basic.py`'s `homogeneous_count` for a single slice-1 *upright* computes `max(⌊x/a⌋⌊y/b⌋, ⌊x/b⌋⌊y/a⌋)` — i.e. it silently tries **both** 90°-swapped footprints even within "one upright." The vehicle case is legitimately different (only one swap is physically legal, because of the door-width gate), and for that case grid-is-optimal holds by a one-line argument: for any split of the container into pieces (two-block/guillotine/pinwheel all reduce to splits plus homogeneous fills within a single fixed a×b orientation), each piece's count is `⌊p/a⌋·⌊q/b⌋` for its own size, and `⌊p1/a⌋+⌊p2/a⌋ ≤ ⌊(p1+p2)/a⌋` (floor sub-additivity) for any split `p1+p2=L`, so no split-based scheme can ever beat the plain grid when the orientation is fixed. I verified this holds on every case I tried and it generalizes cleanly; recommend adding this one-liner (or a citation) so a future reader doesn't have to independently re-derive it, and doesn't accidentally "fix" the vehicle formula to match `homogeneous_count`'s two-orientation max (which would violate the door-width constraint that justified calling it "one orientation" in the first place).

### M2 — §9's prose rounds `max_payload_kg` differently from §6.3's table

§6.3 states `us-53-van` payload as `18,143.69` kg (40,000 lb exactly: `40000 × 0.45359237 = 18,143.6948`, confirmed). §9's example sentence displays `18,144 kg`. Harmless (it's a UI-copy rounding, and `18,143.69` rounds to `18,144` at 0 dp), but worth a one-line note that §9's number is a display rounding of §6.3's stored constant, not a second independent constant — otherwise a future contributor "fixing" one to match the other could introduce a real drift.

### M3 — The two "derived" inner blank-height formulas (seal end, auto-bottom) have no worked check

§4.4's worked check only exercises the RTE formula (`H + 2W + 3t + 2T`). The seal-end (`H + 2W + 3t`, no tuck term) and auto-bottom (`H + 2W + 3t + T`, one tuck term) formulas are each flagged `derived` (appropriately — they're estimates per the Oliver Inc. guide citation), but §11's test plan ("each style on hand-computed cases") has no concrete numbers to pin a test against, unlike RTE. Recommend adding one more worked line per derived style (reusing the same 3×2×1/100×50×200 mm product so the inside/outside numbers are already verified) so the oracle test has a citable, reviewed target rather than being invented at implementation time.

---

## Verified correct (recomputed, no finding)

All of the following were independently recomputed (exact `Fraction` arithmetic or the real slice-1 solver) and matched the spec exactly:

- **§4.2 paperboard table**: `caliper_mm = pt × 0.0254` and `gsm = 22 × pt` for every row (16/18/24 pt SBS, FBB-18, CCNB-20 at 20 pt → 0.508 mm/440 gsm).
- **§4.4 worked check**: inside `301 × 101 × 201`, outside `301.9144 × 101.9144 × 201.9144`, blank `820.8288 × 434.3716`, area `0.356545 m²`, board weight `141.192 g` (`23.532 g`/unit), gross `3.141192 kg` — every digit reproduced.
- **§4.6 joint-cap examples**: `Σ F(2..12) = 73` and `Σ F(2..8) = 37` (verified via `ordered_factorizations_count`), giving `146×146 = 21,316` and `222×222 = 49,284` exactly as stated (see I1 for the caveat on what this bound actually measures).
- **§4.6/§5.1 orientation composition (product → inner → case → pallet)**: traced through `arrange.py`'s `allowed_case_uprights` and confirmed it's generic enough to be reused unchanged one level up for "inner in case," and that feeding the inner's *already-filtered* allowed-upright set into the existing Phase 2 case-level code automatically and correctly propagates the full 3-level composition — no separate "case on pallet, through the inner" code is actually needed, §4.3's prose for that bullet is just explaining what already falls out.
- **Inner dedup safety** (the task's specific worry: same outside dims, different arrangement, could a better candidate be dropped?): since outside dims are a pure function of inside dims (fixed caliper/clearance), two arrangements that coincide on outside dims *and* units *and* derived allowed-uprights must also coincide on inside dims, blank, weight and `inner_fill` — so the dedup key's equivalence classes are exactly the set of candidates that are genuinely indistinguishable at the case/pallet level. No information loss found.
- **Area bound validity** (`upper_bound_units = units_per_inner × Phase-2-bound-in-inners`): valid, because `units_per_inner` is a fixed per-inner-shape multiplier, so scaling a valid upper bound on inners-per-pallet by it yields a valid upper bound on units-per-pallet.
- **Determinism**: `_select_solve_set`'s sort key (`-upper_bound_units, composite key`) and `executor.map`'s order-preservation make the static solve set and job ordering independent of pool vs. serial execution; composite keys are unique by construction (deduped inner key × deduped case key).
- **§5.6 measured feasibility table** (non-timing columns): reran the existing `joint_sweep.py` spike and reproduced every `raw`/`distinct`/`solved` number exactly for all 6 rows (174/88/88; 1,188/600/200; 4,891/2,468/200; 17,155/8,630/200; 29,341/14,783/200; 118,333/59,444/200). Timings are hardware-dependent (spec already disclaims "noisy laptop") and not independently checkable.
- **§6.3 unit conversions**: US van inch→mm (`630/98/108/94 in × 25.4`) and payload lb→kg (`40,000 lb × 0.45359237 = 18,143.69 kg`) both exact.
- **§6.6 vehicle-count table**: reran slice-1 `solve()` for all 8 vehicles × 3 pallets at `gap_mm=0`, reproduced the table exactly, all `proven_optimal=true` (script: `vehicle_counts_check.py`). Also reran at `gap_mm=25` and confirmed the prose claim: EUR1 in `eu-136-curtain` drops from 34 to 33, matching stated practice.
- **Criterion 11** ("30 pallets" for the starter case on GMA in a 53' van): matches the §6.6 table (`us-53-van`/GMA = 30).
- **Gap modelling**: the `(length+gap)×(width+gap)` inflate-then-shrink technique is exactly the standard construction for enforcing a minimum inter-item gap with no trailing gap after the last row/column (`⌊(L+g)/(a+g)⌋` is precisely the largest `N` with `N·a + (N-1)·g ≤ L`), and calling the *full* `solve()` (which internally mixes both 90° sub-orientations via `homogeneous_count`) is correct specifically because it's only used when *both* door orientations are legal — the spec correctly restricts the closed-form single-orientation grid to the case where mixing would be physically illegal.
- **Slice-1 validator edge cases** (explicitly asked for in the review brief): `Inputs` with `pallet.height_mm=1`, `pallet.weight_kg=0`, `constraints.max_layers=1`, and `max_load_height_mm = 1 + height` (tight) all validate successfully — confirmed by direct construction, not just inference from the existing spike's working example.
- **Blank formulas, plausibility per style**: RTE/STE sharing one formula (same panel set, different flap hinge) is consistent with the cited guide; seal-end dropping the `+2T` term and auto-bottom keeping only `+T` are plausible bounding-rectangle approximations for their respective closure mechanics, and both are already correctly flagged `derived` (see M3 for a documentation-completeness suggestion, not a math objection).

---

## Could not verify (out of scope / no implementation to run)

- `innerdesign/` doesn't exist in the repo yet (confirmed via file search), so nothing in §5 could be checked by running real production code — all §4.6/§5.6 numbers above were checked against the throwaway spike (`p3iv-research/spike/joint_sweep.py`), which the spec itself cites as the source of those numbers, not against shipped code.
- §9's `520.72 kg` / `86%` example depends on an external "starter case" definition not included in this document (see I3) — I could confirm internal consistency (30 × 520.72 ÷ 18,143.69) but not the `520.72 kg` figure's own derivation.
- Timing figures throughout (§4.6, §5.6, §6.6, criterion 8) are hardware-dependent; I reproduced the *counts* exactly but my absolute millisecond numbers differ from the spec's (expected, both documents disclaim "noisy laptop"/"Tyler's Mac").

---

## Scripts used (not committed, per the clean-room/throwaway-spike convention)

All under `~/.hermes/cache/scratch/p3-spec-review/`:
- `vehicle_counts_check.py` — §6.6 table + gap_mm=25 check.
- `check_problem_size_vehicle.py` — C1's rejection table.
- `worked_check_and_validators.py` — §4.4/§4.6 exact arithmetic + slice-1 validator edge cases.
- Reused unmodified: `~/.hermes/cache/scratch/p3iv-research/spike/joint_sweep.py` for §5.6.
