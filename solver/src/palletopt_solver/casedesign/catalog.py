"""Board table, allowance defaults and standard case-size presets for
Case Designer (spec §4.3, §4.3a; task P1).
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from palletopt_solver.casedesign.models import Allowances, Board, CaseSpec, CaseStyle, LibraryCase

# --- §4.3 board table defaults -------------------------------------------

BOARDS: tuple[Board, ...] = (
    Board(key="e", name="E flute single wall", caliper_mm=1.5, grammage_gsm=462.4),
    Board(key="b", name="B flute single wall", caliper_mm=3.0, grammage_gsm=468.4),
    Board(key="c", name="C flute single wall", caliper_mm=4.0, grammage_gsm=481.6),
    Board(key="eb", name="EB double wall", caliper_mm=4.5, grammage_gsm=750.8),
    Board(key="bc", name="BC double wall", caliper_mm=7.0, grammage_gsm=770.0),
)

# --- §4.3 default allowances per style -----------------------------------

_DEFAULT_ALLOWANCES: dict[CaseStyle, Allowances] = {
    "rsc": Allowances(length_t=2, width_t=2, height_t=4),
    "fol": Allowances(length_t=2, width_t=2, height_t=6),
    "wrap": Allowances(length_t=4, width_t=2, height_t=2),
}


def default_allowances(style: CaseStyle) -> Allowances:
    """The style's default allowances (spec §4.3 table): RSC {2,2,4}, FOL
    {2,2,6}, wrap {4,2,2}."""
    return _DEFAULT_ALLOWANCES[style]


def resolve_allowances(spec: CaseSpec | LibraryCase) -> Allowances:
    """`spec.allowances`, or the style default when it's `null` (spec
    §4.1: "`allowances: null` means the style default"; §11a extends this
    to `LibraryCase.allowances`, matching saved cases)."""
    return spec.allowances if spec.allowances is not None else default_allowances(spec.style)


# --- §4.3a standard case-size presets -------------------------------------


class CasePreset(BaseModel):
    """`GET /api/case-presets` entry (spec §4.3a)."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    key: str
    name: str
    group: Literal["iso_modular", "us_stock"]
    basis: Literal["outside", "inside"]
    length_mm: float = Field(gt=0)
    width_mm: float = Field(gt=0)
    height_mm: float | None = Field(default=None, gt=0)
    source: str = Field(min_length=1)


_ISO_SOURCE = "ISO 3394:2012 module 600×400 and sub-multiples (DIN 55510 selection series)"

# (key, length_mm, width_mm) — outside basis, plan-only (height null).
_ISO_MODULAR: tuple[tuple[str, float, float], ...] = (
    ("iso-600x400", 600.0, 400.0),
    ("iso-600x200", 600.0, 200.0),
    ("iso-400x300", 400.0, 300.0),
    ("iso-300x200", 300.0, 200.0),
    ("iso-300x400", 300.0, 400.0),
    ("iso-200x150", 200.0, 150.0),
)

_US_SOURCE = "Common US stock RSC sizes (box-seller catalogues; inside dimensions)"
_IN_TO_MM = 25.4

# (key, length_in, width_in, height_in) — inside basis.
_US_STOCK: tuple[tuple[str, float, float, float], ...] = (
    ("us-8x8x8", 8, 8, 8),
    ("us-10x10x10", 10, 10, 10),
    ("us-12x9x6", 12, 9, 6),
    ("us-12x12x12", 12, 12, 12),
    ("us-14x14x14", 14, 14, 14),
    ("us-16x12x8", 16, 12, 8),
    ("us-16x12x12", 16, 12, 12),
    ("us-18x12x12", 18, 12, 12),
    ("us-18x18x16", 18, 18, 16),
    ("us-20x16x12", 20, 16, 12),
    ("us-24x18x16", 24, 18, 16),
    ("us-24x18x18", 24, 18, 18),
)

CASE_PRESETS: tuple[CasePreset, ...] = tuple(
    CasePreset(
        key=key,
        name=f"{int(length_mm)} × {int(width_mm)} mm",
        group="iso_modular",
        basis="outside",
        length_mm=length_mm,
        width_mm=width_mm,
        height_mm=None,
        source=_ISO_SOURCE,
    )
    for key, length_mm, width_mm in _ISO_MODULAR
) + tuple(
    CasePreset(
        key=key,
        name=f"{length_in} × {width_in} × {height_in} in",
        group="us_stock",
        basis="inside",
        length_mm=round(length_in * _IN_TO_MM, 6),
        width_mm=round(width_in * _IN_TO_MM, 6),
        height_mm=round(height_in * _IN_TO_MM, 6),
        source=_US_SOURCE,
    )
    for key, length_in, width_in, height_in in _US_STOCK
)
