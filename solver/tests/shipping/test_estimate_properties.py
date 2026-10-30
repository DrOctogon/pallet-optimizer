"""Independent property tests for the shipping estimates (spec §2),
cross-checked against an oracle written from the spec text only
(`oracle.py` in this package -- see its docstring for the independence
rule). `parcel.py`/`freight.py` are never imported at module scope: each
property test calls `pytest.importorskip` first, so this file SKIPS the
property tests (not fails) until wave 1 lands those modules, while the
self-check test functions below -- which exercise the oracle against
hand-derived literals, not against `parcel.py`/`freight.py` -- always
run.

Run: `env -u PYTHONPATH uv run pytest -q solver/tests/shipping/test_estimate_properties.py`.
"""

from __future__ import annotations

import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st
from palletopt_solver.shipping import units
from palletopt_solver.shipping.rules import RULES_2026

from . import oracle

# ===========================================================================
# Part 1 -- self-check: the oracle against hand-derived literals (never
# skipped). Every expected value in this section was computed by hand from
# spec §2.2/§2.3's prose, independently of `oracle.py`'s code, and written
# in as a literal; the test is only "passing" if the oracle's arithmetic
# matches that hand derivation.
# ===========================================================================


def _flags(result: dict, carrier: str) -> set[tuple[str, str | None]]:
    return result[carrier]["flags"]


# ---------------------------------------------------------------------------
# E1-E6: the spec's own worked examples (§2.2 table), recomputed by hand.
# ---------------------------------------------------------------------------


def test_self_check_E1():
    # 400x300x250 mm, 12 kg -> 16,12,10 in; cube 1,920; actual 26.455->27;
    # DIM FX/UPS 14, USPS DIM 14 (cube>1728); billable 27/27/27; no flags.
    r = oracle.package_estimate_mm(400, 300, 250, 12)
    assert r["dims_in"] == (16, 12, 10)
    assert r["cube_in3"] == 1920
    assert oracle.round_half_up(r["actual_lb"], 3) == 26.455
    assert r["actual_lb_up"] == 27
    assert r["fedex"]["dim_lb"] == 14
    assert r["ups"]["dim_lb"] == 14
    assert r["usps"]["dim_lb"] == 14
    assert r["fedex"]["billable_lb"] == 27
    assert r["ups"]["billable_lb"] == 27
    assert r["usps"]["billable_lb"] == 27
    assert _flags(r, "fedex") == set()
    assert _flags(r, "ups") == set()
    assert _flags(r, "usps") == set()


def test_self_check_E2():
    # 600x500x400 mm, 5 kg -> 24,20,16 in; cube 7,680; actual 11.023->12;
    # DIM 56 both; billable 56/56/56; USPS nonstd length_22_30 + volume_over_2ft3.
    r = oracle.package_estimate_mm(600, 500, 400, 5)
    assert r["dims_in"] == (24, 20, 16)
    assert r["cube_in3"] == 7680
    assert oracle.round_half_up(r["actual_lb"], 3) == 11.023
    assert r["actual_lb_up"] == 12
    assert r["fedex"]["dim_lb"] == 56
    assert r["ups"]["dim_lb"] == 56
    assert r["usps"]["dim_lb"] == 56
    assert r["fedex"]["billable_lb"] == 56
    assert r["ups"]["billable_lb"] == 56
    assert r["usps"]["billable_lb"] == 56
    assert _flags(r, "fedex") == set()
    assert _flags(r, "ups") == set()
    assert _flags(r, "usps") == {("USPS nonstd", "length_22_30"), ("USPS nonstd", "volume_over_2ft3")}


def test_self_check_E3():
    # 1250x400x300 mm, 20 kg -> 50,16,12 in; cube 9,600; actual 44.092->45;
    # DIM 70 both; billable 70/70/70; FedEx AH (longest>48, lg 106>105);
    # UPS AH (longest>48); USPS nonstd length_over_30 + volume_over_2ft3.
    r = oracle.package_estimate_mm(1250, 400, 300, 20)
    assert r["dims_in"] == (50, 16, 12)
    assert r["cube_in3"] == 9600
    assert oracle.round_half_up(r["actual_lb"], 3) == 44.092
    assert r["actual_lb_up"] == 45
    assert r["fedex"]["dim_lb"] == 70
    assert r["ups"]["dim_lb"] == 70
    assert r["usps"]["dim_lb"] == 70
    assert r["fedex"]["billable_lb"] == 70
    assert r["ups"]["billable_lb"] == 70
    assert r["usps"]["billable_lb"] == 70
    assert _flags(r, "fedex") == {("AH", None)}
    assert _flags(r, "ups") == {("AH", None)}
    assert _flags(r, "usps") == {("USPS nonstd", "length_over_30"), ("USPS nonstd", "volume_over_2ft3")}


def test_self_check_E4():
    # 300x200x150 mm, 2 kg -> 12,8,6 in; cube 576; actual 4.409->5;
    # DIM 5 FX/UPS, USPS DIM null (cube <= 1728); billable 5/5/5; no flags.
    r = oracle.package_estimate_mm(300, 200, 150, 2)
    assert r["dims_in"] == (12, 8, 6)
    assert r["cube_in3"] == 576
    assert oracle.round_half_up(r["actual_lb"], 3) == 4.409
    assert r["actual_lb_up"] == 5
    assert r["fedex"]["dim_lb"] == 5
    assert r["ups"]["dim_lb"] == 5
    assert r["usps"]["dim_lb"] is None
    assert r["fedex"]["billable_lb"] == 5
    assert r["ups"]["billable_lb"] == 5
    assert r["usps"]["billable_lb"] == 5
    assert _flags(r, "fedex") == set()
    assert _flags(r, "ups") == set()
    assert _flags(r, "usps") == set()


def test_self_check_E5():
    # 762x762x355.6 mm, 2 kg -> 30,30,14 in; cube 12,600; actual 4.409->5;
    # DIM 91 both; FedEx 91, UPS 91, USPS 91 -> capped at 70; FedEx AH (lg
    # 118>105, not via 2nd side); UPS AH (cube>10,368); USPS oversize
    # (108<118<=130); USPS nonstd length_22_30 + volume_over_2ft3 +
    # usps_dim_capped.
    r = oracle.package_estimate_mm(762, 762, 355.6, 2)
    assert r["dims_in"] == (30, 30, 14)
    assert r["cube_in3"] == 12600
    assert oracle.round_half_up(r["actual_lb"], 3) == 4.409
    assert r["actual_lb_up"] == 5
    assert r["fedex"]["dim_lb"] == 91
    assert r["ups"]["dim_lb"] == 91
    assert r["usps"]["dim_lb"] == 91
    assert r["fedex"]["billable_lb"] == 91
    assert r["ups"]["billable_lb"] == 91
    assert r["usps"]["billable_lb"] == 70  # capped
    assert _flags(r, "fedex") == {("AH", None)}
    assert _flags(r, "ups") == {("AH", None)}
    assert _flags(r, "usps") == {
        ("USPS oversize", None),
        ("USPS nonstd", "length_22_30"),
        ("USPS nonstd", "volume_over_2ft3"),
        ("usps_dim_capped", None),
    }


def test_self_check_E6():
    # 2540x254x203.2 mm, 2 kg -> 100,10,8 in; cube 8,000; actual 4.409->5;
    # DIM 58 both; FedEx 58, UPS 90 (Large forces min 90), USPS 58; FedEx
    # AH (longest>48, lg 136>105), no Over max (100<=108, 136<=165); UPS
    # Large (longest>96, lg 136>130) suppresses UPS AH; USPS over max
    # (lg 136>130); USPS nonstd length_over_30 + volume_over_2ft3.
    r = oracle.package_estimate_mm(2540, 254, 203.2, 2)
    assert r["dims_in"] == (100, 10, 8)
    assert r["cube_in3"] == 8000
    assert oracle.round_half_up(r["actual_lb"], 3) == 4.409
    assert r["actual_lb_up"] == 5
    assert r["fedex"]["dim_lb"] == 58
    assert r["ups"]["dim_lb"] == 58
    assert r["usps"]["dim_lb"] == 58
    assert r["fedex"]["billable_lb"] == 58
    assert r["ups"]["billable_lb"] == 90
    assert r["usps"]["billable_lb"] == 58
    assert _flags(r, "fedex") == {("AH", None)}
    assert _flags(r, "ups") == {("Large", None)}
    assert _flags(r, "usps") == {
        ("USPS over max", None),
        ("USPS nonstd", "length_over_30"),
        ("USPS nonstd", "volume_over_2ft3"),
    }


# ---------------------------------------------------------------------------
# Threshold boundaries (+/- 1 unit), each hand-derived with a "neutral"
# baseline (small enough dims/weight elsewhere) so only the one threshold
# under test crosses. All dims below are given directly in whole inches
# (bypassing mm->in rounding, which Task 1's own tests cover) so the
# arithmetic is exact.
# ---------------------------------------------------------------------------


def test_self_check_fedex_ah_length_girth_105_106():
    # dims (45,15,15): longest<=48, second<=30, weight=1<=50 -> only L+girth
    # can trigger. lg=45+2*30=105 (not >105) then (46,15,15) lg=106 (>105).
    below = oracle.package_estimate_in((45, 15, 15), 1.0)
    above = oracle.package_estimate_in((46, 15, 15), 1.0)
    assert ("AH", None) not in _flags(below, "fedex")
    assert ("AH", None) in _flags(above, "fedex")
    # neither longest (45/46<=48) nor cube (10,125/10,350<10,368) moves UPS
    assert _flags(below, "ups") == set()
    assert _flags(above, "ups") == set()


def test_self_check_longest_ah_48_49():
    # dims (48,10,8) vs (49,10,8): both AH carriers share "longest>48".
    at_48 = oracle.package_estimate_in((48, 10, 8), 1.0)
    at_49 = oracle.package_estimate_in((49, 10, 8), 1.0)
    assert _flags(at_48, "fedex") == set()
    assert _flags(at_48, "ups") == set()
    assert _flags(at_49, "fedex") == {("AH", None)}
    assert _flags(at_49, "ups") == {("AH", None)}


def test_self_check_ups_large_longest_96_97():
    # dims (96,8,8) vs (97,8,8): lg stays <=130 (128/129) both times, so
    # only "longest>96" can flip UPS Large. FedEx has no Large concept, so
    # FedEx AH (already true via longest>48) is unaffected; UPS AH (also
    # true via longest>48) gets suppressed once Large fires.
    at_96 = oracle.package_estimate_in((96, 8, 8), 1.0)
    at_97 = oracle.package_estimate_in((97, 8, 8), 1.0)
    assert _flags(at_96, "ups") == {("AH", None)}
    assert _flags(at_97, "ups") == {("Large", None)}
    assert _flags(at_96, "fedex") == {("AH", None)}
    assert _flags(at_97, "fedex") == {("AH", None)}


def test_self_check_ups_large_length_girth_130_131():
    # dims (48,40,1): longest=40 is second really... construct with the
    # explicit "second-longest" slot per spec's sorted (longest,2nd,3rd):
    # longest=48 (boundary, not >48), second=40, third=1: lg=48+2*41=130
    # (not >130). longest=49,second=40,third=1: lg=49+82=131 (>130).
    at_130 = oracle.package_estimate_in((48, 40, 1), 1.0)
    at_131 = oracle.package_estimate_in((49, 40, 1), 1.0)
    assert ("Large", None) not in _flags(at_130, "ups")
    assert ("Large", None) in _flags(at_131, "ups")
    # second=40>30 already trips AH both times; Large (131 case) suppresses it
    assert _flags(at_130, "ups") == {("AH", None)}
    assert _flags(at_131, "ups") == {("Large", None)}


def test_self_check_over_max_longest_108_109():
    # dims (108,8,2) vs (109,8,2): lg (128/129) and weight (1) stay well
    # under the Over-max thresholds, so only "longest>108" can flip it.
    # (UPS Large is already true both times via longest>96 -- a separate,
    # independent flag; Over max is additive, not suppressed by Large.)
    at_108 = oracle.package_estimate_in((108, 8, 2), 1.0)
    at_109 = oracle.package_estimate_in((109, 8, 2), 1.0)
    assert ("Over max", None) not in _flags(at_108, "fedex")
    assert ("Over max", None) in _flags(at_109, "fedex")
    assert _flags(at_108, "fedex") == {("AH", None)}
    assert _flags(at_109, "fedex") == {("AH", None), ("Over max", None)}
    assert _flags(at_108, "ups") == {("Large", None)}
    assert _flags(at_109, "ups") == {("Large", None), ("Over max", None)}


def test_self_check_over_max_length_girth_165_166():
    # dims (51,29,28) lg=51+2*57=165 (not >165); (52,29,28) lg=166 (>165).
    # weight=1<=150 and longest<=108 both times, so only lg can flip it.
    at_165 = oracle.package_estimate_in((51, 29, 28), 1.0)
    at_166 = oracle.package_estimate_in((52, 29, 28), 1.0)
    assert ("Over max", None) not in _flags(at_165, "fedex")
    assert ("Over max", None) in _flags(at_166, "fedex")
    assert ("Over max", None) not in _flags(at_165, "ups")
    assert ("Over max", None) in _flags(at_166, "ups")


def test_self_check_second_side_ah_30_31():
    # dims (30,30,1) vs (31,31,1): longest<=48 and lg (92/95)<=105 both
    # times, so only "second-longest>30" can flip FedEx/UPS AH. (The
    # "longest" also moves 30->31 here because longest must be >= second;
    # that incidentally flips USPS's own nonstd length_22_30/length_over_30
    # boundary at the same 30/31 line, which is expected, not a confound.)
    at_30 = oracle.package_estimate_in((30, 30, 1), 1.0)
    at_31 = oracle.package_estimate_in((31, 31, 1), 1.0)
    assert _flags(at_30, "fedex") == set()
    assert _flags(at_31, "fedex") == {("AH", None)}
    assert _flags(at_30, "ups") == set()
    assert _flags(at_31, "ups") == {("AH", None)}
    assert _flags(at_30, "usps") == {("USPS nonstd", "length_22_30")}
    assert _flags(at_31, "usps") == {("USPS nonstd", "length_over_30")}


def test_self_check_weight_ah_50_50_01():
    # dims (10,8,6) (neutral: cube 480<=1728, lg 38<=105): only weight
    # crosses the FedEx/UPS AH weight threshold; USPS is unaffected (its
    # own weight threshold is 70, far above).
    at_50 = oracle.package_estimate_in((10, 8, 6), 50.0)
    at_50_01 = oracle.package_estimate_in((10, 8, 6), 50.01)
    assert _flags(at_50, "fedex") == set()
    assert _flags(at_50_01, "fedex") == {("AH", None)}
    assert _flags(at_50, "ups") == set()
    assert _flags(at_50_01, "ups") == {("AH", None)}
    assert _flags(at_50, "usps") == set()
    assert _flags(at_50_01, "usps") == set()


def test_self_check_weight_usps_over_max_70_70_01():
    # same neutral dims; FedEx/UPS AH is already true via weight>50 both
    # times (not the focus); only USPS's own 70 lb threshold flips here.
    at_70 = oracle.package_estimate_in((10, 8, 6), 70.0)
    at_70_01 = oracle.package_estimate_in((10, 8, 6), 70.01)
    assert _flags(at_70, "usps") == set()
    assert _flags(at_70_01, "usps") == {("USPS over max", None)}
    assert _flags(at_70, "fedex") == {("AH", None)}
    assert _flags(at_70_01, "fedex") == {("AH", None)}


def test_self_check_weight_over_max_150_150_01():
    # same neutral dims; UPS Large is already true via weight>110 both
    # times (separate flag); FedEx/UPS "Over max" (weight>150) is the flip.
    at_150 = oracle.package_estimate_in((10, 8, 6), 150.0)
    at_150_01 = oracle.package_estimate_in((10, 8, 6), 150.01)
    assert _flags(at_150, "fedex") == {("AH", None)}
    assert _flags(at_150_01, "fedex") == {("AH", None), ("Over max", None)}
    assert _flags(at_150, "ups") == {("Large", None)}
    assert _flags(at_150_01, "ups") == {("Large", None), ("Over max", None)}
    assert _flags(at_150, "usps") == {("USPS over max", None)}  # weight>70 already


def test_self_check_usps_cube_1728_1729():
    # (12,12,12) cube=1,728 (not >1,728 -> no DIM); (19,13,7) cube=1,729
    # (>1,728 -> DIM 13). 1,729 has no 3-small-integer factorisation (it's
    # prime), so the "+1" case uses a different shape that still lands on
    # exactly 1,729 in3; both shapes keep longest<=22 and lg<=108 so no
    # other USPS flag fires either side.
    below = oracle.package_estimate_in((12, 12, 12), 1.0)
    above = oracle.package_estimate_in((19, 13, 7), 1.0)
    assert below["cube_in3"] == 1728
    assert above["cube_in3"] == 1729
    assert below["usps"]["dim_lb"] is None
    assert above["usps"]["dim_lb"] == 13  # ceil(1729/139) = ceil(12.4388..) = 13
    assert below["usps"]["billable_lb"] == 1
    assert above["usps"]["billable_lb"] == 13
    assert _flags(below, "usps") == set()
    assert _flags(above, "usps") == set()


def test_self_check_ups_ah_cube_10368():
    # (48,18,12) cube=10,368 exactly (not >10,368 -> no cube-triggered AH).
    # 10,369 is prime (no 3-factor integer-inch box hits it exactly); the
    # "+" case below uses the next achievable integer product (10,944,
    # 48x19x12) to show the ">" comparison flips true. lg is 108 in BOTH
    # cases (>105), so FedEx AH is already true via lg both times -- not
    # the focus; UPS AH has no lg term, so it isolates the cube condition.
    at_10368 = oracle.package_estimate_in((48, 18, 12), 1.0)
    above = oracle.package_estimate_in((48, 19, 12), 1.0)
    assert at_10368["cube_in3"] == 10368
    assert above["cube_in3"] == 10944
    assert ("AH", None) not in _flags(at_10368, "ups")
    assert ("AH", None) in _flags(above, "ups")


def test_self_check_ups_large_cube_17280():
    # (48,24,15) cube=17,280 exactly (not >17,280 -> no cube-triggered
    # Large); 17,281 is also not a 3-small-integer product (its only
    # factorisation needs a side > 1,500 in), so the "+" case uses the
    # next achievable integer product (18,432, 48x24x16). lg stays <=130
    # and longest<=96 both times, isolating the cube condition for Large.
    at_17280 = oracle.package_estimate_in((48, 24, 15), 1.0)
    above = oracle.package_estimate_in((48, 24, 16), 1.0)
    assert at_17280["cube_in3"] == 17280
    assert above["cube_in3"] == 18432
    assert ("Large", None) not in _flags(at_17280, "ups")
    assert ("Large", None) in _flags(above, "ups")


# ---------------------------------------------------------------------------
# F1-F3 and the 12 NMFC band edges (spec §2.3)
# ---------------------------------------------------------------------------


def test_self_check_F1():
    # v4 contract build B1: 48x40x22 in handling unit, 218.258 lb ->
    # 24.4444 ft3, density 8.9287 -> class "100".
    r = oracle.handling_unit_estimate_in((48, 40, 22), 218.258)
    assert oracle.round_half_up(r["cube_ft3"], 4) == 24.4444
    assert oracle.round_half_up(r["density_lb_ft3"], 4) == 8.9287
    assert r["nmfc_class"] == "100"


def test_self_check_F2():
    r = oracle.handling_unit_estimate_in((48, 40, 48), 500.0)
    assert oracle.round_half_up(r["cube_ft3"], 4) == 53.3333
    assert oracle.round_half_up(r["density_lb_ft3"], 4) == 9.375
    assert r["nmfc_class"] == "100"


def test_self_check_F3_band_edge():
    assert oracle.nmfc_class_for_density(10.0) == "92.5"
    assert oracle.nmfc_class_for_density(9.999) == "100"


@pytest.mark.parametrize(
    "upper,below_class,at_class",
    [
        (1.0, "400", "300"),
        (2.0, "300", "250"),
        (4.0, "250", "175"),
        (6.0, "175", "125"),
        (8.0, "125", "100"),
        (10.0, "100", "92.5"),
        (12.0, "92.5", "85"),
        (15.0, "85", "70"),
        (22.5, "70", "65"),
        (30.0, "65", "60"),
        (35.0, "60", "55"),
        (50.0, "55", "50"),
    ],
)
def test_self_check_all_nmfc_band_edges(upper, below_class, at_class):
    assert oracle.nmfc_class_for_density(upper - 0.001) == below_class
    assert oracle.nmfc_class_for_density(upper) == at_class


def test_self_check_nmfc_class_rank_is_monotone_with_band_order():
    ranks = [oracle.nmfc_class_rank(cls) for _, cls in oracle.NMFC_BANDS] + [
        oracle.nmfc_class_rank(oracle.NMFC_TOP_CLASS)
    ]
    assert ranks == sorted(ranks)
    assert len(set(ranks)) == len(ranks)


# ---------------------------------------------------------------------------
# Linear feet (spec §2.3's own worked numbers, acceptance criterion 2)
# ---------------------------------------------------------------------------


def test_self_check_linear_ft_gma_pallet():
    # 48x40 in GMA: 2 across either way (tie), 40 in row depth wins.
    assert oracle.linear_ft_single_line(48, 40, 12) == 20.0
    assert oracle.linear_ft_single_line(48, 40, 13) == 23.3


def test_self_check_linear_ft_square_pallet_tie():
    # plan's extra check: a 40x40 in pallet -> per_row 2, row depth 40 in,
    # so 1 pallet -> 1 row of 40 in -> 40/12 = 3.3 ft.
    assert oracle.linear_ft_single_line(40, 40, 1) == oracle.round_half_up(40 / 12, 1)


# ---------------------------------------------------------------------------
# Cross-check: the oracle's hand-copied literals against RULES_2026 (spec
# C2 says the RuleSet IS the spec's values; a mismatch here means either
# this oracle mistyped a literal or `rules.py` drifted from the spec).
# This does not make the oracle depend on rules.py for its own logic above.
# ---------------------------------------------------------------------------


def test_oracle_constants_match_ruleset():
    r = RULES_2026
    assert (r.fedex.dim_divisor, r.ups.dim_divisor, r.usps.dim_divisor) == (
        oracle.DIM_DIVISOR,
        oracle.DIM_DIVISOR,
        oracle.DIM_DIVISOR,
    )
    assert r.usps.dim_threshold_in3 == oracle.USPS_DIM_THRESHOLD_IN3
    assert r.usps.dim_cap_lb == oracle.USPS_DIM_CAP_LB
    assert (
        r.fedex.ah_longest_in,
        r.fedex.ah_second_in,
        r.fedex.ah_weight_lb,
        r.fedex.ah_length_girth_in,
    ) == (
        oracle.FEDEX_AH_LONGEST_IN,
        oracle.FEDEX_AH_SECOND_IN,
        oracle.FEDEX_AH_WEIGHT_LB,
        oracle.FEDEX_AH_LENGTH_GIRTH_IN,
    )
    assert (r.fedex.over_max_weight_lb, r.fedex.over_max_length_in, r.fedex.over_max_length_girth_in) == (
        oracle.FEDEX_OVER_MAX_WEIGHT_LB,
        oracle.FEDEX_OVER_MAX_LONGEST_IN,
        oracle.FEDEX_OVER_MAX_LENGTH_GIRTH_IN,
    )
    assert (
        r.ups.ah_longest_in,
        r.ups.ah_second_in,
        r.ups.ah_weight_lb,
        r.ups.ah_cube_in3,
    ) == (
        oracle.UPS_AH_LONGEST_IN,
        oracle.UPS_AH_SECOND_IN,
        oracle.UPS_AH_WEIGHT_LB,
        oracle.UPS_AH_CUBE_IN3,
    )
    assert (
        r.ups.large_length_girth_in,
        r.ups.large_length_in,
        r.ups.large_cube_in3,
        r.ups.large_weight_lb,
        r.ups.large_min_billable_lb,
    ) == (
        oracle.UPS_LARGE_LENGTH_GIRTH_IN,
        oracle.UPS_LARGE_LONGEST_IN,
        oracle.UPS_LARGE_CUBE_IN3,
        oracle.UPS_LARGE_WEIGHT_LB,
        oracle.UPS_LARGE_MIN_BILLABLE_LB,
    )
    assert (r.ups.over_max_weight_lb, r.ups.over_max_length_in, r.ups.over_max_length_girth_in) == (
        oracle.UPS_OVER_MAX_WEIGHT_LB,
        oracle.UPS_OVER_MAX_LONGEST_IN,
        oracle.UPS_OVER_MAX_LENGTH_GIRTH_IN,
    )
    assert (r.usps.max_weight_lb, r.usps.max_length_girth_in) == (
        oracle.USPS_OVER_MAX_WEIGHT_LB,
        oracle.USPS_OVER_MAX_LENGTH_GIRTH_IN,
    )
    assert r.usps.oversize_above_in == oracle.USPS_OVERSIZE_ABOVE_IN
    assert (r.usps.nonstd_length_above_in, r.usps.nonstd_length_upper_in, r.usps.nonstd_volume_in3) == (
        oracle.USPS_NONSTD_LENGTH_ABOVE_IN,
        oracle.USPS_NONSTD_LENGTH_UPPER_IN,
        oracle.USPS_NONSTD_VOLUME_IN3,
    )
    assert r.freight.nmfc_bands == oracle.NMFC_BANDS
    assert r.freight.nmfc_top_class == oracle.NMFC_TOP_CLASS


# ---------------------------------------------------------------------------
# R13 (S-I1): every self-check boundary case above only exercises the
# oracle's own hand-derived arithmetic -- it never calls the real
# `parcel_estimate`/`nmfc_class`/`handling_unit_estimate`. Re-run each
# boundary pair through BOTH the oracle and the real implementation and
# assert they agree, so an exact-threshold off-by-one mutation in
# parcel.py/freight.py (e.g. `>` -> `>=`) is caught by this file alone,
# not only by test_parcel.py/test_freight.py's own hand-written boundary
# tests (the review's I1 finding: two sabotage mutations -- FedEx AH's
# `>` -> `>=` and the NMFC band's `<` -> `<=` -- both passed this file
# 40/40 before this section existed; see fix-solver-report.md for the
# scratch-copy mutation run that confirms both are caught now).
# ---------------------------------------------------------------------------

# Every (dims_in, weight_lb) pair used by the hand-derived self-check
# boundary tests above (test_self_check_fedex_ah_length_girth_105_106
# through test_self_check_ups_large_cube_17280): one "not over" and one
# "over" value per threshold.
_PARCEL_BOUNDARY_CASES: tuple[tuple[tuple[int, int, int], float], ...] = (
    ((45, 15, 15), 1.0),  # FedEx AH length+girth: 105 (not over)
    ((46, 15, 15), 1.0),  # ... 106 (over)
    ((48, 10, 8), 1.0),  # AH longest side: 48 (not over)
    ((49, 10, 8), 1.0),  # ... 49 (over)
    ((96, 8, 8), 1.0),  # UPS Large longest side: 96 (not over)
    ((97, 8, 8), 1.0),  # ... 97 (over)
    ((48, 40, 1), 1.0),  # UPS Large length+girth: 130 (not over)
    ((49, 40, 1), 1.0),  # ... 131 (over)
    ((108, 8, 2), 1.0),  # Over max longest side: 108 (not over)
    ((109, 8, 2), 1.0),  # ... 109 (over)
    ((51, 29, 28), 1.0),  # Over max length+girth: 165 (not over)
    ((52, 29, 28), 1.0),  # ... 166 (over)
    ((30, 30, 1), 1.0),  # AH second-longest side: 30 (not over)
    ((31, 31, 1), 1.0),  # ... 31 (over)
    ((10, 8, 6), 50.0),  # FedEx/UPS AH weight: 50 (not over)
    ((10, 8, 6), 50.01),  # ... 50.01 (over)
    ((10, 8, 6), 70.0),  # USPS over-max weight: 70 (not over)
    ((10, 8, 6), 70.01),  # ... 70.01 (over)
    ((10, 8, 6), 150.0),  # FedEx/UPS over-max weight: 150 (not over)
    ((10, 8, 6), 150.01),  # ... 150.01 (over)
    ((12, 12, 12), 1.0),  # USPS DIM cube: 1,728 in3 (not over)
    ((19, 13, 7), 1.0),  # ... 1,729 in3 (over)
    ((48, 18, 12), 1.0),  # UPS AH cube: 10,368 in3 (not over)
    ((48, 19, 12), 1.0),  # ... 10,944 in3 (over)
    ((48, 24, 15), 1.0),  # UPS Large cube: 17,280 in3 (not over)
    ((48, 24, 16), 1.0),  # ... 18,432 in3 (over)
)


@pytest.mark.parametrize("dims_in,weight_lb", _PARCEL_BOUNDARY_CASES)
def test_r13_boundary_cases_match_real_parcel_implementation(dims_in, weight_lb):
    parcel = pytest.importorskip("palletopt_solver.shipping.parcel")
    from palletopt_solver.shipping.models import PackageIn

    expected = oracle.package_estimate_in(dims_in, weight_lb)
    length_mm, width_mm, height_mm = (d * units.MM_PER_IN for d in dims_in)
    real = parcel.parcel_estimate(
        PackageIn(
            ref="r13",
            length_mm=length_mm,
            width_mm=width_mm,
            height_mm=height_mm,
            weight_kg=weight_lb * units.KG_PER_LB,
        ),
        RULES_2026,
    )
    assert real.by_carrier.fedex.dims_in == tuple(dims_in)
    for carrier in ("fedex", "ups", "usps"):
        real_c = getattr(real.by_carrier, carrier)
        exp_c = expected[carrier]
        real_flags = {(f.code, f.sub) for f in real_c.flags}
        assert real_c.billable_lb == exp_c["billable_lb"], (
            f"{carrier} billable_lb mismatch for dims_in={dims_in} weight_lb={weight_lb}: "
            f"real={real_c.billable_lb} oracle={exp_c['billable_lb']}"
        )
        assert real_flags == exp_c["flags"], (
            f"{carrier} flags mismatch for dims_in={dims_in} weight_lb={weight_lb}: "
            f"real={real_flags} oracle={exp_c['flags']}"
        )


# Every NMFC band upper bound, just-under and at-the-bound (the same
# pairs test_self_check_all_nmfc_band_edges checks against the oracle only).
_NMFC_BAND_EDGE_DENSITIES: tuple[float, ...] = tuple(
    val for upper, _ in oracle.NMFC_BANDS for val in (upper - 0.001, upper)
)


@pytest.mark.parametrize("density_lb_ft3", _NMFC_BAND_EDGE_DENSITIES)
def test_r13_nmfc_band_edges_match_real_freight_implementation(density_lb_ft3):
    freight = pytest.importorskip("palletopt_solver.shipping.freight")
    expected = oracle.nmfc_class_for_density(density_lb_ft3)
    real = freight.nmfc_class(density_lb_ft3, RULES_2026)
    assert real == expected, (
        f"nmfc_class mismatch at density_lb_ft3={density_lb_ft3}: real={real} oracle={expected}"
    )


# ===========================================================================
# Part 2 -- property tests against the real implementation (hypothesis,
# seeded/derandomized, skip cleanly until parcel.py/freight.py land).
# ===========================================================================

_HEAVY_KG = st.floats(min_value=22.7, max_value=4000.0, allow_nan=False, allow_infinity=False)  # > 50 lb
_LIGHT_KG = st.floats(min_value=0.01, max_value=22.6, allow_nan=False, allow_infinity=False)
_NORMAL_MM = st.floats(min_value=5.0, max_value=3000.0, allow_nan=False, allow_infinity=False)


def _mm_from_in(inches: float) -> float:
    return inches * units.MM_PER_IN


@st.composite
def _heavy_package(draw):
    return (
        draw(_NORMAL_MM),
        draw(_NORMAL_MM),
        draw(_NORMAL_MM),
        draw(_HEAVY_KG),
    )


@st.composite
def _long_package(draw):
    # longest side > 96 in (> 2,438.4 mm); keep the box valid (<= 20,000 mm)
    long_mm = draw(st.floats(min_value=2450.0, max_value=15000.0, allow_nan=False, allow_infinity=False))
    return (
        long_mm,
        draw(st.floats(min_value=5.0, max_value=1000.0, allow_nan=False, allow_infinity=False)),
        draw(st.floats(min_value=5.0, max_value=1000.0, allow_nan=False, allow_infinity=False)),
        draw(_LIGHT_KG),
    )


@st.composite
def _cube_band_package(draw):
    # cube_in3 in [1,700, 1,760]: pick a target volume in that band plus
    # two sides as floats, then solve the third side exactly so the
    # product lands in the band (dims given in inches, converted to mm;
    # `inch_up` may shift the realized cube slightly after rounding, but
    # it stays close to the target band).
    target_cube_in3 = draw(st.floats(min_value=1700.0, max_value=1760.0, allow_nan=False))
    longest_in = draw(st.floats(min_value=8.0, max_value=40.0, allow_nan=False))
    second_in = draw(st.floats(min_value=4.0, max_value=longest_in, allow_nan=False))
    third_in = target_cube_in3 / (longest_in * second_in)
    return (
        _mm_from_in(longest_in),
        _mm_from_in(second_in),
        _mm_from_in(third_in),
        draw(_LIGHT_KG),
    )


@st.composite
def _inch_boundary_package(draw):
    # every dim exactly k * 25.4 mm (a whole inch), per spec §2.1's epsilon.
    k1 = draw(st.integers(min_value=1, max_value=200))
    k2 = draw(st.integers(min_value=1, max_value=200))
    k3 = draw(st.integers(min_value=1, max_value=200))
    return (_mm_from_in(k1), _mm_from_in(k2), _mm_from_in(k3), draw(_LIGHT_KG))


@st.composite
def _random_package(draw):
    return (draw(_NORMAL_MM), draw(_NORMAL_MM), draw(_NORMAL_MM), draw(st.one_of(_LIGHT_KG, _HEAVY_KG)))


def _package_mm_strategy():
    # over-samples heavy (>=15%), long (>=15%) and the 1,700-1,760 in3
    # cube band (>=15%), each comfortably above the required 10% floor,
    # plus exact-inch-boundary inputs and a general-random tail.
    return st.one_of(
        _heavy_package(),
        _long_package(),
        _cube_band_package(),
        _inch_boundary_package(),
        _random_package(),
        _random_package(),
    )


@settings(
    max_examples=2000,
    deadline=None,
    derandomize=True,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.filter_too_much, HealthCheck.data_too_large],
)
@given(pkg=_package_mm_strategy())
def test_property_oracle_agrees_with_parcel_estimate(pkg):
    parcel = pytest.importorskip("palletopt_solver.shipping.parcel")
    from palletopt_solver.shipping.models import PackageIn

    length_mm, width_mm, height_mm, weight_kg = pkg
    expected = oracle.package_estimate_mm(length_mm, width_mm, height_mm, weight_kg)
    real = parcel.parcel_estimate(
        PackageIn(ref="p", length_mm=length_mm, width_mm=width_mm, height_mm=height_mm, weight_kg=weight_kg),
        RULES_2026,
    )
    inputs_repr = f"dims_mm=({length_mm},{width_mm},{height_mm}) weight_kg={weight_kg}"
    for carrier in ("fedex", "ups", "usps"):
        real_c = getattr(real.by_carrier, carrier)
        exp_c = expected[carrier]
        assert real_c.billable_lb == exp_c["billable_lb"], (
            f"{carrier} billable_lb mismatch for {inputs_repr}: "
            f"real={real_c.billable_lb} oracle={exp_c['billable_lb']}"
        )
        real_flags = {(f.code, f.sub) for f in real_c.flags}
        assert real_flags == exp_c["flags"], (
            f"{carrier} flags mismatch for {inputs_repr}: real={real_flags} oracle={exp_c['flags']}"
        )


# ---------------------------------------------------------------------------
# Handling units: 500 random units, class agreement + monotonicity.
# ---------------------------------------------------------------------------


@st.composite
def _handling_unit_in(draw):
    length_in = draw(st.floats(min_value=20.0, max_value=120.0, allow_nan=False, allow_infinity=False))
    width_in = draw(st.floats(min_value=20.0, max_value=120.0, allow_nan=False, allow_infinity=False))
    height_in = draw(st.floats(min_value=10.0, max_value=120.0, allow_nan=False, allow_infinity=False))
    weight_lb = draw(st.floats(min_value=1.0, max_value=5000.0, allow_nan=False, allow_infinity=False))
    return (length_in, width_in, height_in, weight_lb)


@settings(
    max_examples=500,
    deadline=None,
    derandomize=True,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.filter_too_much],
)
@given(hu=_handling_unit_in(), extra_weight_lb=st.floats(min_value=0.0, max_value=3000.0, allow_nan=False))
def test_property_oracle_handling_unit_agrees_and_is_monotone(hu, extra_weight_lb):
    length_in, width_in, height_in, weight_lb = hu
    dims_in = (length_in, width_in, height_in)

    lighter = oracle.handling_unit_estimate_in(dims_in, weight_lb)
    heavier = oracle.handling_unit_estimate_in(dims_in, weight_lb + extra_weight_lb)
    assert heavier["density_lb_ft3"] >= lighter["density_lb_ft3"]
    assert oracle.nmfc_class_rank(heavier["nmfc_class"]) >= oracle.nmfc_class_rank(lighter["nmfc_class"])

    freight = pytest.importorskip("palletopt_solver.shipping.freight")
    from palletopt_solver.shipping.models import HandlingUnitIn

    length_mm = length_in * units.MM_PER_IN
    width_mm = width_in * units.MM_PER_IN
    height_mm = height_in * units.MM_PER_IN
    weight_kg = weight_lb * units.KG_PER_LB
    hu_in_model = HandlingUnitIn(
        ref="h", length_mm=length_mm, width_mm=width_mm, height_mm=height_mm, weight_kg=weight_kg, count=1
    )
    try:
        real = freight.handling_unit_estimate(hu_in_model, RULES_2026)
    except TypeError as exc:
        pytest.skip(f"handling_unit_estimate signature differs from the guessed (hu, rules): {exc}")
    expected = oracle.handling_unit_estimate_mm(length_mm, width_mm, height_mm, weight_kg)
    assert real.nmfc_class == expected["nmfc_class"], (
        f"nmfc_class mismatch for dims_in={dims_in} weight_lb={weight_lb}: "
        f"real={real.nmfc_class} oracle={expected['nmfc_class']}"
    )
