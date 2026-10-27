"""Tests for separate/mixed plans, assignment and portfolio selection
(task S4). Spec: §5.1 steps 4-5, §5.3, §5.4, C2, C5, C6, C7; criteria
1-4.
"""

import itertools
import random

import pytest
from palletopt_solver.mixed import plans, skulayer
from palletopt_solver.mixed.geom import Budget, LayerPlan, SkuLayer
from palletopt_solver.mixed.limits import MAX_TOTAL_CASES, MixedLimitError, all_plans_abandoned_message
from palletopt_solver.mixed.models import MixedConstraints, MixedPalletInputs, MixedSku
from palletopt_solver.mixed.plans import (
    PLAN_ORDER,
    STACK_MAX_REMAINDER_CASES,
    _remainder_pool_size,
    assign_first_fit,
    mixed_plan,
    run_portfolio,
    separate_plan,
)
from palletopt_solver.models import Pallet

GMA_PALLET = Pallet(name="GMA 48x40 in", length_mm=1219.2, width_mm=1016.0, height_mm=150.0, weight_kg=25.0)
DECK_L = 1_219_200
DECK_W = 1_016_000
USABLE_H = 1_374_000  # 1524 - 150 mm
PAYLOAD = 1_475_000_000  # 1500 - 25 kg, mg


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


def _inputs(skus, *, max_load_height_mm=1524.0, max_gross_weight_kg=1500.0):
    return MixedPalletInputs(
        schema_version=4,
        mode="mixed_pallet",
        skus=skus,
        pallet=GMA_PALLET,
        constraints=MixedConstraints(
            max_load_height_mm=max_load_height_mm, max_gross_weight_kg=max_gross_weight_kg
        ),
    )


def _harvest_all(skus) -> tuple[list[SkuLayer], list[int]]:
    """Harvest every SKU (criteria 1-3 build `SkuLayer` via the real
    `classify_and_harvest`, not hand-built fixtures) and return the
    placeable ones with their original qty, in input order."""
    inputs = _inputs(skus)
    outcomes, degraded = skulayer.classify_and_harvest(inputs)
    assert degraded is False
    placeable = [o for o in outcomes if isinstance(o, SkuLayer)]
    qty_by_index = {i: sku.qty for i, sku in enumerate(skus)}
    return placeable, [qty_by_index[o.sku_index] for o in placeable]


def _budget(*, crush_limit=None, n_skus=1, usable_h=USABLE_H, payload=PAYLOAD):
    return Budget(
        deck_l=DECK_L,
        deck_w=DECK_W,
        usable_h=usable_h,
        payload=payload,
        min_support_ppm=750_000,
        crush_limit=crush_limit if crush_limit is not None else (None,) * n_skus,
    )


def _no_top_only(n: int) -> tuple[bool, ...]:
    return (False,) * n


def _pallet_cases(pallet: list[LayerPlan]) -> int:
    return sum(len(layer.placements) for layer in pallet)


# --------------------------------------------------------------------------
# Criterion 1: single SKU equals slice 1 (2 pallets: 5 full + 1 full)
# --------------------------------------------------------------------------


def test_criterion_1_two_pallets_5_full_plus_1_full_separate_wins_tie():
    skus_wire = [_sku("A", 400.0, 300.0, 250.0, 12.0, 60)]
    placeable, qty = _harvest_all(skus_wire)
    assert len(placeable) == 1
    sku = placeable[0]
    assert sku.n == 10

    budget = _budget(n_skus=1)
    top_only = _no_top_only(1)

    plan_name, pallets, plans_tried = run_portfolio(placeable, qty, budget, top_only=top_only)

    assert len(pallets) == 2
    cases = sorted(_pallet_cases(p) for p in pallets)
    assert cases == [10, 50]
    full_pallet = next(p for p in pallets if _pallet_cases(p) == 50)
    assert len(full_pallet) == 5
    assert all(layer.kind == "full" for layer in full_pallet)
    short_pallet = next(p for p in pallets if _pallet_cases(p) == 10)
    assert len(short_pallet) == 1
    assert short_pallet[0].kind == "full"

    # Mixed plans tie on pallet count and mixed-layer count here (a single
    # SKU produces no mixed layers at all); plan order breaks the tie.
    assert plan_name == "separate"
    separate_entry = next(p for p in plans_tried if p["plan"] == "separate")
    assert separate_entry == {"plan": "separate", "pallets": 2, "abandoned": False}


def test_criterion_1_separate_plan_directly():
    placeable, qty = _harvest_all([_sku("A", 400.0, 300.0, 250.0, 12.0, 60)])
    pallets = separate_plan(placeable, qty, _budget(n_skus=1), top_only=_no_top_only(1))
    assert pallets is not None
    assert [len(p) for p in sorted(pallets, key=len, reverse=True)] == [5, 1]


# --------------------------------------------------------------------------
# Criterion 2: remainder, exact partial-layer tie-break
# --------------------------------------------------------------------------


def test_criterion_2_remainder_two_pallets_exact_partial():
    placeable, qty = _harvest_all([_sku("A", 400.0, 300.0, 250.0, 12.0, 55)])
    sku = placeable[0]
    pallets = separate_plan(placeable, qty, _budget(n_skus=1), top_only=_no_top_only(1))

    assert pallets is not None
    assert len(pallets) == 2
    full_pallet = next(p for p in pallets if p[0].kind == "full")
    partial_pallet = next(p for p in pallets if p[0].kind == "partial")
    assert len(full_pallet) == 5
    assert _pallet_cases(full_pallet) == 50
    assert len(partial_pallet) == 1
    assert len(partial_pallet[0].placements) == 5

    got_rects = {(p.rect.x, p.rect.y, p.rect.dx, p.rect.dy) for p in partial_pallet[0].placements}
    # Pinned exactly (spec criterion 2's tie-break, x = 9.6 mm wins over
    # the tied x = 809.6 mm): see test_layers.py for the full derivation.
    expected_rects = {
        (409_600, 408_000, 400_000, 300_000),
        (309_600, 8_000, 300_000, 400_000),
        (609_600, 8_000, 300_000, 400_000),
        (409_600, 708_000, 400_000, 300_000),
        (9_600, 408_000, 400_000, 300_000),
    }
    assert got_rects == expected_rects
    assert sku.sku_index == 0


# --------------------------------------------------------------------------
# Criterion 3: mixing saves a pallet
# --------------------------------------------------------------------------


def test_criterion_3_mixing_saves_a_pallet():
    skus_wire = [
        _sku("X", 400.0, 300.0, 250.0, 10.0, 4, allowed_upright=["H"]),
        _sku("Y", 400.0, 300.0, 250.0, 8.0, 4, allowed_upright=["H"]),
    ]
    placeable, qty = _harvest_all(skus_wire)
    assert len(placeable) == 2
    assert all(sku.n == 10 for sku in placeable)  # qty 4 < n -> pure remainder, no full layers

    budget = _budget(n_skus=2)
    top_only = _no_top_only(2)

    plan_name, pallets, plans_tried = run_portfolio(placeable, qty, budget, top_only=top_only)

    assert len(pallets) == 1
    assert plan_name != "separate"
    assert plan_name.startswith("mixed/")
    assert len(pallets[0]) == 1
    layer = pallets[0][0]
    assert layer.kind == "mixed"
    assert len(layer.placements) == 8

    separate_entry = next(p for p in plans_tried if p["plan"] == "separate")
    assert separate_entry["pallets"] == 2  # separate needed 2; mixing saved one


def test_criterion_3_mixed_plan_directly_both_placers():
    skus_wire = [
        _sku("X", 400.0, 300.0, 250.0, 10.0, 4, allowed_upright=["H"]),
        _sku("Y", 400.0, 300.0, 250.0, 8.0, 4, allowed_upright=["H"]),
    ]
    placeable, qty = _harvest_all(skus_wire)
    budget = _budget(n_skus=2)
    for placer in ("extreme_point", "max_rects"):
        pallets = mixed_plan(placeable, qty, budget, placer=placer, tol_ppm=0, top_only=_no_top_only(2))
        assert pallets is not None
        assert len(pallets) == 1
        assert len(pallets[0]) == 1
        assert len(pallets[0][0].placements) == 8


# --------------------------------------------------------------------------
# Criterion 4: never worse than separate (property test, 50 seeded orders)
# --------------------------------------------------------------------------


def _random_order(rng: random.Random, n_skus: int) -> list[MixedSku]:
    skus = []
    for i in range(n_skus):
        length = rng.uniform(80.0, 500.0)
        width = rng.uniform(80.0, 500.0)
        height = rng.uniform(80.0, 400.0)
        weight = rng.uniform(0.2, 6.0)
        qty = rng.randint(1, 30)
        skus.append(_sku(f"S{i}", length, width, height, weight, qty))
    return skus


def test_criterion_4_pallets_never_worse_than_separate_50_seeded_orders():
    checked = 0
    for seed in range(50):
        rng = random.Random(seed)
        n_skus = rng.randint(1, 4)
        skus_wire = _random_order(rng, n_skus)

        try:
            inputs = _inputs(skus_wire)
        except Exception:
            continue  # a validator rejection (e.g. raw bound) isn't this test's concern
        if sum(s.qty for s in skus_wire) > MAX_TOTAL_CASES:
            continue

        outcomes, degraded = skulayer.classify_and_harvest(inputs)
        assert degraded is False
        placeable = [o for o in outcomes if isinstance(o, SkuLayer)]
        if not placeable:
            continue
        qty = [skus_wire[o.sku_index].qty for o in placeable]

        budget = _budget(n_skus=len(skus_wire))
        top_only = _no_top_only(len(skus_wire))

        separate_pallets = separate_plan(placeable, qty, budget, top_only=top_only)
        assert separate_pallets is not None  # never abandoned at this small scale
        _, portfolio_pallets, _ = run_portfolio(placeable, qty, budget, top_only=top_only)

        assert len(portfolio_pallets) <= len(separate_pallets), (
            f"seed {seed}: portfolio {len(portfolio_pallets)} pallets > "
            f"separate {len(separate_pallets)} pallets"
        )
        checked += 1

    assert checked >= 40  # most of the 50 seeds should produce a usable, placeable order


# --------------------------------------------------------------------------
# k formula: a crush-bound SKU sets k_c (12 kg case, max 30 kg on top -> k_c = 3)
# --------------------------------------------------------------------------


def test_k_crush_bound_sku_k_c_equals_3():
    """floor(30 / 12) + 1 = 3: the SKU's own crush limit, not height or
    weight, is the binding constraint on k."""
    skus_wire = [_sku("C", 400.0, 300.0, 250.0, 12.0, 70, allowed_upright=["H"], max_load_on_top_kg=30.0)]
    placeable, qty = _harvest_all(skus_wire)
    sku = placeable[0]
    assert sku.n == 10
    # qty 70 -> full = 7 layers; k_c = 3 binds (k_h = floor(1374/250) = 5,
    # k_w = floor(1475000/(10*12)) way bigger) -> whole_pallets = 7 // 3 = 2
    # (3 full layers each), leftover 1 full layer on the last pallet.
    crush_mg = 30_000_000
    budget = _budget(n_skus=1, crush_limit=(crush_mg,))

    pallets = separate_plan(placeable, qty, budget, top_only=_no_top_only(1))
    assert pallets is not None
    layer_counts = sorted(len(p) for p in pallets)
    assert layer_counts == [1, 3, 3]
    for pallet in pallets:
        if len(pallet) == 3:
            # Bottom case of a 3-layer column carries 2 * 12 kg = 24 kg <= 30 kg.
            from palletopt_solver.mixed.stacking import crush_loads

            loads = crush_loads(pallet)
            assert loads[0][0] == 24_000_000


# --------------------------------------------------------------------------
# Top-only SKU never under another layer
# --------------------------------------------------------------------------


def test_top_only_sku_never_under_another_layer():
    skus_wire = [
        _sku("N", 400.0, 300.0, 250.0, 12.0, 20, allowed_upright=["H"]),
        _sku("T", 300.0, 200.0, 150.0, 1.0, 2, allowed_upright=["H"], top_only=True),
    ]
    placeable, qty = _harvest_all(skus_wire)
    top_only = tuple(skus_wire[o.sku_index].top_only for o in placeable)
    budget = _budget(n_skus=2)

    pallets = mixed_plan(placeable, qty, budget, placer="extreme_point", tol_ppm=0, top_only=top_only)
    assert pallets is not None

    for pallet in pallets:
        top_positions = [i for i, layer in enumerate(pallet) if layer.kind == "top"]
        if top_positions:
            assert top_positions == [len(pallet) - 1]  # only ever the very last layer
        for layer in pallet:
            for placed in layer.placements:
                if placed.item.top_only:
                    assert layer.kind == "top"

    # At least one pallet actually carries the top-only SKU's cases.
    assert any(any(p.item.top_only for layer in pallet for p in layer.placements) for pallet in pallets)


# --------------------------------------------------------------------------
# Abandonment path (MAX_PALLETS monkeypatch)
# --------------------------------------------------------------------------


def test_abandonment_separate_plan_returns_none_when_max_pallets_too_low(monkeypatch):
    monkeypatch.setattr(plans, "MAX_PALLETS", 1)
    placeable, qty = _harvest_all([_sku("A", 400.0, 300.0, 250.0, 12.0, 60)])  # needs 2 pallets
    pallets = separate_plan(placeable, qty, _budget(n_skus=1), top_only=_no_top_only(1))
    assert pallets is None


def test_abandonment_assign_first_fit_returns_none_when_max_pallets_too_low(monkeypatch):
    monkeypatch.setattr(plans, "MAX_PALLETS", 1)
    placeable, qty = _harvest_all([_sku("A", 400.0, 300.0, 250.0, 12.0, 60)])
    pallets = mixed_plan(
        placeable, qty, _budget(n_skus=1), placer="extreme_point", tol_ppm=0, top_only=_no_top_only(1)
    )
    assert pallets is None


def test_abandonment_run_portfolio_picks_surviving_plan():
    """Criterion 3's scenario: separate needs 2 pallets, mixing needs only
    1. With MAX_PALLETS monkeypatched to 1, separate is abandoned but the
    mixed plans survive, and `run_portfolio` still returns a valid plan."""
    skus_wire = [
        _sku("X", 400.0, 300.0, 250.0, 10.0, 4, allowed_upright=["H"]),
        _sku("Y", 400.0, 300.0, 250.0, 8.0, 4, allowed_upright=["H"]),
    ]
    placeable, qty = _harvest_all(skus_wire)
    budget = _budget(n_skus=2)

    import palletopt_solver.mixed.plans as plans_mod

    original = plans_mod.MAX_PALLETS
    plans_mod.MAX_PALLETS = 1
    try:
        plan_name, pallets, plans_tried = run_portfolio(placeable, qty, budget, top_only=_no_top_only(2))
    finally:
        plans_mod.MAX_PALLETS = original

    assert len(pallets) == 1
    assert plan_name != "separate"
    separate_entry = next(p for p in plans_tried if p["plan"] == "separate")
    assert separate_entry == {"plan": "separate", "pallets": None, "abandoned": True}
    survivors = [p for p in plans_tried if p["plan"] != "separate"]
    assert all(not p["abandoned"] for p in survivors)


# --------------------------------------------------------------------------
# PLAN_ORDER / assign_first_fit sanity
# --------------------------------------------------------------------------


def test_plan_order_is_the_documented_tuple():
    assert PLAN_ORDER == (
        "separate",
        "mixed/extreme_point/0.15",
        "mixed/max_rects/0.15",
        "mixed/extreme_point/0",
        "mixed/max_rects/0",
        # R25 (task S7): support-aware plans, appended at the end.
        "stack/extreme_point",
        "stack/max_rects",
    )


def test_assign_first_fit_empty_input():
    assert assign_first_fit([], _budget(n_skus=1)) == []


# --------------------------------------------------------------------------
# R15 (S4-C1): a full layer heavier than payload is capped, never emitted
# --------------------------------------------------------------------------


def test_r15_heavy_sku_k_formula_never_picks_k_w_zero():
    """R15: SKU B's full layer (n=10 x 160kg = 1,600kg) is heavier than the
    GMA payload (1,475kg) -- the old `k_w = payload // (sku.n * sku.weight)`
    would floor to 0 and the `max(1, ...)` clamp would still silently
    return k=1 for the UNCAPPED (too-heavy) full layer. `_k_for_sku` must
    be fed the R15-capped `n_eff` (m=9 here) instead, which is weight-safe
    by construction."""
    skus_wire = [_sku("B", 400.0, 300.0, 250.0, 160.0, 30, allowed_upright=["H"])]
    placeable, qty = _harvest_all(skus_wire)
    sku = placeable[0]
    assert sku.n == 10
    budget = _budget(n_skus=1)

    n_eff = plans._effective_full_count(sku, budget)
    assert n_eff == 9  # floor(1_475_000_000 / 160_000_000) = 9

    k = plans._k_for_sku(sku, budget, is_top_only=False, n_eff=n_eff)
    assert k == 1
    layer = plans._full_or_capped_layer(sku, budget)
    assert layer.kind == "partial"
    assert len(layer.placements) == 9
    assert layer.weight() <= budget.payload


def test_r15_two_sku_gma_order_every_pallet_under_gross_limit_oracle_clean():
    """R15's named regression: SKU A (30 kg, qty 120, n=10 -> 300 kg/layer,
    fine) and SKU B (160 kg, qty 30, n=10 -> 1,600 kg/layer > 1,475 kg
    payload -> m=9) on the GMA pallet. Every pallet's gross must stay
    <= 1500 kg, all 30 of SKU B's cases must be placed, and the independent
    T1 oracle (through `build_mixed_pallets`) must see no violations."""
    from palletopt_solver.mixed.build import build_mixed_pallets

    from mixed.oracle import check_result

    sku_a = _sku("A", 400.0, 300.0, 250.0, 30.0, 120, allowed_upright=["H"])
    sku_b = _sku("B", 400.0, 300.0, 250.0, 160.0, 30, allowed_upright=["H"])
    inputs = _inputs([sku_a, sku_b])
    result = build_mixed_pallets(inputs)

    assert result.unplaceable == []
    a_total = next(t for t in result.sku_totals if t.sku_id == "A")
    b_total = next(t for t in result.sku_totals if t.sku_id == "B")
    assert a_total.placed == 120
    assert b_total.placed == 30

    for build in result.builds:
        assert build.gross_weight_kg <= 1500.0 + 1e-9

    violations = check_result(inputs, result)
    assert violations == [], f"oracle violations: {violations}"


def test_r15_separate_plan_directly_caps_the_heavy_sku_layer():
    """Same scenario, `separate_plan` in isolation: SKU B's columns are
    all k=1 (capped layers, weight-safe by construction) and every
    pallet's own layer weight stays within payload."""
    skus_wire = [_sku("B", 400.0, 300.0, 250.0, 160.0, 30, allowed_upright=["H"])]
    placeable, qty = _harvest_all(skus_wire)
    budget = _budget(n_skus=1)

    pallets = separate_plan(placeable, qty, budget, top_only=_no_top_only(1))
    assert pallets is not None
    assert sum(_pallet_cases(p) for p in pallets) == 30
    for pallet in pallets:
        assert len(pallet) == 1  # k=1 forced, never doubled up
        assert pallet[0].weight() <= budget.payload


def test_r15_assign_first_fit_asserts_if_a_layer_cannot_open_a_fresh_pallet():
    """R15: `assign_first_fit` must call `can_add` even for the very first
    layer on a brand-new, empty pallet -- a layer too heavy to start a
    fresh pallet at all is a bug upstream and must raise loudly, never be
    silently appended as an invalid pallet."""
    from palletopt_solver.mixed.geom import Rect
    from palletopt_solver.mixed.layers import full_layer

    oversized_sku = SkuLayer(
        sku_index=0,
        upright="H",
        n=1,
        rects=(Rect(x=0, y=0, dx=100_000, dy=100_000),),
        dz=100_000,
        weight=2_000_000_000,  # 2,000 kg: heavier than any budget below
        family="test",
        proven_optimal=True,
    )
    layer = full_layer(oversized_sku, deck_l=1_000_000, deck_w=1_000_000)
    budget = _budget(n_skus=1, payload=1_000_000_000)  # 1,000 kg, less than the layer's 2,000 kg

    with pytest.raises(AssertionError):
        assign_first_fit([layer], budget)


# --------------------------------------------------------------------------
# R16 (S4-I1): every plan abandoned raises the typed MixedLimitError
# --------------------------------------------------------------------------


def test_r16_run_portfolio_raises_mixed_limit_error_with_exact_message(monkeypatch):
    monkeypatch.setattr(plans, "MAX_PALLETS", 0)
    skus_wire = [_sku("X", 400.0, 300.0, 250.0, 10.0, 4, allowed_upright=["H"])]
    placeable, qty = _harvest_all(skus_wire)
    budget = _budget(n_skus=1)

    with pytest.raises(MixedLimitError) as exc_info:
        run_portfolio(placeable, qty, budget, top_only=_no_top_only(1))

    assert exc_info.value.message == all_plans_abandoned_message()
    assert str(exc_info.value) == all_plans_abandoned_message()


# --------------------------------------------------------------------------
# R28 step 3: stack-plan remainder-pool gate
# --------------------------------------------------------------------------


def test_remainder_pool_size_is_pure_sum_of_remainders():
    """Two SKUs with the same full-layer count n=10: qty 55 -> rem 5,
    qty 23 -> rem 3 -- the gate input is their sum, 8, independent of
    top-only status (both streams count)."""
    skus_wire = [
        _sku("A", 400.0, 300.0, 250.0, 12.0, 55, allowed_upright=["H"]),
        _sku("B", 400.0, 300.0, 250.0, 12.0, 23, allowed_upright=["H"], top_only=True),
    ]
    placeable, qty = _harvest_all(skus_wire)
    assert all(sku.n == 10 for sku in placeable)
    budget = _budget(n_skus=2)
    assert _remainder_pool_size(placeable, qty, budget) == 8


def test_run_portfolio_includes_stack_plans_at_or_below_the_remainder_gate():
    skus_wire = [_sku("A", 400.0, 300.0, 250.0, 12.0, 7)]  # rem=7, far below the default gate
    placeable, qty = _harvest_all(skus_wire)
    budget = _budget(n_skus=1)
    _, _, plans_tried = run_portfolio(placeable, qty, budget, top_only=_no_top_only(1))
    assert any(p["plan"].startswith("stack/") for p in plans_tried)


def test_run_portfolio_excludes_stack_plans_above_the_remainder_gate(monkeypatch):
    """R28 step 3: when gated off, the stack plans are simply absent
    from `plans_tried` (no wire-format change) -- the portfolio must
    still succeed via a surviving non-stack plan."""
    monkeypatch.setattr(plans, "STACK_MAX_REMAINDER_CASES", 0)
    skus_wire = [_sku("A", 400.0, 300.0, 250.0, 12.0, 7)]  # rem=7 > the monkeypatched gate of 0
    placeable, qty = _harvest_all(skus_wire)
    budget = _budget(n_skus=1)
    plan_name, pallets, plans_tried = run_portfolio(placeable, qty, budget, top_only=_no_top_only(1))
    assert pallets is not None
    assert plan_name is not None and not plan_name.startswith("stack/")
    assert not any(p["plan"].startswith("stack/") for p in plans_tried)
    assert {p["plan"] for p in plans_tried} == {n for n in PLAN_ORDER if not n.startswith("stack/")}


def test_run_portfolio_gate_is_inclusive_at_the_exact_threshold(monkeypatch):
    skus_wire = [_sku("A", 400.0, 300.0, 250.0, 12.0, 7)]  # rem exactly 7
    placeable, qty = _harvest_all(skus_wire)
    budget = _budget(n_skus=1)

    monkeypatch.setattr(plans, "STACK_MAX_REMAINDER_CASES", 7)
    _, _, plans_tried_at = run_portfolio(placeable, qty, budget, top_only=_no_top_only(1))
    assert any(p["plan"].startswith("stack/") for p in plans_tried_at)

    monkeypatch.setattr(plans, "STACK_MAX_REMAINDER_CASES", 6)
    _, _, plans_tried_below = run_portfolio(placeable, qty, budget, top_only=_no_top_only(1))
    assert not any(p["plan"].startswith("stack/") for p in plans_tried_below)


def test_stack_max_remainder_cases_default_matches_limits_module():
    from palletopt_solver.mixed.limits import STACK_MAX_REMAINDER_CASES as limits_constant

    assert STACK_MAX_REMAINDER_CASES == limits_constant == 1_500


# --------------------------------------------------------------------------
# R28 step 4: stack plans submitted to the executor first
# --------------------------------------------------------------------------


class _RecordingExecutor:
    """Fake `Executor`: records the exact name sequence `run_portfolio`
    submits to `.map` (submission order, not completion order) and
    replays `concurrent.futures.Executor.map`'s own semantics (apply fn
    across the zipped iterables, results in the first iterable's own
    order) without any real concurrency."""

    def __init__(self):
        self.submitted_names: list[str] = []

    def map(self, fn, names, *iterables):
        names = list(names)
        self.submitted_names.extend(names)
        # `run_portfolio` passes `itertools.repeat(...)` (infinite, no
        # count) for the shared args, exactly like the real
        # `Executor.map` does -- `list(it)` on an infinite iterator
        # never returns, so this must only take as many as `names` has.
        other_iters = [list(itertools.islice(it, len(names))) for it in iterables]
        return [fn(name, *(it[i] for it in other_iters)) for i, name in enumerate(names)]


def test_run_portfolio_submits_stack_plans_to_the_executor_first():
    skus_wire = [
        _sku("X", 400.0, 300.0, 250.0, 10.0, 4, allowed_upright=["H"]),
        _sku("Y", 400.0, 300.0, 250.0, 8.0, 4, allowed_upright=["H"]),
    ]
    placeable, qty = _harvest_all(skus_wire)
    budget = _budget(n_skus=2)
    executor = _RecordingExecutor()

    plan_name, pallets, plans_tried = run_portfolio(
        placeable, qty, budget, top_only=_no_top_only(2), executor=executor
    )

    stack_names = [n for n in executor.submitted_names if n.startswith("stack/")]
    other_names = [n for n in executor.submitted_names if not n.startswith("stack/")]
    assert executor.submitted_names == stack_names + other_names
    assert stack_names == ["stack/extreme_point", "stack/max_rects"]
    # Selection logic is unaffected by submission order: `plans_tried`
    # still follows PLAN_ORDER, same as the serial (executor=None) path.
    assert [p["plan"] for p in plans_tried] == list(PLAN_ORDER)
    assert pallets is not None and plan_name is not None
