from palletopt_solver.geometry import Layout, homogeneous_rects
from palletopt_solver.stacking import (
    bridging_ratio,
    center_on_pallet,
    choose_interlock,
    layer_count,
    protrusions,
    transform,
)
from palletopt_solver.units import qw

# 48x40 two-block layer: strip y in [0, 16] with four 12x16 rects at
# x = 0, 12, 24, 36; six 16x12 rects at x in {0, 16, 32}, y in {16, 28}.
TB = (
    (0, 0, 12, 16),
    (12, 0, 12, 16),
    (24, 0, 12, 16),
    (36, 0, 12, 16),
    (0, 16, 16, 12),
    (16, 16, 16, 12),
    (32, 16, 16, 12),
    (0, 28, 16, 12),
    (16, 28, 16, 12),
    (32, 28, 16, 12),
)


def test_center_exact_fit():
    assert center_on_pallet(TB, 48, 40) == tuple(sorted(TB))


def test_center_odd():
    rs = center_on_pallet([(0, 0, 10, 10)], 15, 15)
    assert rs[0][:2] == (2, 2)


def test_protrusion_inside():
    p = protrusions([(2, 2, 10, 10)], 15, 15)
    assert (p.overhang_length, p.underhang_length) == (-2, 3)  # left -2, right -3


def test_protrusion_overhang():
    p = protrusions([(-1, 0, 17, 10)], 15, 15)
    assert p.overhang_length == 1 and p.underhang_length == 0


def test_criterion1_layers():
    # 48x40 GMA in um/mg: h=254_000, avail_h=1_524_000-152_400, case 9_979_032 mg, n=10
    assert layer_count(254_000, 9_979_032, 10, 1_371_600, qw(997.9032) - qw(21.77243376), None) == (
        5,
        "height",
    )


def test_weight_exact_multiple():
    assert layer_count(100, 2_200_000, 10, 10_000, 22_000_000, None) == (1, "weight")


def test_max_layers():
    assert layer_count(100, 1, 1, 10_000, 10**9, 3) == (3, "max_layers")


def test_tie_prefers_height():
    assert layer_count(100, 1, 1, 300, 3, None) == (3, "height")


def test_zero_layers():
    assert layer_count(500, 1, 1, 400, 10, None)[0] == 0


def test_zero_cases_per_layer_is_zero_height():
    assert layer_count(100, 1, 0, 10_000, 10**9, None) == (0, "height")


def test_interlock_two_block():
    t, b, br = choose_interlock(TB)
    assert t == "rotate_180" and br == 1.0 and set(b) != set(TB)


def test_no_interlock_for_symmetric_column():
    assert choose_interlock(tuple(homogeneous_rects(48, 36, 16, 12))) is None


def test_transform_preserves_bbox():
    for k in ("rotate_180", "mirror_length", "mirror_width"):
        assert Layout("column", transform(TB, k)).bbox() == Layout("column", TB).bbox()


def test_bridging_ratio_empty_layer_b_is_zero():
    assert bridging_ratio(TB, ()) == 0.0


def test_bridging_ratio_no_overlap_is_zero():
    assert bridging_ratio([(0, 0, 1, 1)], [(100, 100, 1, 1)]) == 0.0
