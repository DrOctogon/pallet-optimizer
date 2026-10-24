"""Tests for inner-carton enumeration, fixed fit and orientation
composition (spec §4.3, §4.5, §5.1 steps 1-2; task I3).
"""

import copy

from palletopt_solver.casedesign.arrange import ordered_factorizations
from palletopt_solver.casedesign.sweep import ProductLike
from palletopt_solver.innerdesign.inner import (
    InnerKeyParams,
    as_product_like,
    effective_inner_uprights,
    enumerate_designed,
    fixed_inner,
    inner_key,
)
from palletopt_solver.innerdesign.models import CaseDesignInputsV3
from palletopt_solver.innerdesign.paperboard import inner_outside_um
from palletopt_solver.units import q

CALIPER_UM = q(0.457)


def _base() -> dict:
    """A full v3 request (shape borrowed from `test_models.py`'s
    fixtures) with a Designed inner, criterion-1 product (100x50x200mm)
    and default (1,1,1mm) inner clearance."""
    return {
        "schema_version": 3,
        "mode": "case_design",
        "product": {
            "name": "",
            "length_mm": 100.0,
            "width_mm": 50.0,
            "height_mm": 200.0,
            "weight_kg": 0.5,
            "allowed_upright": ["H"],
        },
        "clearance": {"length_mm": 0.0, "width_mm": 0.0, "height_mm": 0.0},
        "case": {
            "style": "rsc",
            "board": {
                "key": "c",
                "name": "C flute single wall",
                "caliper_mm": 4.0,
                "grammage_gsm": 481.6,
            },
            "allowances": None,
            "blank": {"joint_mm": 35.0, "flap_gap_mm": 3.0},
            "dividers": {"enabled": False, "thickness_mm": 2.0, "grammage_gsm": 400.0},
            "rounding_mm": 1.0,
            "allowed_upright": ["H"],
        },
        "sizing": {"kind": "search", "counts": [12]},
        "limits": {
            "max_inside_mm": {"length": None, "width": None, "height": None},
            "max_case_gross_kg": None,
            "warn_case_gross_kg": 23.0,
            "max_aspect_ratio": None,
        },
        "library_cases": [],
        "pallet": {
            "name": "GMA 48x40 in",
            "length_mm": 1219.2,
            "width_mm": 1016.0,
            "height_mm": 152.4,
            "weight_kg": 21.8,
        },
        "constraints": {
            "max_load_height_mm": 1524.0,
            "max_gross_weight_kg": 997.9032,
            "max_overhang_mm": {"length": 0.0, "width": 0.0},
            "max_underhang_mm": {"length": None, "width": None},
            "max_layers": None,
        },
        "inner": {
            "style": "rte",
            "board": {
                "key": "sbs-18",
                "name": "SBS 18 pt",
                "caliper_mm": 0.457,
                "grammage_gsm": 396.0,
                "derived": False,
            },
            "blank": {"glue_mm": 15.0, "tuck_mm": 15.0},
            "clearance_mm": {"length": 1.0, "width": 1.0, "height": 1.0},
            "allowed_upright": ["H", "W", "L"],
            "sizing": {"kind": "designed", "units_per_inner": [6]},
        },
    }


def _inputs(*, product: dict | None = None, inner: dict | None = None) -> CaseDesignInputsV3:
    data = copy.deepcopy(_base())
    if product is not None:
        data["product"].update(product)
    if inner is not None:
        data["inner"].update(inner)
    return CaseDesignInputsV3.model_validate(data)


# --- fixed_inner: Review Focus 1 (exact-fit inclusive) ---------------------


def test_fixed_inner_exact_fit_inclusive():
    """3x2x1 of 100x50x200mm, clearance 1mm -> inside 301x101x201mm
    exactly; integer-micron flooring keeps the boundary inclusive (fits
    3, not 2) -- the criterion-1 Fixed inner."""
    inputs = _inputs(
        inner={
            "sizing": {
                "kind": "fixed",
                "basis": "inside",
                "dims_mm": {"length": 301, "width": 101, "height": 201},
                "units": 6,
            }
        }
    )
    shape = fixed_inner(inputs)
    assert shape is not None
    assert shape.source == "fixed"
    assert shape.units == 6
    assert shape.grid == (3, 2, 1)
    assert shape.derived.inside == (301000, 101000, 201000)
    assert shape.derived.outside == (301914, 101914, 201914)


def test_fixed_inner_outside_basis_reproduces_inside():
    """An outside basis of exactly inside + 2*457um reproduces the inside."""
    inputs = _inputs(
        inner={
            "sizing": {
                "kind": "fixed",
                "basis": "outside",
                "dims_mm": {"length": 301.914, "width": 101.914, "height": 201.914},
                "units": 6,
            }
        }
    )
    shape = fixed_inner(inputs)
    assert shape is not None
    assert shape.derived.inside == (301000, 101000, 201000)
    assert shape.grid == (3, 2, 1)


def test_fixed_outside_basis_non_positive_axis_returns_none():
    """An outside box of 1mm with a 3mm caliper (2t = 6mm) leaves a
    non-positive inside on every axis."""
    inputs = _inputs(
        inner={
            "board": {
                "key": "sbs-18",
                "name": "SBS 18 pt",
                "caliper_mm": 3.0,
                "grammage_gsm": 396.0,
                "derived": False,
            },
            "sizing": {
                "kind": "fixed",
                "basis": "outside",
                "dims_mm": {"length": 1.0, "width": 1.0, "height": 1.0},
                "units": 1,
            },
        }
    )
    assert fixed_inner(inputs) is None


def test_fixed_inner_product_too_big_returns_none():
    """A box exactly the product's own size holds only 1 unit; 6 is
    asked for, so no orientation reaches `units` and the result is
    `None` (`INNER_DOES_NOT_FIT`)."""
    inputs = _inputs(
        inner={
            "sizing": {
                "kind": "fixed",
                "basis": "inside",
                "dims_mm": {"length": 100, "width": 50, "height": 200},
                "units": 6,
            }
        }
    )
    assert fixed_inner(inputs) is None


def test_fixed_inner_keeps_entered_box_with_slack():
    """R2 repro (fix round 1): a Fixed inside box with slack beyond the
    tight pack for its chosen grid keeps the user's entered box in
    `derived.inside`/`outside`, not the product grid's tight-packed
    dims. 350x150x250mm holds 6 of 100x50x200mm @ 1mm clearance with
    room to spare (the tight pack is 301x101x201mm)."""
    inputs = _inputs(
        inner={
            "sizing": {
                "kind": "fixed",
                "basis": "inside",
                "dims_mm": {"length": 350, "width": 150, "height": 250},
                "units": 6,
            }
        }
    )
    shape = fixed_inner(inputs)
    assert shape is not None
    assert shape.units == 6
    # Grid is the max count >= units; length(350) >= width(150) already,
    # so fix_axes is a no-op here.
    assert shape.grid == (3, 2, 1)
    assert shape.derived.inside == (350000, 150000, 250000)
    t2 = 2 * CALIPER_UM
    assert shape.derived.outside == (350000 + t2, 150000 + t2, 250000 + t2)


def test_fixed_inner_outside_basis_keeps_entered_box_with_slack():
    """Same R2 repro via an outside basis: outside = inside + 2t for the
    same slack box, so `box_inside` resolves to the same entered-box
    dims and the fix must keep them (not the tight pack)."""
    inputs = _inputs(
        inner={
            "sizing": {
                "kind": "fixed",
                "basis": "outside",
                "dims_mm": {"length": 350.914, "width": 150.914, "height": 250.914},
                "units": 6,
            }
        }
    )
    shape = fixed_inner(inputs)
    assert shape is not None
    assert shape.units == 6
    assert shape.grid == (3, 2, 1)
    assert shape.derived.inside == (350000, 150000, 250000)
    t2 = 2 * CALIPER_UM
    assert shape.derived.outside == (350000 + t2, 150000 + t2, 250000 + t2)


# --- fixed_inner: Review Focus 2 (R3, empty effective-upright filter) ------


def test_fixed_inner_returns_none_when_every_qualifying_orientation_has_no_upright():
    """R3 repro: product allowed [H, L], inner allowed [W], box inside
    2000x100x410mm, units 36. The only two orientations reaching grid
    count >= 36 (('L','W','H') count 38, ('H','W','L') count 36) both
    have an empty effective inner-upright set for this allowed
    combination, so `fixed_inner` must return `None`
    (`INNER_DOES_NOT_FIT`), not a shape with `allowed_upright == ()`."""
    inputs = _inputs(
        product={"allowed_upright": ["H", "L"]},
        inner={
            "allowed_upright": ["W"],
            "sizing": {
                "kind": "fixed",
                "basis": "inside",
                "dims_mm": {"length": 2000, "width": 100, "height": 410},
                "units": 36,
            },
        },
    )
    assert fixed_inner(inputs) is None


def test_fixed_inner_picks_smaller_count_orientation_with_allowed_upright():
    """R3: among orientations reaching grid count >= units, the one with
    the largest *raw* count can have an empty effective upright set and
    must be skipped in favor of a smaller-count orientation that does
    have one. Box inside 300x150x350mm, product 100x50x200mm allowed
    [H, L], inner allowed [W], units 5:
    - ('H','W','L') count 6 (the largest) -> effective upright () -> skipped.
    - ('L','W','H') count 4 -> below units -> skipped.
    - ('W','L','H') count 5 -> effective upright ('W',) -> the only
      qualifying orientation, so it is chosen despite the lower count.
    """
    inputs = _inputs(
        product={"allowed_upright": ["H", "L"]},
        inner={
            "allowed_upright": ["W"],
            "sizing": {
                "kind": "fixed",
                "basis": "inside",
                "dims_mm": {"length": 300, "width": 150, "height": 350},
                "units": 5,
            },
        },
    )
    shape = fixed_inner(inputs)
    assert shape is not None
    assert shape.units == 5
    assert shape.grid == (5, 1, 1)
    assert shape.product_axes == ("W", "L", "H")
    assert shape.allowed_upright == ("W",)


# --- enumerate_designed: Review Focus 2 (cube product/inner dedup) ---------


def test_cube_product_inner_dedup():
    inputs = _inputs(
        product={
            "length_mm": 100.0,
            "width_mm": 100.0,
            "height_mm": 100.0,
            "allowed_upright": ["H", "W", "L"],
        },
        inner={"allowed_upright": ["H", "W", "L"], "sizing": {"kind": "designed", "units_per_inner": [6]}},
    )
    _raw, shapes, dropped = enumerate_designed(inputs)
    assert dropped == {}

    # Brute force (independent of I3's dedup/canonicalization logic):
    # a cube product has one orientation and symmetric clearance, so the
    # distinct outside triples are exactly the ordered factorizations of
    # 6 canonicalized by sorting the two horizontal counts.
    clearance_um = (q(1.0), q(1.0), q(1.0))
    p_um = q(100.0)
    expected_outside: set[tuple[int, int, int]] = set()
    for nx, ny, nz in ordered_factorizations(6):
        if ny > nx:
            nx, ny = ny, nx
        inside = (nx * p_um + clearance_um[0], ny * p_um + clearance_um[1], nz * p_um + clearance_um[2])
        expected_outside.add(inner_outside_um(inside, CALIPER_UM))

    actual_outside = [shape.derived.outside for shape in shapes]
    assert set(actual_outside) == expected_outside
    assert len(actual_outside) == len(set(actual_outside))  # no two shapes share outside dims
    assert len(shapes) == len(expected_outside)


# --- effective_inner_uprights -----------------------------------------------


def test_effective_inner_uprights_single_product_upright():
    # product allowed H only; inner product_axes (L, W, H) (product H on
    # inner z); inner allows all three -> only H survives.
    assert effective_inner_uprights(("L", "W", "H"), ["H"], ["H", "W", "L"]) == ("H",)


def test_effective_inner_uprights_computed_by_hand():
    # product allowed H, W; inner product_axes (H, L, W) (product H on
    # inner x, L on inner y, W on inner z); inner allows all three.
    # Inner upright H -> vertical axis z -> product_axes[2] = "W" -> allowed.
    # Inner upright W -> vertical axis y -> product_axes[1] = "L" -> not allowed.
    # Inner upright L -> vertical axis x -> product_axes[0] = "H" -> allowed.
    assert effective_inner_uprights(("H", "L", "W"), ["H", "W"], ["H", "W", "L"]) == ("H", "L")


# --- enumerate_designed: dropped NO_ALLOWED_INNER_UPRIGHT -------------------


def test_enumerate_designed_drops_shape_with_no_allowed_upright():
    """Product allows H, W; inner allows only L. The 4 raw (orientation)
    combinations for units_per_inner=[1] canonicalize to 2 distinct
    shapes; the one whose only candidate upright (L) ends up on a
    product face outside {H, W} is dropped."""
    inputs = _inputs(
        product={"allowed_upright": ["H", "W"]},
        inner={"allowed_upright": ["L"], "sizing": {"kind": "designed", "units_per_inner": [1]}},
    )
    raw, shapes, dropped = enumerate_designed(inputs)
    assert raw == 4
    assert dropped == {"NO_ALLOWED_INNER_UPRIGHT": 1}
    assert len(shapes) == 1
    assert shapes[0].allowed_upright == ("L",)
    assert shapes[0].product_axes == ("H", "L", "W")


# --- inner_key: §5.1 format --------------------------------------------------


def test_inner_key_matches_spec_format_on_criterion1():
    params = InnerKeyParams(
        style="rte", board_key="sbs-18", caliper_um=CALIPER_UM, glue_um=15000, tuck_um=15000
    )
    key = inner_key(params, (1000, 1000, 1000), (301914, 101914, 201914), 6, ("H", "W", "L"))
    assert key == "inner|rte|sbs-18|457|15000,15000|1000,1000,1000|301914x101914x201914|6|HWL"


def test_inner_key_sorts_uprights_regardless_of_input_order():
    params = InnerKeyParams(
        style="rte", board_key="sbs-18", caliper_um=CALIPER_UM, glue_um=15000, tuck_um=15000
    )
    key_a = inner_key(params, (0, 0, 0), (1, 1, 1), 1, ("L", "H"))
    key_b = inner_key(params, (0, 0, 0), (1, 1, 1), 1, ("H", "L"))
    assert key_a == key_b
    assert key_a.endswith("|HL")


# --- as_product_like ---------------------------------------------------------


def test_as_product_like_uses_outside_gross_and_effective_uprights():
    inputs = _inputs(
        inner={
            "sizing": {
                "kind": "fixed",
                "basis": "inside",
                "dims_mm": {"length": 301, "width": 101, "height": 201},
                "units": 6,
            }
        }
    )
    shape = fixed_inner(inputs)
    assert shape is not None
    like = as_product_like(shape)
    assert isinstance(like, ProductLike)
    assert like.dims_um == shape.derived.outside
    assert like.weight_mg == shape.derived.gross_mg
    assert like.allowed_upright == shape.allowed_upright
    assert like.volume_um3 == shape.derived.outside[0] * shape.derived.outside[1] * shape.derived.outside[2]
