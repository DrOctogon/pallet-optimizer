"""Tests for folding-carton inner geometry (spec §4.4, criterion 1)."""

import pytest
from palletopt_solver.innerdesign.paperboard import (
    DERIVED_STYLES,
    DerivedInner,
    derive_inner,
    inner_blank_um,
    inner_inside_from_outside_um,
    inner_outside_um,
)
from palletopt_solver.units import q

INSIDE = (301000, 101000, 201000)
CALIPER_UM = q(0.457)
GLUE_UM = 15000
TUCK_UM = 15000
GRAMMAGE_GSM = 396.0
UNITS = 6
UNIT_MG = 500_000


def test_criterion1_worked_example():
    derived = derive_inner(INSIDE, UNITS, UNIT_MG, "rte", CALIPER_UM, GRAMMAGE_GSM, GLUE_UM, TUCK_UM)
    assert derived.outside == (301914, 101914, 201914)
    assert derived.blank == (820828, 434371)
    assert round(derived.area_um2 / 1e12, 6) == 0.356544
    assert derived.board_mg == 141191
    assert derived.gross_mg == 3141191


def test_seal_end_blank_and_weight():
    derived = derive_inner(INSIDE, UNITS, UNIT_MG, "seal_end", CALIPER_UM, GRAMMAGE_GSM, GLUE_UM, TUCK_UM)
    assert derived.blank == (820828, 404371)
    assert derived.board_mg == 131440


def test_auto_bottom_blank_and_weight():
    derived = derive_inner(INSIDE, UNITS, UNIT_MG, "auto_bottom", CALIPER_UM, GRAMMAGE_GSM, GLUE_UM, TUCK_UM)
    assert derived.blank == (820828, 419371)
    assert derived.board_mg == 136316


def test_ste_equals_rte():
    rte = inner_blank_um("rte", INSIDE, CALIPER_UM, GLUE_UM, TUCK_UM)
    ste = inner_blank_um("ste", INSIDE, CALIPER_UM, GLUE_UM, TUCK_UM)
    assert ste == rte


def test_inside_from_outside_round_trip():
    outside = inner_outside_um(INSIDE, CALIPER_UM)
    assert inner_inside_from_outside_um(outside, CALIPER_UM) == INSIDE


def test_inside_from_outside_can_be_non_positive():
    inside = inner_inside_from_outside_um((900, 900, 900), CALIPER_UM)
    assert all(axis <= 0 for axis in inside)


def test_derived_styles_constant():
    assert DERIVED_STYLES == frozenset({"seal_end", "auto_bottom"})


def test_derive_inner_is_frozen_dataclass():
    derived = derive_inner(INSIDE, UNITS, UNIT_MG, "rte", CALIPER_UM, GRAMMAGE_GSM, GLUE_UM, TUCK_UM)
    assert isinstance(derived, DerivedInner)
    with pytest.raises(AttributeError):
        derived.board_mg = 0
