"""Mixed-pallet PDF report (design spec §9, §6 report row, P-I6, A-I7;
task A2).

Reuses `report.py`'s formatting helpers (`fmt_length`, `fmt_weight`,
`fmt_pct`, `_sanitize_text`) and its drawing conventions (dashed pallet
outline, hatched pallet block, dimensioned bands) so the mixed report
never drifts from slice 1's. `run_mixed` (task A1, `routes_mixed.py`) is
the one shared re-solve helper for both mixed-pallet routes (seams §2.1).

Every text-producing helper below (`pallet_lines`, `sku_row_text`,
`summary_lines`, `unplaceable_lines`, `build_header_lines`,
`layer_detail_line`, `build_table_row_text`, `over_60_note`,
`FOOTER_NOTE`) is a pure function; `build_mixed_report` draws from these
same functions (never a second, divergent copy of the text), so tests
can assert text content on the pure functions without parsing a
compressed PDF content stream — the same method `report.py`/`report_lines`
and `report_case.py`/`case_spec_lines` already use.
"""

from collections import Counter
from collections.abc import Sequence
from datetime import UTC, datetime
from io import BytesIO
from typing import Literal

from palletopt_solver.mixed import MixedPalletInputs, MixedPalletResult, MixedSku
from palletopt_solver.mixed.models import MixedLayer, PalletBuild
from pydantic import BaseModel, ConfigDict
from reportlab.graphics import renderPDF
from reportlab.graphics.shapes import Drawing, Rect, String
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, letter
from reportlab.pdfgen import canvas

from .report import TIMES, _sanitize_text, fmt_length, fmt_pct, fmt_weight

MAX_SKU_ROWS_PER_PAGE = 30
MAX_BUILD_PAGES = 60

FOOTER_NOTE = (
    "Support and crush limits are checked with an approximate load model "
    "(rigid cases, weight shared by contact area). Centre of gravity and "
    "wrap/strapping are not assessed."
)

LAYER_KIND_LABELS: dict[str, str] = {
    "full": "Full",
    "partial": "Partial",
    "mixed": "Mixed",
    "top": "Top only",
}

_MARGIN = 40.0
_GUTTER = 12.0
_CAPTION_GAP = 14.0
_FOOTER_RESERVE = 20.0
_LAYER_BOX_H = 90.0
_LAYERS_PER_ROW = 3


class MixedReportRequest(BaseModel):
    """Request body for `POST /api/mixed-pallet/report.pdf` (design spec
    §6, §9). The server always re-solves from `inputs` (never trusts
    client-supplied geometry), through the shared `run_mixed` helper.
    `build_ids` (set) renders only those builds' pages, in the given
    order, and bypasses the `MAX_BUILD_PAGES` cap.
    """

    model_config = ConfigDict(extra="forbid")

    inputs: MixedPalletInputs
    unit_system: Literal["imperial", "metric"]
    build_ids: list[str] | None = None


class UnknownBuildIdError(Exception):
    """Raised by `select_builds` for a `build_ids` entry not present in
    `result.builds`. `index` is the entry's position in the request's
    `build_ids` list (for the 422 loc `["body", "build_ids", index]`).
    """

    def __init__(self, index: int, build_id: str):
        self.index = index
        self.build_id = build_id
        super().__init__(f"unknown build_id {build_id!r} at index {index}")


def select_builds(result: MixedPalletResult, build_ids: list[str] | None) -> list[PalletBuild]:
    """`build_ids=None` -> every build, in result order. Otherwise the
    named builds, in the *requested* order (so "download a single
    build's PDF" by passing one id works), raising `UnknownBuildIdError`
    for the first id not found.
    """
    if build_ids is None:
        return list(result.builds)
    by_id = {b.build_id: b for b in result.builds}
    selected: list[PalletBuild] = []
    for i, build_id in enumerate(build_ids):
        if build_id not in by_id:
            raise UnknownBuildIdError(i, build_id)
        selected.append(by_id[build_id])
    return selected


# --- pure text (never a second copy; build_mixed_report draws these) ------


def pallet_lines(inputs: MixedPalletInputs, unit_system: str) -> list[str]:
    pallet = inputs.pallet
    constraints = inputs.constraints
    return [
        f"Pallet: {pallet.name} \u2014 {fmt_length(pallet.length_mm, unit_system)} {TIMES} "
        f"{fmt_length(pallet.width_mm, unit_system)} {TIMES} {fmt_length(pallet.height_mm, unit_system)}, "
        f"{fmt_weight(pallet.weight_kg, unit_system)}",
        f"Max load height: {fmt_length(constraints.max_load_height_mm, unit_system)}; "
        f"Max gross weight: {fmt_weight(constraints.max_gross_weight_kg, unit_system)}",
        f"Min support: {fmt_pct(constraints.min_support_frac)}",
    ]


def sku_row_text(sku: MixedSku, unit_system: str) -> str:
    dims = (
        f"{fmt_length(sku.length_mm, unit_system)} {TIMES} {fmt_length(sku.width_mm, unit_system)} "
        f"{TIMES} {fmt_length(sku.height_mm, unit_system)}"
    )
    orientation = "/".join(sku.allowed_upright)
    max_top = (
        fmt_weight(sku.max_load_on_top_kg, unit_system) if sku.max_load_on_top_kg is not None else "No limit"
    )
    top_only = "Yes" if sku.top_only else "No"
    name = sku.name or ""
    return (
        f"{sku.sku_id}  {name}  {dims}  {fmt_weight(sku.weight_kg, unit_system)}  qty {sku.qty}  "
        f"{orientation}  max on top {max_top}  top only {top_only}"
    )


def summary_lines(result: MixedPalletResult, unit_system: str) -> list[str]:
    del unit_system  # summary counts/fractions carry no unit (I1 n/a here)
    s = result.summary
    return [
        f"{s.pallets} pallets ({s.builds} builds) \u00b7 {s.cases} cases \u00b7 "
        f"at least {s.lower_bound.value} pallets \u00b7 "
        f"{fmt_pct(s.volume_used_frac)} of usable volume \u00b7 "
        f"{s.mixed_layers} mixed layers",
        f"Full layers: {s.full_layers}; Top-only pallets: {s.top_only_pallets}; Plan: {s.plan}",
        "Each SKU on its own pallets \u2014 mixing didn't save a pallet."
        if s.strategy == "separate"
        else "Mixing SKUs onto shared pallets.",
    ]


def unplaceable_lines(result: MixedPalletResult, unit_system: str) -> list[str]:
    del unit_system  # qty/reason/detail carry no unit (detail is solver free text)
    if not result.unplaceable:
        return ["Unplaceable SKUs: none"]
    lines = ["Unplaceable SKUs"]
    for u in result.unplaceable:
        lines.append(f"SKU {u.sku_id}: qty {u.qty} \u2014 {u.reason} ({_sanitize_text(u.detail)})")
    return lines


def _sku_counts_text(build: PalletBuild) -> str:
    return ", ".join(f"{c.sku_id}{TIMES}{c.cases}" for c in build.sku_counts)


def build_header_lines(build: PalletBuild, unit_system: str) -> list[str]:
    return [
        f"Build {build.build_id} {TIMES} {build.copies} pallets",
        f"Load height: {fmt_length(build.load_height_mm, unit_system)}; "
        f"Gross weight: {fmt_weight(build.gross_weight_kg, unit_system)}",
        f"SKU counts: {_sku_counts_text(build)}",
    ]


def layer_caption(layer: MixedLayer) -> str:
    return f"Layer {layer.index + 1} \u2014 top view"


def layer_detail_line(layer: MixedLayer) -> str:
    counts = Counter(p.sku_id for p in layer.placements)
    desc = ", ".join(f"{n}{TIMES}{sid}" for sid, n in counts.items())
    kind_label = LAYER_KIND_LABELS[layer.kind]
    return f"Layer {layer.index + 1} \u00b7 {kind_label} \u2014 {desc}"


def build_table_row_text(build: PalletBuild, unit_system: str) -> str:
    return (
        f"{build.build_id}  {build.copies}{TIMES}  {fmt_length(build.load_height_mm, unit_system)}  "
        f"{fmt_weight(build.gross_weight_kg, unit_system)}  {_sku_counts_text(build)}"
    )


def over_60_note(result: MixedPalletResult) -> str:
    """Verbatim per spec §9/A-I7, with the last build's id standing in for
    '<n>' (build ids are always sequential `B1..B<count>`, task S5).
    """
    last_id = result.builds[-1].build_id
    return f"Builds B61\u2013{last_id} are listed above; download a single build's PDF from the build table"


# --- drawings ---------------------------------------------------------


def _bbox(xs: Sequence[float], ys: Sequence[float]) -> tuple[float, float, float, float]:
    return min(xs), max(xs), min(ys), max(ys)


def layer_top_view_drawing(
    layer: MixedLayer, pallet_length_mm: float, pallet_width_mm: float, box_w: float, box_h: float
) -> Drawing:
    """A top view of one layer (spec §9): dashed pallet outline, one rect
    per placement labelled with its SKU id. Flush cases (whose quantized
    height exactly fills the layer height, C3) shade lighter; short
    cases (leave an air gap, support nothing above) shade darker, so the
    two are visually distinct without relying on colour alone.
    """
    placements = layer.placements
    min_x, max_x, min_y, max_y = _bbox(
        [0.0, pallet_length_mm] + [p.x_mm for p in placements] + [p.x_mm + p.dx_mm for p in placements],
        [0.0, pallet_width_mm] + [p.y_mm for p in placements] + [p.y_mm + p.dy_mm for p in placements],
    )
    span_x = max(max_x - min_x, 1.0)
    span_y = max(max_y - min_y, 1.0)
    margin = 8.0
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
        flush = abs(p.dz_mm - layer.height_mm) < 1e-6
        fill = colors.Color(0, 0, 0, alpha=0.10) if flush else colors.Color(0, 0, 0, alpha=0.32)
        drawing.add(
            Rect(
                tx(p.x_mm),
                ty(p.y_mm),
                p.dx_mm * scale,
                p.dy_mm * scale,
                fillColor=fill,
                strokeColor=colors.black,
            )
        )
        drawing.add(
            String(
                tx(p.x_mm) + 2,
                ty(p.y_mm) + 2,
                p.sku_id,
                fontName="Helvetica",
                fontSize=6.0,
                fillColor=colors.black,
            )
        )
    return drawing


def build_side_elevation_drawing(
    build: PalletBuild,
    pallet_length_mm: float,
    pallet_height_mm: float,
    unit_system: str,
    box_w: float,
    box_h: float,
) -> Drawing:
    """A side elevation of the build's stack (spec §9): a hatched/filled
    pallet band, one outlined band per layer boundary, and a load-height
    label through `fmt_length` (unit-display rule, I1).
    """
    span_x = max(pallet_length_mm, 1.0)
    total_h = max(build.load_height_mm, 1.0)
    dim_left_w = 46.0
    dim_bottom_h = 14.0
    top_pad = 10.0
    available_w = max(box_w - dim_left_w, 10.0)
    available_h = max(box_h - dim_bottom_h - top_pad, 10.0)
    scale = min(available_w / span_x, available_h / total_h)

    x0, y0 = dim_left_w, dim_bottom_h

    def tx(mm: float) -> float:
        return x0 + mm * scale

    def ty(mm: float) -> float:
        return y0 + mm * scale

    drawing = Drawing(box_w, box_h)
    drawing.add(
        Rect(
            tx(0.0),
            ty(0.0),
            pallet_length_mm * scale,
            pallet_height_mm * scale,
            fillColor=colors.Color(0, 0, 0, alpha=0.08),
            strokeColor=colors.black,
        )
    )
    for layer in build.layers:
        drawing.add(
            Rect(
                tx(0.0),
                ty(pallet_height_mm + layer.z_mm),
                pallet_length_mm * scale,
                layer.height_mm * scale,
                fillColor=None,
                strokeColor=colors.black,
            )
        )
    drawing.add(
        String(
            2,
            y0 + max((ty(total_h) - y0) / 2.0, 0.0),
            f"Load height {fmt_length(build.load_height_mm, unit_system)}",
            fontName="Helvetica",
            fontSize=7.0,
            fillColor=colors.black,
        )
    )
    return drawing


# --- page assembly ------------------------------------------------------


def _draw_footer(c: canvas.Canvas, margin: float) -> None:
    c.setFont("Helvetica", 7)
    c.drawString(margin, margin / 2, FOOTER_NOTE)


def _draw_summary_section(
    c: canvas.Canvas,
    req: MixedReportRequest,
    result: MixedPalletResult,
    page_w: float,
    page_h: float,
    margin: float,
) -> None:
    """Page 1 (+ SKU-table continuation pages above 30 rows, spec §9),
    then one more page for the results summary and unplaceable list.
    """
    unit_system = req.unit_system
    skus = req.inputs.skus
    chunks = [skus[i : i + MAX_SKU_ROWS_PER_PAGE] for i in range(0, len(skus), MAX_SKU_ROWS_PER_PAGE)]
    if not chunks:
        chunks = [[]]

    for i, chunk in enumerate(chunks):
        y = page_h - margin
        c.setFont("Helvetica-Bold", 16)
        c.drawString(margin, y, "Mixed pallet order")
        y -= 20
        c.setFont("Helvetica", 10)
        generated_at = datetime.now(UTC).strftime("%Y-%m-%d")
        c.drawString(margin, y, f"Generated {generated_at} \u00b7 Units: {unit_system}")
        y -= 20

        if i == 0:
            c.setFont("Helvetica-Bold", 12)
            c.drawString(margin, y, "Inputs")
            y -= 16
            c.setFont("Helvetica", 9)
            for line in pallet_lines(req.inputs, unit_system):
                c.drawString(margin, y, line)
                y -= 11
            y -= 8

        c.setFont("Helvetica-Bold", 12)
        c.drawString(margin, y, "SKU table" if i == 0 else "SKU table (continued)")
        y -= 14
        c.setFont("Helvetica", 7)
        for sku in chunk:
            c.drawString(margin, y, _sanitize_text(sku_row_text(sku, unit_system))[:170])
            y -= 9
        c.showPage()

    y = page_h - margin
    c.setFont("Helvetica-Bold", 12)
    c.drawString(margin, y, "Results")
    y -= 18
    c.setFont("Helvetica", 9)
    for line in summary_lines(result, unit_system):
        c.drawString(margin, y, line)
        y -= 11
    y -= 8
    c.setFont("Helvetica-Bold", 12)
    c.drawString(margin, y, "Unplaceable")
    y -= 16
    c.setFont("Helvetica", 9)
    for line in unplaceable_lines(result, unit_system):
        c.drawString(margin, y, _sanitize_text(line)[:160])
        y -= 11
    c.showPage()


def _draw_build_header(
    c: canvas.Canvas, build: PalletBuild, unit_system: str, page_h: float, margin: float, *, continued: bool
) -> float:
    y = page_h - margin
    c.setFont("Helvetica-Bold", 14)
    c.drawString(margin, y, f"Build {build.build_id}" + (" (continued)" if continued else ""))
    y -= 20
    if not continued:
        c.setFont("Helvetica", 9)
        for line in build_header_lines(build, unit_system):
            c.drawString(margin, y, line)
            y -= 11
        y -= 6
    return y


def _draw_build_pages(
    c: canvas.Canvas, req: MixedReportRequest, build: PalletBuild, page_w: float, page_h: float, margin: float
) -> None:
    """One page per build (spec §9): header, per-layer top views in a
    grid, then the side elevation, with the approximation footer on
    every page the build spans.
    """
    pallet = req.inputs.pallet
    unit_system = req.unit_system
    box_w = (page_w - 2 * margin - (_LAYERS_PER_ROW - 1) * _GUTTER) / _LAYERS_PER_ROW
    side_box_h = page_h * 0.2

    y = _draw_build_header(c, build, unit_system, page_h, margin, continued=False)
    row_top = y
    col = 0

    def new_page() -> float:
        _draw_footer(c, margin)
        c.showPage()
        return _draw_build_header(c, build, unit_system, page_h, margin, continued=True)

    for layer in build.layers:
        if col == _LAYERS_PER_ROW:
            col = 0
            row_top -= _LAYER_BOX_H + _CAPTION_GAP
        if row_top - _LAYER_BOX_H < margin + _FOOTER_RESERVE + side_box_h + _CAPTION_GAP:
            row_top = new_page()
            col = 0
        x = margin + col * (box_w + _GUTTER)
        drawing = layer_top_view_drawing(layer, pallet.length_mm, pallet.width_mm, box_w, _LAYER_BOX_H)
        renderPDF.draw(drawing, c, x, row_top - _LAYER_BOX_H)
        c.setFont("Helvetica", 7)
        c.drawString(x, row_top - _LAYER_BOX_H - 9, _sanitize_text(layer_caption(layer)))
        c.setFont("Helvetica", 6)
        c.drawString(x, row_top - _LAYER_BOX_H - 17, _sanitize_text(layer_detail_line(layer))[:60])
        col += 1

    row_top -= _LAYER_BOX_H + _CAPTION_GAP
    if row_top - side_box_h < margin + _FOOTER_RESERVE:
        row_top = new_page()

    side = build_side_elevation_drawing(
        build, pallet.length_mm, pallet.height_mm, unit_system, page_w - 2 * margin, side_box_h
    )
    renderPDF.draw(side, c, margin, row_top - side_box_h)
    c.setFont("Helvetica", 8)
    c.drawString(margin, row_top - side_box_h - 10, "Side elevation")

    _draw_footer(c, margin)
    c.showPage()


def _draw_all_builds_summary_page(
    c: canvas.Canvas,
    req: MixedReportRequest,
    result: MixedPalletResult,
    page_w: float,
    page_h: float,
    margin: float,
) -> None:
    """The >60-builds summary table (spec §9, P-I6, A-I7): every build
    listed, with the verbatim note that only the first `MAX_BUILD_PAGES`
    got their own detail page.
    """
    unit_system = req.unit_system
    y = page_h - margin
    c.setFont("Helvetica-Bold", 14)
    c.drawString(margin, y, "All builds")
    y -= 20
    c.setFont("Helvetica-Oblique", 8)
    c.drawString(margin, y, _sanitize_text(over_60_note(result))[:170])
    y -= 16
    c.setFont("Helvetica", 7)
    for build in result.builds:
        if y < margin + _FOOTER_RESERVE:
            _draw_footer(c, margin)
            c.showPage()
            y = page_h - margin
            c.setFont("Helvetica-Bold", 12)
            c.drawString(margin, y, "All builds (continued)")
            y -= 18
            c.setFont("Helvetica", 7)
        c.drawString(margin, y, _sanitize_text(build_table_row_text(build, unit_system))[:160])
        y -= 10
    _draw_footer(c, margin)


def build_mixed_report(req: MixedReportRequest, result: MixedPalletResult) -> bytes:
    """Render the mixed-pallet PDF (spec §9) and return the raw bytes.
    Letter for imperial, A4 for metric (same rule as `report.py`).
    Raises `UnknownBuildIdError` for an unrecognised `req.build_ids` entry
    before anything is drawn.
    """
    selected = select_builds(result, req.build_ids)
    filtered = req.build_ids is not None
    detail_builds = selected if filtered else selected[:MAX_BUILD_PAGES]
    needs_summary_table = not filtered and len(result.builds) > MAX_BUILD_PAGES

    unit_system = req.unit_system
    pagesize = letter if unit_system == "imperial" else A4
    page_w, page_h = pagesize
    margin = _MARGIN

    buf = BytesIO()
    c = canvas.Canvas(buf, pagesize=pagesize, invariant=1)

    _draw_summary_section(c, req, result, page_w, page_h, margin)

    for build in detail_builds:
        _draw_build_pages(c, req, build, page_w, page_h, margin)

    if needs_summary_table:
        _draw_all_builds_summary_page(c, req, result, page_w, page_h, margin)
        c.showPage()

    c.save()
    return buf.getvalue()
