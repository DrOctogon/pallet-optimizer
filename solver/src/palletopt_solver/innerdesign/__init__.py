"""Inner cartons package (spec §4-5, Phase 3). Re-exports I1's wire
models (`models.py`), the paperboard catalog (`catalog.py`) and I5's
joint sweep entry points (`sweep.py`: `design_cases_v3`, `to_v3_result`).
"""

from palletopt_solver.innerdesign.catalog import INNER_STYLE_DESCRIPTIONS, PAPERBOARDS
from palletopt_solver.innerdesign.models import (
    CandidateV3,
    CaseArrangement,
    CaseDesignInputsV3,
    CaseDesignMetaV3,
    CaseDesignResultV3,
    DesignedInnerSizing,
    FixedInnerSizing,
    InnerArrangement,
    InnerBlank,
    InnerClearance,
    InnerRecord,
    InnerSpec,
    InnerStyle,
    PaperBoard,
)
from palletopt_solver.innerdesign.sweep import design_cases_v3, to_v3_result

__all__ = [
    "CandidateV3",
    "CaseArrangement",
    "CaseDesignInputsV3",
    "CaseDesignMetaV3",
    "CaseDesignResultV3",
    "DesignedInnerSizing",
    "FixedInnerSizing",
    "INNER_STYLE_DESCRIPTIONS",
    "InnerArrangement",
    "InnerBlank",
    "InnerClearance",
    "InnerRecord",
    "InnerSpec",
    "InnerStyle",
    "PAPERBOARDS",
    "PaperBoard",
    "design_cases_v3",
    "to_v3_result",
]
