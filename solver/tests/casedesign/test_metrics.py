from palletopt_solver.casedesign.metrics import (
    case_fill,
    pareto_flags,
    per_unit_area_m2,
    per_unit_weight_g,
    sort_key,
    warnings,
)


def test_case_fill_criterion1():
    # Criterion 1: product 100x50x200mm, inside 400x150x200mm, arrangement 4x3x1.
    p_um = (100_000, 50_000, 200_000)
    inside_um = (400_000, 150_000, 200_000)
    assert case_fill(12, p_um, inside_um) == 1.0


def test_per_unit():
    # Criterion 1: 0.408605 m^2 and 196.784172 g per case, 12 units per case.
    board_area_um2 = 0.408605 * 1_000_000_000_000
    board_mg = 196_784.172
    assert per_unit_area_m2(board_area_um2, 12) == 0.034050
    assert per_unit_weight_g(board_mg, 12) == 16.398681


def test_sort_key_order():
    # (units_per_pallet, case_fill, area_per_unit, key)
    a = (100, 0.9, 0.03, "b")
    b = (100, 0.9, 0.03, "a")  # tie with a, broken by key
    c = (100, 0.95, 0.02, "c")  # higher fill -> ranks ahead of a/b
    d = (90, 0.99, 0.01, "d")  # fewer units per pallet -> ranks last

    candidates = [d, a, c, b]
    ranked = sorted(candidates, key=lambda cand: sort_key(*cand))

    assert ranked == [c, b, a, d]


def test_pareto_simple():
    points = [
        (100, 0.9, 0.03),
        (100, 0.9, 0.03),
        (90, 0.95, 0.02),
        (80, 0.8, 0.04),
    ]
    assert pareto_flags(points) == [True, True, True, False]


def test_warnings():
    assert warnings(23_000_001, 23.0, "rsc", True) == ["HEAVY_CASE"]
    assert warnings(23_000_000, 23.0, "rsc", True) == []
    assert warnings(10_000_000, 23.0, "wrap", True) == ["DERIVED_BLANK"]


def test_warnings_order_and_not_proven():
    result = warnings(23_000_001, 23.0, "wrap", False)
    assert result == ["HEAVY_CASE", "DERIVED_BLANK", "PALLET_NOT_PROVEN"]
