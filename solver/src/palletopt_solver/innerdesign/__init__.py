"""Inner cartons package (spec §4-5, Phase 3). Public symbols are added
incrementally as parallel lanes land (I2 `paperboard.py` geometry, I3
inner enumeration, I5 `design_cases_v3`); this seam currently re-exports
only I1's wire models (`models.py`) and paperboard catalog (`catalog.py`).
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
]
