"""Vehicle page for PDF reports (design spec §10; task A4).

`draw_vehicle_page` renders one page (plan view of the vehicle floor,
pallets numbered from the front wall, the door end marked, and the
vehicle/count/payload/limiting-factor text) that both `report.py`
(pallet tool, v1) and `report_case.py` (Case Designer, v2/v3) append to
their PDF when the request carries a `vehicle_load: VehicleSettings`.

Neither report trusts client-supplied vehicle numbers: the route
re-solves the vehicle load server-side, via `build_unit_load` (the
spec §6.1 "Unit-load footprint" rule, applied to the freshly solved
slice 1 `Solution`) and a fresh `load_vehicle()` call, same as the
pallet/case solve itself is never trusted from the client.

Reuses `report.py`'s `draw_key_line`, `fmt_length`, `fmt_weight`,
`fmt_pct` and `TIMES` so this page's text/number formatting can never
drift from the rest of the report (M1-M5 conventions, global-constraints.md).
"""

from types import SimpleNamespace

from palletopt_solver import Pallet, Solution
from palletopt_solver.vehicle import (
    LoadResult,
    Placement,
    UnitLoad,
    VehicleLoadInputs,
    VehicleLoadResult,
    load_vehicle,
)
from reportlab.graphics import renderPDF
from reportlab.graphics.shapes import Drawing, Line, Rect, String
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, letter
from reportlab.pdfgen import canvas

from .models import VehicleSettings
from .report import TIMES, draw_key_line, fmt_length, fmt_pct, fmt_weight

# §10 (verbatim, like report_case.py's COMPRESSION_NOTE): weight distribution
# and axle loads are out of scope for this phase.
AXLE_NOTE = "Weight distribution and axle loads: not assessed (planned for a later phase)"
PLAN_CAPTION = "Plan view \u2014 pallets numbered from the front wall; door end marked"

# Mirrors `palletopt_solver.vehicle.models.UnitLoad`'s field bounds
# (footprint sides 300..5,000 mm, height 1..4,500 mm) so `build_unit_load`
# can reject an out-of-range solved footprint/height in plain words
# *before* constructing `UnitLoad` (which would otherwise raise a bare
# `pydantic.ValidationError`, not this app's controlled error shape).
_FOOTPRINT_MIN_MM = 300
_FOOTPRINT_MAX_MM = 5000
_HEIGHT_MIN_MM = 1
_HEIGHT_MAX_MM = 4500


class UnitLoadOutOfVehicleBoundsError(ValueError):
    """Raised by `build_unit_load` when a freshly solved pallet/case
    footprint or height is outside the vehicle-load schema's `UnitLoad`
    bounds (e.g. a legal >5,000 mm pallet/case, which slice 1 allows up to
    20,000 mm). Routes catch this and return a 422 at
    `loc = ["body", "vehicle_load"]` with `str(exc)` as the message,
    instead of letting pydantic's `UnitLoad(...)` construction raise an
    uncontrolled 500.
    """


def _fmt_mm(value_mm: float) -> str:
    return f"{value_mm:,.0f}"


def _check_unit_load_bounds(length_mm: float, width_mm: float, height_mm: float) -> None:
    footprint_ok = (
        _FOOTPRINT_MIN_MM <= length_mm <= _FOOTPRINT_MAX_MM
        and _FOOTPRINT_MIN_MM <= width_mm <= _FOOTPRINT_MAX_MM
    )
    height_ok = _HEIGHT_MIN_MM <= height_mm <= _HEIGHT_MAX_MM
    if footprint_ok and height_ok:
        return
    raise UnitLoadOutOfVehicleBoundsError(
        f"This pallet load is {_fmt_mm(length_mm)} {TIMES} {_fmt_mm(width_mm)} {TIMES} "
        f"{_fmt_mm(height_mm)} mm; vehicle loading supports {_FOOTPRINT_MIN_MM:,}\u2013"
        f"{_FOOTPRINT_MAX_MM:,} mm on each side and up to {_HEIGHT_MAX_MM:,} mm tall."
    )


def build_unit_load(key: str, pallet: Pallet, solution: Solution, units: int) -> UnitLoad:
    """Spec §6.1 "Unit-load footprint": a vehicle-load `UnitLoad` built from
    a freshly solved slice 1 `Solution`, for a PDF report's optional
    vehicle page. Shared by `report.py` (pallet tool; `units =
    solution.cases_per_pallet`) and `report_case.py` (Case Designer;
    `units = candidate.units_per_pallet`).

    Validates the solved dims against `UnitLoad`'s own bounds first
    (`_check_unit_load_bounds`) and raises `UnitLoadOutOfVehicleBoundsError`
    in plain words rather than letting `UnitLoad(...)` itself raise a bare
    `pydantic.ValidationError` for a legal, in-schema slice 1 solution
    (final-review-api.md Critical finding).
    """
    length_mm = max(pallet.length_mm, solution.load_length_mm)
    width_mm = max(pallet.width_mm, solution.load_width_mm)
    height_mm = solution.load_height_mm
    _check_unit_load_bounds(length_mm, width_mm, height_mm)
    return UnitLoad(
        key=key,
        length_mm=length_mm,
        width_mm=width_mm,
        height_mm=height_mm,
        gross_weight_kg=solution.gross_weight_kg,
        units=units,
    )


def solve_vehicle_for_report(
    settings: VehicleSettings, unit_load: UnitLoad, *, executor=None
) -> VehicleLoadResult:
    """One-load `load_vehicle()` call for `unit_load` against `settings`
    (the request's `vehicle_load`), server-side (never trusting a
    client-supplied count).
    """
    inputs = VehicleLoadInputs(
        schema_version=1,
        mode="vehicle_load",
        vehicle=settings.vehicle,
        loads=[unit_load],
        gap_mm=settings.gap_mm,
        allow_rotation=settings.allow_rotation,
    )
    return load_vehicle(inputs, executor=executor)


def _find_load_result(result: VehicleLoadResult, load: UnitLoad) -> LoadResult:
    return next(lr for lr in result.loads if lr.key == load.key)


def vehicle_page_lines(
    result: VehicleLoadResult, load: UnitLoad, settings: VehicleSettings, unit_system: str
) -> list[str]:
    """Every text string the vehicle page draws, except the live date
    (there is none on this page). Used by tests to assert the required
    content (spec §10: vehicle/door dims, count, units per vehicle,
    payload used, limiting factor, gap/rotation settings, the fixed axle
    note) without parsing a compressed PDF content stream.
    `draw_vehicle_page` draws these same strings.
    """
    load_result = _find_load_result(result, load)
    vehicle = settings.vehicle
    lines = [
        "Vehicle load",
        f"{vehicle.name} \u2014 {fmt_length(vehicle.inside_mm.length, unit_system)} {TIMES} "
        f"{fmt_length(vehicle.inside_mm.width, unit_system)} {TIMES} "
        f"{fmt_length(vehicle.inside_mm.height, unit_system)}",
        f"Door: {fmt_length(vehicle.door_mm.width, unit_system)} {TIMES} "
        f"{fmt_length(vehicle.door_mm.height, unit_system)}",
        f"Gap: {fmt_length(settings.gap_mm, unit_system)}; "
        f"Rotation: {'allowed' if settings.allow_rotation else 'off'}",
    ]
    if load_result.count == 0:
        lines.append(f"Count: 0 pallets ({load_result.reason or 'no fit'})")
    else:
        lines.append(
            f"{load_result.count} pallets \u00b7 {load.units} units each \u00b7 "
            f"{load_result.units_per_vehicle} units per vehicle \u00b7 payload used "
            f"{fmt_weight(load_result.payload_used_kg, unit_system)} of "
            f"{fmt_weight(vehicle.max_payload_kg, unit_system)} "
            f"({fmt_pct(load_result.payload_used_frac)}) \u00b7 limited by {load_result.limiting}"
        )
    lines.append(PLAN_CAPTION)
    lines.append(AXLE_NOTE)
    return lines


def _vehicle_plan_drawing(
    placements: list[Placement], inside_length_mm: float, inside_width_mm: float, box_w: float, box_h: float
) -> Drawing:
    """A `Drawing` scaled to `(box_w, box_h)`: dashed vehicle-floor
    outline, a marked door end (the far wall from x=0, per the wire
    format's "x from the front wall toward the door"), and one numbered
    rect per placement, numbered 1..N from the front wall (x ascending,
    ties by y).
    """
    margin = 10.0
    span_x = max(inside_length_mm, 1.0)
    span_y = max(inside_width_mm, 1.0)
    scale = min((box_w - 2 * margin) / span_x, (box_h - 2 * margin) / span_y)

    def tx(mm: float) -> float:
        return margin + mm * scale

    def ty(mm: float) -> float:
        return margin + mm * scale

    drawing = Drawing(box_w, box_h)
    drawing.add(
        Rect(
            tx(0.0),
            ty(0.0),
            inside_length_mm * scale,
            inside_width_mm * scale,
            fillColor=None,
            strokeColor=colors.black,
            strokeDashArray=[3, 2],
        )
    )

    door_x = tx(inside_length_mm)
    drawing.add(Line(door_x, ty(0.0), door_x, ty(inside_width_mm), strokeColor=colors.black, strokeWidth=1.5))
    drawing.add(
        String(
            door_x,
            ty(inside_width_mm) + 2.0,
            "Door",
            fontName="Helvetica",
            fontSize=7.0,
            fillColor=colors.black,
            textAnchor="end",
        )
    )
    drawing.add(
        String(
            tx(0.0),
            ty(inside_width_mm) + 2.0,
            "Front wall",
            fontName="Helvetica",
            fontSize=7.0,
            fillColor=colors.black,
        )
    )

    ordered = sorted(placements, key=lambda p: (p.x_mm, p.y_mm))
    for i, p in enumerate(ordered, start=1):
        drawing.add(
            Rect(
                tx(p.x_mm),
                ty(p.y_mm),
                p.dx_mm * scale,
                p.dy_mm * scale,
                fillColor=None,
                strokeColor=colors.black,
            )
        )
        drawing.add(
            String(
                tx(p.x_mm + p.dx_mm / 2.0),
                ty(p.y_mm + p.dy_mm / 2.0) - 3.0,
                str(i),
                fontName="Helvetica",
                fontSize=7.0,
                fillColor=colors.black,
                textAnchor="middle",
            )
        )
    return drawing


def draw_vehicle_page(
    c: canvas.Canvas,
    result: VehicleLoadResult,
    load: UnitLoad,
    settings: VehicleSettings,
    unit_system: str,
) -> None:
    """Draw the vehicle page (§10) on `c`'s current (already-fresh) page:
    the caller has just called `showPage()` to start it, matching
    `report.py`/`report_case.py`'s own page-transition convention.
    """
    load_result = _find_load_result(result, load)
    lines = vehicle_page_lines(result, load, settings, unit_system)
    pagesize = letter if unit_system == "imperial" else A4
    page_w, page_h = pagesize
    margin = 40.0

    y = page_h - margin
    c.setFont("Helvetica-Bold", 16)
    c.drawString(margin, y, lines[0])
    y -= 20
    c.setFont("Helvetica", 9)
    for line in lines[1:-2]:
        c.drawString(margin, y, line)
        y -= 11
    y -= 8

    # M5 (report.py): the raw key's '|' reads like 'l' in small Helvetica;
    # `draw_key_line` draws the value in Courier. There is no `Solution`
    # here, so the "key" traced is the vehicle layout key (duck-typed:
    # `draw_key_line` only reads `.solution_key`).
    key_text = load_result.layout_key if load_result.layout_key is not None else "none"
    draw_key_line(c, margin, y, SimpleNamespace(solution_key=key_text))
    y -= 16

    box_w = page_w - 2 * margin
    box_h = page_h * 0.4
    placements = (
        result.layouts[load_result.layout_key].placements if load_result.layout_key is not None else []
    )
    drawing = _vehicle_plan_drawing(
        placements, settings.vehicle.inside_mm.length, settings.vehicle.inside_mm.width, box_w, box_h
    )
    renderPDF.draw(drawing, c, margin, y - box_h)
    c.setFont("Helvetica", 8)
    c.drawString(margin, y - box_h - 10, lines[-2])
    y -= box_h + 24

    c.setFont("Helvetica", 9)
    c.drawString(margin, margin / 2, lines[-1])
