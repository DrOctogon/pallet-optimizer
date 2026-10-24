"""Inner-carton enumeration (Designed), fixed-inner fit, and inner
orientation composition (spec §4.3, §4.5, §5.1 steps 1-2; task I3).

Consumes I1 (`innerdesign.models`), I2 (`innerdesign.paperboard`) and
`casedesign.arrange`'s pure arrangement primitives
(`ordered_factorizations`, `product_orientations`, `fixed_counts`,
`fix_axes`, `inside_for`, `allowed_case_uprights`), never reimplementing
any of them. Produces the `InnerShape` the case-level sweep (I5,
`innerdesign.sweep`) packs through `casedesign.sweep.case_stage` as a
`ProductLike` (`as_product_like`).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

from palletopt_solver.casedesign.arrange import (
    Orientation,
    allowed_case_uprights,
    fix_axes,
    fixed_counts,
    inside_for,
    ordered_factorizations,
    product_orientations,
)
from palletopt_solver.casedesign.sweep import ProductLike
from palletopt_solver.innerdesign.paperboard import DerivedInner, derive_inner, inner_inside_from_outside_um
from palletopt_solver.models import Upright
from palletopt_solver.units import q, qw

if TYPE_CHECKING:
    from palletopt_solver.innerdesign.models import CaseDesignInputsV3, InnerSpec

# §4.4: "no dividers in inners".
_NO_DIVIDER_UM = 0


@dataclass(frozen=True)
class InnerShape:
    """One deduped inner carton shape: either the single Fixed inner
    (§4.5) or one Designed shape surviving §5.1 step 2's dedup."""

    key: str
    source: Literal["fixed", "designed"]
    units: int
    grid: tuple[int, int, int]
    product_axes: tuple[str, str, str]
    derived: DerivedInner
    allowed_upright: tuple[Upright, ...]
    inner_fill: float


@dataclass(frozen=True)
class InnerKeyParams:
    """The inner-spec fields `inner_key` needs, held apart from the
    arrangement-specific arguments (clearance, outside dims, units,
    uprights) that vary per shape."""

    style: str
    board_key: str
    caliper_um: int
    glue_um: int
    tuck_um: int


def inner_key(
    spec_params: InnerKeyParams,
    clearance_um: tuple[int, int, int],
    outside_um: tuple[int, int, int],
    units: int,
    uprights: Sequence[Upright],
) -> str:
    """§5.1 step 2's string form: `"inner|<style>|<board>|<caliper_um>|
    <glue_um>,<tuck_um>|<cx_um>,<cy_um>,<cz_um>|<L_um>x<W_um>x<H_um>|
    <units>|<sorted uprights>"`.

    `uprights` is sorted into H, W, L order (same convention as
    `casedesign.arrange.canonical_key`), so callers passing the same set
    in a different order still get an identical key.
    """
    cx, cy, cz = clearance_um
    length_um, width_um, height_um = outside_um
    sorted_uprights = sorted(uprights, key=("H", "W", "L").index)
    uprights_part = "".join(sorted_uprights)
    return (
        f"inner|{spec_params.style}|{spec_params.board_key}|{spec_params.caliper_um}|"
        f"{spec_params.glue_um},{spec_params.tuck_um}|{cx},{cy},{cz}|"
        f"{length_um}x{width_um}x{height_um}|{units}|{uprights_part}"
    )


def effective_inner_uprights(
    product_axes: Orientation,
    product_allowed: Sequence[Upright],
    inner_allowed: Sequence[Upright],
) -> tuple[Upright, ...]:
    """§4.3's "inner in the case" rule, Phase 2's own orientation rule
    composed one level up: an inner upright `u` is allowed iff `u` is in
    `inner_allowed` and the product dimension that ends up vertical
    (via `product_axes`, the product's orientation inside the inner) is
    in `product_allowed`. Identical in shape to
    `casedesign.arrange.allowed_case_uprights` (case upright <- inner
    upright, product-in-case orientation <- product-in-inner
    orientation), reused rather than reimplemented.
    """
    return allowed_case_uprights(product_axes, product_allowed, inner_allowed)


def _inner_fill(units: int, product_dims_um: tuple[int, int, int], inside_um: tuple[int, int, int]) -> float:
    """§5.3: `inner_fill = units * product volume / inner inside volume`."""
    product_volume = product_dims_um[0] * product_dims_um[1] * product_dims_um[2]
    inside_volume = inside_um[0] * inside_um[1] * inside_um[2]
    if inside_volume <= 0:
        return 0.0
    return round(units * product_volume / inside_volume, 6)


def _key_params(inner: InnerSpec) -> InnerKeyParams:
    return InnerKeyParams(
        style=inner.style,
        board_key=inner.board.key,
        caliper_um=q(inner.board.caliper_mm),
        glue_um=q(inner.blank.glue_mm),
        tuck_um=q(inner.blank.tuck_mm),
    )


def _clearance_um(inner: InnerSpec) -> tuple[int, int, int]:
    return (q(inner.clearance_mm.length), q(inner.clearance_mm.width), q(inner.clearance_mm.height))


def enumerate_designed(inputs: CaseDesignInputsV3) -> tuple[int, list[InnerShape], dict[str, int]]:
    """§5.1 step 2's Designed path: for each `u` in
    `inner.sizing.units_per_inner`, each ordered factorization
    `nx*ny*nz == u`, each allowed product orientation: derive the
    inner, fix axes, canonicalize (dedup by `inner_key`, first in
    enumeration order -- `u` ascending, `nx` ascending, `ny` ascending,
    `nz` ascending, orientation index ascending -- wins). A distinct
    shape whose effective inner uprights come back empty is dropped and
    counted under `NO_ALLOWED_INNER_UPRIGHT` (§4.3).

    Returns `(raw_count, shapes, dropped)`: `raw_count` is every
    `(u, nx, ny, nz, orientation)` combination before dedup; `shapes`
    are the surviving distinct `InnerShape`s in dedup order; `dropped`
    counts shapes removed after dedup, by reason.
    """
    inner = inputs.inner
    assert inner is not None and inner.sizing.kind == "designed"
    product = inputs.product

    product_dims_um = (q(product.length_mm), q(product.width_mm), q(product.height_mm))
    unit_mg = qw(product.weight_kg)
    clearance_um = _clearance_um(inner)
    key_params = _key_params(inner)

    orientations = product_orientations(product_dims_um, product.allowed_upright)
    axis_value = {"L": product_dims_um[0], "W": product_dims_um[1], "H": product_dims_um[2]}

    raw_count = 0
    kept: dict[str, InnerShape] = {}
    order: list[str] = []
    for units in sorted(set(inner.sizing.units_per_inner)):
        for nxyz in ordered_factorizations(units):
            for orientation in orientations:
                raw_count += 1
                p_um = (axis_value[orientation[0]], axis_value[orientation[1]], axis_value[orientation[2]])
                inside = inside_for(nxyz, p_um, clearance_um, _NO_DIVIDER_UM)
                fixed_nxyz, fixed_orientation, fixed_inside = fix_axes(nxyz, orientation, inside)
                derived = derive_inner(
                    fixed_inside,
                    units,
                    unit_mg,
                    inner.style,
                    key_params.caliper_um,
                    inner.board.grammage_gsm,
                    key_params.glue_um,
                    key_params.tuck_um,
                )
                effective = effective_inner_uprights(
                    fixed_orientation, product.allowed_upright, inner.allowed_upright
                )
                key = inner_key(key_params, clearance_um, derived.outside, units, effective)
                if key in kept:
                    continue
                shape = InnerShape(
                    key=key,
                    source="designed",
                    units=units,
                    grid=fixed_nxyz,
                    product_axes=fixed_orientation,
                    derived=derived,
                    allowed_upright=effective,
                    inner_fill=_inner_fill(units, product_dims_um, fixed_inside),
                )
                kept[key] = shape
                order.append(key)

    dropped: dict[str, int] = {}
    shapes: list[InnerShape] = []
    for key in order:
        shape = kept[key]
        if not shape.allowed_upright:
            dropped["NO_ALLOWED_INNER_UPRIGHT"] = dropped.get("NO_ALLOWED_INNER_UPRIGHT", 0) + 1
            continue
        shapes.append(shape)
    return raw_count, shapes, dropped


def fixed_inner(inputs: CaseDesignInputsV3) -> InnerShape | None:
    """§4.5: the single Fixed inner shape, or `None` for
    `INNER_DOES_NOT_FIT` (a non-positive inside axis on an outside
    basis, or no product orientation holding `units`).

    The product grid is Phase 2's Fixed-case grid (`fixed_counts`, every
    allowed product orientation, no dividers): the orientation with the
    largest grid count >= `units` wins, ties broken by orientation
    order (first checked wins). Partial fill is allowed (`units` <=
    the grid count); the shape keeps the full grid and the requested
    `units`.
    """
    inner = inputs.inner
    assert inner is not None and inner.sizing.kind == "fixed"
    sizing = inner.sizing
    product = inputs.product
    caliper_um = q(inner.board.caliper_mm)

    if sizing.basis == "outside":
        outside_box = (q(sizing.dims_mm.length), q(sizing.dims_mm.width), q(sizing.dims_mm.height))
        box_inside = inner_inside_from_outside_um(outside_box, caliper_um)
        if any(axis <= 0 for axis in box_inside):
            return None
    else:
        box_inside = (q(sizing.dims_mm.length), q(sizing.dims_mm.width), q(sizing.dims_mm.height))

    clearance_um = _clearance_um(inner)
    product_dims_um = (q(product.length_mm), q(product.width_mm), q(product.height_mm))
    axis_value = {"L": product_dims_um[0], "W": product_dims_um[1], "H": product_dims_um[2]}
    orientations = product_orientations(product_dims_um, product.allowed_upright)

    units = sizing.units
    best: tuple[int, Orientation, tuple[int, int, int], tuple[int, int, int]] | None = None
    for orientation in orientations:
        p_um = (axis_value[orientation[0]], axis_value[orientation[1]], axis_value[orientation[2]])
        nxyz = fixed_counts(box_inside, p_um, clearance_um, _NO_DIVIDER_UM)
        count = nxyz[0] * nxyz[1] * nxyz[2]
        if count < units:
            continue
        # R3: only consider orientations whose effective inner uprights
        # (computed on the box-fixed orientation, since `box_inside` --
        # unlike the per-orientation tight pack -- doesn't vary with
        # `orientation`, so the fix_axes swap decision doesn't either)
        # are non-empty; the max grid count wins only among those.
        _, fixed_orientation_candidate, _ = fix_axes(nxyz, orientation, box_inside)
        if not effective_inner_uprights(
            fixed_orientation_candidate, product.allowed_upright, inner.allowed_upright
        ):
            continue
        if best is None or count > best[0]:
            best = (count, orientation, nxyz, p_um)
    if best is None:
        return None

    _, orientation, nxyz, p_um = best
    # R2: the Fixed inner keeps the user's entered box (`box_inside`); the
    # product grid only decided orientation/grid/fit above, it never
    # re-derives the inner's dims from a tight pack.
    fixed_nxyz, fixed_orientation, fixed_inside = fix_axes(nxyz, orientation, box_inside)

    unit_mg = qw(product.weight_kg)
    key_params = _key_params(inner)
    derived = derive_inner(
        fixed_inside,
        units,
        unit_mg,
        inner.style,
        caliper_um,
        inner.board.grammage_gsm,
        key_params.glue_um,
        key_params.tuck_um,
    )
    effective = effective_inner_uprights(fixed_orientation, product.allowed_upright, inner.allowed_upright)
    key = inner_key(key_params, clearance_um, derived.outside, units, effective)

    return InnerShape(
        key=key,
        source="fixed",
        units=units,
        grid=fixed_nxyz,
        product_axes=fixed_orientation,
        derived=derived,
        allowed_upright=effective,
        inner_fill=_inner_fill(units, product_dims_um, fixed_inside),
    )


def as_product_like(shape: InnerShape) -> ProductLike:
    """§5.1 step 3: an inner shape standing in for a product, for the
    case-level sweep (`casedesign.sweep.case_stage`). Dims and volume
    are outside, weight is gross, uprights are the effective inner
    uprights.
    """
    outside = shape.derived.outside
    return ProductLike(
        dims_um=outside,
        weight_mg=shape.derived.gross_mg,
        allowed_upright=shape.allowed_upright,
        volume_um3=outside[0] * outside[1] * outside[2],
    )


__all__ = [
    "InnerKeyParams",
    "InnerShape",
    "as_product_like",
    "effective_inner_uprights",
    "enumerate_designed",
    "fixed_inner",
    "inner_key",
]
