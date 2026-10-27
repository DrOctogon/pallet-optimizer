"""Bench instance generator for the mixed-pallet solver (task M-bench,
spec §4.4, §11, criteria 7-8).

Ports the research spike's seeded generator
(`~/.hermes/cache/scratch/p4-spike/genset.py`) into real `MixedPalletInputs`
requests: `gen_random_instance`, `gen_warehouse_order` and
`gen_many_small_leftovers` reproduce the spike's own RNG call sequence
exactly, so the same seed draws the same SKUs (verified against the
spike doc's own total-qty numbers: random_60 seed=4 -> 3,684 cases,
warehouse_12 seed=777 -> 416, many_small_50 seed=4242 -> 608).

`SPIKE_SIX` is the spec criterion 7 set: `random_8/20/40/60`
(`gen_random_instance`, seeds 1-4), `warehouse_12` (seed 777),
`many_small_50` (seed 4242) -- the spike's own instance-to-seed mapping
(spike `sweep.py`'s `__main__`: `gen_random_instance(8, seed=1)`;
`gen_warehouse_order`/`gen_many_small_leftovers` default to 777/4242).

Four more instances the spike didn't have (spec §11, task M-bench brief):
`crush_limited` (S-I3: crush, not height or weight, sets a SKU's layers
per pallet), `sku150_near_20k_cases` (§4.4 `MAX_SKUS`), `near_2000_pallets_low_repeat`
(§4.4 `MAX_PALLETS`, many distinct low-quantity SKUs) and the worst-legal
search helper `many_small_150` (used by `test_bench_mixed.py` to find the
worst legal request -- see that file's docstring for "how").
"""

import random

from palletopt_solver.mixed.models import MixedConstraints, MixedPalletInputs, MixedSku
from palletopt_solver.models import Pallet, Upright

_H_ONLY: list[Upright] = ["H"]
_ALL_UPRIGHTS: list[Upright] = ["H", "W", "L"]

GMA_PALLET = Pallet(name="GMA 48x40 in", length_mm=1219.2, width_mm=1016.0, height_mm=150.0, weight_kg=25.0)
GMA_CONSTRAINTS = MixedConstraints(
    max_load_height_mm=1524.0, max_gross_weight_kg=1500.0, min_support_frac=0.75
)


def _inputs(skus: list[MixedSku]) -> MixedPalletInputs:
    return MixedPalletInputs(
        schema_version=4, mode="mixed_pallet", skus=skus, pallet=GMA_PALLET, constraints=GMA_CONSTRAINTS
    )


def gen_random_instance(n_skus: int, seed: int, qty_range: tuple[int, int] = (3, 120)) -> MixedPalletInputs:
    """Spike `genset.gen_random_instance`: case sides 150-600mm, 1-30kg,
    qty in `qty_range`, 80% H-only/20% all-upright, 60% have a crush
    limit, 5% top_only (capped qty <= 40)."""
    rng = random.Random(seed)
    skus = []
    for i in range(n_skus):
        length = rng.randint(150, 600)
        width = rng.randint(150, 600)
        height = rng.randint(150, 600)
        weight = round(rng.uniform(1.0, 30.0), 2)
        qty = rng.randint(*qty_range)
        allowed = _H_ONLY if rng.random() < 0.8 else _ALL_UPRIGHTS
        max_load = round(weight * rng.uniform(3.0, 15.0), 1) if rng.random() < 0.6 else None
        top_only = rng.random() < 0.05
        if top_only:
            qty = min(qty, rng.randint(3, 40))
        skus.append(
            MixedSku(
                sku_id=f"sku{i:03d}",
                length_mm=float(length),
                width_mm=float(width),
                height_mm=float(height),
                weight_kg=weight,
                qty=qty,
                allowed_upright=allowed,
                max_load_on_top_kg=max_load,
                top_only=top_only,
            )
        )
    return _inputs(skus)


def gen_warehouse_order(seed: int = 777) -> MixedPalletInputs:
    """Spike `genset.gen_warehouse_order`: 12 SKUs, mostly-standard
    footprints (400x300/600x400/300x200 +-10mm jitter), heights
    150-350mm, qty 5-60."""
    rng = random.Random(seed)
    footprints = [(400, 300), (600, 400), (300, 200)]
    skus = []
    for i in range(12):
        length, width = footprints[i % len(footprints)]
        length = length + rng.randint(-10, 10)
        width = width + rng.randint(-10, 10)
        height = rng.randint(150, 350)
        weight = round(rng.uniform(2.0, 20.0), 2)
        qty = rng.randint(5, 60)
        max_load = round(weight * rng.uniform(4.0, 12.0), 1) if rng.random() < 0.6 else None
        top_only = rng.random() < 0.05
        if top_only:
            qty = min(qty, rng.randint(3, 20))
        skus.append(
            MixedSku(
                sku_id=f"wh{i:02d}",
                length_mm=float(length),
                width_mm=float(width),
                height_mm=float(height),
                weight_kg=weight,
                qty=qty,
                allowed_upright=["H"],
                max_load_on_top_kg=max_load,
                top_only=top_only,
            )
        )
    return _inputs(skus)


def gen_many_small_leftovers(seed: int = 4242) -> MixedPalletInputs:
    """Spike `genset.gen_many_small_leftovers`: 50 SKUs, small case
    sizes (150-300mm), quantities deliberately not a multiple of any
    clean layer count, to maximize the fraction of cases that fall into
    the mixed-layer leftover pool."""
    rng = random.Random(seed)
    skus = []
    for i in range(50):
        length = rng.randint(150, 300)
        width = rng.randint(150, 300)
        height = rng.randint(150, 300)
        weight = round(rng.uniform(1.0, 10.0), 2)
        qty = rng.choice([5, 7, 9, 11, 13, 17, 19, 23])
        max_load = round(weight * rng.uniform(3.0, 10.0), 1) if rng.random() < 0.5 else None
        top_only = rng.random() < 0.08
        if top_only:
            qty = min(qty, rng.choice([5, 7, 9]))
        skus.append(
            MixedSku(
                sku_id=f"sm{i:03d}",
                length_mm=float(length),
                width_mm=float(width),
                height_mm=float(height),
                weight_kg=weight,
                qty=qty,
                allowed_upright=["H"],
                max_load_on_top_kg=max_load,
                top_only=top_only,
            )
        )
    return _inputs(skus)


# Spec criterion 7's six seeded instances, spike seeds exactly as found
# in `sweep.py`'s own `__main__` (random_8 -> seed=1) and `genset.py`'s
# own defaults (warehouse_12 -> seed=777, many_small_50 -> seed=4242);
# random_20/40/60 follow the same seed sequence (2, 3, 4) -- confirmed
# by matching the spike doc's own total-qty numbers (random_60 seed=4 ->
# 3,684 cases, matching research doc §6's worst-case-scaling table).
SPIKE_SIX: dict[str, MixedPalletInputs] = {
    "random_8": gen_random_instance(8, 1),
    "random_20": gen_random_instance(20, 2),
    "random_40": gen_random_instance(40, 3),
    "random_60": gen_random_instance(60, 4),
    "warehouse_12": gen_warehouse_order(777),
    "many_small_50": gen_many_small_leftovers(4242),
}


def crush_limited() -> MixedPalletInputs:
    """M-bench instance (S-I3, spec criterion 7): a single SKU whose
    *crush* limit -- not height or weight -- sets how many layers fit
    per pallet. 400x300x100mm, 10kg, qty 120 on the GMA pallet: without
    a crush limit, `k = min(k_h=13, k_w=14) = 13` (every full layer fits
    on one pallet, since `120 // n <= 13` for any `n >= 10` cases/layer).
    With `max_load_on_top_kg=25.0`, `k_c = floor(25/10)+1 = 3` becomes
    the binding term (measured below: 4 pallets vs 1 without the limit).
    """
    sku = MixedSku(
        sku_id="crushA",
        length_mm=400.0,
        width_mm=300.0,
        height_mm=100.0,
        weight_kg=10.0,
        qty=120,
        allowed_upright=["H"],
        max_load_on_top_kg=25.0,
        top_only=False,
    )
    return _inputs([sku])


def crush_limited_no_crush() -> MixedPalletInputs:
    """Same SKU as `crush_limited` but with no crush limit -- the
    height/weight-only control used to prove the crush limit is what's
    actually binding (measured: 1 pallet here vs 4 with the limit)."""
    sku = MixedSku(
        sku_id="crushA",
        length_mm=400.0,
        width_mm=300.0,
        height_mm=100.0,
        weight_kg=10.0,
        qty=120,
        allowed_upright=["H"],
        max_load_on_top_kg=None,
        top_only=False,
    )
    return _inputs([sku])


def sku150_near_20k_cases(seed: int = 4, qty_range: tuple[int, int] = (128, 142)) -> MixedPalletInputs:
    """M-bench instance (§4.4 `MAX_SKUS=150`, criterion 8): 150 SKUs
    (the SKU-count cap) with `qty_range` tuned so total qty sits just
    under `MAX_TOTAL_CASES=20_000` (measured: seed=4, (128, 142) ->
    19,928 cases, raw bound 578, well under `MAX_PALLETS=2_000`)."""
    return gen_random_instance(150, seed, qty_range=qty_range)


def near_2000_pallets_low_repeat(seed: int = 99) -> MixedPalletInputs:
    """M-bench instance (§4.4 `MAX_PALLETS=2_000`, criterion 8): 150
    distinct SKUs ("low-repeat" -- no two share a footprint or height),
    each with a large-ish footprint (~900x800mm) and a height close to
    the usable height (1374mm), so `k_h=1` for every SKU: one layer per
    pallet, independent of mixing, forcing roughly one pallet per case.
    40 SKUs at qty=14 and 110 at qty=13 (measured: seed=99 -> 1,990
    cases -> 1,990 pallets, raw bound 1,102 -- safely under the cap)."""
    rng = random.Random(seed)
    skus = []
    for i in range(150):
        length = rng.uniform(850.0, 1150.0)
        width = rng.uniform(650.0, 950.0)
        height = rng.uniform(1100.0, 1300.0)  # usable height 1374mm -> k_h = 1
        weight = rng.uniform(5.0, 20.0)
        qty = 14 if i < 40 else 13
        skus.append(
            MixedSku(
                sku_id=f"lr{i:03d}",
                length_mm=round(length, 2),
                width_mm=round(width, 2),
                height_mm=round(height, 2),
                weight_kg=round(weight, 2),
                qty=qty,
                allowed_upright=["H"],
                max_load_on_top_kg=None,
                top_only=False,
            )
        )
    return _inputs(skus)


def many_small_150(seed: int, qty_choices: list[int]) -> MixedPalletInputs:
    """The `gen_many_small_leftovers` shape (small 150-300mm footprints,
    non-layer-multiple quantities) scaled to 150 SKUs, parameterized by
    `qty_choices` -- the short-search helper that found the worst legal
    request (`test_bench_mixed.py`'s docstring records how and the
    measured result)."""
    rng = random.Random(seed)
    skus = []
    for i in range(150):
        length = rng.randint(150, 300)
        width = rng.randint(150, 300)
        height = rng.randint(150, 300)
        weight = round(rng.uniform(1.0, 10.0), 2)
        qty = rng.choice(qty_choices)
        max_load = round(weight * rng.uniform(3.0, 10.0), 1) if rng.random() < 0.5 else None
        top_only = rng.random() < 0.08
        if top_only:
            qty = min(qty, min(qty_choices))
        skus.append(
            MixedSku(
                sku_id=f"sm{i:03d}",
                length_mm=float(length),
                width_mm=float(width),
                height_mm=float(height),
                weight_kg=weight,
                qty=qty,
                allowed_upright=["H"],
                max_load_on_top_kg=max_load,
                top_only=top_only,
            )
        )
    return _inputs(skus)


def worst_legal_request() -> MixedPalletInputs:
    """The worst legal request found by the M-bench short search (see
    `test_bench_mixed.py` for the search and the measured numbers):
    `many_small_150(seed=5, qty_choices=[100, 110, 120])` -- 150 SKUs,
    16,190 total cases (well under `MAX_TOTAL_CASES`), raw bound 106
    (well under `MAX_PALLETS`), 189 built pallets. It is legal by every
    §4.4 pre-search check, but its solve time is dominated by
    `run_portfolio`'s serial 5-plan search over very large mixed-layer
    remainder pools (never pool-dispatched -- only per-SKU harvest is),
    and badly misses the criterion 8 worst-legal target. See the task
    report for the full measurement and the NEEDS_CONTEXT ruling this
    requires before any ceiling or test here can assert a pass."""
    return many_small_150(5, [100, 110, 120])
