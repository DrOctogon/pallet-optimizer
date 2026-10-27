"""Mixed-pallet v4 problem-size limits (spec §4.4).

Initial values from research 4; M-bench confirms.

`MAX_SKUS`, `MAX_TOTAL_CASES` and `MAX_PALLETS` bound the request before
any solve runs (model validator, O(SKUs), no solves). `raw_lower_bound`
is the §4.4 "raw bound": a deliberately pessimistic pre-search pallet
estimate computed over *every* SKU, placeable or not. It is distinct
from `summary.lower_bound` (spec §5.5), which is computed in the
pipeline over placeable cases only, after classification.

`POOL_MIN_SKUS` is the SKU-count crossover above which `skulayer.py`
dispatches per-SKU harvesting through the shared pool instead of running
serially (seams §1.2). Measured (task M-bench, `test_bench_mixed.py`'s
`test_bench_pool_min_skus_crossover`, warm 4-worker pool vs serial,
best-of-5, `harvest_job` called directly, bypassing the gate to find the
true crossover): at `n_skus=1` serial and pooled are within noise of
each other (sub-millisecond `executor.map` round-trip against one
already-picklable job, no parallelism to gain); from `n_skus=2` on, the
pool is consistently 35-60% faster and the margin only grows with `n`
(each harvest runs slice 1's own `solve()`, including an exact CP-SAT
phase -- real, non-trivial per-SKU CPU work that four workers overlap).
Lowered from the initial research-4 guess of 8 to the measured
crossover of 2.
"""

from typing import TYPE_CHECKING

from palletopt_solver.units import q, qw

if TYPE_CHECKING:
    from palletopt_solver.mixed.models import MixedPalletInputs

MAX_SKUS = 150
MAX_TOTAL_CASES = 20_000
MAX_PALLETS = 2_000
POOL_MIN_SKUS = 2


class MixedLimitError(ValueError):
    """Raised during the build (not validation) when an order hits a
    problem-size limit that only search can discover, e.g. every candidate
    plan was abandoned at `MAX_PALLETS`. The API maps it to a 422 at
    `["body", "skus"]` with `message` as the detail text (spec §4.4, §8.1).
    """

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


def all_plans_abandoned_message() -> str:
    """The §8.1 sentence for a search that exceeded `MAX_PALLETS` in every plan."""
    return (
        f"This order needs more than {MAX_PALLETS:,} pallets (limit {MAX_PALLETS:,}). "
        "Remove rows or reduce quantities and build the rest as a second order."
    )


def _ceil_div(numerator: int, denominator: int) -> int:
    """Exact integer ceiling division for a non-negative numerator and a
    strictly positive denominator (no float rounding)."""
    return -(-numerator // denominator)


def raw_lower_bound(inputs: "MixedPalletInputs") -> int:
    """Spec §4.4: the raw, pre-search pallet lower bound —

        max(ceil(Σ all requested case volume / (deck area * usable height)),
            ceil(Σ all requested case weight / (max gross - pallet weight)))

    over every SKU (placeable or not; deliberately pessimistic). Pure,
    O(SKUs), integer µm/mg throughout, with an exact (integer) ceiling
    division — never float rounding.
    """
    deck_area = q(inputs.pallet.length_mm) * q(inputs.pallet.width_mm)
    usable_h = q(inputs.constraints.max_load_height_mm) - q(inputs.pallet.height_mm)
    payload = qw(inputs.constraints.max_gross_weight_kg) - qw(inputs.pallet.weight_kg)

    total_volume = sum(q(sku.length_mm) * q(sku.width_mm) * q(sku.height_mm) * sku.qty for sku in inputs.skus)
    total_weight = sum(qw(sku.weight_kg) * sku.qty for sku in inputs.skus)

    # A non-positive usable height or payload makes a term's ceiling
    # division meaningless (it is the model validator's later, more
    # specific height/weight cross-field rules that reject such a
    # request, not this pre-search bound), so that term contributes
    # nothing here rather than raising ZeroDivisionError or forcing an
    # arbitrary sentinel through the MAX_PALLETS check.
    capacity_volume = deck_area * usable_h
    volume_bound = _ceil_div(total_volume, capacity_volume) if capacity_volume > 0 else 0
    weight_bound = _ceil_div(total_weight, payload) if payload > 0 else 0

    return max(volume_bound, weight_bound)
