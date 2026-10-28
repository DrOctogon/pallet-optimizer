"""Public entry point for the mixed-pallet solver (task S5): classify and
harvest each SKU -> build the per-request `Budget` -> run the plan
portfolio -> group into builds and assemble the wire result. Spec: §4.2
(all), §5.1 steps 1 and 6, §5.5, C8, C10.
"""

import time
from concurrent.futures import Executor
from concurrent.futures.process import BrokenProcessPool

from palletopt_solver.mixed import builds
from palletopt_solver.mixed.geom import Budget, SkuLayer
from palletopt_solver.mixed.models import MixedPalletInputs, MixedPalletResult
from palletopt_solver.mixed.plans import run_portfolio
from palletopt_solver.mixed.skulayer import classify_and_harvest
from palletopt_solver.units import q, q_floor, qw, qw_floor


def _budget(inputs: MixedPalletInputs) -> Budget:
    """§5.1: the per-request `Budget`, integer µm/mg. `max_load_height_mm`,
    `max_gross_weight_kg` (R18) and each SKU's `max_load_on_top_kg` are all
    upper limits, so they floor (`q_floor`/`qw_floor`, matching
    `skulayer.py`'s and the oracle's own convention for these same
    fields); the pallet's own dimensions and weight are regular
    quantities (`q`/`qw`, matching `skulayer.py`'s `_harvest`).
    `crush_limit` is indexed by `sku_index`, one entry per SKU in the
    original request order (`None` = unlimited).
    """
    pallet = inputs.pallet
    constraints = inputs.constraints
    usable_h = q_floor(constraints.max_load_height_mm) - q(pallet.height_mm)
    payload = qw_floor(constraints.max_gross_weight_kg) - qw(pallet.weight_kg)
    crush_limit = tuple(
        qw_floor(sku.max_load_on_top_kg) if sku.max_load_on_top_kg is not None else None
        for sku in inputs.skus
    )
    max_cog_um = q_floor(constraints.max_cog_offset_mm) if constraints.max_cog_offset_mm is not None else None
    return Budget(
        deck_l=q(pallet.length_mm),
        deck_w=q(pallet.width_mm),
        usable_h=usable_h,
        payload=payload,
        min_support_ppm=round(constraints.min_support_frac * 1_000_000),
        crush_limit=crush_limit,
        max_cog_um=max_cog_um,
    )


def build_mixed_pallets(inputs: MixedPalletInputs, *, executor: Executor | None = None) -> MixedPalletResult:
    """§5.1: the mixed-pallet pipeline's public entry point, run against
    an already-validated `MixedPalletInputs` (pydantic validation, §4.4,
    runs when the model is constructed): per-SKU harvest and
    classification -> the plan portfolio (C2) -> grouping into builds and
    wire assembly (C8, §5.1 step 6). `executor=None` runs the harvest
    serially; `classify_and_harvest` only dispatches to a given executor
    once the SKU count reaches `limits.POOL_MIN_SKUS` (never created here
    -- solver purity, no pools of its own).
    """
    start = time.perf_counter()

    t0 = time.perf_counter()
    outcomes, pool_degraded = classify_and_harvest(inputs, executor=executor)
    harvest_ms = (time.perf_counter() - t0) * 1000

    budget = _budget(inputs)
    placeable = [outcome for outcome in outcomes if isinstance(outcome, SkuLayer)]
    qty = [inputs.skus[sku_layer.sku_index].qty for sku_layer in placeable]
    top_only = [sku.top_only for sku in inputs.skus]

    t1 = time.perf_counter()
    try:
        plan_name, pallets, plans_tried = run_portfolio(
            placeable, qty, budget, top_only=top_only, executor=executor
        )
    except BrokenProcessPool:
        # S6-perf-I1: same fallback as the harvest seam -- a worker crash
        # during the plan portfolio reruns it serially (plans are pure, so
        # the result is identical) and is reported as pool_degraded.
        pool_degraded = True
        plan_name, pallets, plans_tried = run_portfolio(placeable, qty, budget, top_only=top_only)
    plans_ms = (time.perf_counter() - t1) * 1000

    t2 = time.perf_counter()
    result = builds.assemble_result(inputs, outcomes, plan_name, pallets, plans_tried, budget, pool_degraded)
    assemble_ms = (time.perf_counter() - t2) * 1000

    total_ms = (time.perf_counter() - start) * 1000
    timings_ms = {
        "harvest": harvest_ms,
        "plans": plans_ms,
        "assemble": assemble_ms,
        "total": total_ms,
    }
    return result.model_copy(update={"meta": result.meta.model_copy(update={"timings_ms": timings_ms})})
