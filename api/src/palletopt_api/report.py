"""Server-side PDF report generation (design spec §9).

`build_report` renders a vector PDF (ReportLab) from a freshly computed
`SolveResult`/`Solution` — it never trusts client-supplied geometry, only
the client-supplied `snapshot_png_base64` 3D capture, which is validated
separately by `decode_snapshot` so the cheap rejects happen before the
(expensive) re-solve.
"""

import binascii
import math
import re
from base64 import b64decode
from datetime import UTC, datetime
from io import BytesIO

from palletopt_solver import SOLVER_VERSION, Pallet, Placement, Solution, SolveResult
from reportlab.graphics import renderPDF
from reportlab.graphics.shapes import Drawing, Rect, String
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


def _side_elevation_drawing(
    layer_a: list[Placement], pallet: Pallet, solution: Solution, box_w: float, box_h: float
) -> Drawing:
    """A side elevation: dashed pallet block, one solid band per layer, and
    the total load height label. Reuses layer A's x-extent (which already
    carries any length-axis overhang) for the horizontal span.
    """
    min_x, max_x, _, _ = _bbox(layer_a, pallet.length_mm, pallet.width_mm)
    span_x = max(max_x - min_x, 1.0)
    total_h = max(solution.load_height_mm, 1.0)
    margin = 10.0
    scale = min((box_w - 2 * margin) / span_x, (box_h - 2 * margin) / total_h)

    def tx(mm: float) -> float:
        return margin + (mm - min_x) * scale

    def ty(mm: float) -> float:
        return margin + mm * scale

    drawing = Drawing(box_w, box_h)
    drawing.add(
        Rect(
            tx(0.0),
            ty(0.0),
            pallet.length_mm * scale,
            pallet.height_mm * scale,
            fillColor=None,
            strokeColor=colors.black,
            strokeDashArray=[3, 2],
        )
    )
    layers = max(solution.layers, 1)
    layer_h = (solution.load_height_mm - pallet.height_mm) / layers
    for i in range(solution.layers):
        y0 = pallet.height_mm + i * layer_h
        drawing.add(
            Rect(tx(min_x), ty(y0), span_x * scale, layer_h * scale, fillColor=None, strokeColor=colors.black)
        )
    drawing.add(String(margin, box_h - 10, f"total height {solution.load_height_mm:.1f} mm", fontSize=6))
    return drawing


def build_report(
    req: ReportRequest, result: SolveResult, solution: Solution, snapshot_png: bytes | None
) -> bytes:
    """Render the PDF report for `solution` (one of `result.solutions`) and
    return the raw bytes. Letter page size for imperial, A4 for metric
    (§9). `invariant=1` makes the output byte-for-byte deterministic
    (no embedded timestamp/doc id), matching the solver's determinism
    guarantee.
    """
    unit_system = req.unit_system
    pagesize = letter if unit_system == "imperial" else A4
    page_w, page_h = pagesize
    margin = 40.0

    buf = BytesIO()
    c = canvas.Canvas(buf, pagesize=pagesize, invariant=1)

    project_name = _sanitize_text(req.project_name) if req.project_name else "Untitled project"
    pallet = req.inputs.pallet
    case = req.inputs.case
    constraints = req.inputs.constraints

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
    for line in (
        f"Case: {fmt_length(case.length_mm, unit_system)} x {fmt_length(case.width_mm, unit_system)} x "
        f"{fmt_length(case.height_mm, unit_system)}, {fmt_weight(case.weight_kg, unit_system)}",
        f"Pallet: {pallet.name} \u2014 {fmt_length(pallet.length_mm, unit_system)} x "
        f"{fmt_length(pallet.width_mm, unit_system)} x {fmt_length(pallet.height_mm, unit_system)}, "
        f"{fmt_weight(pallet.weight_kg, unit_system)}",
        f"Max load height: {fmt_length(constraints.max_load_height_mm, unit_system)}; "
        f"Max gross weight: {fmt_weight(constraints.max_gross_weight_kg, unit_system)}",
    ):
        c.drawString(margin, y, line)
        y -= 11
    y -= 8

    c.setFont("Helvetica-Bold", 12)
    c.drawString(margin, y, "Selected solution")
    y -= 16
    c.setFont("Helvetica", 9)
    for line in (
        f"Solution key: {solution.solution_key}",
        f"Cases per pallet: {solution.cases_per_pallet} "
        f"({solution.cases_per_layer}/layer x {solution.layers} layers)",
        f"Load size: {fmt_length(solution.load_length_mm, unit_system)} x "
        f"{fmt_length(solution.load_width_mm, unit_system)} x "
        f"{fmt_length(solution.load_height_mm, unit_system)}",
        f"Gross weight: {fmt_weight(solution.gross_weight_kg, unit_system)}",
        f"Overhang: {fmt_length(solution.overhang_mm.length, unit_system)} x "
        f"{fmt_length(solution.overhang_mm.width, unit_system)}; "
        f"Underhang: {fmt_length(solution.underhang_mm.length, unit_system)} x "
        f"{fmt_length(solution.underhang_mm.width, unit_system)}",
        f"Area efficiency: {fmt_pct(solution.area_efficiency)}; "
        f"Cube efficiency: {fmt_pct(solution.cube_efficiency)}",
        f"Limiting factor: {solution.limiting_factor}",
    ):
        c.drawString(margin, y, line)
        y -= 11
    y -= 10

    box_w = (page_w - 2 * margin - 20) / 2
    box_h = 130.0

    top_a = _top_view_drawing(solution.layer_a, pallet.length_mm, pallet.width_mm, box_w, box_h)
    renderPDF.draw(top_a, c, margin, y - box_h)
    c.setFont("Helvetica", 8)
    c.drawString(margin, y - box_h - 10, "Layer A \u2014 top view")
    if solution.layer_b:
        top_b = _top_view_drawing(solution.layer_b, pallet.length_mm, pallet.width_mm, box_w, box_h)
        renderPDF.draw(top_b, c, margin + box_w + 20, y - box_h)
        c.drawString(margin + box_w + 20, y - box_h - 10, "Layer B \u2014 top view")
    y -= box_h + 24

    side_box_h = 100.0
    side = _side_elevation_drawing(solution.layer_a, pallet, solution, page_w - 2 * margin, side_box_h)
    renderPDF.draw(side, c, margin, y - side_box_h)
    c.drawString(margin, y - side_box_h - 10, "Side elevation")
    y -= side_box_h + 24

    if snapshot_png is not None:
        image_h = 120.0
        image = ImageReader(BytesIO(snapshot_png))
        c.drawImage(
            image, margin, max(y - image_h, margin), width=image_h, height=image_h, preserveAspectRatio=True
        )

    c.setFont("Helvetica", 8)
    c.drawString(margin, margin / 2, f"Generated by Pallet Optimizer \u00b7 solver v{SOLVER_VERSION}")

    c.showPage()
    c.save()
    return buf.getvalue()
