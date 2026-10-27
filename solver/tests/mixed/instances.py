"""Seeded property-test instance generator for the mixed-pallet solver
(task S5). Spec brief: crush limits, top-only SKUs, multi-upright SKUs,
tiny/huge SKUs, and heavy SKUs (R15: a full layer heavier than the
pallet's own payload), all within a fixed GMA pallet and kept small
enough (1-3 SKUs, modest qty) that >= 200 of these run in well under the
property test's ~60 s single-process budget.
"""

from __future__ import annotations

import random

from palletopt_solver.mixed.limits import MAX_TOTAL_CASES
from palletopt_solver.mixed.models import MixedConstraints, MixedPalletInputs, MixedSku
from palletopt_solver.models import Pallet, Upright

GMA_PALLET = Pallet(name="GMA 48x40 in", length_mm=1219.2, width_mm=1016.0, height_mm=150.0, weight_kg=25.0)

# The fixed GMA request's own payload (the R15 heavy-SKU branch below
# needs this to pick a per-case weight below TOO_HEAVY but whose *full
# layer* -- n cases, n >= 2 by construction below -- still exceeds it):
# max_gross_weight_kg (1500.0) - pallet.weight_kg (25.0), matching
# `seeded_instance`'s own fixed constraints below.
_PAYLOAD_KG = 1500.0 - GMA_PALLET.weight_kg

_UPRIGHTS: list[Upright] = ["H", "W", "L"]


def _random_sku(rng: random.Random, index: int) -> MixedSku:
    """One SKU drawn from a mix of ordinary, tiny, huge and heavy
    footprints, with a chance of multiple allowed uprights, a top-only
    flag, and a per-SKU crush limit (`max_load_on_top_kg`)."""
    size_roll = rng.random()
    heavy = False
    if size_roll < 0.12:  # tiny (small enough to matter, not so fine the
        # exact-phase search over hundreds of per-layer cases dominates runtime)
        length = rng.uniform(60.0, 150.0)
        width = rng.uniform(60.0, 150.0)
        height = rng.uniform(60.0, 150.0)
    elif size_roll < 0.24:  # heavy (R15, >= 12% of SKUs): an ordinary-
        # sized footprint (so a full layer reliably holds >= 2 cases on
        # the GMA deck) paired with a per-case weight close to the
        # payload, so n * weight > payload even though one case alone is
        # well under it -- exercises the capped-layer (kind="partial")
        # path end to end through the real pipeline.
        heavy = True
        length = rng.uniform(100.0, 450.0)
        width = rng.uniform(100.0, 400.0)
        height = rng.uniform(80.0, 350.0)
    elif size_roll < 0.39:  # huge
        length = rng.uniform(600.0, 1150.0)
        width = rng.uniform(500.0, 950.0)
        height = rng.uniform(100.0, 300.0)
    else:  # ordinary
        length = rng.uniform(100.0, 450.0)
        width = rng.uniform(100.0, 400.0)
        height = rng.uniform(80.0, 350.0)

    if heavy:
        # Below the TOO_HEAVY single-case threshold (payload) but close
        # enough to it that >= 2 cases in a full layer already exceed it.
        weight = rng.uniform(0.55, 0.95) * _PAYLOAD_KG
    else:
        weight = rng.uniform(0.2, 25.0)
    qty = rng.randint(1, 24)

    # Multiple uprights widen slice 1's own search per SKU (one `solve()`
    # call across every surviving upright); kept less common so the 200
    # instances stay well inside the ~60 s single-process budget.
    n_uprights = rng.choices([1, 2, 3], weights=[0.75, 0.2, 0.05])[0]
    allowed_upright = rng.sample(_UPRIGHTS, n_uprights)

    max_load_on_top_kg = round(rng.uniform(0.0, 80.0), 3) if rng.random() < 0.3 else None
    top_only = rng.random() < 0.15

    return MixedSku(
        sku_id=f"S{index}",
        length_mm=round(length, 3),
        width_mm=round(width, 3),
        height_mm=round(height, 3),
        weight_kg=round(weight, 4),
        qty=qty,
        allowed_upright=allowed_upright,
        max_load_on_top_kg=max_load_on_top_kg,
        top_only=top_only,
    )


def seeded_instance(seed: int) -> MixedPalletInputs | None:
    """One pseudo-random request derived from `seed`, or `None` if it
    fails model validation (e.g. the §4.4 raw pallet-count bound) -- the
    property test skips those seeds, same pattern as `test_plans.py`'s
    own 50-seed generator."""
    rng = random.Random(seed)
    n_skus = rng.randint(1, 3)
    skus = [_random_sku(rng, i) for i in range(n_skus)]
    if sum(sku.qty for sku in skus) > MAX_TOTAL_CASES:
        return None
    try:
        return MixedPalletInputs(
            schema_version=4,
            mode="mixed_pallet",
            skus=skus,
            pallet=GMA_PALLET,
            constraints=MixedConstraints(
                max_load_height_mm=1524.0,
                max_gross_weight_kg=1500.0,
                min_support_frac=round(rng.uniform(0.5, 1.0), 2),
            ),
        )
    except Exception:
        return None


def seeded_instances(count: int, *, start_seed: int = 0) -> list[MixedPalletInputs]:
    """The first `count` valid instances from consecutive seeds starting
    at `start_seed` (deterministic and reproducible)."""
    out: list[MixedPalletInputs] = []
    seed = start_seed
    while len(out) < count:
        instance = seeded_instance(seed)
        if instance is not None:
            out.append(instance)
        seed += 1
    return out
