from palletopt_solver.casedesign.board import (
    CaseParams,
    blank_um,
    board_weight_mg,
    derive_case,
    divider_area_um2,
    inside_from_outside_um,
    outside_um,
)
from palletopt_solver.units import q, qw


def test_criterion1_rsc():
    inside = (q(400), q(150), q(200))
    params = CaseParams(
        style="RSC",
        caliper_um=q(4.0),
        grammage_gsm=481.6,
        allow=(2.0, 2.0, 4.0),
        joint_um=q(35),
        gap_um=q(3),
        rounding_um=q(1),
        dividers_on=False,
        divider_um=0,
        divider_gsm=0.0,
        nx=0,
        ny=0,
    )

    derived = derive_case(inside, units=12, unit_mg=qw(0.5), spec_params=params)

    assert derived.inside == inside
    assert derived.outside == (q(408), q(158), q(216))
    assert derived.blank == (q(1151), q(355))
    assert derived.board_area_um2 == 408_605_000_000
    assert derived.board_mg == 196_784
    assert derived.gross_mg == 6_196_784


def test_fol_blank_cardboardshaper():
    inside = (q(300), q(200), q(150))
    caliper_um = q(3)
    joint_um = q(35)
    gap_um = q(3)

    rsc_blank = blank_um("RSC", inside, caliper_um, joint_um, gap_um)
    fol_blank = blank_um("FOL", inside, caliper_um, joint_um, gap_um)

    assert rsc_blank == (q(1047), q(353))
    assert fol_blank == (q(1047), q(553))


def test_wrap_outside_and_blank():
    inside = (q(400), q(150), q(200))
    caliper_um = q(4)
    allow = (4.0, 2.0, 2.0)

    outside = outside_um(inside, allow, caliper_um, rounding_um=0)
    blank = blank_um("Wrap", inside, caliper_um, joint_um=q(35), gap_um=q(3))

    assert outside == (q(416), q(158), q(208))
    assert blank == (q(751), q(555))


def test_rounding_up_only_outside():
    inside_mm = 400.2
    inside = (q(inside_mm), 0, 0)
    allow = (2.0, 0.0, 0.0)
    caliper_um = q(4)

    rounded = outside_um(inside, allow, caliper_um, rounding_um=q(1))
    unrounded = outside_um(inside, allow, caliper_um, rounding_um=0)

    assert rounded[0] == q(409)
    assert unrounded[0] == q(408.2)


def test_imperial_rounding_1_16():
    rounding_um = q(1.5875)
    assert rounding_um == 1588

    inside = (q(400), q(150), q(200))
    allow = (2.0, 2.0, 4.0)
    caliper_um = q(4)

    outside = outside_um(inside, allow, caliper_um, rounding_um)

    for axis in outside:
        assert axis % rounding_um == 0


def test_dividers_area_and_weight():
    inside = (q(400), q(150), q(200))

    area = divider_area_um2(nx=4, ny=3, inside=inside)
    assert area == 250_000 * 1000 * 1000  # 250,000 mm^2 in um^2

    added_mg = board_weight_mg(
        blank=(0, 0),
        grammage_gsm=0.0,
        divider_area_um2=area,
        divider_gsm=400.0,
    )
    assert added_mg == 100_000  # 100 g


def test_inside_from_outside_roundtrip():
    outside = (q(416), q(158), q(208))
    allow = (4.0, 2.0, 2.0)
    caliper_um = q(4)

    inside = inside_from_outside_um(outside, allow, caliper_um)
    roundtripped = outside_um(inside, allow, caliper_um, rounding_um=0)

    assert roundtripped == outside
