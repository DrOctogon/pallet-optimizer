"""Mixed-pallet PDF report (design spec §9, §6 report row, P-I6, A-I7;
task A2; fix round 1 R22).

Reuses `report.py`'s formatting helpers (`fmt_length`, `fmt_weight`,
`fmt_pct`, `_sanitize_text`) and its drawing conventions (dashed pallet
outline, hatched pallet block, dimensioned bands) so the mixed report
never drifts from slice 1's. `run_mixed` (task A1, `routes_mixed.py`) is
the one shared re-solve helper for both mixed-pallet routes (seams §2.1).

Every text-producing helper below (`pallet_lines`, `sku_row_fields`,
`summary_lines`, `summary_line_text`, `unplaceable_lines`,
`build_header_lines`, `build_list_row_fields`, `layer_detail_line`,
`layer_band_label`, `side_elevation_caption`, `build_table_row_text`,
`over_60_note`, `FOOTER_NOTE`) is a pure function; `build_mixed_report`
draws from these same functions (never a second, divergent copy of the
text), so tests can assert text content on the pure functions without
parsing a compressed PDF content stream — the same method
`report.py`/`report_lines` and `report_case.py`/`case_spec_lines`
already use.

R22 fix round 1: page 1 now holds inputs, the SKU table, the results
summary and the unplaceable list together (no near-empty page 2 for a
small order, R22.1); the SKU table and the new build-list table are
real tables with a header row and aligned columns (R22.2, R22.5);
sentences use plural nouns matching `mixedText.ts`'s wording (R22.3); no
internal plan id is ever drawn (R22.4); each side-elevation band is
labelled and sized to its own layer extent, with the load-height label
moved outside the drawing so it can't cross a band's lines (R22.6).

R26 (A2 review fixes): the build-list table itself now paginates (A2-C1)
-- it stops drawing rows once they would cross the footer-reserve line
and continues on a fresh "(continued)" page with the header row
repeated, so a many-layer build (e.g. a 77-layer, 1-SKU build) can no
longer drive `y` below the page and silently lose its top-view grid and
side elevation off every page. A side-elevation band too thin for its
own label is grouped with its neighbours into one "Layers N-M - H mm"
label instead of one overlapping label per band. The pallet name is
sanitized like every other user string (A2-I1), and a top-view's
SKU-id label is sanitized and ellipsised to its own case width (A2-I2).

R30 (A2-F3-C1): the build-list table is drawn exactly once per build,
across however many pages the table itself needs for its own
pagination -- never redrawn again on a later top-view-grid continuation
page. A real 1-SKU/qty-1,000 solve (R26's own repro, re-run through the
real solver) packs enough cases per layer that its 50-row table fits a
single page, so R26's "redraw the small table for context on every
continuation page" rule (keyed on the table itself fitting one page)
redrew the *same* 50-row table on all 17 remaining grid pages, giving a
19-page document for an ordinary, legal 1-pallet order. Continuation
pages now carry only the top-view grid (and, on the build's last page,
the side elevation); the repeated "Build B1 (continued)" header is
enough context when flipping pages.
"""

from collections import Counter
from collections.abc import Sequence
from datetime import UTC, datetime
from io import BytesIO
from typing import Literal

from palletopt_solver.mixed import MixedPalletInputs, MixedPalletResult, MixedSku
from palletopt_solver.mixed.models import MixedLayer, PalletBuild
from pydantic import BaseModel, ConfigDict, field_validator
from reportlab.graphics import renderPDF
from reportlab.graphics.shapes import Drawing, Rect, String
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, letter
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfgen import canvas

from .report import TIMES, _sanitize_text, fmt_length, fmt_pct, fmt_weight

MAX_SKU_ROWS_PER_PAGE = 30
MAX_BUILD_PAGES = 60
MIN_HEADER_ROW_GAP = 3.0

FOOTER_NOTE = (
    "Support and crush limits are checked with an approximate load model "
    "(rigid cases, weight shared by contact area). Centre of gravity assumes "
    "uniform density within each case; wrap/strapping are not assessed."
)

LAYER_KIND_LABELS: dict[str, str] = {
    "full": "Full",
    "partial": "Partial",
    "mixed": "Mixed",
    "top": "Top only",
}

SKU_TABLE_HEADERS = [
    "SKU",
    "Name",
    "L \u00d7 W \u00d7 H",
    "Weight",
    "Qty",
    "Orientation",
    "Max weight on top",
    "Top only",
]
_SKU_TABLE_COL_FRACS = (0.08, 0.16, 0.22, 0.09, 0.06, 0.15, 0.15, 0.09)

BUILD_LIST_HEADERS = ["Layer", "Kind", "Contents", "Height", "Weight"]
_BUILD_LIST_COL_FRACS = (0.12, 0.13, 0.45, 0.14, 0.16)

_MARGIN = 40.0
_GUTTER = 12.0
_CAPTION_GAP = 14.0
_FOOTER_RESERVE = 20.0
_LAYER_BOX_H = 90.0
_LAYERS_PER_ROW = 3
_MIN_BAND_LABEL_H = 8.0


MAX_RAW_BUILD_IDS = 2000


class MixedReportRequest(BaseModel):
    """Request body for `POST /api/mixed-pallet/report.pdf` (design spec
    §6, §9). The server always re-solves from `inputs` (never trusts
    client-supplied geometry), through the shared `run_mixed` helper.
    `build_ids` (set) renders only those builds' pages, in the given
    order, and bypasses the `MAX_BUILD_PAGES` cap on *distinct* ids
    (`select_builds` still de-dupes and caps distinct ids -- R34/API-I1).

    A raw `build_ids` list longer than `MAX_RAW_BUILD_IDS` is rejected
    by this field validator before any solve or draw work ever starts
    (R34/API-I1): the repeated-valid-id DoS itself is closed by
    `select_builds`'s de-dupe, but this is a cheap belt-and-suspenders
    bound on the request body itself.
    """

    model_config = ConfigDict(extra="forbid")

    inputs: MixedPalletInputs
    unit_system: Literal["imperial", "metric"]
    build_ids: list[str] | None = None

    @field_validator("build_ids")
    @classmethod
    def _cap_raw_build_ids(cls, v: list[str] | None) -> list[str] | None:
        if v is not None and len(v) > MAX_RAW_BUILD_IDS:
            raise ValueError(f"Send at most {MAX_RAW_BUILD_IDS} build_ids per request.")
        return v


class UnknownBuildIdError(Exception):
    """Raised by `select_builds` for a `build_ids` entry not present in
    `result.builds`. `index` is the entry's position in the request's
    `build_ids` list (for the 422 loc `["body", "build_ids", index]`).
    """

    def __init__(self, index: int, build_id: str):
        self.index = index
        self.build_id = build_id
        super().__init__(f"unknown build_id {build_id!r} at index {index}")


class TooManyBuildIdsError(Exception):
    """Raised by `select_builds` when more than `MAX_BUILD_PAGES`
    *distinct* build ids remain after de-duplication (R34/API-I1).
    `distinct_count` is the number of distinct ids requested, for the
    422 body.
    """

    def __init__(self, distinct_count: int):
        self.distinct_count = distinct_count
        super().__init__(f"{distinct_count} distinct build_ids requested, more than MAX_BUILD_PAGES")


def select_builds(result: MixedPalletResult, build_ids: list[str] | None) -> list[PalletBuild]:
    """`build_ids=None` -> every build, in result order. Otherwise the
    named builds, in the *requested* order (so "download a single
    build's PDF" by passing one id works).

    Repeated ids are de-duplicated first, preserving first-seen order
    (R34/API-I1): a body like `["B1"] * 5000` costs one lookup, not
    5,000, closing the PDF-rendering DoS the repeated-id case opened
    (`MAX_BUILD_PAGES` used to apply only on the `build_ids=None` path).
    `TooManyBuildIdsError` is then raised if more than `MAX_BUILD_PAGES`
    *distinct* ids remain -- a legitimately large, distinct request
    still has to pick a bounded set to render in one PDF.
    `UnknownBuildIdError` is raised for the first distinct id not found.
    """
    if build_ids is None:
        return list(result.builds)
    deduped = list(dict.fromkeys(build_ids))
    if len(deduped) > MAX_BUILD_PAGES:
        raise TooManyBuildIdsError(len(deduped))
    by_id = {b.build_id: b for b in result.builds}
    selected: list[PalletBuild] = []
    for i, build_id in enumerate(deduped):
        if build_id not in by_id:
            raise UnknownBuildIdError(i, build_id)
        selected.append(by_id[build_id])
    return selected


# --- pure text (never a second copy; build_mixed_report draws these) ------


def _plural(n: int, singular: str, pluralform: str | None = None) -> str:
    """Mirrors `mixedText.ts`'s `plural()`: default plural is `singular + 's'`
    (R22.3, so the PDF never says "1 pallets" or "1 mixed layers")."""
    pf = pluralform if pluralform is not None else f"{singular}s"
    return singular if n == 1 else pf


def _commas(n: int) -> str:
    return f"{n:,}"


def strategy_label(strategy: str) -> str:
    """R22.4: the PDF never shows an internal plan id (e.g.
    "mixed/extreme_point/0.15") -- `meta.plans_tried` stays API-only.
    R26: only the literal "separate" strategy value states the
    separate-pallets sentence; everything else -- the binary "mixed"
    value, or (defensively) a raw plan id of any shape, including the
    "stack/..." plans S7 is adding to the portfolio -- states the
    mixed sentence, so a stack plan id can never fall through to the
    wrong sentence.
    """
    return "Each SKU on its own pallets" if strategy == "separate" else "Mixed SKUs on shared pallets"


def summary_line_text(summary) -> str:
    """The exact sentence `mixedText.ts`'s `summaryLine` builds for the web
    (R22.3), e.g. "7 pallets (3 builds) \u00b7 1,240 cases \u00b7 at least 5
    pallets \u00b7 71% of usable volume \u00b7 2 mixed layers": plural nouns,
    thousands separators, a rounded whole-number volume percentage, and the
    mixed-layers clause omitted when there are none.
    """
    parts = [
        f"{_commas(summary.pallets)} {_plural(summary.pallets, 'pallet')} "
        f"({_commas(summary.builds)} {_plural(summary.builds, 'build')})",
        f"{_commas(summary.cases)} {_plural(summary.cases, 'case')}",
        f"at least {_commas(summary.lower_bound.value)} {_plural(summary.lower_bound.value, 'pallet')}",
        f"{round(summary.volume_used_frac * 100)}% of usable volume",
    ]
    if summary.mixed_layers > 0:
        parts.append(f"{_commas(summary.mixed_layers)} {_plural(summary.mixed_layers, 'mixed layer')}")
    return " \u00b7 ".join(parts)


def pallet_lines(inputs: MixedPalletInputs, unit_system: str) -> list[str]:
    """R26/A2-I1: `pallet.name` is sanitized here (inline, consistent
    with how `unplaceable_lines` already sanitizes `u.detail` inline)
    -- it's free text with no pattern restriction, unlike `sku_id`.
    """
    pallet = inputs.pallet
    constraints = inputs.constraints
    max_off_centre = (
        "none"
        if constraints.max_cog_offset_mm is None
        else fmt_length(constraints.max_cog_offset_mm, unit_system)
    )
    return [
        f"Pallet: {_sanitize_text(pallet.name)} \u2014 {fmt_length(pallet.length_mm, unit_system)} {TIMES} "
        f"{fmt_length(pallet.width_mm, unit_system)} {TIMES} {fmt_length(pallet.height_mm, unit_system)}, "
        f"{fmt_weight(pallet.weight_kg, unit_system)}",
        f"Max load height: {fmt_length(constraints.max_load_height_mm, unit_system)}; "
        f"Max gross weight: {fmt_weight(constraints.max_gross_weight_kg, unit_system)}",
        f"Min support: {fmt_pct(constraints.min_support_frac)}",
        # Phase 4.1 (task A4, spec B9): "Max off-centre: none" when
        # `constraints.max_cog_offset_mm` is unset (B2's no-limit default),
        # else the value formatted exactly like every other length field in
        # this module (`fmt_length`, same unit-system rule).
        f"Max off-centre: {max_off_centre}",
    ]


def _orientation_label(allowed_upright: Sequence[str]) -> str:
    """R22.2: "This side up" (H only), "Any side up" (H, W, L), else the
    allowed letters -- mirrors the web's §8 orientation wording."""
    s = set(allowed_upright)
    if s == {"H"}:
        return "This side up"
    if s == {"H", "W", "L"}:
        return "Any side up"
    return "/".join(allowed_upright)


def sku_row_fields(sku: MixedSku, unit_system: str) -> list[str]:
    """One SKU-table row's column values, in `SKU_TABLE_HEADERS` order
    (R22.2) -- the single source `build_mixed_report` draws from."""
    dims = (
        f"{fmt_length(sku.length_mm, unit_system)} {TIMES} {fmt_length(sku.width_mm, unit_system)} "
        f"{TIMES} {fmt_length(sku.height_mm, unit_system)}"
    )
    max_top = (
        fmt_weight(sku.max_load_on_top_kg, unit_system) if sku.max_load_on_top_kg is not None else "No limit"
    )
    return [
        sku.sku_id,
        sku.name or "",
        dims,
        fmt_weight(sku.weight_kg, unit_system),
        str(sku.qty),
        _orientation_label(sku.allowed_upright),
        max_top,
        "Yes" if sku.top_only else "No",
    ]


def summary_lines(result: MixedPalletResult, unit_system: str) -> list[str]:
    del unit_system  # summary counts/fractions carry no unit (I1 n/a here)
    s = result.summary
    return [
        summary_line_text(s),
        f"Full layers: {s.full_layers}; Top-only pallets: {s.top_only_pallets}",
        "Each SKU on its own pallets \u2014 mixing didn't save a pallet."
        if s.strategy == "separate"
        else f"{strategy_label(s.strategy)}.",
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
        f"Build {build.build_id} {TIMES} {build.copies} {_plural(build.copies, 'pallet')}",
        f"Load height: {fmt_length(build.load_height_mm, unit_system)}; "
        f"Gross weight: {fmt_weight(build.gross_weight_kg, unit_system)}",
        cog_line(build, unit_system),
        f"SKU counts: {_sku_counts_text(build)}",
    ]


def cog_line(build: PalletBuild, unit_system: str) -> str:
    """Phase 4.1 (task A4, spec B9): the per-build load-balance line, e.g.
    "Load centre of gravity: 167.9 mm from the deck centre". `cog_within_limit`
    is `None` (no limit set, B6) or `True` (within the limit) -> the plain
    sentence. `False` (B3/B5: only possible because `can_add` never checks
    balance on an empty pallet) appends the matching wording: a one-layer
    build gets the B5 single-layer exception sentence ("Single layer --
    can't be rebalanced by stacking"); a multi-layer build over the limit
    gets the web's own `mixedText.ts` `OVER_LIMIT_TEXT` literal ("over
    limit"), kept word-for-word so the two surfaces never drift apart.
    """
    base = f"Load centre of gravity: {fmt_length(build.cog_offset_mm, unit_system)} from the deck centre"
    if build.cog_within_limit is False:
        if len(build.layers) == 1:
            return f"{base} \u2014 Single layer \u2014 can't be rebalanced by stacking"
        return f"{base} \u2014 over limit"
    return base


def build_continued_header_text(build_id: str) -> str:
    """R24.3: the page title on every page after a build's first (its
    top-view grid continuing, its build-list table continuing) -- the
    single source `_draw_build_header` draws from.
    """
    return f"Build {build_id} (continued)"


def layer_caption(layer: MixedLayer) -> str:
    return f"Layer {layer.index + 1} \u2014 top view"


def _layer_contents_text(layer: MixedLayer) -> str:
    counts = Counter(p.sku_id for p in layer.placements)
    return ", ".join(f"{n}{TIMES}{sid}" for sid, n in counts.items())


def layer_detail_line(layer: MixedLayer) -> str:
    kind_label = LAYER_KIND_LABELS[layer.kind]
    return f"Layer {layer.index + 1} \u00b7 {kind_label} \u2014 {_layer_contents_text(layer)}"


def build_list_row_fields(layer: MixedLayer, unit_system: str) -> list[str]:
    """One build-list-table row, in `BUILD_LIST_HEADERS` order (R22.5)."""
    return [
        f"Layer {layer.index + 1}",
        LAYER_KIND_LABELS[layer.kind],
        _layer_contents_text(layer),
        fmt_length(layer.height_mm, unit_system),
        fmt_weight(layer.weight_kg, unit_system),
    ]


def layer_band_label(layer: MixedLayer, unit_system: str) -> str:
    """R22.6: a side-elevation band's own label, e.g. "Layer 2 \u00b7 250.0 mm"."""
    return f"Layer {layer.index + 1} \u00b7 {fmt_length(layer.height_mm, unit_system)}"


def layer_band_group_label(layers: Sequence[MixedLayer], start: int, end: int, unit_system: str) -> str:
    """R26 (A2-C1): one side-elevation band label for a *group* of
    layers too thin to label individually (e.g. "Layers 1\u20135 \u00b7 75.0 mm"
    for five 15 mm layers) -- falls back to `layer_band_label` when the
    group is a single layer, so the common (tall-band) case is
    unchanged.
    """
    if start == end:
        return layer_band_label(layers[start], unit_system)
    total_h = sum(layers[i].height_mm for i in range(start, end + 1))
    return (
        f"Layers {layers[start].index + 1}\u2013{layers[end].index + 1} \u00b7 "
        f"{fmt_length(total_h, unit_system)}"
    )


def side_elevation_caption(build: PalletBuild, unit_system: str) -> str:
    """R22.6: the load-height sentence lives in this caption drawn below the
    side-elevation drawing -- never inside it, where it used to cross a band."""
    return f"Side elevation \u2014 Load height {fmt_length(build.load_height_mm, unit_system)}"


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


def _fit_text(text: str, max_w: float, font_name: str, font_size: float) -> str:
    """Ellipsise `text` so it never overflows `max_w` at `font_size` --
    keeps a table's columns aligned (R22.2/R22.5) even with a long
    name, and (R26/A2-I2) keeps a top-view's SKU-id label inside its
    own case rect. Measured via `pdfmetrics.stringWidth` directly, not
    a live `canvas.Canvas`, so it works both inside a table draw
    (which has a canvas) and inside `layer_top_view_drawing` (a pure
    `Drawing`-returning function that never sees one).
    """
    if max_w <= 0 or pdfmetrics.stringWidth(text, font_name, font_size) <= max_w:
        return text
    ell = "\u2026"
    while text and pdfmetrics.stringWidth(text + ell, font_name, font_size) > max_w:
        text = text[:-1]
    return (text + ell) if text else ell


def table_header_rule_y(header_y: float, header_font_size: float) -> float:
    """y of a table's header rule, a fixed gap below the header text's own
    baseline `header_y` (unchanged since R22.2)."""
    return header_y - header_font_size - 2.0


def table_first_row_y(rule_y: float, row_font_name: str, row_font_size: float) -> float:
    """R24.1: a table's first body row's baseline, placed so the row's own
    glyph ascent still leaves >= `MIN_HEADER_ROW_GAP` pt of clear space
    below the header rule (previously ~0.5 pt regardless of font, so rows
    visually sat on the rule)."""
    ascent, _descent = pdfmetrics.getAscentDescent(row_font_name, row_font_size)
    return rule_y - ascent - MIN_HEADER_ROW_GAP


def build_list_rows_that_fit(rows_count: int, first_row_y: float, min_y: float, row_h: float) -> int:
    """R26 (A2-C1): how many of `rows_count` rows fit between
    `first_row_y` (a table's first body row's own baseline, as
    `table_first_row_y` returns) and `min_y` (the footer-reserve line)
    at `row_h` points per row -- the single source both the real
    build-list-table pagination and this module's tests reason from,
    so "a table's rows never cross the footer" can be asserted without
    a live canvas. Returns 0 when even the first row wouldn't fit.
    """
    if first_row_y < min_y:
        return 0
    fit = int((first_row_y - min_y) // row_h) + 1
    return min(fit, rows_count)


def _draw_table_header(
    c: canvas.Canvas,
    headers: Sequence[str],
    col_widths: Sequence[float],
    x: float,
    y: float,
    header_font_size: float,
) -> tuple[list[float], float]:
    """Draws a table's bold header row and its rule; returns the
    per-column x positions and the rule's y. Shared by `_draw_table`
    (the SKU table, unbounded) and `_draw_build_list_table` (R26/
    A2-C1, paginated) so the two tables' header styling can never
    drift apart.
    """
    xs: list[float] = []
    cx = x
    for w in col_widths:
        xs.append(cx)
        cx += w
    c.setFont("Helvetica-Bold", header_font_size)
    for hx, htext, w in zip(xs, headers, col_widths, strict=True):
        c.drawString(hx, y, _fit_text(htext, w - 4, "Helvetica-Bold", header_font_size))
    rule_y = table_header_rule_y(y, header_font_size)
    c.setLineWidth(0.5)
    c.line(x, rule_y, cx, rule_y)
    return xs, rule_y


def _draw_table(
    c: canvas.Canvas,
    headers: Sequence[str],
    rows: Sequence[Sequence[str]],
    col_widths: Sequence[float],
    x: float,
    y: float,
    *,
    header_font_size: float = 7.5,
    row_font_size: float = 7.0,
    row_h: float = 9.0,
) -> float:
    """A real table (R22.2/R22.5): a bold header row, a rule, then body
    rows aligned to the same per-column x positions, text ellipsised to
    its own column so columns never run into each other. R24.1: the
    first body row is placed `table_first_row_y` below the rule, which
    leaves >= `MIN_HEADER_ROW_GAP` pt of clear space below the rule even
    after the row's own glyph ascent (previously ~0.5 pt, so rows looked
    like they sat on the rule). Used for the (always short, fixed-size-
    chunked) SKU table -- draws every given row unbounded; the
    build-list table's own pagination is `_draw_build_list_table`
    (R26/A2-C1), which bounds itself instead. Returns the y position
    just below the last row.
    """
    xs, rule_y = _draw_table_header(c, headers, col_widths, x, y, header_font_size)
    y = table_first_row_y(rule_y, "Helvetica", row_font_size)
    c.setFont("Helvetica", row_font_size)
    for row in rows:
        for hx, cell, w in zip(xs, row, col_widths, strict=True):
            c.drawString(hx, y, _fit_text(_sanitize_text(cell), w - 4, "Helvetica", row_font_size))
        y -= row_h
    return y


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
        label = _fit_text(_sanitize_text(p.sku_id), max(p.dx_mm * scale - 4.0, 0.0), "Helvetica", 6.0)
        drawing.add(
            String(
                tx(p.x_mm) + 2,
                ty(p.y_mm) + 2,
                label,
                fontName="Helvetica",
                fontSize=6.0,
                fillColor=colors.black,
            )
        )
    return drawing


def _label_groups(band_heights: Sequence[float], min_h: float) -> list[tuple[int, int]]:
    """R26 (A2-C1): groups consecutive 0-based band indices for
    side-elevation labelling -- each group accumulates bands until its
    own total height reaches `min_h` (so a label is drawn once per
    group instead of once per too-thin band, which would overlap its
    neighbours). A trailing remainder shorter than `min_h` (e.g. 77
    layers grouped 5-at-a-time leaves 2 left over) is merged into the
    previous group rather than left as its own short, too-close-to-its-
    neighbour group -- every returned group's own height is `>= min_h`
    except when there's only one group in total. Returns
    `[(start, end), ...]` inclusive index pairs.
    """
    groups: list[tuple[int, int]] = []
    start = 0
    acc = 0.0
    for i, h in enumerate(band_heights):
        acc += h
        if acc >= min_h or i == len(band_heights) - 1:
            groups.append((start, i))
            start = i + 1
            acc = 0.0
    if len(groups) >= 2:
        last_start, last_end = groups[-1]
        last_h = sum(band_heights[last_start : last_end + 1])
        if last_h < min_h:
            prev_start, _prev_end = groups[-2]
            groups[-2] = (prev_start, last_end)
            groups.pop()
    return groups


def build_side_elevation_drawing(
    build: PalletBuild,
    pallet_length_mm: float,
    pallet_height_mm: float,
    unit_system: str,
    box_w: float,
    box_h: float,
) -> Drawing:
    """A side elevation of the build's stack (spec §9, R22.6): a shaded
    deck band, one outlined band per layer drawn at that layer's own
    x-extent (its placements' bounding box, not the full pallet width),
    each labelled ("Layer N \u00b7 250 mm") just outside its own band so
    no label ever crosses a line. The load-height sentence used to be
    drawn inside this box and could cross a band; it now lives in
    `side_elevation_caption`, drawn by the caller below the drawing.
    """
    span_x = max(pallet_length_mm, 1.0)
    total_h = max(build.load_height_mm, 1.0)
    dim_left_w = 4.0
    dim_right_w = 95.0
    top_pad = 10.0
    bottom_pad = 4.0
    available_w = max(box_w - dim_left_w - dim_right_w, 10.0)
    available_h = max(box_h - bottom_pad - top_pad, 10.0)
    scale = min(available_w / span_x, available_h / total_h)

    x0, y0 = dim_left_w, bottom_pad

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
        placements = layer.placements
        if placements:
            x_min = min(p.x_mm for p in placements)
            x_max = max(p.x_mm + p.dx_mm for p in placements)
        else:
            x_min, x_max = 0.0, pallet_length_mm
        band_y = ty(pallet_height_mm + layer.z_mm)
        band_h = layer.height_mm * scale
        drawing.add(
            Rect(
                tx(x_min),
                band_y,
                max((x_max - x_min) * scale, 1.0),
                band_h,
                fillColor=None,
                strokeColor=colors.black,
            )
        )

    # R26 (A2-C1): labels are drawn in a second pass, grouped where
    # individual bands are too thin (`_MIN_BAND_LABEL_H`) to each carry
    # their own label without overlapping the next one.
    layers = build.layers
    band_heights_pt = [layer.height_mm * scale for layer in layers]
    for start, end in _label_groups(band_heights_pt, _MIN_BAND_LABEL_H):
        group_layers = layers[start : end + 1]
        group_placements = [p for layer in group_layers for p in layer.placements]
        x_max = max((p.x_mm + p.dx_mm for p in group_placements), default=pallet_length_mm)
        group_bottom_z = layers[start].z_mm
        group_top_z = layers[end].z_mm + layers[end].height_mm
        band_y = ty(pallet_height_mm + group_bottom_z)
        band_h = (group_top_z - group_bottom_z) * scale
        drawing.add(
            String(
                tx(x_max) + 4,
                band_y + max(band_h / 2.0 - 2.5, 0.0),
                layer_band_group_label(layers, start, end, unit_system),
                fontName="Helvetica",
                fontSize=6.0,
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
    """Page 1 (+ SKU-table continuation pages above 30 rows, spec §9):
    inputs, the SKU table, the results summary and the unplaceable list
    together, in that order (R22.1 -- no near-empty page 2 for a small
    order). Only the SKU-table continuation pages (between chunks) get
    their own `showPage()`; the results/unplaceable sections are drawn
    straight after the SKU table's own last page, since 30 rows of
    table plus these two short sections always clears the page's bottom
    margin at this font size (measured on the shorter of A4/letter).
    """
    unit_system = req.unit_system
    skus = req.inputs.skus
    chunks = [skus[i : i + MAX_SKU_ROWS_PER_PAGE] for i in range(0, len(skus), MAX_SKU_ROWS_PER_PAGE)]
    if not chunks:
        chunks = [[]]
    table_w = page_w - 2 * margin
    sku_col_widths = [f * table_w for f in _SKU_TABLE_COL_FRACS]

    y = page_h - margin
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
        rows = [sku_row_fields(sku, unit_system) for sku in chunk]
        y = _draw_table(c, SKU_TABLE_HEADERS, rows, sku_col_widths, margin, y)

        if i < len(chunks) - 1:
            c.showPage()

    y -= 10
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
    title = build_continued_header_text(build.build_id) if continued else f"Build {build.build_id}"
    c.drawString(margin, y, title)
    y -= 20
    if not continued:
        c.setFont("Helvetica", 9)
        for line in build_header_lines(build, unit_system):
            c.drawString(margin, y, line)
            y -= 11
        y -= 6
    return y


def _draw_build_list_table(
    c: canvas.Canvas,
    rows: Sequence[Sequence[str]],
    col_widths: Sequence[float],
    margin: float,
    y: float,
    min_y: float,
) -> tuple[float, int]:
    """R22.5/R24.3/R26 (A2-C1): draws the "Build list" caption, header
    row and as many of `rows` as `build_list_rows_that_fit` says fit
    above `min_y` (the footer-reserve line). Returns the y position
    just below the last row drawn and the count of rows actually
    drawn, so the caller can continue the rest on a fresh page (header
    row repeated, same pagination convention
    `_draw_all_builds_summary_page`'s >60-build table already uses) --
    a many-layer build's table can no longer silently drive `y` below
    the page and push its top-view grid and side elevation off every
    page.
    """
    c.setFont("Helvetica-Bold", 10)
    c.drawString(margin, y, "Build list")
    y -= 13
    xs, rule_y = _draw_table_header(c, BUILD_LIST_HEADERS, col_widths, margin, y, 7.5)
    row_y = table_first_row_y(rule_y, "Helvetica", 7.0)
    n = build_list_rows_that_fit(len(rows), row_y, min_y, row_h=10.0)
    c.setFont("Helvetica", 7.0)
    for row in rows[:n]:
        for hx, cell, w in zip(xs, row, col_widths, strict=True):
            c.drawString(hx, row_y, _fit_text(_sanitize_text(cell), w - 4, "Helvetica", 7.0))
        row_y -= 10.0
    return row_y, n


def _draw_build_pages(
    c: canvas.Canvas, req: MixedReportRequest, build: PalletBuild, page_w: float, page_h: float, margin: float
) -> None:
    """One or more pages per build (spec §9, R24.3, R26, R30): header, the
    build-list table (R22.5), then per-layer top views in a grid (3 per
    row), then the side elevation, with the approximation footer on
    every page the build spans.

    R26 (A2-C1): the build-list table itself paginates first, across
    as many pages as its own rows need (header row repeated) -- a
    many-layer build (e.g. 77 layers) can no longer drive `y` below
    the page and silently push the top-view grid and side elevation
    off every page.

    R30 (A2-F3-C1): the table is then drawn once per build, full stop
    -- it is never redrawn again once the top-view grid starts, on any
    continuation page. R26 kept redrawing a small (single-page) table
    on every later grid page "for context", but a real multi-layer
    solve (R26's own repro's 50-row table, re-run through the real
    solver) is exactly the common case that rule made worse: the small
    table is cheap per redraw but gets redrawn on dozens of pages,
    ballooning a 1-pallet order to 19 pages. The repeated
    "Build B1 (continued)" header is enough context on its own. The
    side elevation is placed only once, right after the last top view
    -- never reserved mid-grid, so top-view rows pack as tightly as
    they actually fit.
    """
    pallet = req.inputs.pallet
    unit_system = req.unit_system
    box_w = (page_w - 2 * margin - (_LAYERS_PER_ROW - 1) * _GUTTER) / _LAYERS_PER_ROW
    side_box_h = page_h * 0.2
    table_w = page_w - 2 * margin
    build_list_col_widths = [f * table_w for f in _BUILD_LIST_COL_FRACS]
    min_table_y = margin + _FOOTER_RESERVE

    def new_build_page() -> float:
        _draw_footer(c, margin)
        c.showPage()
        return _draw_build_header(c, build, unit_system, page_h, margin, continued=True)

    all_rows = [build_list_row_fields(layer, unit_system) for layer in build.layers]
    y = _draw_build_header(c, build, unit_system, page_h, margin, continued=False)
    remaining = all_rows
    while True:
        y, drawn = _draw_build_list_table(c, remaining, build_list_col_widths, margin, y, min_table_y)
        assert drawn > 0, "a fresh page must fit at least one build-list row (A2-C1)"
        remaining = remaining[drawn:]
        if not remaining:
            break
        y = new_build_page()

    row_top = y - 10
    col = 0

    def new_page() -> float:
        return new_build_page() - 10

    for layer in build.layers:
        if col == _LAYERS_PER_ROW:
            col = 0
            row_top -= _LAYER_BOX_H + _CAPTION_GAP
        if row_top - _LAYER_BOX_H < margin + _FOOTER_RESERVE + _CAPTION_GAP:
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
    caption = _sanitize_text(side_elevation_caption(build, unit_system))[:120]
    c.drawString(margin, row_top - side_box_h - 10, caption)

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
