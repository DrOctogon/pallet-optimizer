"""Task 2: freight estimate (spec §2.3, §2.5) -- NMFC density class,
linear feet, trucks needed, FTL suggestion, and the top-level
`estimate`.
"""

from datetime import date

import pytest
from palletopt_solver.mixed.build import build_mixed_pallets
from palletopt_solver.mixed.models import MixedPalletInputs
from palletopt_solver.shipping.freight import (
    _row_rule,
    estimate,
    handling_unit_estimate,
    nmfc_class,
    shipment_estimate,
)
from palletopt_solver.shipping.models import EstimateRequest, HandlingUnitIn
from palletopt_solver.shipping.rules import RULES_2026
from palletopt_solver.shipping.units import inch_up
from palletopt_solver.vehicle.limits import MAX_FOOTPRINTS

RULES = RULES_2026
BANDS = RULES.freight.nmfc_bands  # ((1.0,"400"), (2.0,"300"), ..., (50.0,"55"))


def _hu(ref="H1", length_mm=1219.2, width_mm=1016.0, height_mm=1500.0, weight_kg=600.0, count=1):
    return HandlingUnitIn(
        ref=ref, length_mm=length_mm, width_mm=width_mm, height_mm=height_mm, weight_kg=weight_kg, count=count
    )


# --- nmfc_class: band edges and worked examples -----------------------------


def test_f1_matches_the_v4_contract_example_recomputed():
    """Recompute from the v4 contract example build B1: the mixed-pallet
    build's placement bbox vs the deck, by `load_height_mm` (which
    already includes the deck)."""
    req = MixedPalletInputs(
        schema_version=4,
        mode="mixed_pallet",
        skus=[
            {
                "sku_id": "X",
                "length_mm": 400.0,
                "width_mm": 300.0,
                "height_mm": 250.0,
                "weight_kg": 10.0,
                "qty": 4,
                "allowed_upright": ["H"],
            },
            {
                "sku_id": "Y",
                "length_mm": 400.0,
                "width_mm": 300.0,
                "height_mm": 250.0,
                "weight_kg": 8.0,
                "qty": 4,
                "allowed_upright": ["H"],
            },
            {
                "sku_id": "T",
                "length_mm": 300.0,
                "width_mm": 200.0,
                "height_mm": 150.0,
                "weight_kg": 1.0,
                "qty": 2,
                "allowed_upright": ["H"],
                "top_only": True,
            },
        ],
        pallet={
            "name": "GMA 48x40 in",
            "length_mm": 1219.2,
            "width_mm": 1016.0,
            "height_mm": 150.0,
            "weight_kg": 25.0,
        },
        constraints={
            "max_load_height_mm": 1524.0,
            "max_gross_weight_kg": 1500.0,
            "min_support_frac": 0.75,
        },
    )
    result = build_mixed_pallets(req)
    assert len(result.builds) == 1
    build = result.builds[0]

    max_x = max(p.x_mm + p.dx_mm for layer in build.layers for p in layer.placements)
    max_y = max(p.y_mm + p.dy_mm for layer in build.layers for p in layer.placements)
    length_mm = max(req.pallet.length_mm, max_x)
    width_mm = max(req.pallet.width_mm, max_y)
    height_mm = build.load_height_mm  # already includes the deck (builds.py)

    # recomputed bbox: deck wins on both axes here (1209.6 < 1219.2, 908.0 < 1016.0)
    assert (length_mm, width_mm, height_mm) == (1219.2, 1016.0, 550.0)
    assert build.gross_weight_kg == 99.0

    hu = HandlingUnitIn(
        ref="B1",
        length_mm=length_mm,
        width_mm=width_mm,
        height_mm=height_mm,
        weight_kg=build.gross_weight_kg,
        count=1,
    )
    est = handling_unit_estimate(hu, RULES)
    assert est.dims_in == (48, 40, 22)
    assert est.cube_ft3 == pytest.approx(24.4444)
    assert est.weight_lb == pytest.approx(218.258)
    assert est.density_lb_ft3 == pytest.approx(8.9287)
    assert est.nmfc_class == "100"


def test_f2_worked_example():
    hu = _hu(length_mm=48 * 25.4, width_mm=40 * 25.4, height_mm=48 * 25.4, weight_kg=500.0 * 0.45359237)
    est = handling_unit_estimate(hu, RULES)
    assert est.dims_in == (48, 40, 48)
    assert est.density_lb_ft3 == pytest.approx(9.3750)
    assert est.nmfc_class == "100"


def test_f3_band_edge_10_exact_vs_just_under():
    assert nmfc_class(10.0, RULES) == "92.5"
    assert nmfc_class(9.999, RULES) == "100"


@pytest.mark.parametrize("upper,cls", BANDS)
def test_every_band_edge_both_sides(upper, cls):
    # just under the upper bound: still this band's class
    assert nmfc_class(upper - 0.001, RULES) == cls
    # at or above the upper bound: the next band's class (or top_class
    # for the last band)
    bands_after = [c for u, c in BANDS if u > upper]
    expected_at_upper = bands_after[0] if bands_after else RULES.freight.nmfc_top_class
    assert nmfc_class(upper, RULES) == expected_at_upper


def test_density_at_or_above_last_band_is_top_class():
    assert nmfc_class(50.0, RULES) == "50"
    assert nmfc_class(1000.0, RULES) == "50"
    assert nmfc_class(0.0001, RULES) == "400"


# --- linear feet -------------------------------------------------------------


def test_row_rule_gma_tie_picks_shorter_row_depth():
    # 48 x 40 GMA: 2 across either way, tie -> the shorter row depth (40) wins
    assert _row_rule(48, 40, 98) == (2, 40)


def test_row_rule_square_pallet():
    assert _row_rule(40, 40, 98) == (2, 40)


def test_linear_ft_12_gma_pallets():
    hus = [_hu(count=12, length_mm=1219.2, width_mm=1016.0)]
    shipment = shipment_estimate(hus, RULES)
    assert shipment.linear_ft == pytest.approx(20.0)


def test_linear_ft_13_gma_pallets():
    hus = [_hu(count=13, length_mm=1219.2, width_mm=1016.0)]
    shipment = shipment_estimate(hus, RULES)
    assert shipment.linear_ft == pytest.approx(23.3)


def test_linear_ft_half_up_at_exact_x_x5():
    """Two single-pallet lines whose row depths sum to exactly 147 in
    (12.25 ft before rounding): 42 + 105 = 147, 147 / 12 = 12.25 ->
    half-up to 12.3, not banker's-rounding's 12.2."""
    line_a = _hu(ref="A", length_mm=42 * 25.4, width_mm=42 * 25.4, count=1)  # row_depth 42, per_row 2
    line_b = _hu(ref="B", length_mm=105 * 25.4, width_mm=40 * 25.4, count=1)  # row_depth 105, per_row 2
    assert _row_rule(42, 42, 98) == (2, 42)
    assert _row_rule(105, 40, 98) == (2, 105)
    shipment = shipment_estimate([line_a, line_b], RULES)
    assert shipment.linear_ft == 12.3


def test_volume_ltl_advisory_just_above_12ft():
    # 7 GMA pallets: ceil(7/2)*40/12 = 160/12 = 13.333... -> advisory True
    below = shipment_estimate([_hu(count=6)], RULES)
    above = shipment_estimate([_hu(count=7)], RULES)
    assert below.linear_ft <= 12.0 and not below.volume_ltl_advisory
    assert above.linear_ft > 12.0 and above.volume_ltl_advisory


# --- trucks needed ------------------------------------------------------------


def test_trucks_single_line_exact_at_600kg_floor_limited():
    hus = [_hu(count=40, length_mm=1219.2, width_mm=1016.0, height_mm=1500.0, weight_kg=600.0)]
    shipment = shipment_estimate(hus, RULES)
    assert shipment.trucks_basis == "exact"
    assert shipment.trucks_53ft == 2  # 40 / 30 per van -> ceil 2


def test_trucks_single_line_exact_at_900kg_payload_limited():
    hus = [_hu(count=40, length_mm=1219.2, width_mm=1016.0, height_mm=1500.0, weight_kg=900.0)]
    shipment = shipment_estimate(hus, RULES)
    assert shipment.trucks_basis == "exact"
    assert shipment.trucks_53ft == 2  # 40 / 20 per van -> ceil 2


def test_trucks_multi_line_is_approximate():
    hus = [
        _hu(ref="A", count=10, length_mm=1219.2, width_mm=1016.0, weight_kg=600.0),
        _hu(ref="B", count=5, length_mm=1000.0, width_mm=800.0, weight_kg=400.0),
    ]
    shipment = shipment_estimate(hus, RULES)
    assert shipment.trucks_basis == "approximate"
    assert shipment.trucks_53ft >= 1


def test_trucks_over_8_distinct_footprints_is_rough():
    hus = [
        _hu(ref=f"H{i}", count=1, length_mm=1000.0 + i * 10, width_mm=800.0 + i * 5, weight_kg=300.0)
        for i in range(RULES.freight.trucks_load_vehicle_max_footprints + 1)
    ]
    assert len({(hu.length_mm, hu.width_mm) for hu in hus}) > RULES.freight.trucks_load_vehicle_max_footprints
    shipment = shipment_estimate(hus, RULES)
    assert shipment.trucks_basis == "rough"


def test_trucks_footprint_outside_unit_load_range_is_rough():
    # 6000 mm exceeds UnitLoad's 5,000 mm side max; a single line would
    # otherwise qualify for the exact/load_vehicle path.
    hus = [_hu(count=3, length_mm=6000.0, width_mm=1016.0, weight_kg=600.0)]
    shipment = shipment_estimate(hus, RULES)
    assert shipment.trucks_basis == "rough"
    assert shipment.trucks_53ft >= 1


def test_trucks_load_vehicle_max_footprints_is_8_and_under_vehicle_cap():
    assert RULES.freight.trucks_load_vehicle_max_footprints == 8
    assert RULES.freight.trucks_load_vehicle_max_footprints <= MAX_FOOTPRINTS


# --- FTL suggestion ------------------------------------------------------------


def test_ftl_suggested_at_6_pallets_not_at_5():
    assert shipment_estimate([_hu(count=6, weight_kg=10.0)], RULES).ftl_suggested is True
    assert shipment_estimate([_hu(count=5, weight_kg=10.0)], RULES).ftl_suggested is False


def test_ftl_suggested_at_10000lb_not_at_9999lb():
    # weight_kg chosen so gross lb lands exactly at/just under 10,000
    kg_at_10000lb = 10000.0 * 0.45359237
    kg_just_under = 9999.0 * 0.45359237
    assert shipment_estimate([_hu(count=1, weight_kg=kg_at_10000lb)], RULES).ftl_suggested is True
    assert shipment_estimate([_hu(count=1, weight_kg=kg_just_under)], RULES).ftl_suggested is False


# --- estimate() (top-level) ---------------------------------------------------


def test_estimate_with_handling_units_only():
    req = EstimateRequest(
        schema_version=1,
        packages=[],
        handling_units=[
            {
                "ref": "B1",
                "length_mm": 1219.2,
                "width_mm": 1016.0,
                "height_mm": 550.0,
                "weight_kg": 99.0,
                "count": 1,
            }
        ],
    )
    result = estimate(req, today=date(2026, 10, 29))
    assert result.schema_version == 1
    assert result.rules_effective_from == "2026-07-12"
    assert result.packages == []
    assert len(result.handling_units) == 1
    assert result.handling_units[0].nmfc_class == "100"
    assert result.shipment is not None
    assert result.shipment.pallets == 1


def test_estimate_rules_effective_from_tracks_today():
    req = EstimateRequest(
        schema_version=1,
        packages=[],
        handling_units=[
            {
                "ref": "B1",
                "length_mm": 1000,
                "width_mm": 1000,
                "height_mm": 1000,
                "weight_kg": 50.0,
                "count": 1,
            }
        ],
    )
    result = estimate(req, today=date(2020, 1, 1))
    assert result.rules_effective_from == RULES_2026.effective_from.isoformat()


def test_inch_up_sanity_used_by_this_module():
    # sanity check the conversions this module relies on, not a re-test of units.py
    assert inch_up(1219.2) == 48
    assert inch_up(1016.0) == 40


# --- R11: half-up (not banker's) rounding of displayed floats ---------------


def test_r11_weight_lb_half_up_at_exact_x_xxx5():
    # weight_kg chosen so the exact lb value is 4.0905 (verified
    # round-trip exact through float division): half-up to 3 dp is
    # 4.091, not round()'s banker's-rounding 4.09.
    hu = _hu(length_mm=1219.2, width_mm=1016.0, height_mm=1500.0, weight_kg=1.8554195894849999, count=1)
    est = handling_unit_estimate(hu, RULES)
    assert est.weight_lb == 4.091


def test_r11_cube_ft3_half_up_at_exact_x_xxxx5():
    # dims 3x3x6 in -> cube_in3 54 -> cube_ft3 54/1728 == 0.03125 exactly
    # (float division): half-up to 4 dp is 0.0313, not round()'s
    # banker's-rounding 0.0312.
    hu = _hu(length_mm=3 * 25.4, width_mm=3 * 25.4, height_mm=6 * 25.4, weight_kg=10.0, count=1)
    est = handling_unit_estimate(hu, RULES)
    assert est.dims_in == (3, 3, 6)
    assert est.cube_ft3 == 0.0313


def test_r11_density_lb_ft3_half_up_at_exact_x_xxxx5():
    # dims 12x12x12 in -> cube_ft3 exactly 1.0 (cube_in3 == IN3_PER_FT3),
    # so density_lb_ft3 == weight_lb_exact exactly: weight_kg chosen so
    # that exact value is 24.44445 -- half-up to 4 dp is 24.4445, not
    # round()'s banker's-rounding 24.4444.
    hu = _hu(
        length_mm=12 * 25.4, width_mm=12 * 25.4, height_mm=12 * 25.4, weight_kg=11.0878160088465, count=1
    )
    est = handling_unit_estimate(hu, RULES)
    assert est.cube_ft3 == 1.0
    assert est.density_lb_ft3 == 24.4445


def test_r11_no_1728_literal_cube_ft3_matches_in3_per_ft3():
    from palletopt_solver.shipping.units import IN3_PER_FT3

    hu = _hu(length_mm=12 * 25.4, width_mm=12 * 25.4, height_mm=12 * 25.4, weight_kg=1.0, count=1)
    est = handling_unit_estimate(hu, RULES)
    assert est.dims_in[0] * est.dims_in[1] * est.dims_in[2] == IN3_PER_FT3
    assert est.cube_ft3 == 1.0


# --- R12: a handling unit heavier than the van payload -----------------------


def test_r12_single_overweight_line_is_one_truck_per_unit_rough():
    # us-53-van max_payload_kg is ~18,143.7 kg; 20,000 kg per unit
    # exceeds it, so `_closed_form_units_per_vehicle` returns 0 (payload
    # cap floors to 0). R12/S-I2: pin this branch explicitly as "1 truck
    # per unit" (not a generic, untested max(...,1) clamp) -- 3 units ->
    # 3 trucks, basis "rough".
    hus = [_hu(count=3, length_mm=1200.0, width_mm=1000.0, height_mm=1500.0, weight_kg=20000.0)]
    shipment = shipment_estimate(hus, RULES)
    assert shipment.trucks_basis == "rough"
    assert shipment.trucks_53ft == 3


def test_r12_mixed_lines_overweight_plus_normal_is_rough():
    # One overweight line (2 units, 1 truck each) + one normal line (10
    # units at 600 kg, 30 fit per van -> 1 truck): the overweight line
    # forces the WHOLE shipment onto the closed-form "rough" fallback
    # (load_vehicle returns units_per_vehicle<=0 for the heavy line, so
    # _trucks_via_load_vehicle gives up for every line, not just that
    # one), and each line's own truck count is pinned by R12.
    hus = [
        _hu(ref="heavy", count=2, length_mm=1200.0, width_mm=1000.0, height_mm=1500.0, weight_kg=20000.0),
        _hu(ref="normal", count=10, length_mm=1219.2, width_mm=1016.0, height_mm=1500.0, weight_kg=600.0),
    ]
    shipment = shipment_estimate(hus, RULES)
    assert shipment.trucks_basis == "rough"
    assert shipment.trucks_53ft == 3  # 2 (heavy, 1/truck) + 1 (normal, fits in one van)
