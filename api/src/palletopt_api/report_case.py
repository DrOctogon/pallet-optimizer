"""Case-design PDF report (design spec §9; task P11).

`build_case_report` renders a two-page vector PDF: page 1 is the case
spec (product, arrangement, inside/outside/blank dims, style/board/
allowances/dividers, weights/fill, board per unit), page 2 is "the
slice 1 pallet page" for the chosen pallet solution. Both the API route
and this module re-solve server-side (`design_cases`, then `solve()` on
the candidate's `pallet_case`) rather than trusting any client-supplied
geometry — the route does the re-solving and candidate lookup; this
module only draws.

Page 2 reuses `report.py`'s drawing/text helpers (`human_solution_label`,
`key_line`, `solution_detail_lines`, `build_layer_drawings`,
`side_elevation_drawing`) via its exported names, so the case-design
report's pallet page can never visually drift from the slice 1 report's.
"""

from io import BytesIO

from palletopt_solver import Pallet, Solution, SolveResult
from palletopt_solver.casedesign.catalog import resolve_allowances
from palletopt_solver.casedesign.models import Candidate, Dividers
from reportlab.graphics import renderPDF
from reportlab.graphics.shapes import Drawing, Rect
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, letter
from reportlab.pdfgen import canvas

from .models import CaseDesignReportRequest
from .report import (
    NO_LAYER_B_NOTE,
    TIMES,
    build_layer_drawings,
    fmt_length,
    fmt_pct,
    fmt_weight,
    human_solution_label,
    key_line,
    side_elevation_drawing,
    solution_detail_lines,
)

_MM_PER_INCH = 25.4
_IN2_PER_M2 = 1.0 / (_MM_PER_INCH / 1000.0) ** 2

STYLE_LABELS: dict[str, str] = {"rsc": "RSC", "fol": "FOL", "wrap": "Wrap"}

# §9: "the line 'Box compression strength: not assessed (planned for a
# later phase)'" (verbatim).
COMPRESSION_NOTE = "Box compression strength: not assessed (planned for a later phase)"

# §9/§4.3: the wrap blank formula is "Derived" (not a cited standard) —
# flagged on page 1 when `case.style == "wrap"`.
WRAP_DERIVED_NOTE = (
    "Wrap blank size is a derived formula (not a cited standard); verify against your box maker."
)


def _fmt_area_m2(value_m2: float, unit_system: str) -> str:
    if unit_system == "imperial":
        return f"{value_m2 * _IN2_PER_M2:.2f} in\u00b2"
    return f"{value_m2:.4f} m\u00b2"


def _dividers_line(dividers: Dividers, unit_system: str) -> str:
    if not dividers.enabled:
        return "Dividers: none"
    return (
        f"Dividers: {fmt_length(dividers.thickness_mm, unit_system)}, {dividers.grammage_gsm:.1f} g/m\u00b2"
    )


def case_spec_lines(req: CaseDesignReportRequest, candidate: Candidate) -> list[str]:
    """Every text string page 1 (the case spec) draws, except the live
    date. Used by tests to assert the required content (spec §9: product,
    arrangement, inside/outside/blank dims, style, board, allowances,
    dividers, weights/fill, board per unit, the wrap-derived note, and the
    compression-strength note) without parsing a compressed PDF content
    stream — `build_case_report` draws these same strings. The unit
    system is `req.unit_system`; every length/weight goes through
    `fmt_length`/`fmt_weight` so the unit-display rule holds here too.
    """
    unit_system = req.unit_system
    case_spec = req.inputs.case
    product = req.inputs.product
    allowances = resolve_allowances(case_spec)
    arrangement = candidate.arrangement

    lines = [
        "Product",
        f"{fmt_length(product.length_mm, unit_system)} {TIMES} {fmt_length(product.width_mm, unit_system)} "
        f"{TIMES} {fmt_length(product.height_mm, unit_system)}, {fmt_weight(product.weight_kg, unit_system)}",
        f"Arrangement: {arrangement.nx} {TIMES} {arrangement.ny} {TIMES} {arrangement.nz} "
        f"({candidate.units_per_case} units per case)",
        "Case",
        f"Style: {STYLE_LABELS[case_spec.style]}",
        f"Board: {case_spec.board.name} ({fmt_length(case_spec.board.caliper_mm, unit_system)} caliper, "
        f"{case_spec.board.grammage_gsm:.1f} g/m\u00b2)",
        f"Inside: {fmt_length(candidate.inside_mm.length, unit_system)} {TIMES} "
        f"{fmt_length(candidate.inside_mm.width, unit_system)} {TIMES} "
        f"{fmt_length(candidate.inside_mm.height, unit_system)}",
        f"Outside: {fmt_length(candidate.outside_mm.length, unit_system)} {TIMES} "
        f"{fmt_length(candidate.outside_mm.width, unit_system)} {TIMES} "
        f"{fmt_length(candidate.outside_mm.height, unit_system)}",
        f"Blank: {fmt_length(candidate.blank_mm.length, unit_system)} {TIMES} "
        f"{fmt_length(candidate.blank_mm.height, unit_system)}",
        f"Allowances ({TIMES} caliper): {allowances.length_t:g} {TIMES} {allowances.width_t:g} "
        f"{TIMES} {allowances.height_t:g}",
        _dividers_line(case_spec.dividers, unit_system),
        f"Gross weight: {fmt_weight(candidate.gross_weight_kg, unit_system)}; "
        f"Case fill: {fmt_pct(candidate.case_fill)}",
        f"Board per unit: {_fmt_area_m2(candidate.board_area_per_unit_m2, unit_system)}; "
        f"{fmt_weight(candidate.board_weight_per_unit_g / 1000.0, unit_system)}",
    ]
    if case_spec.style == "wrap":
        lines.append(WRAP_DERIVED_NOTE)
    lines.append(COMPRESSION_NOTE)
    return lines


def pallet_page_lines(pallet: Pallet, solution: Solution, unit_system: str) -> list[str]:
    """Every text string page 2 (the slice 1 pallet page) draws for
    `solution`, mirroring `report.py`'s `report_lines` layout (human
    label, raw key, solution detail lines, layer headers). Used by tests
    to assert page 2 really is "the slice 1 pallet page" (spec §9) for
    tests that don't need `pallet` itself.
    """
    del pallet  # kept for a stable signature matching report.py's conventions
    lines = [
        "Pallet arrangement",
        human_solution_label(solution),
        key_line(solution),
        *solution_detail_lines(solution, unit_system),
        "Layer A \u2014 top view",
    ]
    lines.append("Layer B \u2014 top view" if solution.layer_b else NO_LAYER_B_NOTE)
    return lines


def _unit_grid_drawing(cols: int, rows: int, box_w: float, box_h: float) -> Drawing:
    """A schematic `cols` x `rows` grid of equal cells, centred in the
    box (spec §9: "arrangement drawing (plan and side views with
    counts)"). Each cell stands for one product unit; this is a layout
    schematic, not a scaled footprint drawing.
    """
    margin = 10.0
    cols = max(cols, 1)
    rows = max(rows, 1)
    cell = min((box_w - 2 * margin) / cols, (box_h - 2 * margin) / rows)
    total_w, total_h = cell * cols, cell * rows
    x0 = (box_w - total_w) / 2.0
    y0 = (box_h - total_h) / 2.0
    drawing = Drawing(box_w, box_h)
    for i in range(cols):
        for j in range(rows):
            drawing.add(
                Rect(x0 + i * cell, y0 + j * cell, cell, cell, fillColor=None, strokeColor=colors.black)
            )
    return drawing


def build_case_report(
    req: CaseDesignReportRequest, candidate: Candidate, pallet_result: SolveResult, solution: Solution
) -> bytes:
    """Render the two-page case-design PDF (§9) and return the raw bytes.
    Letter page size for imperial, A4 for metric, matching the slice 1
    report. `invariant=1` makes the output byte-for-byte deterministic.
    """
    del pallet_result  # the chosen `solution` is all page 2 needs to draw
    unit_system = req.unit_system
    pagesize = letter if unit_system == "imperial" else A4
    page_w, page_h = pagesize
    margin = 40.0
    gutter = 20.0
    box_w = (page_w - 2 * margin - gutter) / 2

    buf = BytesIO()
    c = canvas.Canvas(buf, pagesize=pagesize, invariant=1)

    # --- page 1: case spec ---------------------------------------------
    y = page_h - margin
    c.setFont("Helvetica-Bold", 16)
    c.drawString(margin, y, "Case design report")
    y -= 20
    c.setFont("Helvetica", 9)
    c.drawString(margin, y, f"Candidate: {candidate.candidate_key}")
    y -= 20

    c.setFont("Helvetica", 9)
    for line in case_spec_lines(req, candidate):
        if line in ("Product", "Case"):
            y -= 4
            c.setFont("Helvetica-Bold", 11)
            c.drawString(margin, y, line)
            y -= 14
            c.setFont("Helvetica", 9)
            continue
        c.drawString(margin, y, line)
        y -= 11
    y -= 10

    arrangement = candidate.arrangement
    diagram_h = 120.0
    plan = _unit_grid_drawing(arrangement.nx, arrangement.ny, box_w, diagram_h)
    renderPDF.draw(plan, c, margin, y - diagram_h)
    c.setFont("Helvetica", 8)
    c.drawString(margin, y - diagram_h - 10, "Plan view (per layer)")
    side = _unit_grid_drawing(arrangement.nx, arrangement.nz, box_w, diagram_h)
    renderPDF.draw(side, c, margin + box_w + gutter, y - diagram_h)
    c.drawString(margin + box_w + gutter, y - diagram_h - 10, "Side view (layers)")

    c.showPage()

    # --- page 2: pallet (slice 1 pallet page, §9) -----------------------
    pallet = req.inputs.pallet
    y = page_h - margin
    c.setFont("Helvetica-Bold", 16)
    c.drawString(margin, y, "Pallet arrangement")
    y -= 24
    c.setFont("Helvetica-Bold", 12)
    c.drawString(margin, y, human_solution_label(solution))
    y -= 13
    # M5 (report.py): the raw key's '|' reads like 'l' in small Helvetica;
    # draw the value in Courier, matching the slice 1 report exactly.
    c.setFont("Helvetica", 7)
    c.setFillColor(colors.grey)
    key_prefix = "Key: "
    c.drawString(margin, y, key_prefix)
    prefix_w = c.stringWidth(key_prefix, "Helvetica", 7)
    c.setFont("Courier", 7)
    c.drawString(margin + prefix_w, y, solution.solution_key)
    c.setFillColor(colors.black)
    y -= 12
    c.setFont("Helvetica", 9)
    for line in solution_detail_lines(solution, unit_system):
        c.drawString(margin, y, line)
        y -= 11
    y -= 10

    top_box_h = 160.0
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
    y -= top_box_h + 12

    side_box_h = page_h * 0.24
    side_drawing = side_elevation_drawing(
        solution.layer_a, pallet, solution, unit_system, page_w - 2 * margin, side_box_h
    )
    renderPDF.draw(side_drawing, c, margin, y - side_box_h)
    c.setFont("Helvetica", 8)
    c.drawString(margin, y - side_box_h - 10, "Side elevation")

    c.setFont("Helvetica", 8)
    c.drawString(margin, margin / 2, "Generated by Pallet Optimizer \u00b7 case design report")

    c.showPage()
    c.save()
    return buf.getvalue()
