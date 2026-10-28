"""Tests for build grouping (C8), build_order and wire-result assembly,
and the `build_mixed_pallets` public entry point (task S5). Spec: §4.2
(all), §5.1 steps 1 and 6, §5.5, C8, C10; criteria 1, 2, 3, 6, 9.
"""

from concurrent.futures import Executor

import pytest
from palletopt_solver import Case, Constraints, Inputs, q, solve
from palletopt_solver.mixed.build import build_mixed_pallets
from palletopt_solver.mixed.builds import group_pallets
from palletopt_solver.mixed.geom import Item, LayerPlan, Placed, Rect
from palletopt_solver.mixed.models import MixedConstraints, MixedPalletInputs, MixedSku
from palletopt_solver.models import Pallet

GMA_PALLET = Pallet(name="GMA 48x40 in", length_mm=1219.2, width_mm=1016.0, height_mm=150.0, weight_kg=25.0)


def _sku(sku_id, length_mm, width_mm, height_mm, weight_kg, qty, **kw):
    return MixedSku(
        sku_id=sku_id,
        length_mm=length_mm,
        width_mm=width_mm,
        height_mm=height_mm,
        weight_kg=weight_kg,
        qty=qty,
        **kw,
    )


def _inputs(
    skus,
    *,
    max_load_height_mm=1524.0,
    max_gross_weight_kg=1500.0,
    min_support_frac=0.75,
    max_cog_offset_mm=None,
):
    return MixedPalletInputs(
        schema_version=4,
        mode="mixed_pallet",
        skus=skus,
        pallet=GMA_PALLET,
        constraints=MixedConstraints(
            max_load_height_mm=max_load_height_mm,
            max_gross_weight_kg=max_gross_weight_kg,
            min_support_frac=min_support_frac,
            max_cog_offset_mm=max_cog_offset_mm,
        ),
    )


# --------------------------------------------------------------------------
# Criterion 1: single SKU equals slice 1 (2 pallets: 5 full + 1 full)
# --------------------------------------------------------------------------


def test_criterion_1_two_builds_full_layers_match_slice1_layer_a():
    sku = _sku("A", 400.0, 300.0, 250.0, 12.0, 60, allowed_upright=["H"])
    result = build_mixed_pallets(_inputs([sku]))

    assert result.summary.pallets == 2
    assert result.summary.builds == 2
    assert result.summary.cases == 60
    assert result.summary.strategy == "separate"
    assert result.summary.plan == "separate"
    assert len(result.builds) == 2
    assert all(build.copies == 1 for build in result.builds)

    p1 = next(b for b in result.builds if b.sku_counts[0].cases == 50)
    p2 = next(b for b in result.builds if b.sku_counts[0].cases == 10)

    assert len(p1.layers) == 5
    assert all(layer.kind == "full" for layer in p1.layers)
    assert p1.load_height_mm == pytest.approx(1400.0)
    assert p1.gross_weight_kg == pytest.approx(625.0)

    assert len(p2.layers) == 1
    assert p2.layers[0].kind == "full"
    assert p2.load_height_mm == pytest.approx(400.0)
    assert p2.gross_weight_kg == pytest.approx(145.0)

    # Every full layer's placements equal slice 1's own `layer_a`.
    direct = solve(
        Inputs(
            schema_version=1,
            mode="single_sku_case",
            case=Case(
                length_mm=400.0, width_mm=300.0, height_mm=250.0, weight_kg=12.0, allowed_upright=["H"]
            ),
            pallet=GMA_PALLET,
            constraints=Constraints(max_load_height_mm=1524.0, max_gross_weight_kg=1500.0),
        ),
        exact_phase=True,
    )
    expected_rects = {(q(p.x_mm), q(p.y_mm), q(p.dx_mm), q(p.dy_mm)) for p in direct.solutions[0].layer_a}
    for layer in [*p1.layers, *p2.layers]:
        got_rects = {(q(p.x_mm), q(p.y_mm), q(p.dx_mm), q(p.dy_mm)) for p in layer.placements}
        assert got_rects == expected_rects


# --------------------------------------------------------------------------
# Criterion 2: remainder, exact partial-layer tie-break
# --------------------------------------------------------------------------


def test_criterion_2_remainder_pinned_partial_layer_rects():
    sku = _sku("A", 400.0, 300.0, 250.0, 12.0, 55, allowed_upright=["H"])
    result = build_mixed_pallets(_inputs([sku]))

    assert result.summary.pallets == 2
    assert result.summary.cases == 55

    full_build = next(b for b in result.builds if b.layers[0].kind == "full")
    partial_build = next(b for b in result.builds if b.layers[0].kind == "partial")
    assert len(full_build.layers) == 5
    assert full_build.sku_counts[0].cases == 50
    assert len(partial_build.layers) == 1
    assert len(partial_build.layers[0].placements) == 5

    got_rects = {(q(p.x_mm), q(p.y_mm), q(p.dx_mm), q(p.dy_mm)) for p in partial_build.layers[0].placements}
    # Pinned exactly (spec criterion 2's tie-break, x = 9.6 mm wins over the
    # tied x = 809.6 mm): see test_layers.py / test_plans.py for the derivation.
    expected_rects = {
        (409_600, 408_000, 400_000, 300_000),
        (309_600, 8_000, 300_000, 400_000),
        (609_600, 8_000, 300_000, 400_000),
        (409_600, 708_000, 400_000, 300_000),
        (9_600, 408_000, 400_000, 300_000),
    }
    assert got_rects == expected_rects


# --------------------------------------------------------------------------
# Criterion 3: mixing saves a pallet
# --------------------------------------------------------------------------


def test_criterion_3_mixing_saves_a_pallet_end_to_end():
    skus = [
        _sku("X", 400.0, 300.0, 250.0, 10.0, 4, allowed_upright=["H"]),
        _sku("Y", 400.0, 300.0, 250.0, 8.0, 4, allowed_upright=["H"]),
    ]
    result = build_mixed_pallets(_inputs(skus))

    assert result.summary.pallets == 1
    assert result.summary.builds == 1
    assert result.summary.cases == 8
    assert result.summary.strategy == "mixed"
    assert result.summary.plan.startswith("mixed/")

    build = result.builds[0]
    assert len(build.layers) == 1
    assert build.layers[0].kind == "mixed"
    assert len(build.layers[0].placements) == 8
    sku_ids_present = {sc.sku_id for sc in build.sku_counts}
    assert sku_ids_present == {"X", "Y"}

    separate_entry = next(p for p in result.meta.plans_tried if p.plan == "separate")
    assert separate_entry.pallets == 2  # separate needed 2; mixing saved one


# --------------------------------------------------------------------------
# Criterion 6: unplaceable SKUs reported, the rest of the order still builds
# --------------------------------------------------------------------------


def test_criterion_6_footprint_too_large_sku_reported_rest_still_built():
    too_large = _sku("BIG", 1300.0, 1100.0, 200.0, 5.0, 3, allowed_upright=["H"])
    normal = _sku("A", 400.0, 300.0, 250.0, 12.0, 10, allowed_upright=["H"])
    result = build_mixed_pallets(_inputs([too_large, normal]))

    assert len(result.unplaceable) == 1
    unplaceable = result.unplaceable[0]
    assert unplaceable.sku_id == "BIG"
    assert unplaceable.reason == "FOOTPRINT_TOO_LARGE"
    assert unplaceable.qty == 3

    big_total = next(t for t in result.sku_totals if t.sku_id == "BIG")
    assert big_total == type(big_total)(sku_id="BIG", requested=3, placed=0, unplaceable=3)
    normal_total = next(t for t in result.sku_totals if t.sku_id == "A")
    assert normal_total == type(normal_total)(sku_id="A", requested=10, placed=10, unplaceable=0)

    assert result.summary.cases == 10
    assert any(sc.sku_id == "A" for build in result.builds for sc in build.sku_counts)


def test_criterion_6_pinned_placeable_not_unplaceable_fine_upright_h_placeable_upright_w():
    """SKU 1000 x 1 x 500 mm with uprights H and W is placeable (H alone is
    too fine for the raster search, but W gives 2 per layer); must not be
    reported as unplaceable."""
    sku = _sku("FINE", 1000.0, 1.0, 500.0, 1.0, 2, allowed_upright=["H", "W"])
    result = build_mixed_pallets(_inputs([sku]))

    assert result.unplaceable == []
    total = next(t for t in result.sku_totals if t.sku_id == "FINE")
    assert total.placed == 2
    assert total.unplaceable == 0


# --------------------------------------------------------------------------
# Grouping identity (C8): group_pallets
# --------------------------------------------------------------------------


def _layer(
    sku_index: int, x: int, y: int, dx: int, dy: int, dz: int, weight: int, *, kind="full"
) -> LayerPlan:
    item = Item(key=0, sku_index=sku_index, dx=dx, dy=dy, dz=dz, weight=weight, top_only=False)
    return LayerPlan(kind=kind, height=dz, placements=(Placed(item=item, rect=Rect(x=x, y=y, dx=dx, dy=dy)),))


def test_group_pallets_identical_pallets_group_with_correct_copies():
    a = [_layer(0, 0, 0, 100, 100, 50, 1000)]
    b = [_layer(0, 0, 0, 100, 100, 50, 1000)]  # identical content to `a`
    c = [_layer(1, 0, 0, 100, 100, 50, 1000)]  # different SKU -- distinct build

    groups = group_pallets([a, b, c])

    assert len(groups) == 2
    # `a`/`b` (2 copies, first index 0) sorts before `c` (1 copy).
    (rep1, copies1, first1), (rep2, copies2, first2) = groups
    assert copies1 == 2 and first1 == 0
    assert copies2 == 1 and first2 == 2
    assert rep1 is a  # the representative pallet is the first occurrence
    assert rep2 is c


def test_group_pallets_differing_rect_position_is_a_different_build():
    a = [_layer(0, 0, 0, 100, 100, 50, 1000)]
    moved = [_layer(0, 1, 0, 100, 100, 50, 1000)]  # same sku/size, different x

    groups = group_pallets([a, moved])
    assert len(groups) == 2
    assert {copies for _, copies, _ in groups} == {1}


def test_group_pallets_copies_desc_then_first_index_asc_tie_break():
    single = [_layer(2, 0, 0, 100, 100, 50, 1000)]  # 1 copy, appears first
    pair_a = [_layer(0, 0, 0, 100, 100, 50, 1000)]
    pair_b = [_layer(0, 0, 0, 100, 100, 50, 1000)]  # same as pair_a -> 2 copies

    groups = group_pallets([single, pair_a, pair_b])
    assert [copies for _, copies, _ in groups] == [2, 1]  # 2 copies ranks first


def test_group_pallets_empty_input():
    assert group_pallets([]) == []


# --------------------------------------------------------------------------
# Criterion 9: determinism, pool vs serial (excluding meta.timings_ms)
# --------------------------------------------------------------------------


def test_determinism_pool_vs_serial_json_equal_excluding_timings():
    from concurrent.futures import ProcessPoolExecutor

    skus = [_sku(f"D{i}", 300.0, 200.0, 150.0, 2.0, 5, allowed_upright=["H"]) for i in range(8)]
    inputs = _inputs(skus)

    serial = build_mixed_pallets(inputs)
    with ProcessPoolExecutor(max_workers=2) as executor:
        pooled = build_mixed_pallets(inputs, executor=executor)

    assert pooled.meta.pool_degraded is False

    def _without_timings(result):
        data = result.model_dump(mode="json")
        data["meta"]["timings_ms"] = {}
        return data

    assert _without_timings(serial) == _without_timings(pooled)


class _PlansStageBrokenExecutor(Executor):
    """Serves the harvest stage inline but raises `BrokenProcessPool` for
    the plan-portfolio jobs, simulating a worker crash mid-portfolio."""

    def map(self, fn, *iterables, timeout=None, chunksize=1):
        from concurrent.futures.process import BrokenProcessPool

        from palletopt_solver.mixed import plans

        if fn is plans._run_plan_job:
            raise BrokenProcessPool("simulated pool crash during plans")
        return map(fn, *iterables)


def test_s6_perf_i1_broken_pool_during_plans_degrades_to_serial():
    skus = [_sku(f"D{i}", 300.0, 200.0, 150.0, 2.0, 5, allowed_upright=["H"]) for i in range(8)]
    inputs = _inputs(skus)

    serial = build_mixed_pallets(inputs)
    degraded = build_mixed_pallets(inputs, executor=_PlansStageBrokenExecutor())

    assert degraded.meta.pool_degraded is True
    serial_data = serial.model_dump(mode="json", exclude={"meta"})
    degraded_data = degraded.model_dump(mode="json", exclude={"meta"})
    assert serial_data == degraded_data


# --------------------------------------------------------------------------
# Sanity: no placeable SKUs at all -> zero pallets, no crash
# --------------------------------------------------------------------------


def test_all_skus_unplaceable_zero_pallets_no_crash():
    sku = _sku("TOOHEAVY", 400.0, 300.0, 250.0, 2000.0, 1, allowed_upright=["H"])
    result = build_mixed_pallets(_inputs([sku], max_gross_weight_kg=100.0))

    assert result.summary.pallets == 0
    assert result.summary.builds == 0
    assert result.summary.cases == 0
    assert result.builds == []
    assert len(result.unplaceable) == 1
    assert result.unplaceable[0].reason == "TOO_HEAVY"


# --------------------------------------------------------------------------
# R18: payload floors max_gross_weight_kg, never rounds it
# --------------------------------------------------------------------------


def test_r18_budget_payload_floors_max_gross_weight_not_rounds():
    """R18: `payload = qw_floor(max_gross_weight_kg) - qw(pallet.weight_kg)`.
    1500.0000006 kg rounds UP to 1,500,000,001 mg with `qw` but floors DOWN
    to 1,500,000,000 mg with `qw_floor`; the budget's payload must reflect
    the floor (1,475,000,000 mg with the GMA pallet's 25 kg), never the
    1 mg-more-generous rounded value."""
    from palletopt_solver.mixed.build import _budget

    sku = _sku("A", 400.0, 300.0, 250.0, 12.0, 1, allowed_upright=["H"])
    inputs = _inputs([sku], max_gross_weight_kg=1500.0000006)
    budget = _budget(inputs)
    assert budget.payload == 1_475_000_000


# --------------------------------------------------------------------------
# Task S9 (B1-B7): load balance -- wire fields, criteria 2, 4
# --------------------------------------------------------------------------


def _order8_skus() -> list[MixedSku]:
    """`e2e/fixtures/order-8.csv` (spec §1's own motivating example,
    controller's R36/S8 measurement): 8 SKUs, 54 cases, one top-only
    SKU (H)."""
    rows = [
        ("SKU-A", 300.0, 200.0, 150.0, 5.0, 10, {}),
        ("SKU-B", 250.0, 250.0, 100.0, 3.0, 8, {}),
        ("SKU-C", 400.0, 300.0, 200.0, 12.0, 6, {}),
        ("SKU-D", 350.0, 250.0, 180.0, 8.0, 5, {}),
        ("SKU-E", 200.0, 150.0, 120.0, 2.0, 12, {}),
        ("SKU-F", 300.0, 300.0, 250.0, 15.0, 4, {}),
        ("SKU-G", 450.0, 350.0, 220.0, 18.0, 3, {}),
        (
            "SKU-H",
            250.0,
            200.0,
            100.0,
            4.0,
            6,
            {"allowed_upright": ["H", "W", "L"], "max_load_on_top_kg": 10.0, "top_only": True},
        ),
    ]
    return [_sku(*row[:6], **row[6]) for row in rows]


def test_criterion_2_order8_no_limit_cog_offsets():
    """Criterion 2: order-8 at HEAD reports B1 `cog_offset_mm` = 167.9
    (+/- 0.1) and B2 = 114.6 (+/- 0.1) -- the S8 report numbers,
    confirmed unchanged by this task (B1-B7 don't touch plan selection
    or geometry when no limit is set, criterion 1)."""
    result = build_mixed_pallets(_inputs(_order8_skus()))
    assert result.summary.pallets == 2
    b1 = next(b for b in result.builds if b.build_id == "B1")
    b2 = next(b for b in result.builds if b.build_id == "B2")
    assert b1.cog_offset_mm == pytest.approx(167.9, abs=0.1)
    assert b2.cog_offset_mm == pytest.approx(114.6, abs=0.1)
    assert b1.cog_within_limit is None  # no limit set (spec B6)
    assert b2.cog_within_limit is None
    assert result.summary.max_cog_offset_mm == pytest.approx(167.9, abs=0.1)


def test_criterion_4_order8_50mm_limit_oracle_clean_and_within_limit():
    """Criterion 4: order-8 with a 50 mm limit -- every multi-layer
    build is within 50 mm, the result is oracle-clean, and the pallet
    count is >= 2 (the no-limit count; a tighter limit never needs
    fewer pallets)."""
    from mixed.oracle import check_result

    inputs = _inputs(_order8_skus(), max_cog_offset_mm=50.0)
    result = build_mixed_pallets(inputs)

    assert result.summary.pallets >= 2
    for build in result.builds:
        if len(build.layers) >= 2:
            assert build.cog_within_limit is True, (
                f"{build.build_id}: {len(build.layers)}-layer build not within the 50 mm limit "
                f"(cog_offset_mm={build.cog_offset_mm})"
            )
            assert build.cog_offset_mm <= 50.0 + 1e-6

    violations = check_result(inputs, result)
    assert violations == [], f"oracle violations: {violations}"


def test_b5_single_layer_over_limit_still_built_and_flagged():
    """Spec B5: a one-layer pallet over the limit is still built; its
    `cog_within_limit` is `False` (never silently omitted or coerced to
    `None`/`True`). This SKU's own best full layer (5 cases, slice 1's
    own packing) is genuinely off-centre (measured 74.0 mm) with no
    second SKU to rebalance it, so a 1 mm limit forces exactly this."""
    sku = _sku("A", 651.557, 665.422, 297.198, 18.3063, 22, allowed_upright=["L"])
    inputs = _inputs([sku], max_cog_offset_mm=1.0)
    result = build_mixed_pallets(inputs)
    assert len(result.builds) >= 1
    build = next(b for b in result.builds if len(b.layers) == 1 and b.layers[0].kind == "full")
    assert build.cog_within_limit is False
    assert build.cog_offset_mm > 1.0


def test_b7_balance_limit_can_force_more_pallets_than_no_limit():
    """Spec B3/criterion 3: a tight-enough limit can force a SKU that
    would otherwise stack `k` identical full layers per pallet (R15/
    §5.4) onto one layer per pallet instead -- more pallets than the
    no-limit plan, never fewer, and no case lost. Same SKU as the B5
    test (its full layer stacks `k=2` per pallet with no limit;
    `_column_k_respecting_balance` must cap that to `k=1` once a
    single copy already exceeds the limit)."""
    sku = _sku("A", 651.557, 665.422, 297.198, 18.3063, 22, allowed_upright=["L"])
    no_limit = build_mixed_pallets(_inputs([sku]))
    limited = build_mixed_pallets(_inputs([sku], max_cog_offset_mm=1.0))

    assert no_limit.summary.pallets == 3
    assert limited.summary.pallets > no_limit.summary.pallets
    assert limited.summary.cases == no_limit.summary.cases == 22
    for build in limited.builds:
        if len(build.layers) >= 2:
            assert build.cog_within_limit is True


@pytest.mark.parametrize("limit_mm", [25.0, 50.0, 100.0, 200.0])
def test_order8_at_each_limit_oracle_clean_and_within_limit(limit_mm):
    """Task brief: order-8 pallet counts at limits 25/50/100/200 mm --
    every limit is oracle-clean, pallet count never drops below the
    no-limit count, and every *multi-layer* build respects the limit
    (a single-layer build may legitimately exceed it, spec B5). Measured
    (see task-S9-report.md): no-limit 2 pallets; 25/50/100 mm -> 4
    pallets each; 200 mm -> 2 pallets (the no-limit plan already clears
    200 mm, spec B2's "first strict improvement wins" tie convention)."""
    from mixed.oracle import check_result

    no_limit_result = build_mixed_pallets(_inputs(_order8_skus()))
    inputs = _inputs(_order8_skus(), max_cog_offset_mm=limit_mm)
    result = build_mixed_pallets(inputs)

    assert result.summary.pallets >= no_limit_result.summary.pallets
    violations = check_result(inputs, result)
    assert violations == [], f"limit={limit_mm}: oracle violations: {violations}"
    for build in result.builds:
        if len(build.layers) >= 2:
            assert build.cog_within_limit is True, (
                f"limit={limit_mm}: {build.build_id} ({len(build.layers)} layers) "
                f"offset={build.cog_offset_mm} over the limit"
            )


# --------------------------------------------------------------------------
# Sabotage check (contract step 4): drop the crush check in `can_add`.
# --------------------------------------------------------------------------
#
# The sabotage edit/revert against `mixed/stacking.py`'s `can_add` crush
# check was performed by hand against `test_build_properties.py`'s property
# test (it requires editing another task's source file, which this test
# file should not do even transiently) -- see task-S5-report.md's
# "Sabotage check" section for the exact edit, the resulting failure, and
# the revert.
