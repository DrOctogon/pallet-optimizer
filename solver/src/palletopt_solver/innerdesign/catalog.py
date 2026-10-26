"""Paperboard table and inner-style a11y copy for Case Designer's inner
carton step (spec §4.2; task I1).
"""

from palletopt_solver.innerdesign.models import InnerStyle, PaperBoard

# --- §4.2 paperboard table defaults ---------------------------------------

PAPERBOARDS: tuple[PaperBoard, ...] = (
    PaperBoard(key="sbs-16", name="SBS 16 pt", caliper_mm=0.406, grammage_gsm=352.0, derived=False),
    PaperBoard(key="sbs-18", name="SBS 18 pt", caliper_mm=0.457, grammage_gsm=396.0, derived=False),
    PaperBoard(key="sbs-24", name="SBS 24 pt", caliper_mm=0.610, grammage_gsm=528.0, derived=False),
    PaperBoard(
        key="fbb-18", name="Folding boxboard 18 pt", caliper_mm=0.457, grammage_gsm=396.0, derived=True
    ),
    PaperBoard(key="ccnb-20", name="Recycled CCNB 20 pt", caliper_mm=0.508, grammage_gsm=440.0, derived=True),
)

# --- §9 a11y copy: one line per inner style -------------------------------

INNER_STYLE_DESCRIPTIONS: dict[InnerStyle, str] = {
    "rte": "Reverse tuck end: The top and bottom tucks fold in from opposite panels.",
    "ste": "Straight tuck end: The top and bottom flaps hinge from the same panel and tuck the same way.",
    "seal_end": "Seal end: Both ends are full-overlap flaps that are glued shut, with no tucks.",
    "auto_bottom": (
        "Auto-bottom (crash lock): A crash-lock bottom pops flat to close, with a reverse tuck top."
    ),
}
