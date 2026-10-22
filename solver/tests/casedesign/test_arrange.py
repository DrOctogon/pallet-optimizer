"""Tests for `arrange.py` (task P3, spec §4.2, §4.3, §5.1 step 2, §5.3):
product orientations, ordered factorizations, fixed-case counts, axis
fixing, allowed case uprights and canonical keys.

Note: `test_criterion3_counts` is intentionally not here — controller
ruling (global-constraints.md): it needs `board.py`, and P6's
`test_criterion3_distinct_counts` covers it.
"""

from palletopt_solver.casedesign.arrange import (
    allowed_case_uprights,
    canonical_key,
    fix_axes,
    fixed_counts,
    ordered_factorizations,
    product_orientations,
)


def test_factorizations_12():
    result = ordered_factorizations(12)
    assert len(result) == 18
    assert result[0] == (1, 1, 12)
    assert result[-1] == (12, 1, 1)


def test_orientations_H_only():
    orientations = product_orientations((100_000, 50_000, 200_000), ["H"])
    assert orientations == [("L", "W", "H"), ("W", "L", "H")]


def test_cube_product_no_duplicate_candidates():
    # Review Focus 1: a cube collapses every orientation to one candidate.
    cube = product_orientations((100_000, 100_000, 100_000), ["H", "W", "L"])
    assert len(cube) == 1

    square_footprint = product_orientations((100_000, 100_000, 200_000), ["H", "W", "L"])
    assert len(square_footprint) == 3


def test_fixed_exact_fit_counts_inclusive():
    # Review Focus 2: inside exactly n*p + (n-1)*d + c mm must give nx == n,
    # one micrometre less must give nx == n - 1.
    p = 100_000  # 100 mm
    d = 2_000  # 2 mm divider
    c = 1_000  # 1 mm clearance
    inside_x = 4 * p + 3 * d + c  # 407_000 um

    nx, _, _ = fixed_counts((inside_x, inside_x, inside_x), (p, p, p), (c, c, c), d)
    assert nx == 4

    nx_minus, _, _ = fixed_counts((inside_x - 1, inside_x, inside_x), (p, p, p), (c, c, c), d)
    assert nx_minus == 3


def test_fixed_counts_criterion4():
    inside = (400_000, 150_000, 200_000)  # 400x150x200 mm
    # Product 100x50x200 mm, upright H only.
    orientations = product_orientations((100_000, 50_000, 200_000), ["H"])
    assert orientations == [("L", "W", "H"), ("W", "L", "H")]

    axis_value = {"L": 100_000, "W": 50_000, "H": 200_000}

    straight = fixed_counts(inside, tuple(axis_value[a] for a in orientations[0]), (0, 0, 0), 0)
    assert straight == (4, 3, 1)

    rotated = fixed_counts(inside, tuple(axis_value[a] for a in orientations[1]), (0, 0, 0), 0)
    assert rotated == (8, 1, 1)

    best = max(straight, rotated, key=lambda t: t[0] * t[1] * t[2])
    assert best == (4, 3, 1)
    assert straight[0] * straight[1] * straight[2] == 12
    assert rotated[0] * rotated[1] * rotated[2] == 8


def test_fix_axes_wrap_role():
    nxyz = (1, 3, 1)
    orientation = ("L", "W", "H")
    inside = (100_000, 150_000, 200_000)  # product 100x50, nx=1,ny=3 -> W_in (150) > L_in (100)

    swapped_nxyz, swapped_orientation, swapped_inside = fix_axes(nxyz, orientation, inside)

    assert swapped_nxyz == (3, 1, 1)
    assert swapped_orientation == ("W", "L", "H")
    assert swapped_inside == (150_000, 100_000, 200_000)


def test_allowed_case_uprights():
    result = allowed_case_uprights(("L", "W", "H"), ["H"], ["H", "W", "L"])
    assert result == ("H",)


def test_canonical_key_format():
    key = canonical_key(
        "rsc",
        "c",
        4000,
        (2, 2, 4),
        False,
        0,
        (408_000, 158_000, 216_000),
        12,
        ("H",),
    )
    assert key == "rsc|c|4000|2,2,4|0|408000x158000x216000|12|H"

    # dividers_on False always prints 0, even when divider_um is nonzero
    # (a disabled divider's thickness is irrelevant to the physical case).
    key_dividers_off_nonzero = canonical_key(
        "rsc",
        "c",
        4000,
        (2, 2, 4),
        False,
        1500,
        (408_000, 158_000, 216_000),
        12,
        ("H",),
    )
    assert key_dividers_off_nonzero == "rsc|c|4000|2,2,4|0|408000x158000x216000|12|H"

    # dividers_on True prints the divider thickness instead of 0.
    key_with_dividers = canonical_key(
        "rsc",
        "c",
        4000,
        (2, 2.5, 4),
        True,
        1500,
        (408_000, 158_000, 216_000),
        12,
        ("H",),
    )
    assert key_with_dividers == "rsc|c|4000|2,2.5,4|1500|408000x158000x216000|12|H"


def test_canonical_key_multi_upright():
    # Spec §5.3: the canonical key uses the "sorted allowed case uprights",
    # so `canonical_key` must sort into H, W, L order itself (not trust the
    # caller's order) -- the uprights part (no separator, same as a single
    # upright: see `test_canonical_key_format`) must come out identical
    # regardless of the order the caller passes.
    key_lh = canonical_key(
        "rsc",
        "c",
        4000,
        (2, 2, 4),
        False,
        0,
        (408_000, 158_000, 216_000),
        12,
        ("L", "H"),
    )
    key_hl = canonical_key(
        "rsc",
        "c",
        4000,
        (2, 2, 4),
        False,
        0,
        (408_000, 158_000, 216_000),
        12,
        ("H", "L"),
    )
    assert key_lh == key_hl
    assert key_lh == "rsc|c|4000|2,2,4|0|408000x158000x216000|12|HL"
