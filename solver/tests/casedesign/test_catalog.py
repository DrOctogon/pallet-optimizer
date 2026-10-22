"""Tests for `casedesign.catalog` (task P1): board table defaults (§4.3),
style allowance defaults, and the standard case-size presets (§4.3a), with
the exact keys/names/sources ruled by the controller for cross-lane
equality with the web lane.
"""

from palletopt_solver.casedesign.catalog import BOARDS, CASE_PRESETS, default_allowances
from palletopt_solver.casedesign.models import Allowances

_EXPECTED_BOARDS = {
    "e": ("E flute single wall", 1.5, 462.4),
    "b": ("B flute single wall", 3.0, 468.4),
    "c": ("C flute single wall", 4.0, 481.6),
    "eb": ("EB double wall", 4.5, 750.8),
    "bc": ("BC double wall", 7.0, 770.0),
}


def test_boards_table():
    assert {board.key for board in BOARDS} == set(_EXPECTED_BOARDS)
    for board in BOARDS:
        name, caliper, grammage = _EXPECTED_BOARDS[board.key]
        assert board.name == name
        assert board.caliper_mm == caliper
        assert board.grammage_gsm == grammage


def test_default_allowances_by_style():
    assert default_allowances("rsc") == Allowances(length_t=2, width_t=2, height_t=4)
    assert default_allowances("fol") == Allowances(length_t=2, width_t=2, height_t=6)
    assert default_allowances("wrap") == Allowances(length_t=4, width_t=2, height_t=2)


_EXPECTED_ISO_KEYS = [
    "iso-600x400",
    "iso-600x200",
    "iso-400x300",
    "iso-300x200",
    "iso-300x400",
    "iso-200x150",
]

_EXPECTED_US_KEYS = [
    "us-8x8x8",
    "us-10x10x10",
    "us-12x9x6",
    "us-12x12x12",
    "us-14x14x14",
    "us-16x12x8",
    "us-16x12x12",
    "us-18x12x12",
    "us-18x18x16",
    "us-20x16x12",
    "us-24x18x16",
    "us-24x18x18",
]


def test_case_presets_keys_unique_and_complete():
    keys = [preset.key for preset in CASE_PRESETS]
    assert len(keys) == len(set(keys))
    assert len(CASE_PRESETS) == 18
    assert keys == _EXPECTED_ISO_KEYS + _EXPECTED_US_KEYS


def test_iso_presets_are_outside_basis_with_null_height():
    iso = [preset for preset in CASE_PRESETS if preset.group == "iso_modular"]
    assert len(iso) == 6
    for preset in iso:
        assert preset.basis == "outside"
        assert preset.height_mm is None
        assert preset.source == "ISO 3394:2012 module 600×400 and sub-multiples (DIN 55510 selection series)"
        assert preset.name.endswith(" mm")


def test_us_presets_are_inside_basis_with_exact_inch_to_mm():
    us_in_inches = {
        "us-8x8x8": (8, 8, 8),
        "us-10x10x10": (10, 10, 10),
        "us-12x9x6": (12, 9, 6),
        "us-12x12x12": (12, 12, 12),
        "us-14x14x14": (14, 14, 14),
        "us-16x12x8": (16, 12, 8),
        "us-16x12x12": (16, 12, 12),
        "us-18x12x12": (18, 12, 12),
        "us-18x18x16": (18, 18, 16),
        "us-20x16x12": (20, 16, 12),
        "us-24x18x16": (24, 18, 16),
        "us-24x18x18": (24, 18, 18),
    }
    us = {preset.key: preset for preset in CASE_PRESETS if preset.group == "us_stock"}
    assert set(us) == set(us_in_inches)
    for key, (length_in, width_in, height_in) in us_in_inches.items():
        preset = us[key]
        assert preset.basis == "inside"
        assert preset.length_mm == round(length_in * 25.4, 6)
        assert preset.width_mm == round(width_in * 25.4, 6)
        assert preset.height_mm == round(height_in * 25.4, 6)
        assert preset.source == "Common US stock RSC sizes (box-seller catalogues; inside dimensions)"
        assert preset.name == f"{length_in} × {width_in} × {height_in} in"


def test_every_preset_source_non_empty():
    for preset in CASE_PRESETS:
        assert preset.source


def test_us_preset_12in_is_exactly_304_8_mm():
    # Fix round 1 (controller ruling, catalog.py): 12 in must convert to
    # exactly 304.8 mm, not the raw float product 304.79999999999995.
    preset = next(p for p in CASE_PRESETS if p.key == "us-12x12x12")
    assert preset.length_mm == 304.8
    assert preset.width_mm == 304.8
    assert preset.height_mm == 304.8


def test_every_us_preset_mm_value_is_rounded_to_6dp():
    us_in_inches = {
        "us-8x8x8": (8, 8, 8),
        "us-10x10x10": (10, 10, 10),
        "us-12x9x6": (12, 9, 6),
        "us-12x12x12": (12, 12, 12),
        "us-14x14x14": (14, 14, 14),
        "us-16x12x8": (16, 12, 8),
        "us-16x12x12": (16, 12, 12),
        "us-18x12x12": (18, 12, 12),
        "us-18x18x16": (18, 18, 16),
        "us-20x16x12": (20, 16, 12),
        "us-24x18x16": (24, 18, 16),
        "us-24x18x18": (24, 18, 18),
    }
    us = {preset.key: preset for preset in CASE_PRESETS if preset.group == "us_stock"}
    for key, (length_in, width_in, height_in) in us_in_inches.items():
        preset = us[key]
        assert preset.height_mm is not None  # us_stock presets always set height
        for value, inches in (
            (preset.length_mm, length_in),
            (preset.width_mm, width_in),
            (preset.height_mm, height_in),
        ):
            assert value == round(inches * 25.4, 6)
            assert value == round(value, 6)
