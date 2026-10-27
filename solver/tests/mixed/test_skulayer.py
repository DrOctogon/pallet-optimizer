"""Tests for the per-SKU harvest and classification pipeline step
(task S2, spec §5.1 step 2, §4.4, criterion 6).
"""

from concurrent.futures import Executor, ProcessPoolExecutor
from concurrent.futures.process import BrokenProcessPool

import pytest
from palletopt_solver import Case, Constraints, Inputs
from palletopt_solver import q as to_um
from palletopt_solver.mixed import skulayer
from palletopt_solver.mixed.geom import SkuLayer, Unplaceable
from palletopt_solver.mixed.models import MixedConstraints, MixedPalletInputs, MixedSku
from palletopt_solver.models import Pallet
from palletopt_solver.pipeline import solve as slice1_solve
from pydantic import ValidationError

GMA_PALLET = Pallet(name="GMA 48x40 in", length_mm=1219.2, width_mm=1016.0, height_mm=150.0, weight_kg=25.0)


def _sku(sku_id: str, length_mm: float, width_mm: float, height_mm: float, weight_kg: float, qty: int, **kw):
    return MixedSku(
        sku_id=sku_id,
        length_mm=length_mm,
        width_mm=width_mm,
        height_mm=height_mm,
        weight_kg=weight_kg,
        qty=qty,
        **kw,
    )


def _inputs(skus: list[MixedSku], *, max_load_height_mm: float = 1524.0, max_gross_weight_kg: float = 1500.0):
    constraints = MixedConstraints(
        max_load_height_mm=max_load_height_mm, max_gross_weight_kg=max_gross_weight_kg
    )
    return MixedPalletInputs(
        schema_version=4,
        mode="mixed_pallet",
        skus=skus,
        pallet=GMA_PALLET,
        constraints=constraints,
    )


def _single(sku: MixedSku) -> SkuLayer | Unplaceable:
    """Harvest exactly one SKU and return its single outcome."""
    outcomes, pool_degraded = skulayer.classify_and_harvest(_inputs([sku]))
    assert pool_degraded is False
    assert len(outcomes) == 1
    return outcomes[0]


def test_criterion_1_sku_a_matches_direct_solve():
    """Criterion 1's SKU A: 400 x 300 x 250 mm, 12 kg, upright H, qty 60.
    `skulayer` must find the same full layer slice 1's own `solve()`
    finds on an equivalent padded request (n=10, two_block, proven
    optimal, identical `layer_a` rects)."""
    sku = _sku("A", 400.0, 300.0, 250.0, 12.0, 60)
    outcome = _single(sku)

    assert isinstance(outcome, SkuLayer)
    assert outcome.sku_index == 0
    assert outcome.upright == "H"
    assert outcome.n == 10
    assert outcome.family == "two_block"
    assert outcome.proven_optimal is True
    assert outcome.dz == to_um(250.0)
    assert outcome.weight == 12_000_000

    # Independent reference: build the padded request directly (spec
    # §5.1 step 2's formula) and call slice 1's solve() ourselves.
    direct = Inputs(
        schema_version=1,
        mode="single_sku_case",
        case=Case(length_mm=400.0, width_mm=300.0, height_mm=250.0, weight_kg=12.0, allowed_upright=["H"]),
        pallet=GMA_PALLET,
        constraints=Constraints(
            max_load_height_mm=150.0 + 1.5 * 400.0, max_gross_weight_kg=1e9, max_layers=1
        ),
    )
    direct_result = slice1_solve(direct, exact_phase=True)
    direct_sol = direct_result.solutions[0]
    assert direct_sol.cases_per_layer == outcome.n
    assert direct_sol.family == outcome.family
    direct_rects = [
        (to_um(p.x_mm), to_um(p.y_mm), to_um(p.dx_mm), to_um(p.dy_mm)) for p in direct_sol.layer_a
    ]
    harvested_rects = [(r.x, r.y, r.dx, r.dy) for r in outcome.rects]
    assert harvested_rects == direct_rects


def test_criterion_6_footprint_too_large():
    sku = _sku("B", 1300.0, 1100.0, 200.0, 10.0, 5)
    outcome = _single(sku)
    assert isinstance(outcome, Unplaceable)
    assert outcome.reason == "FOOTPRINT_TOO_LARGE"
    assert outcome.qty == 5
    assert outcome.detail


def test_criterion_6_too_tall():
    sku = _sku("C", 300.0, 200.0, 1500.0, 10.0, 5, allowed_upright=["H"])
    outcome = _single(sku)
    assert isinstance(outcome, Unplaceable)
    assert outcome.reason == "TOO_TALL"
    assert outcome.qty == 5
    assert outcome.detail


def test_r6_padded_budget_clamp_too_tall_h_only():
    """Controller ruling R6: the padded budget is `min(pallet.height_mm +
    1.5 * max_side, 20000)` because `Constraints.max_load_height_mm` is
    `le=20000`. A 300 x 200 x 15,000 mm H-only SKU would overflow that
    bound unclamped (150 + 1.5 * 15,000 = 22,650 > 20,000): it must
    still classify cleanly, with no exception, as TOO_TALL (its real
    usable height is far below 15,000 mm regardless of the padding)."""
    sku = _sku("R6a", 300.0, 200.0, 15_000.0, 10.0, 5, allowed_upright=["H"])
    outcome = _single(sku)
    assert isinstance(outcome, Unplaceable)
    assert outcome.reason == "TOO_TALL"
    assert outcome.qty == 5
    assert outcome.detail


def test_r6_near_cap_sku_classified_without_exception():
    """Controller ruling R6, second case: a near-cap SKU (one side at
    19,000 mm) with uprights H and L, in a request whose own
    `max_load_height_mm` is already at the 20,000 mm cap. Unclamped,
    the padding (150 + 1.5 * 19,000 = 28,650 mm) would overflow the
    `Constraints` field bound and raise before classification even
    runs. The clamp must let this classify without exception; upright L
    turns the SKU's 19,000 mm side into its vertical extent (<= the
    request's own usable height of 19,850 mm), so it is placeable,
    while upright H's footprint (19,000 x 300 mm) can never fit the
    pallet deck."""
    sku = _sku("R6b", 19_000.0, 300.0, 200.0, 5.0, 3, allowed_upright=["H", "L"])
    outcomes, pool_degraded = skulayer.classify_and_harvest(_inputs([sku], max_load_height_mm=20_000.0))
    assert pool_degraded is False
    outcome = outcomes[0]
    assert isinstance(outcome, SkuLayer)
    assert outcome.upright == "L"


def test_criterion_6_too_heavy():
    sku = _sku("D", 400.0, 300.0, 250.0, 1600.0, 3)
    outcome = _single(sku)
    assert isinstance(outcome, Unplaceable)
    assert outcome.reason == "TOO_HEAVY"
    assert outcome.qty == 3
    assert outcome.detail


def test_r18_too_heavy_check_floors_max_gross_weight_not_rounds():
    """R18: the TOO_HEAVY payload uses `qw_floor(max_gross_weight_kg)`,
    never `qw`'s round-to-nearest. 1500.0000006 kg rounds UP to
    1,500,000,001 mg with `qw` but floors DOWN to 1,500,000,000 mg with
    `qw_floor`; with the GMA pallet's 25 kg, payload floors to
    1,475,000,000 mg. A case weighing exactly 1,475,000,001 mg
    (1475.000001 kg) -- 1 mg over the floored payload, but AT the
    un-floored (rounded) payload -- must still be TOO_HEAVY."""
    sku = _sku("H", 400.0, 300.0, 250.0, 1475.000001, 1, allowed_upright=["H"])
    outcomes, degraded = skulayer.classify_and_harvest(_inputs([sku], max_gross_weight_kg=1500.0000006))
    assert degraded is False
    outcome = outcomes[0]
    assert isinstance(outcome, Unplaceable)
    assert outcome.reason == "TOO_HEAVY"


def test_criterion_6_footprint_too_fine():
    sku = _sku("E", 10.0, 10.0, 10.0, 0.01, 5000, allowed_upright=["H"])
    outcome = _single(sku)
    assert isinstance(outcome, Unplaceable)
    assert outcome.reason == "FOOTPRINT_TOO_FINE"
    assert outcome.qty == 5000
    assert outcome.detail


def test_multi_upright_too_fine_in_h_placeable_in_w():
    """S-C2's pinned regression (criterion 6): 1000 x 1 x 500 mm with
    uprights H and W is placeable via W (H alone is too fine for the
    raster search) -- the per-upright check must never reject the whole
    SKU because *one* of several allowed uprights is too fine."""
    sku = _sku("F", 1000.0, 1.0, 500.0, 1.0, 10, allowed_upright=["H", "W"])
    outcome = _single(sku)
    assert isinstance(outcome, SkuLayer)
    assert outcome.upright == "W"
    assert outcome.n == 2


def test_s_c3_budget_uses_largest_side_not_height():
    """S-C3's pinned regression: 500 x 500 x 100 mm with uprights H and L
    must harvest n=24 via upright L (the budget uses the SKU's largest
    side, 500 mm, not `height_mm` x 1.5 = 150 mm, which would exclude L
    by padding alone and leave only H's n=4)."""
    sku = _sku("G", 500.0, 500.0, 100.0, 1.0, 100, allowed_upright=["H", "L"])
    outcome = _single(sku)
    assert isinstance(outcome, SkuLayer)
    assert outcome.upright == "L"
    assert outcome.n == 24


def test_per_upright_problem_size_check_always_runs_first():
    """Sabotage check for the S-C2 regression: if the per-upright
    `check_problem_size` filter were skipped and a multi-upright padded
    `Case` were built and validated directly instead, this SKU (H alone
    is too fine) would raise before classification -- the oracle test
    above must see a clean `SkuLayer`, not an exception."""
    sku = _sku("F", 1000.0, 1.0, 500.0, 1.0, 10, allowed_upright=["H", "W"])
    with pytest.raises(ValidationError):
        Inputs(
            schema_version=1,
            mode="single_sku_case",
            case=Case(
                length_mm=sku.length_mm,
                width_mm=sku.width_mm,
                height_mm=sku.height_mm,
                weight_kg=sku.weight_kg,
                allowed_upright=["H", "W"],
            ),
            pallet=GMA_PALLET,
            constraints=Constraints(
                max_load_height_mm=150.0 + 1.5 * 1000.0, max_gross_weight_kg=1e9, max_layers=1
            ),
        )
    # ... yet `skulayer` itself handles it cleanly (same assertion as above).
    outcome = _single(sku)
    assert isinstance(outcome, SkuLayer)
    assert outcome.upright == "W"


def _eight_skus() -> list[MixedSku]:
    return [_sku(f"S{i}", 400.0, 300.0, 250.0, 12.0, 1) for i in range(8)]


def test_pool_matches_serial():
    """Determinism (criterion 9): the pool path (>= POOL_MIN_SKUS distinct
    SKUs, a real two-worker `ProcessPoolExecutor` created by this test)
    returns the exact same outcomes, in the exact same order, as serial.
    """
    skus = _eight_skus()
    serial_outcomes, serial_degraded = skulayer.classify_and_harvest(_inputs(skus))
    assert serial_degraded is False

    with ProcessPoolExecutor(2) as executor:
        pool_outcomes, pool_degraded = skulayer.classify_and_harvest(_inputs(skus), executor=executor)
    assert pool_degraded is False

    assert len(pool_outcomes) == len(serial_outcomes) == 8
    for pool_outcome, serial_outcome in zip(pool_outcomes, serial_outcomes, strict=True):
        assert pool_outcome == serial_outcome


class _BrokenExecutor(Executor):
    """A fake pool whose `map` always raises `BrokenProcessPool`, so the
    fallback-to-serial path (and `pool_degraded=True`) can be exercised
    without actually crashing worker processes."""

    def map(self, fn, *iterables, timeout=None, chunksize=1, buffersize=None):
        raise BrokenProcessPool("simulated pool crash")


def test_broken_pool_falls_back_to_serial():
    skus = _eight_skus()
    serial_outcomes, serial_degraded = skulayer.classify_and_harvest(_inputs(skus))
    assert serial_degraded is False

    fallback_outcomes, fallback_degraded = skulayer.classify_and_harvest(
        _inputs(skus), executor=_BrokenExecutor()
    )
    assert fallback_degraded is True
    assert fallback_outcomes == serial_outcomes


def test_pool_not_used_below_threshold():
    """Fewer than `POOL_MIN_SKUS` distinct SKUs never touch the executor,
    even when one is supplied: an executor whose `map` always raises
    proves the pool path was not taken."""
    skus = [_sku(f"T{i}", 400.0, 300.0, 250.0, 12.0, 1) for i in range(skulayer.POOL_MIN_SKUS - 1)]
    outcomes, degraded = skulayer.classify_and_harvest(_inputs(skus), executor=_BrokenExecutor())
    assert degraded is False
    assert len(outcomes) == len(skus)
    assert all(isinstance(o, SkuLayer) for o in outcomes)
