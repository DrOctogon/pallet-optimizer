"""Per-SKU harvest and classification (spec §5.1 step 2, §4.4, criterion 6).

For each SKU, finds its best full single-SKU layer via slice 1's own
`solve()` (C1: `max_layers=1`, a one-case-height budget, `solutions[0]`)
or classifies it `Unplaceable` with a reason.

Mirrors `vehicle/load.py`'s seam exactly (`_floor_inputs` /
`_passes_problem_size` / `_dispatch_solve_jobs`): a padded
`single_sku_case` `Inputs` is built via `Inputs.model_construct` so its
own aggregate validator -- which would call `check_problem_size` across
*every* allowed upright at once and raise on the first violation --
never runs. Instead `check_problem_size` runs once per single-upright
`Case` first (S-C2): an upright that is too fine for the raster search is
dropped, and the SKU is `FOOTPRINT_TOO_FINE` only when every allowed
upright fails that check. The survivors (as a group, so `solve()` can
still rank an interlock/family choice across them) go to one `solve()`
call, and only then does the real usable height (not the padding
budget's generous one) drop a surviving upright's chosen solution
(S-C3's "largest side" budget keeps every surviving upright from being
excluded by the padding itself).
"""

import json
from concurrent.futures import Executor
from concurrent.futures.process import BrokenProcessPool

from palletopt_solver import (
    MAX_CASES_PER_LAYER,
    Case,
    Constraints,
    Inputs,
    Pallet,
    Upright,
    check_problem_size,
    mm,
    q,
    qw,
    upright_footprint,
)
from palletopt_solver.mixed.geom import Rect, SkuLayer, Unplaceable
from palletopt_solver.mixed.limits import POOL_MIN_SKUS
from palletopt_solver.mixed.models import MixedPalletInputs
from palletopt_solver.pipeline import solve
from palletopt_solver.units import q_floor, qw_floor

# §5.1 step 2: the padded request has no real weight limit (payload is
# checked separately, up front and independent of upright) and exactly
# one layer.
_PADDED_MAX_GROSS_KG = 1e9


def _padded_inputs(
    length_mm: float,
    width_mm: float,
    height_mm: float,
    weight_kg: float,
    allowed_upright: list[Upright],
    pallet: Pallet,
) -> Inputs:
    """The padded `single_sku_case` request for one SKU (spec §5.1 step
    2), built like `vehicle/load.py`'s `_floor_inputs` via
    `model_construct` so `Inputs`'s own aggregate validator never runs.

    The budget (S-C3) uses the SKU's **largest side**, not its
    `height_mm`: `1.5 * max(l, w, h) >= h` for every upright's own
    vertical extent `h`, so no allowed upright is excluded by the
    padding itself (unlike the ambiguous `height_mm * 1.5` reading).

    R6: the sum is clamped to 20,000 mm because slice 1's own
    `Constraints.max_load_height_mm` is `le=20000` -- safe, since the
    request's own usable height is always <= 20000 - pallet height, so
    an upright cut by the clamp is `TOO_TALL` anyway (`_harvest`'s real-
    height filter uses the request's own `max_load_height_mm`, not this
    padded one).
    """
    max_side_mm = max(length_mm, width_mm, height_mm)
    case = Case(
        length_mm=length_mm,
        width_mm=width_mm,
        height_mm=height_mm,
        weight_kg=weight_kg,
        allowed_upright=list(allowed_upright),
    )
    # R6: clamp to the `Constraints.max_load_height_mm` field's `le=20000` cap.
    padded_max_load_height_mm = min(pallet.height_mm + 1.5 * max_side_mm, 20_000.0)
    constraints = Constraints(
        max_load_height_mm=padded_max_load_height_mm,
        max_gross_weight_kg=_PADDED_MAX_GROSS_KG,
        max_layers=1,
    )
    return Inputs.model_construct(
        schema_version=1, mode="single_sku_case", case=case, pallet=pallet, constraints=constraints
    )


def _surviving_uprights(
    length_mm: float,
    width_mm: float,
    height_mm: float,
    weight_kg: float,
    allowed_upright: list[Upright],
    pallet: Pallet,
) -> list[Upright]:
    """§4.4 / S-C2: run `check_problem_size` once per single-upright
    `Case`, in the SKU's own `allowed_upright` order. An upright that
    fails is dropped; the others still get a chance at `solve()` -- a
    multi-upright padded `Case` is never built before this filter runs.
    """
    survivors: list[Upright] = []
    for upright in allowed_upright:
        padded = _padded_inputs(length_mm, width_mm, height_mm, weight_kg, [upright], pallet)
        if not check_problem_size(padded):
            survivors.append(upright)
    return survivors


def _too_heavy_detail(weight_kg: float, payload_mg: int) -> str:
    payload_kg = payload_mg / 1_000_000
    return f"One case weighs {weight_kg:,.2f} kg; the pallet allows {payload_kg:,.2f} kg of load."


def _too_fine_detail() -> str:
    return (
        f"This SKU is very small for this pallet (more than {MAX_CASES_PER_LAYER:,} would fit in one "
        "layer). Pack it into a larger case first."
    )


def _too_large_detail(length_mm: float, width_mm: float, pallet: Pallet) -> str:
    return (
        f"This SKU is {length_mm:,.0f} x {width_mm:,.0f} mm; the pallet deck is "
        f"{pallet.length_mm:,.0f} x {pallet.width_mm:,.0f} mm and mixed pallets don't overhang."
    )


def _too_tall_detail(extent_mm: float, usable_mm: float) -> str:
    return (
        f"This SKU is {extent_mm:,.0f} mm tall in its allowed orientations; the pallet allows "
        f"{usable_mm:,.0f} mm of load."
    )


def _harvest(
    *,
    length_mm: float,
    width_mm: float,
    height_mm: float,
    weight_kg: float,
    qty: int,
    allowed_upright: list[Upright],
    pallet: Pallet,
    max_load_height_mm: float,
    max_gross_weight_kg: float,
) -> dict:
    """Core per-SKU harvest (spec §5.1 step 2). Returns a JSON-safe dict
    tagged `kind` ("layer" or "unplaceable"); no `sku_index` -- the
    caller fills that in after zipping results back to SKU order.
    """
    case_mg = qw(weight_kg)
    pallet_mg = qw(pallet.weight_kg)
    # R18: max_gross_weight_kg is an upper limit, so it floors (never
    # rounds) -- matching build.py's _budget and the T1 oracle.
    max_gross_mg = qw_floor(max_gross_weight_kg)
    payload_mg = max_gross_mg - pallet_mg

    # Classification order (spec §5.1 step 2): TOO_HEAVY first,
    # independent of upright.
    if case_mg > payload_mg:
        return {
            "kind": "unplaceable",
            "reason": "TOO_HEAVY",
            "qty": qty,
            "detail": _too_heavy_detail(weight_kg, payload_mg),
        }

    running = _surviving_uprights(length_mm, width_mm, height_mm, weight_kg, allowed_upright, pallet)
    if not running:
        return {
            "kind": "unplaceable",
            "reason": "FOOTPRINT_TOO_FINE",
            "qty": qty,
            "detail": _too_fine_detail(),
        }

    padded = _padded_inputs(length_mm, width_mm, height_mm, weight_kg, running, pallet)
    result = solve(padded, exact_phase=True)

    # The real usable height (not the padding budget's generous one):
    # drop any solution whose chosen upright's vertical extent exceeds it.
    usable_h_um = q_floor(max_load_height_mm) - q(pallet.height_mm)

    kept = None
    for sol in result.solutions:
        _, _, h_um = upright_footprint(length_mm, width_mm, height_mm, sol.upright)
        if h_um <= usable_h_um:
            kept = sol
            break

    if kept is not None:
        _, _, dz_um = upright_footprint(length_mm, width_mm, height_mm, kept.upright)
        rects = [[q(p.x_mm), q(p.y_mm), q(p.dx_mm), q(p.dy_mm)] for p in kept.layer_a]
        return {
            "kind": "layer",
            "upright": kept.upright,
            "n": kept.cases_per_layer,
            "rects": rects,
            "dz": dz_um,
            "weight": case_mg,
            "family": kept.family,
            "proven_optimal": kept.proven_optimal,
        }

    # No solution survived the real height filter: §5.1 step 2 -- solve()
    # reports FOOTPRINT_TOO_LARGE if every surviving upright is NO_FIT,
    # else TOO_TALL (a surviving upright that produced a layer but was
    # only dropped by the real-height filter above, not by solve() itself).
    no_fit_uprights = {inf.upright for inf in result.meta.infeasible if inf.reason == "NO_FIT"}
    if set(running) <= no_fit_uprights:
        return {
            "kind": "unplaceable",
            "reason": "FOOTPRINT_TOO_LARGE",
            "qty": qty,
            "detail": _too_large_detail(length_mm, width_mm, pallet),
        }

    extent_mm = min(mm(upright_footprint(length_mm, width_mm, height_mm, u)[2]) for u in running)
    return {
        "kind": "unplaceable",
        "reason": "TOO_TALL",
        "qty": qty,
        "detail": _too_tall_detail(extent_mm, mm(usable_h_um)),
    }


def harvest_job(payload_json: str) -> str:
    """Top-level, picklable per-SKU harvest worker (spec §5.1 step 2):
    JSON in, JSON out, so it crosses a process-pool boundary with only
    picklable builtins (mirrors `vehicle/load.py`'s `floor_job`).
    """
    job = json.loads(payload_json)
    pallet = Pallet(
        name=job["pallet"]["name"],
        length_mm=job["pallet"]["length_mm"],
        width_mm=job["pallet"]["width_mm"],
        height_mm=job["pallet"]["height_mm"],
        weight_kg=job["pallet"]["weight_kg"],
    )
    outcome = _harvest(
        length_mm=job["length_mm"],
        width_mm=job["width_mm"],
        height_mm=job["height_mm"],
        weight_kg=job["weight_kg"],
        qty=job["qty"],
        allowed_upright=job["allowed_upright"],
        pallet=pallet,
        max_load_height_mm=job["max_load_height_mm"],
        max_gross_weight_kg=job["max_gross_weight_kg"],
    )
    return json.dumps(outcome)


def _sku_payload(sku, pallet: Pallet, max_load_height_mm: float, max_gross_weight_kg: float) -> str:
    return json.dumps(
        {
            "length_mm": sku.length_mm,
            "width_mm": sku.width_mm,
            "height_mm": sku.height_mm,
            "weight_kg": sku.weight_kg,
            "qty": sku.qty,
            "allowed_upright": list(sku.allowed_upright),
            "pallet": {
                "name": pallet.name,
                "length_mm": pallet.length_mm,
                "width_mm": pallet.width_mm,
                "height_mm": pallet.height_mm,
                "weight_kg": pallet.weight_kg,
            },
            "max_load_height_mm": max_load_height_mm,
            "max_gross_weight_kg": max_gross_weight_kg,
        }
    )


def _to_outcome(sku_index: int, parsed: dict) -> SkuLayer | Unplaceable:
    if parsed["kind"] == "unplaceable":
        return Unplaceable(
            sku_index=sku_index, reason=parsed["reason"], qty=parsed["qty"], detail=parsed["detail"]
        )
    rects = tuple(Rect(x=r[0], y=r[1], dx=r[2], dy=r[3]) for r in parsed["rects"])
    return SkuLayer(
        sku_index=sku_index,
        upright=parsed["upright"],
        n=parsed["n"],
        rects=rects,
        dz=parsed["dz"],
        weight=parsed["weight"],
        family=parsed["family"],
        proven_optimal=parsed["proven_optimal"],
    )


def classify_and_harvest(
    inputs: MixedPalletInputs, *, executor: Executor | None = None
) -> tuple[list[SkuLayer | Unplaceable], bool]:
    """§5.1 step 2: one entry per SKU, in input order.

    Dispatched through the shared pool when the number of distinct SKUs
    is >= `POOL_MIN_SKUS`, as an ordered `executor.map` over the
    JSON-in/JSON-out `harvest_job`, zipped back to SKU order with
    `zip(..., strict=True)` (S-M3: exactly `vehicle/load.py`'s seam,
    never `as_completed`). `BrokenProcessPool` falls back to serial with
    `pool_degraded=True`.
    """
    pallet = inputs.pallet
    max_load_height_mm = inputs.constraints.max_load_height_mm
    max_gross_weight_kg = inputs.constraints.max_gross_weight_kg

    payloads = [_sku_payload(sku, pallet, max_load_height_mm, max_gross_weight_kg) for sku in inputs.skus]

    pool_degraded = False
    if executor is not None and len(inputs.skus) >= POOL_MIN_SKUS:
        try:
            raw_results = list(executor.map(harvest_job, payloads))
        except BrokenProcessPool:
            pool_degraded = True
            raw_results = [harvest_job(payload) for payload in payloads]
    else:
        raw_results = [harvest_job(payload) for payload in payloads]

    outcomes = [
        _to_outcome(sku_index, json.loads(raw))
        for sku_index, raw in zip(range(len(inputs.skus)), raw_results, strict=True)
    ]
    return outcomes, pool_degraded
