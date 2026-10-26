"""Server-side PDF report generation (design spec §9).

`build_report` renders a vector PDF (ReportLab) from a freshly computed
`SolveResult`/`Solution` — it never trusts client-supplied geometry, only
the client-supplied `snapshot_png_base64` 3D capture, which is validated
separately by `decode_snapshot` so the cheap rejects happen before the
(expensive) re-solve.

Every `String` drawn explicitly sets `fontName="Helvetica"` (ReportLab
graphics shapes default to Times-Roman, which does not match the page's
Helvetica body text) and every length is rendered through `fmt_length`
so the unit-display rule (imperial never shows "mm"/"kg", metric never
shows "in"/"lb") holds inside vector drawings too, not just the page text.
"""

import binascii
import math
import re
from base64 import b64decode
from datetime import UTC, datetime
from io import BytesIO

from palletopt_solver import SOLVER_VERSION, Pallet, Placement, Solution, SolveResult
from palletopt_solver.vehicle import UnitLoad, VehicleLoadResult
from reportlab.graphics import renderPDF
from reportlab.graphics.shapes import Drawing, Group, Line, Rect, String
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, letter
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

from .models import ReportRequest

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
DATA_URL_PREFIX = "data:image/png;base64,"
MAX_SNAPSHOT_BYTES = 5 * 1024 * 1024
# Reject oversized base64 *text* before decoding it, so a malicious/huge
# payload never reaches `b64decode`. ceil(bytes * 4/3) is the base64
# expansion factor; +64 covers padding/whitespace slack.
MAX_SNAPSHOT_B64_CHARS = math.ceil(MAX_SNAPSHOT_BYTES * 4 / 3) + 64

_MM_PER_INCH = 25.4
_LB_PER_KG = 2.2046226218487757
_CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")

TIMES = "\u00d7"  # U+00D7 MULTIPLICATION SIGN (M2) — present in Helvetica WinAnsi.

FAMILY_LABELS: dict[str, str] = {
    "column": "Column",
    "two_block": "Two-block",
    "pinwheel": "Pinwheel",
    "guillotine": "Guillotine",
    "optimized": "Optimized",
}
STACK_LABELS: dict[str, str] = {"column": "Column stack", "interlock": "Interlock"}
UPRIGHT_LABELS: dict[str, str] = {"H": "Upright", "W": "On side", "L": "On end"}
NO_LAYER_B_NOTE = "All layers identical (column stack)"


class InvalidSnapshotError(Exception):
    """Raised by `decode_snapshot` for any snapshot that fails validation."""


def decode_snapshot(snapshot_png_base64: str | None) -> bytes | None:
    """Strip the optional data-URL prefix, base64-decode, and validate the
    result is a PNG no larger than `MAX_SNAPSHOT_BYTES`. Returns `None` for
    no snapshot, else the decoded PNG bytes; raises `InvalidSnapshotError`
    for anything invalid.
    """
    if snapshot_png_base64 is None:
        return None
    text = snapshot_png_base64
    if text.startswith(DATA_URL_PREFIX):
        text = text[len(DATA_URL_PREFIX) :]
    if len(text) > MAX_SNAPSHOT_B64_CHARS:
        raise InvalidSnapshotError("snapshot base64 text too long")
    try:
        decoded = b64decode(text, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise InvalidSnapshotError("snapshot is not valid base64") from exc
    if len(decoded) > MAX_SNAPSHOT_BYTES:
        raise InvalidSnapshotError("snapshot exceeds 5 MB decoded")
    if not decoded.startswith(PNG_SIGNATURE):
        raise InvalidSnapshotError("snapshot is not a PNG")
    return decoded


def _sanitize_text(text: str) -> str:
    """Strip control characters from user-supplied text before it goes into
    a PDF content stream (project_name is untrusted input).
    """
    return _CONTROL_CHARS_RE.sub("", text)


def fmt_length(value_mm: float, unit_system: str) -> str:
    if unit_system == "imperial":
        return f"{value_mm / _MM_PER_INCH:.2f} in"
    return f"{value_mm:.1f} mm"


def fmt_weight(value_kg: float, unit_system: str) -> str:
    if unit_system == "imperial":
        return f"{value_kg * _LB_PER_KG:.1f} lb"
    return f"{value_kg:.1f} kg"


def fmt_pct(fraction: float) -> str:
    return f"{fraction * 100:.1f}%"


def _clamp_overhang_display(value_mm: float) -> float:
    """Solutions carry *signed* overhang (spec §5.4: negative means the load
    sits inside the pallet edge), but every user-facing display shows
    `max(0, value)` — a negative overhang is not a meaningful "amount the
    load sticks out" to show a reader (I3). Underhang is already >= 0 and
    is unaffected.
    """
    return max(0.0, value_mm)


def human_solution_label(solution: Solution) -> str:
    """'Two-block · Column stack · Upright (H)' (M1) — matches the web
    app's FAMILY_LABELS/STACK_LABELS/UPRIGHT_LABELS dictionaries, with the
    raw upright key appended in parens since "Upright" alone is ambiguous
    with the family/stack words above it.
    """
    return (
        f"{FAMILY_LABELS[solution.family]} \u00b7 {STACK_LABELS[solution.stack_mode]} \u00b7 "
        f"{UPRIGHT_LABELS[solution.upright]} ({solution.upright})"
    )


def key_line(solution: Solution) -> str:
    """The raw solution key, kept on its own (smaller, on the page) line
    for traceability alongside the human label (M1).
    """
    return f"Key: {solution.solution_key}"


def _draw_key_line(c: canvas.Canvas, margin: float, y: float, solution: Solution) -> None:
    """Draw the 'Key: <raw key>' line (M5): the prefix in small grey
    Helvetica, the key *value* in Courier (monospace, unambiguous pipes) at
    the same size, so "L|pinwheel|interlock" never reads like
    "Llpinwheellinterlock". Shared by the slice 1 report (`build_report`)
    and the case-design report's pallet page (`report_case.build_case_report`)
    via the exported `draw_key_line` alias below, so the two pages can
    never render this line differently.
    """
    c.setFont("Helvetica", 7)
    c.setFillColor(colors.grey)
    key_prefix = "Key: "
    c.drawString(margin, y, key_prefix)
    prefix_w = c.stringWidth(key_prefix, "Helvetica", 7)
    c.setFont("Courier", 7)
    c.drawString(margin + prefix_w, y, solution.solution_key)
    c.setFillColor(colors.black)


def _input_lines(req: ReportRequest) -> list[str]:
    unit_system = req.unit_system
    pallet = req.inputs.pallet
    case = req.inputs.case
    constraints = req.inputs.constraints
    return [
        f"Case: {fmt_length(case.length_mm, unit_system)} {TIMES} {fmt_length(case.width_mm, unit_system)} "
        f"{TIMES} {fmt_length(case.height_mm, unit_system)}, {fmt_weight(case.weight_kg, unit_system)}",
        f"Pallet: {pallet.name} \u2014 {fmt_length(pallet.length_mm, unit_system)} {TIMES} "
        f"{fmt_length(pallet.width_mm, unit_system)} {TIMES} {fmt_length(pallet.height_mm, unit_system)}, "
        f"{fmt_weight(pallet.weight_kg, unit_system)}",
        f"Max load height: {fmt_length(constraints.max_load_height_mm, unit_system)}; "
        f"Max gross weight: {fmt_weight(constraints.max_gross_weight_kg, unit_system)}",
    ]


def _solution_detail_lines(solution: Solution, unit_system: str) -> list[str]:
    return [
        f"Cases per pallet: {solution.cases_per_pallet} "
        f"({solution.cases_per_layer}/layer {TIMES} {solution.layers} layers)",
        f"Load size: {fmt_length(solution.load_length_mm, unit_system)} {TIMES} "
        f"{fmt_length(solution.load_width_mm, unit_system)} {TIMES} "
        f"{fmt_length(solution.load_height_mm, unit_system)}",
        f"Gross weight: {fmt_weight(solution.gross_weight_kg, unit_system)}",
        f"Overhang: {fmt_length(_clamp_overhang_display(solution.overhang_mm.length), unit_system)} "
        f"{TIMES} {fmt_length(_clamp_overhang_display(solution.overhang_mm.width), unit_system)}; "
        f"Underhang: {fmt_length(solution.underhang_mm.length, unit_system)} {TIMES} "
        f"{fmt_length(solution.underhang_mm.width, unit_system)}",
        f"Area efficiency: {fmt_pct(solution.area_efficiency)}; "
        f"Cube efficiency: {fmt_pct(solution.cube_efficiency)}",
        f"Limiting factor: {solution.limiting_factor}",
    ]


def _side_elevation_labels(pallet: Pallet, solution: Solution, unit_system: str) -> dict[str, str]:
    """Dimension-annotation label text for the side elevation (I2): overall
    load height (pallet floor to top), pallet height, and load length —
    all through `fmt_length` like the rest of the report text (I1).
    """
    return {
        "height": f"Load height {fmt_length(solution.load_height_mm, unit_system)}",
        "pallet_height": f"Pallet height {fmt_length(pallet.height_mm, unit_system)}",
        "length": f"Load length {fmt_length(solution.load_length_mm, unit_system)}",
    }


def report_lines(req: ReportRequest, result: SolveResult, solution: Solution) -> list[str]:
    """Every text string the report draws, except the free-text project
    name and the live-generated date (both outside this function's
    control). Used by tests to assert the unit-display rule, the '×'
    convention (M2), the human solution label (M1), and the presence of
    dimension/caption text — without parsing a compressed PDF content
    stream. `build_report` draws these same strings (via the same helper
    functions), so the two can never drift apart.
    """
    del result  # not needed to produce the text, kept for a stable call signature
    unit_system = req.unit_system
    pallet = req.inputs.pallet
    lines = [
        "Inputs",
        *_input_lines(req),
        "Selected solution",
        human_solution_label(solution),
        key_line(solution),
        *_solution_detail_lines(solution, unit_system),
        "Layer A \u2014 top view",
    ]
    lines.append("Layer B \u2014 top view" if solution.layer_b else NO_LAYER_B_NOTE)
    side_labels = _side_elevation_labels(pallet, solution, unit_system)
    lines.extend(
        [side_labels["height"], side_labels["pallet_height"], side_labels["length"], "Side elevation"]
    )
    lines.append(f"Generated by Pallet Optimizer \u00b7 solver v{SOLVER_VERSION}")
    return lines


def _bbox(
    placements: list[Placement], pallet_length_mm: float, pallet_width_mm: float
) -> tuple[float, float, float, float]:
    xs = [0.0, pallet_length_mm] + [p.x_mm for p in placements] + [p.x_mm + p.dx_mm for p in placements]
    ys = [0.0, pallet_width_mm] + [p.y_mm for p in placements] + [p.y_mm + p.dy_mm for p in placements]
    return min(xs), max(xs), min(ys), max(ys)


def _top_view_drawing(
    placements: list[Placement], pallet_length_mm: float, pallet_width_mm: float, box_w: float, box_h: float
) -> Drawing:
    """A `Drawing` scaled to `(box_w, box_h)`: dashed pallet outline, solid
    case outlines; cases overhanging the pallet draw outside the outline
    (their x/y can be negative or exceed the pallet footprint).
    """
    min_x, max_x, min_y, max_y = _bbox(placements, pallet_length_mm, pallet_width_mm)
    span_x = max(max_x - min_x, 1.0)
    span_y = max(max_y - min_y, 1.0)
    margin = 10.0
    scale = min((box_w - 2 * margin) / span_x, (box_h - 2 * margin) / span_y)

    def tx(mm: float) -> float:
        return margin + (mm - min_x) * scale

    def ty(mm: float) -> float:
        return margin + (mm - min_y) * scale

    drawing = Drawing(box_w, box_h)
    drawing.add(
        Rect(
            tx(0.0),
            ty(0.0),
            pallet_length_mm * scale,
            pallet_width_mm * scale,
            fillColor=None,
            strokeColor=colors.black,
            strokeDashArray=[3, 2],
        )
    )
    for p in placements:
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
    return drawing


def build_layer_drawings(solution: Solution, pallet: Pallet, box_w: float, box_h: float) -> list[Drawing]:
    """The top-view `Drawing`s for `solution`: one (Layer A) for a column
    stack, two (Layer A, Layer B) for an interlock stack (M3/I2 coverage).
    """
    drawings = [_top_view_drawing(solution.layer_a, pallet.length_mm, pallet.width_mm, box_w, box_h)]
    if solution.layer_b:
        drawings.append(_top_view_drawing(solution.layer_b, pallet.length_mm, pallet.width_mm, box_w, box_h))
    return drawings


def _hatch_lines(x: float, y: float, w: float, h: float, spacing: float = 6.0) -> list[Line]:
    """45-degree hatch lines clipped to the rect `(x, y, w, h)` — the
    pallet block's "hatched/filled band" (I2).
    """
    lines: list[Line] = []
    n = int((w + h) / spacing) + 1
    for i in range(n):
        offset = i * spacing
        x0, y0 = x + offset, y
        x1, y1 = x, y + offset
        if x0 > x + w:
            over = x0 - (x + w)
            x0 = x + w
            y0 += over
        if y1 > y + h:
            over = y1 - (y + h)
            y1 = y + h
            x1 += over
        if x1 <= x + w and y0 <= y + h and x0 >= x and y1 >= y:
            lines.append(Line(x0, y0, x1, y1, strokeColor=colors.grey, strokeWidth=0.4))
    return lines


def _vertical_dim(x: float, y0: float, y1: float, label: str, label_offset: float) -> list:
    """A vertical dimension line with tick ends and a centred, rotated
    (reads bottom-to-top) label (I2). 7pt minimum font size (M4).
    """
    tick = 3.0
    items: list = [
        Line(x, y0, x, y1, strokeColor=colors.black, strokeWidth=0.5),
        Line(x - tick, y0, x + tick, y0, strokeColor=colors.black, strokeWidth=0.5),
        Line(x - tick, y1, x + tick, y1, strokeColor=colors.black, strokeWidth=0.5),
    ]
    mid_y = (y0 + y1) / 2.0
    text = String(
        0,
        0,
        label,
        fontName="Helvetica",
        fontSize=7.0,
        fillColor=colors.black,
        textAnchor="middle",
    )
    group = Group(text)
    group.transform = (0, 1, -1, 0, x + label_offset, mid_y)
    items.append(group)
    return items


def _horizontal_dim(y: float, x0: float, x1: float, label: str) -> list:
    """A horizontal dimension line with tick ends and a centred label
    below it (I2). 7pt minimum font size (M4)."""
    tick = 3.0
    return [
        Line(x0, y, x1, y, strokeColor=colors.black, strokeWidth=0.5),
        Line(x0, y - tick, x0, y + tick, strokeColor=colors.black, strokeWidth=0.5),
        Line(x1, y - tick, x1, y + tick, strokeColor=colors.black, strokeWidth=0.5),
        String(
            (x0 + x1) / 2.0,
            max(y - 11.0, 1.0),
            label,
            fontName="Helvetica",
            fontSize=7.0,
            fillColor=colors.black,
            textAnchor="middle",
        ),
    ]


def _side_elevation_drawing(
    layer_a: list[Placement], pallet: Pallet, solution: Solution, unit_system: str, box_w: float, box_h: float
) -> Drawing:
    """A dimensioned side elevation (spec §9, I2): the pallet drawn as a
    hatched/filled band of its height, one outlined band per layer
    boundary, and three dimension lines (overall load height, pallet
    height, load length) with tick ends and centred labels in report
    units. Reuses layer A's x-extent (which already carries any
    length-axis overhang) for the horizontal span. All labels live in
    dedicated margin columns/rows, never overlapping the drawn geometry.
    """
    min_x, max_x, _, _ = _bbox(layer_a, pallet.length_mm, pallet.width_mm)
    span_x = max(max_x - min_x, 1.0)
    total_h = max(solution.load_height_mm, 1.0)

    dim_left_w = (
        62.0  # two vertical dimension columns (overall height, pallet height) — widened for 7pt labels (M4)
    )
    dim_bottom_h = 24.0  # horizontal (length) dimension row — heightened for 7pt labels (M4)
    top_pad = 8.0
    right_pad = 8.0

    available_w = max(box_w - dim_left_w - right_pad, 10.0)
    available_h = max(box_h - dim_bottom_h - top_pad, 10.0)
    scale = min(available_w / span_x, available_h / total_h)

    x0 = dim_left_w
    y0 = dim_bottom_h

    def tx(mm: float) -> float:
        return x0 + (mm - min_x) * scale

    def ty(mm: float) -> float:
        return y0 + mm * scale

    drawing = Drawing(box_w, box_h)

    pallet_x, pallet_y = tx(0.0), ty(0.0)
    pallet_w, pallet_h = pallet.length_mm * scale, pallet.height_mm * scale
    drawing.add(
        Rect(
            pallet_x,
            pallet_y,
            pallet_w,
            pallet_h,
            fillColor=colors.Color(0, 0, 0, alpha=0.08),
            strokeColor=colors.black,
        )
    )
    for hatch in _hatch_lines(pallet_x, pallet_y, pallet_w, pallet_h):
        drawing.add(hatch)

    layers = max(solution.layers, 1)
    layer_h = (solution.load_height_mm - pallet.height_mm) / layers
    for i in range(solution.layers):
        y_mm = pallet.height_mm + i * layer_h
        drawing.add(
            Rect(
                tx(min_x),
                ty(y_mm),
                span_x * scale,
                layer_h * scale,
                fillColor=None,
                strokeColor=colors.black,
            )
        )

    labels = _side_elevation_labels(pallet, solution, unit_system)
    for item in _vertical_dim(18.0, y0, ty(total_h), labels["height"], label_offset=-10.0):
        drawing.add(item)
    for item in _vertical_dim(42.0, y0, ty(pallet.height_mm), labels["pallet_height"], label_offset=-10.0):
        drawing.add(item)
    for item in _horizontal_dim(12.0, tx(min_x), tx(max_x), labels["length"]):
        drawing.add(item)

    return drawing


def build_report(
    req: ReportRequest,
    result: SolveResult,
    solution: Solution,
    snapshot_png: bytes | None,
    vehicle_result: VehicleLoadResult | None = None,
    vehicle_unit_load: UnitLoad | None = None,
) -> bytes:
    """Render the PDF report for `solution` (one of `result.solutions`) and
    return the raw bytes. Letter page size for imperial, A4 for metric
    (§9). `invariant=1` makes the output byte-for-byte deterministic
    (no embedded timestamp/doc id), matching the solver's determinism
    guarantee.

    Layout (M3): Layer A / Layer B top views side by side (Layer A alone
    plus a note for column stacks), a full-width ~quarter-page side
    elevation below, and the optional snapshot image below that. If the
    diagrams would not fit on the current page, a fresh page is started
    rather than clipping content.

    §10/R13: when `vehicle_result`/`vehicle_unit_load` are both given (the
    route only builds them when `req.vehicle_load` is set), a vehicle page
    is appended after the pallet page. Without them, this function's
    output is unchanged (the frozen-behaviour requirement, task A4). The
    `report_vehicle` import is local to avoid a module-level import cycle
    (`report_vehicle` imports `draw_key_line`/`fmt_*` from this module).
    """
    unit_system = req.unit_system
    pagesize = letter if unit_system == "imperial" else A4
    page_w, page_h = pagesize
    margin = 40.0

    buf = BytesIO()
    c = canvas.Canvas(buf, pagesize=pagesize, invariant=1)

    project_name = _sanitize_text(req.project_name) if req.project_name else "Untitled project"
    pallet = req.inputs.pallet

    y = page_h - margin
    c.setFont("Helvetica-Bold", 16)
    c.drawString(margin, y, project_name[:120])
    y -= 20
    c.setFont("Helvetica", 10)
    generated_at = datetime.now(UTC).strftime("%Y-%m-%d")
    c.drawString(margin, y, f"Generated {generated_at} \u00b7 Units: {unit_system}")
    y -= 24

    c.setFont("Helvetica-Bold", 12)
    c.drawString(margin, y, "Inputs")
    y -= 16
    c.setFont("Helvetica", 9)
    for line in _input_lines(req):
        c.drawString(margin, y, line)
        y -= 11
    y -= 8

    c.setFont("Helvetica-Bold", 12)
    c.drawString(margin, y, "Selected solution")
    y -= 16
    c.setFont("Helvetica-Bold", 11)
    c.drawString(margin, y, human_solution_label(solution))
    y -= 13
    # M5: "|" in small grey Helvetica reads like "l" ("L|pinwheel|interlock"
    # becomes "Llpinwheellinterlock"); render the key *value* in Courier
    # (monospace, unambiguous pipes) at the same size, prefix stays Helvetica.
    _draw_key_line(c, margin, y, solution)
    y -= 12
    c.setFont("Helvetica", 9)
    for line in _solution_detail_lines(solution, unit_system):
        c.drawString(margin, y, line)
        y -= 11
    y -= 10

    gutter = 20.0
    box_w = (page_w - 2 * margin - gutter) / 2
    top_box_h = 140.0
    caption_gap = 12.0
    side_box_h = page_h * 0.24
    image_h = 110.0 if snapshot_png is not None else 0.0
    footer_reserve = 20.0

    content_h = top_box_h + caption_gap + side_box_h + caption_gap
    if snapshot_png is not None:
        content_h += image_h + 10.0

    if y - margin - content_h < footer_reserve:
        c.showPage()
        y = page_h - margin
        c.setFont("Helvetica-Bold", 12)
        c.drawString(margin, y, "Diagrams (continued)")
        y -= 20

    drawings = build_layer_drawings(solution, pallet, box_w, top_box_h)
    renderPDF.draw(drawings[0], c, margin, y - top_box_h)
    c.setFont("Helvetica", 8)
    c.drawString(margin, y - top_box_h - 10, "Layer A \u2014 top view")
    if len(drawings) > 1:
        renderPDF.draw(drawings[1], c, margin + box_w + gutter, y - top_box_h)
        c.drawString(margin + box_w + gutter, y - top_box_h - 10, "Layer B \u2014 top view")
    else:
        c.setFont("Helvetica-Oblique", 9)
        note_width = c.stringWidth(NO_LAYER_B_NOTE, "Helvetica-Oblique", 9)
        note_x = margin + box_w + gutter + max((box_w - note_width) / 2.0, 0.0)
        c.drawString(note_x, y - top_box_h / 2, NO_LAYER_B_NOTE)
    y -= top_box_h + caption_gap

    side = _side_elevation_drawing(
        solution.layer_a, pallet, solution, unit_system, page_w - 2 * margin, side_box_h
    )
    renderPDF.draw(side, c, margin, y - side_box_h)
    c.setFont("Helvetica", 8)
    c.drawString(margin, y - side_box_h - 10, "Side elevation")
    y -= side_box_h + caption_gap

    if snapshot_png is not None:
        image = ImageReader(BytesIO(snapshot_png))
        avail_w = page_w - 2 * margin
        avail_h = max(y - margin - footer_reserve, 20.0)
        c.drawImage(
            image,
            margin,
            max(y - avail_h, margin),
            width=avail_w,
            height=avail_h,
            preserveAspectRatio=True,
            anchor="n",
        )

    c.setFont("Helvetica", 8)
    c.drawString(margin, margin / 2, f"Generated by Pallet Optimizer \u00b7 solver v{SOLVER_VERSION}")

    c.showPage()
    if vehicle_result is not None and vehicle_unit_load is not None and req.vehicle_load is not None:
        from .report_vehicle import draw_vehicle_page  # local: avoids a module import cycle

        draw_vehicle_page(c, vehicle_result, vehicle_unit_load, req.vehicle_load, unit_system)
        c.showPage()
    c.save()
    return buf.getvalue()


# --- exported helper names (task P11): no behaviour change, report.py's own
# `build_report` keeps calling the private names above. `report_case.py`
# imports these public aliases so the case-design PDF's pallet page (§9
# page 2) reuses the exact same drawing/text logic as the slice 1 report,
# instead of a second, divergent copy. ---------------------------------

solution_detail_lines = _solution_detail_lines
side_elevation_drawing = _side_elevation_drawing
draw_key_line = _draw_key_line
