"""Tests for `innerdesign.catalog` (task I1): the §4.2 paperboard table and
the inner-style descriptions used for the web a11y labels.
"""

from palletopt_solver.innerdesign.catalog import INNER_STYLE_DESCRIPTIONS, PAPERBOARDS
from palletopt_solver.innerdesign.models import InnerStyle

_EXPECTED_BOARDS = {
    "sbs-16": (0.406, 352.0, False),
    "sbs-18": (0.457, 396.0, False),
    "sbs-24": (0.610, 528.0, False),
    "fbb-18": (0.457, 396.0, True),
    "ccnb-20": (0.508, 440.0, True),
}


def test_paperboards_table():
    assert {board.key for board in PAPERBOARDS} == set(_EXPECTED_BOARDS)
    for board in PAPERBOARDS:
        caliper_mm, grammage_gsm, derived = _EXPECTED_BOARDS[board.key]
        assert board.caliper_mm == caliper_mm
        assert board.grammage_gsm == grammage_gsm
        assert board.derived is derived


def test_paperboard_names_non_empty():
    for board in PAPERBOARDS:
        assert board.name


def test_every_inner_style_has_a_description():
    styles: tuple[InnerStyle, ...] = ("rte", "ste", "seal_end", "auto_bottom")
    assert set(INNER_STYLE_DESCRIPTIONS) == set(styles)
    for style in styles:
        assert isinstance(INNER_STYLE_DESCRIPTIONS[style], str)
        assert INNER_STYLE_DESCRIPTIONS[style].strip()
