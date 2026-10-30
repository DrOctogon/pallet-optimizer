# Phase 6 shipping-quotes spec — maths/rules review

Reviewed: `docs/superpowers/specs/2026-10-29-shipping-quotes-design.md` §2 (estimates),
§4.2 (money), §5 (limits/perf), §8 criteria 1–2, against the cited carrier research
`docs/research/shipping-quotes/3-shipping-rules.md`.

Method: every worked number was independently recomputed in Python (not read off the
spec's own table) under `~/.hermes/cache/scratch/p6-rev-math/`, and the freight/vehicle
numbers were run through the actual solver (`palletopt_solver.mixed.build.build_mixed_pallets`
on `docs/contract/mixed-pallet-request.v4.example.json`, and
`palletopt_solver.vehicle.load.load_vehicle` with the real `us-53-van` preset from
`VEHICLE_PRESETS`), not re-derived by hand from the spec's description of them.

**Verdict:** the E1–E4 parcel numbers, the F1–F3 density/class numbers, the 13 NMFC band
edges, the linear-feet tie rule, and the `trucks_53ft` worked example all reproduce
exactly. Two real rule/implementation gaps and one self-contradicting performance target
were found; see Critical findings below.

---

## Recomputed values (independent, not copied from the spec table)

### §2.2 Parcel — E1–E4

| # | Input (mm, kg) | dims_in | cube_in³ | actual_lb → up | DIM FX/UPS | DIM USPS | Billable FX/UPS / USPS | Flags | Spec match? |
|---|---|---|---|---|---|---|---|---|---|
| E1 | 400×300×250, 12 | 16,12,10 | 1,920 | 26.455→27 | 14 | 14 | 27 / 27 | none | ✅ exact |
| E2 | 600×500×400, 5 | 24,20,16 | 7,680 | 11.023→12 | 56 | 56 | 56 / 56 | USPS `length_22_30`, `volume_over_2ft3` | ✅ exact |
| E3 | 1250×400×300, 20 | 50,16,12 | 9,600 | 44.092→45 | 70 | 70 | 70 / 70 | FedEx `AH` (longest 50>48; L+girth 106>105); UPS `AH` (longest>48); USPS `length_over_30`, `volume_over_2ft3` | ✅ exact |
| E4 | 300×200×150, 2 | 12,8,6 | 576 | 4.409→5 | 5 | null (≤1 ft³) | 5 / 5 | none | ✅ exact |

`inch_up`, `lb`, girth/L+girth all reproduce the spec's §2.1 formulas; the `1e-9` epsilon
correctly keeps 1219.2 mm → 48 in (not 49) and every E1–E4 dimension lands on the spec's
quoted value.

### §2.3 Freight — F1–F3 (F1 run through the real build, not hand-derived)

`build_mixed_pallets` on the v4 example gives build `B1`: `load_height_mm=550.0`,
`gross_weight_kg=99.0` (74 kg cargo + 25 kg pallet — confirms "weight including the
pallet"), and a placement bounding box of 1200.0×800.0 mm (both ≤ the 1219.2×1016 mm
deck, so the deck wins per §2.3's "the deck, or the bounding box... if larger").

| # | Dims_in (max(deck,bbox)) | cube_ft³ | weight_lb | density | class | Spec match? |
|---|---|---|---|---|---|---|
| F1 | 48×40×22 (deck wins; height 550 mm already includes the 150 mm deck per §2.3's opening sentence) | 24.4444 | 218.2576 | 8.9287 | 100 | ✅ exact |
| F2 | 48×40×48 | 53.3333 | 500 | 9.3750 | 100 | ✅ exact |
| F3 | — | — | — | 10.000 / 9.999 | 92.5 / 100 | ✅ exact |

All 13 NMFC band edges reproduce lower-inclusive/upper-exclusive exactly (e.g. at the
density=10.0 edge: 92.5; at 10.0−ε: 100; checked all 12 boundaries 1,2,4,6,8,10,12,15,
22.5,30,35,50).

### §2.3 / §8.2 trucks & linear feet (run through the real `load_vehicle`, `us-53-van` preset)

| Scenario | Spec claim | Recomputed | Match? |
|---|---|---|---|
| 40 GMA 1219.2×1016×1500 mm @ 600 kg | 30/van (floor-limited), 2 trucks | `floor_count=30`, `payload_count=30`, `limiting="floor"`, ⌈40/30⌉=2 | ✅ |
| 40 GMA @ 900 kg | 20/van (payload-limited, 40,000 lb), 2 trucks | `floor_count=30`, `payload_count=20`, `limiting="payload"`, ⌈40/20⌉=2 | ✅ |
| 12 GMA, linear feet | 2 across either way, tie→40 in rows, 6 rows → 20.0 ft | ⌊98/40⌋=⌊98/48⌋=2; row depth 40 in (shorter); ⌈12/2⌉×40/12 = 20.0 | ✅ |
| 13 GMA, linear feet | 23.3 ft | ⌈13/2⌉×40/12 = 23.333… → 23.3 | ✅ |

`max_payload_kg` for `us-53-van` = 40,000 lb × 0.45359237 = 18,143.6948 kg;
18,143.6948/900 = 20.159… → floor 20, matching the "payload-limited at 40,000 lb" claim exactly.

---

## Critical findings

### M-C1 — `billable_lb`'s formula (§2.2) omits the two per-carrier overrides the same section describes in prose

§2.2 gives one formula for all three carrier families: `billable_lb = max(actual_lb_up,
dim_lb or 0)`. Two sentences later, the same section states two carrier-specific
overrides that this formula does not implement:

- *"USPS... DIM above 70 lb is billed at 70 (a flag notes it)."* — but nowhere does
  `dim_lb` get capped at 70 before the `max()`; the formula uses the raw,
  uncapped `ceil(cube/139)`.
- *"When `Large` applies, UPS `AH` is suppressed... and billable becomes max(billable, 90)."*
  — this 90 lb floor is also not folded into the stated `billable_lb` formula; it reads
  as an afterthought bolted onto a `Large`-flag bullet, not a documented step of the
  billable-weight computation itself.

Recomputed counter-examples (neither is covered by E1–E4, which all stay ≤70 lb DIM and
never trigger UPS `Large`, so the gap passes the acceptance tests as written):

| Case | dims_in | cube_in³ | actual_lb_up | raw `dim_lb` | naive `billable_lb` | correct per spec's own prose | Direction of error |
|---|---|---|---|---|---|---|---|
| USPS DIM>70 | 30×30×14 | 12,600 | 5 | 91 | **91** | 70 (DIM capped) | **overcharges** by 21 lb-equivalent |
| UPS `Large` (longest 100 in > 96) | 100×10×8 | 8,000 | 5 | 58 | **58** | 90 (Large min) | **undercharges** by 32 lb-equivalent |

Both directions are real: the USPS gap over-quotes (annoying but safe), the UPS gap
under-quotes (a shipper is told a lower price than the carrier will actually charge —
the more damaging direction for a "quotes" product per D1).

**Fix:** make `billable_lb` carrier-specific, not one shared formula:
- USPS: `dim_lb_capped = min(dim_lb, 70) if dim_lb is not None else None`; `billable_lb = max(actual_lb_up, dim_lb_capped or 0)`.
- UPS: compute the generic `billable_lb` first, flag `Large`, then `billable_lb = max(billable_lb, 90)` *when* `Large` fires, and suppress `AH` in the same step.
- Add two property-test cases (or two more worked examples, "E5"/"E6") that exercise DIM>70 for USPS and `Large` for UPS, since none of E1–E4 does.

### M-C2 — §5's "60 distinct footprints" performance target cannot occur with the cited solver, and the measured time at the max it does allow is ~5–14× over budget

§5.1 says: *"With `trucks_53ft`, ≤ 300 ms at 60 lines, measured in-process with the
serial pool. If the vehicle solver exceeds this at 60 distinct footprints, `trucks_53ft`
falls back to..."* — this frames 60 distinct footprints as a real input to measure.

But `VehicleLoadInputs` (the actual model `load_vehicle` consumes) already caps
`distinct_footprints` at `vehicle/limits.py`'s `MAX_FOOTPRINTS = 50` and raises a
`ValidationError` before any solve runs. A request with 60 distinct handling-unit
footprints — which §2.5 itself permits (`handling units ≤ 60`) — cannot reach
`load_vehicle` at all; it 422s. The 300 ms target as worded is therefore untestable at
the stated input size, and the 60-vs-50 mismatch between §2.5's own limit and the cited
solver's `MAX_FOOTPRINTS` is an internal inconsistency independent of timing.

Measured (this review, real `load_vehicle`, `us-53-van` preset, 50 distinct footprints —
the maximum the model allows — 20 units each, random dims in the UnitLoad-legal range,
most needing a real "both orientations" CP-SAT floor solve rather than the cheap
single-orientation grid path):

| Path | Elapsed |
|---|---|
| Serial (`executor=None`, the documented default) | **4,197 ms** |
| Pooled, 8 workers (`ProcessPoolExecutor`) | **1,648 ms** |

Both are far over the 300 ms target — serial is ~14× over, and even the pooled path
(which needs a process pool to be wired up; §5.1 doesn't say one is used for this call)
is ~5.5× over. §5's own fallback ("a single-footprint solve per distinct footprint") is
not actually cheaper than what `load_vehicle` already does per footprint internally, so
it does not close this gap by itself.

**Fix:**
1. Either raise `MAX_FOOTPRINTS` to cover §2.5's 60-handling-unit case, or cap §2.5's
   handling-unit limit so it can never exceed `MAX_FOOTPRINTS` — pick one and state the
   relationship explicitly instead of letting two different limits (60 vs 50) silently
   collide at request time.
2. Re-measure the 300 ms target with the actual code path the API will use (pool or
   not) at a *reachable* footprint count, and if it's still not achievable, change the
   number or the mitigation (e.g., cap the number of "both-orientation" footprints that
   get a real CP-SAT solve per request, falling back to a cheaper closed-form bound for
   the rest) rather than asserting a budget the code already fails to meet at its own
   ceiling.

---

## Important findings

### M-I1 — §2.3's `trucks_53ft` sum-of-fractions formula for multi-line shipments is a heuristic, not a provable bound, and can go either direction

§2.3: *"With several lines it's a sum-of-fractions bound: ⌈Σ (line pallets /
units_per_vehicle)⌉."* Calling this a "bound" implies a guaranteed relationship to the
true minimum trucks needed. It is not one in general, in either direction:

- **Can overestimate:** if one line is floor-limited and another is payload-limited
  with negligible impact on the other's binding resource (e.g. a line with large
  footprint/zero weight and a line with tiny footprint/large weight), the two can share
  a truck far more efficiently than the fractional sum predicts, because
  `units_per_vehicle` for each line already bakes in whichever resource is *worse* for
  that line alone. Worked check: floor cap 100 units²; line A footprint 50→cap 2, line B
  footprint 49→cap 2; 1 of each physically fits in one truck (99 ≤ 100), but the formula
  gives ⌈1/2+1/2⌉ = 1 only by luck of these particular numbers — slightly different caps
  (e.g. A footprint 51→cap 1, B footprint 49→cap 2) push the sum to ⌈1/1+1/2⌉=2 while the
  true floor usage (51+49=100) still fits one truck.
- **Can underestimate:** the fractional sum assumes different lines' *leftover* floor
  capacity is freely shareable, which is only true for weight (a scalar) — it is not
  generally true for floor area, because two distinct footprints that each tile a
  truck's floor perfectly on their own do not necessarily interlock with each other's
  grid. A request combining several geometrically awkward, mutually incompatible
  footprints can need strictly more trucks than ⌈Σ (n_i / cap_i)⌉ predicts.

The spec already hedges this with *"it is labelled an estimate and is never shown as a
load plan,"* which limits real-world damage, but the current wording doesn't say *why*
it can be wrong or in which direction, so a reader could reasonably treat it as a safe
lower bound (overshoot-safe) when it is not.

**Proposed replacement wording:** *"Trucks = max over lines of ⌈line pallets /
units_per_vehicle⌉ when there is a single line (exact). With several lines, trucks ≈
⌈Σ (line pallets / units_per_vehicle)⌉ — a **heuristic**, not a guaranteed bound: it can
under-count when dissimilar footprints don't actually share floor space as efficiently
as the sum assumes, and can over-count when lines are limited by different resources
(floor vs. payload) that would combine better than the sum implies. It is always labelled
an estimate and never shown as a load plan; multi-line shipments should treat the number
as approximate in both directions, not just as a safe minimum."*

### M-I2 — UPS's fixed divisor (139) silently assumes daily/account rates; the no-account estimate doesn't disclose this

§2.4 fixes one UPS DIM divisor (139) in the `RuleSet`. The cited research
(`3-shipping-rules.md` §1) explicitly flags that UPS uses 139 for **daily/account
rates** but **166 for retail rates (incl. The UPS Store)**. §2's estimate endpoint runs
*"without any account"* (C3) — by construction the tool cannot know, for a UPS package,
whether the eventual rate will be a daily/account rate or a retail rate, yet it reports
one authoritative DIM/billable number computed at /139. For a retail-rate customer, the
real UPS DIM weight is calculated at /166 (smaller DIM weight, generally a lower
billable), so the estimate would be a conservative overshoot (safe direction) — but this
assumption is nowhere stated to the user.

**Fix:** either note in the UI/response (e.g., a `notes` entry or the "not applied"-style
caveat already used for USPS ≤1 ft³) that the UPS DIM/billable figures assume
daily/account rates, or make the assumption an explicit `sources`-style comment in the
`RuleSet` next to the UPS divisor value so a future rate-table update doesn't silently
drop it.

---

## Minor findings

### M-M1 — Linear-feet rounding mode (§2.3) is unspecified

*"Linear ft = ⌈pallets / per_row⌉ × row_depth_in / 12, to 1 dp."* doesn't say whether
"to 1 dp" rounds half-up, half-even, or truncates. It doesn't affect the two worked
examples (20.0 and 23.333…→23.3 round the same way under any common rounding mode), but
the spec is explicit about rounding mode everywhere else (inch_up's epsilon, money's
half-up) — this one field should say so too for consistency, e.g. "to 1 dp, half-up,
matching C8's money convention."

### M-M2 — §2.5 vs §4.3 handling-unit line limits (60 vs 20) aren't cross-referenced

§2.5 (the no-account estimate) allows up to 60 handling-unit lines; §4.3 (the freight
*quote* endpoint) caps the same kind of input at 20 lines. This is plausibly intentional
(quotes are costlier/slower than estimates), and isn't itself a math error, but given
M-C2's 50-vs-60 `MAX_FOOTPRINTS` collision, it's worth a one-line note in §2.5 or §4.3
making clear that the 60-line estimate limit and the 20-line quote limit are
deliberately different, so a future reader doesn't assume one was meant to mirror the
other (or "fix" one to match the other without re-checking `MAX_FOOTPRINTS`).

---

## Confirmed correct (no finding)

- `inch_up` epsilon direction and value (`-1e-9`) — correctly keeps exact-inch mm values
  (1219.2 mm → 48 in, not 49) across all of E1–E4, F1, and the 40-GMA-pallet truck case.
- E1–E4's flags (FedEx/UPS `AH`, USPS `nonstd` sub-codes) — all four reproduce exactly,
  including the double-trigger in E3 (`AH` via both longest>48 and L+girth>105).
- The NMFC 13-band table and its lower-inclusive/upper-exclusive edge semantics — all 12
  boundaries checked both sides, match `3-shipping-rules.md` §3 exactly.
- F1's handling-unit dimensions, run through the real `build_mixed_pallets` pipeline
  (not hand-derived): the build's bounding box (1200×800 mm) is smaller than the pallet
  deck (1219.2×1016 mm) on both axes, so the deck correctly wins per §2.3's "the deck...
  if larger" rule, and `load_height_mm=550` already includes the 150 mm deck height
  exactly as §2.3's opening sentence states.
- `trucks_53ft`'s single-line worked example (40 GMA pallets, 600 kg and 900 kg) and the
  linear-feet tie rule (12 and 13 pallets) — both reproduce exactly against the real
  `load_vehicle`/`us-53-van` preset, including the floor-vs-payload `limiting` field.
- §2.5's `count` range (1..2,000) correctly matches the cited Phase 4 `MAX_PALLETS = 2_000`.
- Money rounding (`Decimal` + half-up to cents, C8) and `cost_per_unit_cents` ceiling —
  sound, standard technique; no worked numeric example in the spec to recompute against,
  but no defect in the described method.
