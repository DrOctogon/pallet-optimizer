"""Independent result oracle for mixed-pallet v4 (task T1).

`check_result(inputs, result)` rebuilds every check in acceptance criterion
5 from the wire `MixedPalletResult` and its `MixedPalletInputs` alone. It is
written from the design spec only (criterion 5, §4.2 field meanings, C3
flush support, C4 crush load transfer, §5.3) -- it never imports from the
solver's mixed-pallet implementation (`stacking.py`, `layers.py`,
`plans.py`, `builds.py`, `build.py`), so a bug shared between the
implementation and this oracle sharing the same wrong assumption is
implausible.

Every wire mm/kg float is re-quantized to integer micrometres/milligrams
with `palletopt_solver.units` before any check, and every comparison is
exact (`int` or `fractions.Fraction`) -- never a float comparison -- except
the small, per-case crush tolerance (R12: `limit + number of layers above
this case's layer` mg, one rounding step per transfer), which accounts for
the double mg -> kg -> mg round trip through the wire format, not for any
imprecision in the check itself.

The oracle also recomputes the vertical stack (R13): each layer's
cumulative `z_mm` and `height_mm`, and every placement's `z_mm`/`dz_mm`
against them, so a cross-layer 3-D collision from a mis-stacked cumulative
z cannot pass even though the overlap check itself is only within a layer.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from fractions import Fraction

from palletopt_solver import units
from palletopt_solver.mixed.models import MixedPalletInputs, MixedPalletResult, PalletBuild


@dataclass(frozen=True)
class _Rect:
    """Axis-aligned rectangle in integer micrometres, deck coordinates."""

    x: int
    y: int
    dx: int
    dy: int

    def area(self) -> int:
        return self.dx * self.dy

    def overlap(self, other: _Rect) -> int:
        ox = min(self.x + self.dx, other.x + other.dx) - max(self.x, other.x)
        oy = min(self.y + self.dy, other.y + other.dy) - max(self.y, other.y)
        if ox <= 0 or oy <= 0:
            return 0
        return ox * oy


@dataclass(frozen=True)
class _CaseView:
    """One placement, re-quantized to integer µm/mg, with its SKU's rules."""

    sku_id: str
    rect: _Rect
    z: int
    dz: int
    weight_mg: int
    build_order: int
    top_only: bool
    max_load_on_top_mg: int | None


def check_result(inputs: MixedPalletInputs, result: MixedPalletResult) -> list[str]:
    """Return human-readable criterion-5 violations; an empty list is valid."""
    violations: list[str] = []

    sku_by_id = {sku.sku_id: sku for sku in inputs.skus}
    requested = {sku.sku_id: sku.qty for sku in inputs.skus}

    deck_l = units.q(inputs.pallet.length_mm)
    deck_w = units.q(inputs.pallet.width_mm)
    pallet_h_um = units.q(inputs.pallet.height_mm)
    pallet_weight_mg = units.qw(inputs.pallet.weight_kg)
    max_load_height_um = units.q_floor(inputs.constraints.max_load_height_mm)
    max_gross_mg = units.qw_floor(inputs.constraints.max_gross_weight_kg)
    min_support_ppm = round(inputs.constraints.min_support_frac * 1_000_000)

    placed_per_sku: dict[str, int] = defaultdict(int)

    for build in result.builds:
        build_violations, build_placed = _check_build(
            build,
            sku_by_id=sku_by_id,
            deck_l=deck_l,
            deck_w=deck_w,
            pallet_h_um=pallet_h_um,
            pallet_weight_mg=pallet_weight_mg,
            max_load_height_um=max_load_height_um,
            max_gross_mg=max_gross_mg,
            min_support_ppm=min_support_ppm,
        )
        violations.extend(build_violations)
        for sku_id, count in build_placed.items():
            placed_per_sku[sku_id] += count * build.copies

    # Conservation (criterion 5): requested = placed + unplaceable, per SKU,
    # using the placements actually found in `builds` -- never the result's
    # own summary fields -- as the independent source of truth for "placed".
    unplaceable_qty = {u.sku_id: u.qty for u in result.unplaceable}
    for sku_id in unplaceable_qty:
        if sku_id not in requested:
            violations.append(f"unplaceable: unknown sku_id {sku_id!r}")
    for sku_id, req in requested.items():
        placed = placed_per_sku.get(sku_id, 0)
        unplaceable = unplaceable_qty.get(sku_id, 0)
        if placed + unplaceable != req:
            violations.append(
                f"conservation: sku {sku_id!r} requested {req} but placed {placed} + "
                f"unplaceable {unplaceable} = {placed + unplaceable}"
            )

    for total in result.sku_totals:
        req = requested.get(total.sku_id)
        if req is None:
            violations.append(f"sku_totals: unknown sku_id {total.sku_id!r}")
            continue
        if total.requested != req:
            violations.append(
                f"sku_totals: sku {total.sku_id!r} reports requested {total.requested}, input qty is {req}"
            )
        if total.placed + total.unplaceable != total.requested:
            violations.append(
                f"sku_totals: sku {total.sku_id!r} placed {total.placed} + "
                f"unplaceable {total.unplaceable} != requested {total.requested}"
            )

    return violations


def _check_build(
    build: PalletBuild,
    *,
    sku_by_id: dict,
    deck_l: int,
    deck_w: int,
    pallet_h_um: int,
    pallet_weight_mg: int,
    max_load_height_um: int,
    max_gross_mg: int,
    min_support_ppm: int,
) -> tuple[list[str], dict[str, int]]:
    """Criterion-5 checks for one build's layer sequence (once; `copies` is
    not a factor here -- every physical copy shares the same geometry)."""
    tag = build.build_id
    violations: list[str] = []
    placed: dict[str, int] = defaultdict(int)

    layers: list[list[_CaseView]] = []
    for layer in build.layers:
        cases: list[_CaseView] = []
        for p in layer.placements:
            sku = sku_by_id.get(p.sku_id)
            if sku is None:
                violations.append(f"{tag}: invented case for unknown sku_id {p.sku_id!r}")
                weight_mg, top_only, crush_mg = 0, False, None
            else:
                placed[p.sku_id] += 1
                weight_mg = units.qw(sku.weight_kg)
                top_only = sku.top_only
                crush_mg = (
                    units.qw_floor(sku.max_load_on_top_kg) if sku.max_load_on_top_kg is not None else None
                )
            rect = _Rect(units.q(p.x_mm), units.q(p.y_mm), units.q(p.dx_mm), units.q(p.dy_mm))
            cases.append(
                _CaseView(
                    sku_id=p.sku_id,
                    rect=rect,
                    z=units.q(p.z_mm),
                    dz=units.q(p.dz_mm),
                    weight_mg=weight_mg,
                    build_order=p.build_order,
                    top_only=top_only,
                    max_load_on_top_mg=crush_mg,
                )
            )
        layers.append(cases)

    violations.extend(_check_overlap_and_deck(tag, layers, deck_l, deck_w))
    violations.extend(_check_support(tag, layers, min_support_ppm))
    violations.extend(_check_top_only(tag, layers))
    violations.extend(_check_crush(tag, layers))
    violations.extend(_check_density(tag, build, layers))
    violations.extend(
        _check_height_and_gross(tag, layers, pallet_h_um, pallet_weight_mg, max_load_height_um, max_gross_mg)
    )
    violations.extend(_check_build_order(tag, layers))
    violations.extend(_check_vertical_stack(tag, build, layers, pallet_h_um))

    return violations, dict(placed)


def _flush_cases(layer: list[_CaseView]) -> list[_CaseView]:
    """C3: a case is flush iff its quantized height equals the layer's
    tallest quantized case height; only flush cases of a layer support (or
    receive crush load from) the layer above."""
    if not layer:
        return []
    max_dz = max(c.dz for c in layer)
    return [c for c in layer if c.dz == max_dz]


def _check_overlap_and_deck(tag: str, layers: list[list[_CaseView]], deck_l: int, deck_w: int) -> list[str]:
    violations: list[str] = []
    for li, cases in enumerate(layers):
        for case in cases:
            r = case.rect
            if r.x < 0 or r.y < 0 or r.x + r.dx > deck_l or r.y + r.dy > deck_w:
                violations.append(
                    f"{tag} layer {li}: {case.sku_id} case out of deck "
                    f"(x={r.x} y={r.y} dx={r.dx} dy={r.dy} µm, deck {deck_l}x{deck_w} µm)"
                )
        for i in range(len(cases)):
            for j in range(i + 1, len(cases)):
                ov = cases[i].rect.overlap(cases[j].rect)
                if ov > 0:
                    violations.append(
                        f"{tag} layer {li}: {cases[i].sku_id} and {cases[j].sku_id} "
                        f"placements overlap by {ov} µm²"
                    )
    return violations


def _check_support(tag: str, layers: list[list[_CaseView]], min_support_ppm: int) -> list[str]:
    """C3: every case on layer >= 1 needs >= min_support_frac of its
    footprint over the flush-topped cases of the layer below; the deck
    supports layer 0 fully (nothing to check there)."""
    violations: list[str] = []
    for li in range(1, len(layers)):
        flush_below = _flush_cases(layers[li - 1])
        for case in layers[li]:
            area = case.rect.area()
            if area == 0:
                continue
            supported_area = sum(f.rect.overlap(case.rect) for f in flush_below)
            if supported_area * 1_000_000 < area * min_support_ppm:
                violations.append(
                    f"{tag} layer {li}: {case.sku_id} case is only "
                    f"{supported_area / area:.4f} supported by flush cases below "
                    f"(needs >= {min_support_ppm / 1_000_000:.4f})"
                )
    return violations


def _check_top_only(tag: str, layers: list[list[_CaseView]]) -> list[str]:
    """Criterion 5: a top-only SKU appears only in the top layer of its pallet."""
    positions = {li for li, cases in enumerate(layers) for case in cases if case.top_only}
    if positions and positions != {len(layers) - 1}:
        return [
            f"{tag}: top-only sku case(s) found outside the build's topmost layer "
            f"(found in layer(s) {sorted(positions)} of {len(layers)})"
        ]
    return []


def _check_crush(tag: str, layers: list[list[_CaseView]]) -> list[str]:
    """C4: top-down overlap-proportional load transfer, recomputed with
    exact `Fraction`s, independent of the solver's own integer-mg pass."""
    if not layers:
        return []
    violations: list[str] = []
    load: list[list[Fraction]] = [[Fraction(0) for _ in layer] for layer in layers]
    for li in range(len(layers) - 2, -1, -1):
        below, above, above_load = layers[li], layers[li + 1], load[li + 1]
        flush_mask = [c.dz == max((b.dz for b in below), default=0) for c in below]
        this_load = [Fraction(0) for _ in below]
        for c, c_load in zip(above, above_load, strict=True):
            overlaps = [
                (bi, f.rect.overlap(c.rect))
                for bi, f in enumerate(below)
                if flush_mask[bi] and f.rect.overlap(c.rect) > 0
            ]
            total_overlap = sum(ov for _, ov in overlaps)
            if total_overlap == 0:
                continue
            transfer_total = Fraction(c.weight_mg) + c_load
            for bi, ov in overlaps:
                this_load[bi] += transfer_total * ov / total_overlap
        load[li] = this_load

    # R12: the double mg -> kg -> mg round trip through the wire format can
    # shift a case's weight by a fraction of a mg per transfer it passes
    # through on the way down to this case's layer; the tolerance is the
    # limit plus one mg per layer above this case's layer, never a flat
    # budget keyed off the total case count.
    n_layers = len(layers)
    for li, cases in enumerate(layers):
        layers_above = n_layers - 1 - li
        for case, case_load in zip(cases, load[li], strict=True):
            if case.max_load_on_top_mg is None:
                continue
            allowed_mg = case.max_load_on_top_mg + layers_above
            if case_load > allowed_mg:
                violations.append(
                    f"{tag} layer {li}: {case.sku_id} case carries "
                    f"{float(case_load) / 1_000_000:.6f} kg, over its max_load_on_top_kg "
                    f"limit of {case.max_load_on_top_mg / 1_000_000:.6f} kg"
                )
    return violations


def _check_density(tag: str, build: PalletBuild, layers: list[list[_CaseView]]) -> list[str]:
    """C5: layer density is non-increasing bottom-up, except top-only layers
    (`kind == "top"`), which are exempt from the ordering."""
    violations: list[str] = []
    densities: list[tuple[int, Fraction] | None] = []
    for li, (layer, cases) in enumerate(zip(build.layers, layers, strict=True)):
        if layer.kind == "top":
            densities.append(None)
            continue
        area = sum(c.rect.area() for c in cases)
        weight = sum(c.weight_mg for c in cases)
        densities.append((li, Fraction(weight, area) if area > 0 else Fraction(0)))

    prev: tuple[int, Fraction] | None = None
    for entry in densities:
        if entry is None:
            continue
        if prev is not None and entry[1] > prev[1]:
            violations.append(
                f"{tag}: layer density increases from layer {prev[0]} to layer {entry[0]} "
                f"({float(prev[1]):.8f} -> {float(entry[1]):.8f} mg/µm²); must be "
                "non-increasing bottom-up"
            )
        prev = entry
    return violations


def _check_height_and_gross(
    tag: str,
    layers: list[list[_CaseView]],
    pallet_h_um: int,
    pallet_weight_mg: int,
    max_load_height_um: int,
    max_gross_mg: int,
) -> list[str]:
    """Load height and gross weight, recomputed from the placements (not
    trusted from `PalletBuild.load_height_mm` / `.gross_weight_kg`)."""
    violations: list[str] = []
    total_height_um = pallet_h_um + sum(max((c.dz for c in cases), default=0) for cases in layers)
    if total_height_um > max_load_height_um:
        violations.append(
            f"{tag}: load height {units.mm(total_height_um)} mm exceeds the "
            f"{units.mm(max_load_height_um)} mm limit"
        )
    total_weight_mg = pallet_weight_mg + sum(c.weight_mg for cases in layers for c in cases)
    if total_weight_mg > max_gross_mg:
        violations.append(
            f"{tag}: gross weight {units.kg(total_weight_mg)} kg exceeds the "
            f"{units.kg(max_gross_mg)} kg limit"
        )
    return violations


def _check_build_order(tag: str, layers: list[list[_CaseView]]) -> list[str]:
    """`build_order` is strictly increasing bottom-up (in layer, then
    emission order) and every supporting case precedes the cases it supports."""
    violations: list[str] = []
    order_seen = [case.build_order for cases in layers for case in cases]
    if sorted(order_seen) != list(range(1, len(order_seen) + 1)):
        violations.append(f"{tag}: build_order values are not a 1..N permutation: {order_seen}")
    elif order_seen != sorted(order_seen):
        violations.append(
            f"{tag}: build_order is not strictly increasing in bottom-up emission order: {order_seen}"
        )

    for li in range(1, len(layers)):
        flush_below = _flush_cases(layers[li - 1])
        for case in layers[li]:
            for f in flush_below:
                if f.rect.overlap(case.rect) > 0 and f.build_order >= case.build_order:
                    violations.append(
                        f"{tag}: supporting case (build_order {f.build_order}) does not "
                        f"precede the case it supports (build_order {case.build_order})"
                    )
    return violations


def _check_vertical_stack(
    tag: str,
    build: PalletBuild,
    layers: list[list[_CaseView]],
    pallet_h_um: int,
) -> list[str]:
    """R13: recompute the vertical stack and compare it to the wire
    `z_mm`/`height_mm` fields, so a cross-layer 3-D collision from a
    mis-stacked cumulative z cannot pass -- the overlap check above only
    ever looks within one layer's own placement list.

    - a layer's wire `z_mm` must equal the sum of the (recomputed) heights
      of the layers below it, within +/- 1 µm;
    - every placement's wire `z_mm` must equal its own layer's wire `z_mm`;
    - every placement's `dz_mm` must not exceed its layer's wire `height_mm`;
    - a layer's wire `height_mm` must equal its tallest placement's `dz_mm`;
    - the build's wire `load_height_mm` must equal the pallet height plus
      the sum of the (recomputed) layer heights.
    """
    violations: list[str] = []
    cum_um = 0
    for li, (wire_layer, cases) in enumerate(zip(build.layers, layers, strict=True)):
        wire_z_um = units.q(wire_layer.z_mm)
        wire_height_um = units.q(wire_layer.height_mm)
        if abs(wire_z_um - cum_um) > 1:
            violations.append(
                f"{tag} layer {li}: wire z_mm {units.mm(wire_z_um)} mm does not match "
                f"the cumulative height of the layers below ({units.mm(cum_um)} mm)"
            )
        recomputed_height_um = max((c.dz for c in cases), default=0)
        if wire_height_um != recomputed_height_um:
            violations.append(
                f"{tag} layer {li}: wire height_mm {units.mm(wire_height_um)} mm does not "
                f"match the tallest placement dz_mm ({units.mm(recomputed_height_um)} mm)"
            )
        for case in cases:
            if case.z != wire_z_um:
                violations.append(
                    f"{tag} layer {li}: {case.sku_id} placement z_mm {units.mm(case.z)} mm "
                    f"does not match its layer's z_mm {units.mm(wire_z_um)} mm"
                )
            if case.dz > wire_height_um:
                violations.append(
                    f"{tag} layer {li}: {case.sku_id} placement dz_mm {units.mm(case.dz)} mm "
                    f"exceeds its layer's height_mm {units.mm(wire_height_um)} mm"
                )
        cum_um += recomputed_height_um

    total_load_height_um = pallet_h_um + cum_um
    wire_load_height_um = units.q(build.load_height_mm)
    if wire_load_height_um != total_load_height_um:
        violations.append(
            f"{tag}: wire load_height_mm {units.mm(wire_load_height_um)} mm does not match "
            f"pallet height + the sum of layer heights ({units.mm(total_load_height_um)} mm)"
        )
    return violations
