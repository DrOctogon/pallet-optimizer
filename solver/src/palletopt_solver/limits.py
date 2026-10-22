"""Problem-size limits enforced on `Inputs` before the solver ever runs
(spec §4.3 amendment, "Problem-size limits", commit bb757d6 — the
whole-branch merge-gate review's Critical finding: `POST /api/solve` and
`POST /api/report.pdf` were reachable with validator-legal `Inputs` that
hang `raster_points` forever (a quantized-to-0 footprint) or make it
enumerate hundreds of millions of candidate points (e.g. 20x15x10 mm on
GMA 48x40, ~14 s; several similar sizes did not finish in 40 s). Case and
pallet dimensions are additionally floored at `ge=1` mm in `models.py`
(closes the a==0 infinite loop at its source); this module closes the
remaining quadratic-blowup gap with a per-upright, O(1) problem-size
estimate evaluated *before* any raster point is ever generated.

All three checks here are cheap closed-form arithmetic (no loop, no
`raster_points` call) so they cannot themselves become the next DoS
vector.

## Final constants and how they were measured

    MAX_CASES_PER_LAYER = 1200
    MAX_CASES_PER_PALLET = 50_000
    MAX_RASTER_POINTS_PER_AXIS = 1220

The spec's provisional values (2,500 / 50,000 / 5,000) were measured
against the §1 criterion-4 pathological target (<=3.0 s warm) with
`solve()` against real `Inputs`, not just the formula, and the per-layer
value missed badly: a near-square footprint sized to ~2,500 cases/layer
(all uprights, H-only shares the whole five-block cell budget so it is
the worst allocation) took 3.0-4.2 s on every preset depending on the
footprint's aspect ratio (worst observed: 4:3-ish ratios, not the 1:1 or
2:1 "nice" ratios that get a cheap single/simple raster generator).
`MAX_CASES_PER_LAYER` was lowered until the worst aspect ratio across
GMA/EUR-1/ISO/AU stayed <=3.0 s with margin: 1,200 measures ~1.4-2.4 s
worst-of-breed.

`MAX_CASES_PER_PALLET` does **not** bound wall time: `layer_count` is a
closed-form `floor` (no per-layer loop), so a footprint with 1
case/layer and 19,800 layers (the max the 20,000 mm pallet-height ceiling
allows) still solves in <0.01 s. Its role is the spec's other named
target — keeping `cases_per_pallet` inside the range the 3D viewer was
verified at (§1 criterion 6, 10,000 cases) — but it was raised to the
spec's provisional 50,000 because the required-legal bench "pathological"
61x41x30 mm case (all uprights, GMA) has a naive (`floor(Lc*Wc/(a*b))
* floor(avail_h/h)`) per-pallet estimate up to 38,610 for its least
favourable upright even though its *real* `cases_per_pallet` is far
smaller; lowering the cap below that would reject a bench input the task
requires to stay legal. This naive estimate is a loose, not tight, upper
bound — a genuine spec trade-off, not an oversight.

`MAX_RASTER_POINTS_PER_AXIS` was the hardest of the three, and is the
one with a real, documented residual gap (see Concerns below). The spec
formula `min((D//a+1)*(D//b+1), D//gcd(a,b)+1)` is a valid but *loose*
upper bound on `len(raster.raster_points(D, a, b))` — the gap between the
estimate and the true count varies a lot by shape:

- The bench "pathological" case's worst upright (L: footprint 41x30 µm
  on GMA) has an estimate of 1,220 points but a *real* raster-point count
  of only 640 (ratio ~1.9) — the estimate is loose here, and 640 points
  with a non-degenerate orthogonal axis solves in well under 1 s.
- A specifically-shaped elongated-pallet footprint (e.g. 85x34 mm on a
  20,000x200 mm custom pallet) can get the estimate and the *real* count
  to coincide almost exactly (1,177 estimated, 1,175 real) — and at that
  real point count, `GuillotineTable.build`'s unvectorized per-candidate
  `floor_index` loop (`guillotine.py`, out of this task's file scope) and
  `fiveblock.five_block`'s `(x1, x2)` double loop (whose cell budget only
  bites when the *orthogonal* axis also has enough interior raster
  points that `row_cells = m*(m-1)//2` is large — not true for a long,
  narrow pallet) together cost **4.5 s**, over the 3.0 s target, even
  though the input's `cases_per_layer` (1,176) is far under
  `MAX_CASES_PER_LAYER`.

`MAX_RASTER_POINTS_PER_AXIS` is therefore set to 1,220 — the minimum
value that keeps the bench pathological case legal (its estimate is
exactly 1,220) — rather than lower, because the task's bench-legality
requirement is a hard MUST and this estimate/real-count mismatch means
no single per-axis threshold can satisfy both "bench legal" and "every
legal input <=3.0 s" against the *current* `fiveblock.py`/`guillotine.py`
implementation. See Concerns in the report for the follow-up this
implies (out of this task's touched-file scope).

Probe table (final constants; wall time, warm, this Mac, min of 3 timed
runs after 1 warm-up, `solve()` with every allowed upright the input
permits unless noted). "est." columns are `check_problem_size`'s
closed-form numbers, not necessarily the real achieved count:

    input (mm; pallet)                                    est/layer  est/pallet  time(s)
    ---------------------------------------------------------------------------------------
    61x41x30 on GMA, bench pathological, all uprights          1,007     38,610     0.86
    20x15x10 on GMA, H only (original DoS repro)                4,129          -   rejected (layer)
    15x10x10 / 10x8x10 / 40x30x5, all up. (controller repro)   8k-15k   1.1M-2.1M  rejected (layer/pallet)
    0.0001x0.0001x10, H only (orig. infinite-loop repro)             -          -   rejected (ge=1mm), <1ms
    footprint @ ~1,150/layer, GMA/EUR1/ISO/AU, ratio 1.1-3.2     ~1,150     ~1,150   1.7-2.8
    1 case/layer x 19,800 layers, GMA, H only                        1     19,800   <0.01
    20,000x200/100 mm, case 84x63mm, overhang 0mm and 50mm        714-317    same    2.0-2.1
    odd dims 23.3x17.9x10 mm on GMA, all uprights             2,970-6,920   400k+   rejected (layer)
    KNOWN GAP: 85x34 mm on 20,000x200mm, H only (legal, est 1,177)  1,176   1,176    4.49  (>3.0s)

(See `.hermes/cache/scratch/limits_probe*.py`, not committed per
global-constraints.md, for the full sweep this table summarizes.)

## Why `check_problem_size` works the way it does

For each allowed upright (checked in H, W, L order), the footprint
`(a, b, h)` and container `(Lc, Wc)` (identical definitions to
`pipeline.solve`, shared via `upright_footprint`/`container_dims` below
so the two can never drift apart) feed three independent, monotonic,
closed-form estimates:

- cases per layer: `floor(Lc*Wc / (a*b))` — the same area upper bound
  `pipeline.upper_bound` computes exactly, just without the raster
  refinement (which would require generating raster points).
- cases per pallet: cases-per-layer times `floor(avail_h / h)` full
  layers.
- raster points per axis: `min((D//a+1)*(D//b+1), D//gcd(a,b)+1)` for
  each container axis `D` — an upper bound on `len(raster_points(D, a,
  b))` that mirrors the actual generator's two nested loops (the product
  term) and the dedup ceiling (the gcd term), without ever calling
  `raster_points` itself.

The first violation found for an upright is reported and the loop moves
to the next upright; `check_problem_size` returns one `("case", message)`
entry per violating upright (empty list when every allowed upright is
within every limit). `models.Inputs`'s cross-field validator raises on
the first entry, matching the existing `max_load_height_mm`/
`max_gross_weight_kg` checks' pattern (loc given explicitly, so FastAPI's
422 shows a field path rather than `loc=["body"]`).
"""

import math
from typing import TYPE_CHECKING

from palletopt_solver.units import q

if TYPE_CHECKING:
    from palletopt_solver.models import Inputs

# Final values; see the module docstring's probe table for how they were
# measured. Ordering (layer < pallet, both << raster) mirrors the spec
# amendment's provisional values.
MAX_CASES_PER_LAYER = 1200
MAX_CASES_PER_PALLET = 50_000
MAX_RASTER_POINTS_PER_AXIS = 1220

_UPRIGHT_ORDER: tuple[str, ...] = ("H", "W", "L")
# "The web's words" for naming an upright orientation in a user-facing
# message (final-review-api.md fix direction; web/src labels these three
# the same way).
_UPRIGHT_PHRASE: dict[str, str] = {"H": "upright", "W": "on its side", "L": "on its end"}


def container_dims(
    pallet_length_mm: float,
    pallet_width_mm: float,
    overhang_length_mm: float,
    overhang_width_mm: float,
) -> tuple[int, int]:
    """Container `Lc x Wc` in integer micrometres (spec §5.1 step 1):
    pallet plus overhang on both sides of each axis. Shared by
    `pipeline.solve` and this module so the two definitions can never
    drift apart."""
    Lc = q(pallet_length_mm) + 2 * q(overhang_length_mm)
    Wc = q(pallet_width_mm) + 2 * q(overhang_width_mm)
    return Lc, Wc


def upright_footprint(
    length_mm: float, width_mm: float, height_mm: float, upright: str
) -> tuple[int, int, int]:
    """Upright -> (a, b, h) footprint/vertical mapping in integer
    micrometres (spec §4.2): `H` -> (L, W, H); `W` -> (L, H, W); `L` ->
    (W, H, L). Shared by `pipeline.solve` and this module."""
    length, width, height = q(length_mm), q(width_mm), q(height_mm)
    if upright == "H":
        return length, width, height
    if upright == "W":
        return length, height, width
    return width, height, length  # "L"


def raster_point_estimate(D: int, a: int, b: int) -> int:
    """Cheap O(1) upper bound on `len(raster.raster_points(D, a, b))`
    (spec §4.3 amendment): `min((D//a+1)*(D//b+1), D//gcd(a,b)+1)`. Never
    calls `raster_points` itself — generating that array unboundedly is
    exactly the failure this module exists to prevent."""
    g = math.gcd(a, b)
    bound_product = (D // a + 1) * (D // b + 1)
    bound_gcd = D // g + 1
    return min(bound_product, bound_gcd)


def _message(kind: str, upright: str, estimate: int, limit: int) -> str:
    phrase = _UPRIGHT_PHRASE[upright]
    if kind == "layer":
        body = f"about {estimate:,} cases per layer {phrase}"
    elif kind == "pallet":
        body = f"about {estimate:,} cases per pallet {phrase}"
    else:
        body = f"a search grid of about {estimate:,} positions along one side, {phrase}"
    return (
        f"Case is too small for this pallet: {body} — the limit is {limit:,}. "
        "Use larger case dimensions or a smaller pallet."
    )


def check_problem_size(inputs: "Inputs") -> list[tuple[str, str]]:
    """Spec §4.3 amendment: for every allowed upright, flag a footprint
    whose estimated cases-per-layer, cases-per-pallet, or raster-point
    count (either container axis) exceeds the limit above.

    Pure and side-effect free: returns `[]` when every allowed upright is
    within every limit, else one `("case", message)` entry per violating
    upright, in H/W/L order. `models.Inputs`'s cross-field validator
    raises on the first entry.
    """
    pallet = inputs.pallet
    case = inputs.case
    constraints = inputs.constraints
    Lc, Wc = container_dims(
        pallet.length_mm,
        pallet.width_mm,
        constraints.max_overhang_mm.length,
        constraints.max_overhang_mm.width,
    )
    avail_h = q(constraints.max_load_height_mm) - q(pallet.height_mm)

    violations: list[tuple[str, str]] = []
    for upright in _UPRIGHT_ORDER:
        if upright not in case.allowed_upright:
            continue
        a, b, h = upright_footprint(case.length_mm, case.width_mm, case.height_mm, upright)

        per_layer = (Lc * Wc) // (a * b)
        if per_layer > MAX_CASES_PER_LAYER:
            violations.append(("case", _message("layer", upright, per_layer, MAX_CASES_PER_LAYER)))
            continue

        layers = max(avail_h // h, 0) if h > 0 else 0
        per_pallet = per_layer * layers
        if per_pallet > MAX_CASES_PER_PALLET:
            violations.append(("case", _message("pallet", upright, per_pallet, MAX_CASES_PER_PALLET)))
            continue

        for D in (Lc, Wc):
            estimate = raster_point_estimate(D, a, b)
            if estimate > MAX_RASTER_POINTS_PER_AXIS:
                violations.append(("case", _message("raster", upright, estimate, MAX_RASTER_POINTS_PER_AXIS)))
                break

    return violations
