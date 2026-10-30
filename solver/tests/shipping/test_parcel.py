"""Task 1: parcel estimate — DIM/billable weight and surcharge flags (spec §2.2).

E1-E6 worked examples, their flag codes/subs, and every named threshold
boundary (±1 unit) from the task brief. Thresholds in these tests are
literal numbers taken from the spec table and `RULES_2026`, by design:
these tests are the independent check that the *implementation* (which
reads only from the `RuleSet`) computes the right thing.
"""

import math

import pytest
from palletopt_solver.shipping.models import PackageIn
from palletopt_solver.shipping.parcel import parcel_estimate
from palletopt_solver.shipping.rules import RULES_2026
from palletopt_solver.shipping.units import KG_PER_LB

RULES = RULES_2026


def _pkg(ref: str, length_mm: float, width_mm: float, height_mm: float, weight_kg: float) -> PackageIn:
    return PackageIn(
        ref=ref, length_mm=length_mm, width_mm=width_mm, height_mm=height_mm, weight_kg=weight_kg
    )


def _pkg_in(ref: str, l_in: float, w_in: float, h_in: float, weight_lb: float) -> PackageIn:
    """Build a package from inch dims and a pound weight (exact round-trip)."""
    mm_per_in = 25.4
    return _pkg(ref, l_in * mm_per_in, w_in * mm_per_in, h_in * mm_per_in, weight_lb * KG_PER_LB)


def _codes(flags) -> set[tuple[str, str | None]]:
    return {(f.code, f.sub) for f in flags}


# ---------------------------------------------------------------------------
# E1-E6 worked examples (spec §2.2 table)
# ---------------------------------------------------------------------------


def test_e1_no_flags():
    est = parcel_estimate(_pkg("c1", 400, 300, 250, 12), RULES)
    assert est.ref == "c1"
    fx, ups, usps = est.by_carrier.fedex, est.by_carrier.ups, est.by_carrier.usps
    assert fx.dims_in == ups.dims_in == usps.dims_in == (16, 12, 10)
    assert fx.cube_in3 == ups.cube_in3 == usps.cube_in3 == 1920
    assert fx.actual_lb == ups.actual_lb == usps.actual_lb == pytest.approx(26.455)
    assert fx.actual_lb_up == ups.actual_lb_up == usps.actual_lb_up == 27
    assert fx.dim_lb == ups.dim_lb == usps.dim_lb == 14
    assert fx.billable_lb == 27
    assert ups.billable_lb == 27
    assert usps.billable_lb == 27
    assert fx.flags == []
    assert ups.flags == []
    assert usps.flags == []
    assert ups.notes == ["UPS DIM assumes daily/account rates (\u00f7139)"]
    assert fx.notes == []
    assert usps.notes == []


def test_e2_usps_nonstd_only():
    est = parcel_estimate(_pkg("c2", 600, 500, 400, 5), RULES)
    fx, ups, usps = est.by_carrier.fedex, est.by_carrier.ups, est.by_carrier.usps
    assert fx.dims_in == (24, 20, 16)
    assert fx.cube_in3 == 7680
    assert fx.actual_lb == pytest.approx(11.023)
    assert fx.actual_lb_up == 12
    assert fx.dim_lb == ups.dim_lb == usps.dim_lb == 56
    assert fx.billable_lb == 56
    assert ups.billable_lb == 56
    assert usps.billable_lb == 56
    assert fx.flags == []
    assert ups.flags == []
    assert _codes(usps.flags) == {("USPS nonstd", "length_22_30"), ("USPS nonstd", "volume_over_2ft3")}


def test_e3_fedex_ups_ah_usps_nonstd_long():
    est = parcel_estimate(_pkg("c3", 1250, 400, 300, 20), RULES)
    fx, ups, usps = est.by_carrier.fedex, est.by_carrier.ups, est.by_carrier.usps
    assert fx.dims_in == (50, 16, 12)
    assert fx.cube_in3 == 9600
    assert fx.actual_lb == pytest.approx(44.092)
    assert fx.actual_lb_up == 45
    assert fx.dim_lb == ups.dim_lb == usps.dim_lb == 70
    assert fx.billable_lb == 70
    assert ups.billable_lb == 70
    assert usps.billable_lb == 70
    assert _codes(fx.flags) == {("AH", None)}
    assert _codes(ups.flags) == {("AH", None)}
    assert _codes(usps.flags) == {("USPS nonstd", "length_over_30"), ("USPS nonstd", "volume_over_2ft3")}


def test_e4_small_no_usps_dim():
    est = parcel_estimate(_pkg("c4", 300, 200, 150, 2), RULES)
    fx, ups, usps = est.by_carrier.fedex, est.by_carrier.ups, est.by_carrier.usps
    assert fx.dims_in == (12, 8, 6)
    assert fx.cube_in3 == 576
    assert fx.actual_lb == pytest.approx(4.409)
    assert fx.actual_lb_up == 5
    assert fx.dim_lb == ups.dim_lb == 5
    assert usps.dim_lb is None
    assert fx.billable_lb == 5
    assert ups.billable_lb == 5
    assert usps.billable_lb == 5
    assert fx.flags == ups.flags == usps.flags == []


def test_e5_usps_dim_capped_and_oversize():
    est = parcel_estimate(_pkg("c5", 762, 762, 355.6, 2), RULES)
    fx, ups, usps = est.by_carrier.fedex, est.by_carrier.ups, est.by_carrier.usps
    assert fx.dims_in == ups.dims_in == usps.dims_in == (30, 30, 14)
    assert fx.cube_in3 == 12600
    assert fx.actual_lb == pytest.approx(4.409)
    assert fx.actual_lb_up == 5
    assert fx.dim_lb == ups.dim_lb == usps.dim_lb == 91
    assert fx.billable_lb == 91
    assert ups.billable_lb == 91
    assert usps.billable_lb == 70
    assert _codes(fx.flags) == {("AH", None)}
    assert _codes(ups.flags) == {("AH", None)}
    assert _codes(usps.flags) == {
        ("USPS nonstd", "length_22_30"),
        ("USPS nonstd", "volume_over_2ft3"),
        ("usps_dim_capped", None),
        ("USPS oversize", None),
    }


def test_e6_ups_large_suppresses_ah():
    est = parcel_estimate(_pkg("c6", 2540, 254, 203.2, 2), RULES)
    fx, ups, usps = est.by_carrier.fedex, est.by_carrier.ups, est.by_carrier.usps
    assert fx.dims_in == ups.dims_in == usps.dims_in == (100, 10, 8)
    assert fx.cube_in3 == 8000
    assert fx.actual_lb == pytest.approx(4.409)
    assert fx.actual_lb_up == 5
    assert fx.dim_lb == ups.dim_lb == usps.dim_lb == 58
    assert fx.billable_lb == 58
    assert ups.billable_lb == 90  # Large -> max(58, 90)
    assert usps.billable_lb == 58
    assert _codes(fx.flags) == {("AH", None)}
    assert _codes(ups.flags) == {("Large", None)}  # AH suppressed
    assert _codes(usps.flags) == {
        ("USPS nonstd", "length_over_30"),
        ("USPS nonstd", "volume_over_2ft3"),
        ("USPS over max", None),
    }


# ---------------------------------------------------------------------------
# inch_up / cube exactness
# ---------------------------------------------------------------------------


def test_inch_up_1219_2_stays_48():
    # 1219.2 mm = exactly 48 in; must not round up to 49 (units epsilon).
    est = parcel_estimate(_pkg("u1", 1219.2, 25.4, 25.4, 0.45359237), RULES)
    assert est.by_carrier.fedex.dims_in[0] == 48


def test_usps_cube_exactly_1728_no_dim():
    # 12 x 12 x 12 in = 1,728 in^3 exactly -> no USPS DIM.
    pkg = _pkg_in("v1", 12, 12, 12, 1)
    est = parcel_estimate(pkg, RULES)
    assert est.by_carrier.usps.cube_in3 == 1728
    assert est.by_carrier.usps.dim_lb is None


def test_usps_cube_1729_has_dim():
    # 19 x 13 x 7 in = 1,729 in^3 -> DIM applies.
    pkg = PackageIn(ref="v2", length_mm=330.2, width_mm=482.6, height_mm=177.8, weight_kg=0.45359237)
    est = parcel_estimate(pkg, RULES)
    assert est.by_carrier.usps.cube_in3 == 1729
    assert est.by_carrier.usps.dim_lb is not None


# ---------------------------------------------------------------------------
# Threshold boundaries (±1 unit), from the task brief
# ---------------------------------------------------------------------------


def test_fedex_ah_length_girth_105_106():
    no_ah = parcel_estimate(_pkg_in("b1", 45, 22, 8, 10), RULES)
    assert math.isclose(45 + 2 * 30, 105)
    assert ("AH", None) not in _codes(no_ah.by_carrier.fedex.flags)
    ah = parcel_estimate(_pkg_in("b2", 46, 22, 8, 10), RULES)
    assert ("AH", None) in _codes(ah.by_carrier.fedex.flags)


def test_ups_large_and_usps_length_girth_130_131():
    # Sorted dims (96,16,1) -> L+girth 130; (95,16,2) -> 131. Built to
    # isolate the L+girth condition only (longest<=96, cube<=17280, weight
    # low) -- note dims_in is sorted longest-first, so the inputs must
    # already respect that order or the "longest" moves.
    no_large = parcel_estimate(_pkg_in("b3", 96, 16, 1, 10), RULES)
    ups3, usps3 = no_large.by_carrier.ups, no_large.by_carrier.usps
    lg3 = 96 + 2 * (16 + 1)
    assert lg3 == 130
    assert no_large.by_carrier.ups.dims_in == (96, 16, 1)
    assert ("Large", None) not in _codes(ups3.flags)
    assert ("USPS oversize", None) in _codes(usps3.flags)
    assert ("USPS over max", None) not in _codes(usps3.flags)

    over = parcel_estimate(_pkg_in("b4", 95, 16, 2, 10), RULES)
    ups4, usps4 = over.by_carrier.ups, over.by_carrier.usps
    lg4 = 95 + 2 * (16 + 2)
    assert lg4 == 131
    assert over.by_carrier.ups.dims_in == (95, 16, 2)
    assert ("Large", None) in _codes(ups4.flags)
    assert ("USPS oversize", None) not in _codes(usps4.flags)
    assert ("USPS over max", None) in _codes(usps4.flags)


def test_fedex_ups_over_max_length_girth_165_166():
    no_over = parcel_estimate(_pkg_in("b5", 51, 30, 27, 10), RULES)
    lg5 = 51 + 2 * (30 + 27)
    assert lg5 == 165
    assert ("Over max", None) not in _codes(no_over.by_carrier.fedex.flags)
    assert ("Over max", None) not in _codes(no_over.by_carrier.ups.flags)

    over = parcel_estimate(_pkg_in("b6", 52, 30, 27, 10), RULES)
    lg6 = 52 + 2 * (30 + 27)
    assert lg6 == 166
    assert ("Over max", None) in _codes(over.by_carrier.fedex.flags)
    assert ("Over max", None) in _codes(over.by_carrier.ups.flags)


def test_ah_longest_48_49():
    no_ah = parcel_estimate(_pkg_in("b7", 48, 5, 5, 10), RULES)
    assert ("AH", None) not in _codes(no_ah.by_carrier.fedex.flags)
    assert ("AH", None) not in _codes(no_ah.by_carrier.ups.flags)

    ah = parcel_estimate(_pkg_in("b8", 49, 5, 5, 10), RULES)
    assert ("AH", None) in _codes(ah.by_carrier.fedex.flags)
    assert ("AH", None) in _codes(ah.by_carrier.ups.flags)


def test_ups_large_longest_96_97():
    no_large = parcel_estimate(_pkg_in("b9", 96, 5, 3, 10), RULES)
    assert ("Large", None) not in _codes(no_large.by_carrier.ups.flags)

    large = parcel_estimate(_pkg_in("b10", 97, 5, 3, 10), RULES)
    assert ("Large", None) in _codes(large.by_carrier.ups.flags)


def test_over_max_longest_108_109():
    no_over = parcel_estimate(_pkg_in("b11", 108, 5, 3, 10), RULES)
    assert ("Over max", None) not in _codes(no_over.by_carrier.fedex.flags)
    assert ("Over max", None) not in _codes(no_over.by_carrier.ups.flags)

    over = parcel_estimate(_pkg_in("b12", 109, 5, 3, 10), RULES)
    assert ("Over max", None) in _codes(over.by_carrier.fedex.flags)
    assert ("Over max", None) in _codes(over.by_carrier.ups.flags)


def test_ah_second_side_30_31():
    no_ah = parcel_estimate(_pkg_in("b13", 32, 30, 1, 10), RULES)
    assert ("AH", None) not in _codes(no_ah.by_carrier.fedex.flags)
    assert ("AH", None) not in _codes(no_ah.by_carrier.ups.flags)

    ah = parcel_estimate(_pkg_in("b14", 32, 31, 1, 10), RULES)
    assert ("AH", None) in _codes(ah.by_carrier.fedex.flags)
    assert ("AH", None) in _codes(ah.by_carrier.ups.flags)


def test_ah_weight_50_50_01():
    no_ah = parcel_estimate(_pkg_in("b15", 10, 5, 3, 50), RULES)
    assert ("AH", None) not in _codes(no_ah.by_carrier.fedex.flags)
    assert ("AH", None) not in _codes(no_ah.by_carrier.ups.flags)

    ah = parcel_estimate(_pkg_in("b16", 10, 5, 3, 50.01), RULES)
    assert ("AH", None) in _codes(ah.by_carrier.fedex.flags)
    assert ("AH", None) in _codes(ah.by_carrier.ups.flags)


def test_usps_over_max_weight_70_70_01():
    no_over = parcel_estimate(_pkg_in("b17", 10, 5, 3, 70), RULES)
    assert ("USPS over max", None) not in _codes(no_over.by_carrier.usps.flags)

    over = parcel_estimate(_pkg_in("b18", 10, 5, 3, 70.01), RULES)
    assert ("USPS over max", None) in _codes(over.by_carrier.usps.flags)


def test_over_max_weight_150_150_01():
    no_over = parcel_estimate(_pkg_in("b19", 10, 5, 3, 150), RULES)
    assert ("Over max", None) not in _codes(no_over.by_carrier.fedex.flags)
    assert ("Over max", None) not in _codes(no_over.by_carrier.ups.flags)

    over = parcel_estimate(_pkg_in("b20", 10, 5, 3, 150.01), RULES)
    assert ("Over max", None) in _codes(over.by_carrier.fedex.flags)
    assert ("Over max", None) in _codes(over.by_carrier.ups.flags)


def test_ups_ah_cube_10368_10369():
    # Exact cube 10369 is prime and unreachable within the 20,000 mm
    # dimension cap (would need a side > 787 in); 10,374 is the nearest
    # achievable cube with all three sides small enough to isolate the
    # cube condition alone (longest<=48, second<=30, L+girth<=105).
    dims32 = (32, 18, 18)
    assert dims32[0] * dims32[1] * dims32[2] == 10368
    no_ah = parcel_estimate(_pkg_in("b21", *dims32, 10), RULES)
    assert ("AH", None) not in _codes(no_ah.by_carrier.ups.flags)

    dims39 = (39, 19, 14)
    assert dims39[0] * dims39[1] * dims39[2] == 10374
    ah = parcel_estimate(_pkg_in("b22", *dims39, 10), RULES)
    assert ("AH", None) in _codes(ah.by_carrier.ups.flags)


def test_r10_exact_lb_billing_589kg_repro():
    # R10 / S-C1 repro: 5x5x5 mm, 589.2166115090745 kg. Exact lb is
    # 1299.0002709... (> 1299), so actual_lb_up must ceil to 1300 even
    # though the 3-dp display value (1299.000) rounds back below the
    # whole-pound boundary. All three carriers read the same
    # actual_lb_up, so billable_lb must be 1300 everywhere, never 1299
    # (the under-quote the review caught).
    pkg = PackageIn(ref="r10", length_mm=5.0, width_mm=5.0, height_mm=5.0, weight_kg=589.2166115090745)
    est = parcel_estimate(pkg, RULES)
    exact_lb = 589.2166115090745 / KG_PER_LB
    assert exact_lb > 1299.0  # confirms this is the narrow under-ceiling band
    fx, ups, usps = est.by_carrier.fedex, est.by_carrier.ups, est.by_carrier.usps
    assert fx.actual_lb_up == 1300
    assert ups.actual_lb_up == 1300
    assert usps.actual_lb_up == 1300
    assert fx.billable_lb == 1300
    assert ups.billable_lb == 1300
    assert usps.billable_lb == 1300
    # the displayed actual_lb stays the 3-dp half-up value (not the ceiling)
    assert fx.actual_lb == pytest.approx(1299.0)


def test_r10_exact_lb_threshold_just_above_50_by_tiny_fraction():
    # A weight whose exact lb is 50.0002 lb (just above the FedEx/UPS AH
    # 50 lb threshold by < 0.0005 lb) must trip AH -- even though
    # round(50.0002, 3) == 50.0, which would read as "not over 50" if any
    # comparison used the rounded display value instead of the exact one.
    est = parcel_estimate(_pkg_in("r10b", 10, 5, 3, 50.0002), RULES)
    assert est.by_carrier.fedex.actual_lb == pytest.approx(50.0, abs=1e-3)
    assert ("AH", None) in _codes(est.by_carrier.fedex.flags)
    assert ("AH", None) in _codes(est.by_carrier.ups.flags)


def test_r11_actual_lb_half_up_at_exact_x_xxx5():
    # weight_kg chosen so the exact lb value is 2.0005 (verified
    # round-trip exact through float division): half-up to 3 dp is
    # 2.001, not round()'s banker's-rounding 2.0.
    pkg = PackageIn(ref="r11", length_mm=254.0, width_mm=127.0, height_mm=76.2, weight_kg=0.9074115361850001)
    est = parcel_estimate(pkg, RULES)
    assert est.by_carrier.fedex.actual_lb == 2.001


def test_ups_large_cube_17280_17281():
    # Exact cube 17281 is 11 x 1571 (1571 in is unreachable, > 20,000 mm
    # cap); 17,290 is the nearest achievable cube with sides small enough
    # to isolate the cube condition alone (longest<=96, L+girth<=130).
    dims30 = (30, 24, 24)
    assert dims30[0] * dims30[1] * dims30[2] == 17280
    no_large = parcel_estimate(_pkg_in("b23", *dims30, 10), RULES)
    assert ("Large", None) not in _codes(no_large.by_carrier.ups.flags)

    dims35 = (35, 26, 19)
    assert dims35[0] * dims35[1] * dims35[2] == 17290
    large = parcel_estimate(_pkg_in("b24", *dims35, 10), RULES)
    assert ("Large", None) in _codes(large.by_carrier.ups.flags)
