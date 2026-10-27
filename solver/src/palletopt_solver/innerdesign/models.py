"""Wire Format v3 pydantic models for Case Designer's inner-carton step
(spec §4.1, §4.6, §5.4; task I1). Mirrors `casedesign.models`' conventions
exactly: every model is frozen and forbids unknown fields (`_Wire`), and
cross-field errors are raised as
`pydantic_core.ValidationError.from_exception_data` with an explicit
`loc` so FastAPI's 422 shows a field path.

Every v2 field of `CaseDesignInputs`/`Candidate` is reused by import from
`casedesign.models` (never copied): `Product`, `Clearance`, `CaseSpec`,
`Sizing`, `SearchLimits`, `LibraryCase`, `Dims3`, `_BlankMm`, `Arrangement`,
`PalletSummary`, `Excluded`, `CandidateSource`, `FilteredReason`. `Pallet`,
`Constraints` and `Upright` are slice 1 types, also imported.
"""

from typing import Annotated, Literal

import pydantic_core
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from pydantic import ValidationError as PydanticValidationError

from palletopt_solver.casedesign import limits as climits
from palletopt_solver.casedesign.models import (
    Arrangement,
    CandidateSource,
    CandidateWarning,
    CaseDesignInputs,
    CaseSpec,
    Clearance,
    Dims3,
    Excluded,
    FilteredReason,
    LibraryCase,
    PalletSummary,
    Product,
    SearchLimits,
    Sizing,
    _BlankMm,
)
from palletopt_solver.innerdesign import limits as ilimits
from palletopt_solver.models import Case, Constraints, Pallet, Upright

InnerStyle = Literal["rte", "ste", "seal_end", "auto_bottom"]
CandidateWarningV3 = Literal[
    "HEAVY_CASE", "DERIVED_BLANK", "PALLET_NOT_PROVEN", "DERIVED_INNER_BLANK", "DERIVED_PAPERBOARD"
]
FilteredReasonV3 = Literal[
    "OVER_MAX_INSIDE",
    "OVER_ASPECT_RATIO",
    "OVER_MAX_GROSS",
    "NO_ALLOWED_CASE_UPRIGHT",
    "NO_ALLOWED_INNER_UPRIGHT",
]


class _Wire(BaseModel):
    """Base for every v3 wire-format model: no unknown fields, immutable."""

    model_config = ConfigDict(extra="forbid", frozen=True)


def _no_duplicate_uprights(value: list[Upright]) -> list[Upright]:
    if len(set(value)) != len(value):
        raise ValueError("allowed_upright must not contain duplicates")
    return value


# --- §4.1 inner-carton entities -------------------------------------------


class PaperBoard(_Wire):
    key: str = Field(min_length=1)
    name: str = Field(min_length=1)
    caliper_mm: float = Field(ge=0.1, le=3.0)
    grammage_gsm: float = Field(ge=50, le=2000)
    derived: bool = False


class InnerBlank(_Wire):
    glue_mm: float = Field(default=15.0, ge=0, le=100)
    tuck_mm: float = Field(default=15.0, ge=0, le=100)


class InnerClearance(_Wire):
    """Insertion clearance between the product and the inner, inside the
    carton (§4.1). Field names have no `_mm` suffix because the parent
    key is already `clearance_mm`, matching `Dims3`'s convention."""

    length: float = Field(default=1.0, ge=0, le=100)
    width: float = Field(default=1.0, ge=0, le=100)
    height: float = Field(default=1.0, ge=0, le=100)


class _InnerDims3(_Wire):
    """A Fixed inner's user-entered dims: §4.6's "inner dims 1-5,000 mm"
    bound (unlike v2's `Dims3`, which is only `gt=0` for a case)."""

    length: float = Field(ge=1, le=5000)
    width: float = Field(ge=1, le=5000)
    height: float = Field(ge=1, le=5000)


_UnitsItem = Annotated[int, Field(ge=1, le=ilimits.MAX_UNITS_PER_INNER)]


class FixedInnerSizing(_Wire):
    kind: Literal["fixed"]
    basis: Literal["inside", "outside"] = "inside"
    dims_mm: _InnerDims3
    units: int = Field(ge=1, le=ilimits.MAX_UNITS_PER_INNER)


class DesignedInnerSizing(_Wire):
    kind: Literal["designed"]
    units_per_inner: list[_UnitsItem] = Field(min_length=1, max_length=ilimits.MAX_UNITS_LIST)


InnerSizing = Annotated[FixedInnerSizing | DesignedInnerSizing, Field(discriminator="kind")]


class InnerSpec(_Wire):
    style: InnerStyle
    board: PaperBoard
    blank: InnerBlank = Field(default_factory=InnerBlank)
    clearance_mm: InnerClearance = Field(default_factory=InnerClearance)
    allowed_upright: list[Upright] = Field(default_factory=lambda: ["H", "W", "L"], min_length=1)
    sizing: InnerSizing

    @field_validator("allowed_upright")
    @classmethod
    def _validate_allowed_upright(cls, value: list[Upright]) -> list[Upright]:
        return _no_duplicate_uprights(value)


def _case_level_raw_count(sizing: Sizing, library_cases: list[LibraryCase], orientations: int) -> int:
    """`casedesign.limits.raw_candidate_count`'s dispatch, with
    `orientations` passed in directly instead of derived from
    `product.allowed_upright` -- spec §4.6 rule 4: a Fixed inner's case
    level uses `O_i = 2 * |inner.allowed_upright|` in place of the
    product's orientations."""
    if sizing.kind == "search":
        return sum(climits.ordered_factorizations_count(n) for n in sizing.counts) * orientations
    if sizing.kind == "library":
        return len(sizing.case_ids) * orientations
    return orientations  # "fixed": one case size


class CaseDesignInputsV3(_Wire):
    schema_version: Literal[3]
    mode: Literal["case_design"]
    product: Product
    clearance: Clearance = Field(default_factory=Clearance)
    case: CaseSpec
    sizing: Sizing
    limits: SearchLimits = Field(default_factory=SearchLimits)
    library_cases: list[LibraryCase] = Field(default_factory=list)
    pallet: Pallet
    constraints: Constraints
    inner: InnerSpec | None = None

    def as_v2(self) -> CaseDesignInputs:
        """The same fields with `schema_version=2`, no `inner` (spec
        §4.1). A request with an inner that fails v2's own raw-candidate
        cap (computed from `product.allowed_upright`, not the inner's)
        can still legitimately raise here -- callers that need the
        inner-aware caps should validate `self` (via `model_validate`),
        not call this on an as-yet-unvalidated instance."""
        data = self.model_dump(mode="python", exclude={"inner"})
        data["schema_version"] = 2
        return CaseDesignInputs.model_validate(data)

    @model_validator(mode="after")
    def _cross_field_rules(self) -> "CaseDesignInputsV3":
        # Step 1: the v2 cross-field rules (height/weight/library ids,
        # plus v2's own raw-candidate cap), by validating a v2 dict built
        # from these fields. With `inner` present, `sizing` is swapped
        # for the smallest legal Phase 2 Fixed sizing (one case size, so
        # its raw count is just the orientations and never hits the
        # cap) so only the non-cap v2 rules run here; the §4.6 inner caps
        # in steps 2-4 below replace the v2 raw-candidate cap for a
        # request with an inner.
        v2_dict = self.model_dump(mode="python", exclude={"inner"})
        v2_dict["schema_version"] = 2
        if self.inner is not None:
            v2_dict["sizing"] = {
                "kind": "fixed",
                "basis": "inside",
                "dims_mm": {"length": 1.0, "width": 1.0, "height": 1.0},
            }
        try:
            CaseDesignInputs.model_validate(v2_dict)
        except PydanticValidationError as exc:
            raise pydantic_core.ValidationError.from_exception_data(
                "CaseDesignInputsV3", exc.errors(include_url=False)
            ) from None

        # Step 1b: the swap above replaces `sizing` with a trivial Fixed
        # sizing whenever `inner` is present, so the v2 library-ids-match
        # rule (casedesign/models.py's `_cross_field_rules`, keyed on the
        # dict's *substitute* `sizing.kind`) never fires for the real
        # `sizing`/`library_cases` in that case. That rule isn't cap-related
        # (R4), so re-check it here against the real fields, with the same
        # loc/message as v2. When `inner` is None, no swap happened and v2
        # already checked this against the real sizing above.
        if self.inner is not None and self.sizing.kind == "library":
            resolved_ids = [case.id for case in self.library_cases]
            if resolved_ids != self.sizing.case_ids:
                raise pydantic_core.ValidationError.from_exception_data(
                    "CaseDesignInputsV3",
                    [
                        {
                            "type": "value_error",
                            "loc": ("library_cases",),
                            "input": resolved_ids,
                            "ctx": {
                                "error": ValueError(
                                    "library_cases ids must match sizing.case_ids exactly, in order"
                                )
                            },
                        }
                    ],
                )

        if self.inner is None:
            return self

        if self.inner.sizing.kind == "designed":
            # Step 2: a Designed inner needs case Search sizing.
            if self.sizing.kind != "search":
                raise pydantic_core.ValidationError.from_exception_data(
                    "CaseDesignInputsV3",
                    [
                        {
                            "type": "value_error",
                            "loc": ("inner", "sizing"),
                            "input": self.sizing.kind,
                            "ctx": {"error": ValueError("A designed inner carton needs case Search sizing.")},
                        }
                    ],
                )
            # Step 3: the §4.6 joint cap.
            raw = ilimits.joint_raw(self)
            if raw > ilimits.MAX_JOINT_RAW:
                raise pydantic_core.ValidationError.from_exception_data(
                    "CaseDesignInputsV3",
                    [
                        {
                            "type": "value_error",
                            "loc": ("inner", "sizing"),
                            "input": raw,
                            "ctx": {
                                "error": ValueError(
                                    f"This would check up to {raw:,} inner and case combinations, "
                                    f"over the limit of {ilimits.MAX_JOINT_RAW:,}; narrow the ranges."
                                )
                            },
                        }
                    ],
                )
        else:
            # Step 4: a Fixed inner still hits the Phase 2 raw cap at the
            # case level, with O_i in place of the product's orientations.
            orientations = 2 * len(self.inner.allowed_upright)
            count = _case_level_raw_count(self.sizing, self.library_cases, orientations)
            if count > climits.MAX_RAW_CANDIDATES:
                raise pydantic_core.ValidationError.from_exception_data(
                    "CaseDesignInputsV3",
                    [
                        {
                            "type": "value_error",
                            "loc": ("sizing",),
                            "input": count,
                            "ctx": {
                                "error": ValueError(
                                    f"this request would produce {count:,} candidate case sizes before "
                                    f"filtering, over the limit of {climits.MAX_RAW_CANDIDATES:,}"
                                )
                            },
                        }
                    ],
                )
        return self


# --- §5.4 result (v3) -----------------------------------------------------


class InnerArrangement(_Wire):
    """How products sit inside one inner (Fixed: §4.5's grid; Designed:
    §5.1 step 2's ordered factorization)."""

    nx: int = Field(ge=1)
    ny: int = Field(ge=1)
    nz: int = Field(ge=1)
    product_axes: list[Literal["L", "W", "H"]] = Field(min_length=3, max_length=3)
    units: int = Field(ge=1)


class InnerRecord(_Wire):
    inner_key: str
    source: Literal["fixed", "designed"]
    arrangement: InnerArrangement
    inside_mm: Dims3
    outside_mm: Dims3
    blank_mm: _BlankMm
    board_area_m2: float = Field(ge=0)
    board_weight_kg: float = Field(ge=0)
    gross_weight_kg: float = Field(gt=0)
    inner_fill: float = Field(ge=0)
    style: InnerStyle
    board_key: str


class CaseArrangement(_Wire):
    """How inners sit inside the case (§5.2): the case-level analogue of
    `casedesign.models.Arrangement`, with `inner_axes` in place of
    `product_axes` since the case's "product" is the inner shape."""

    nx: int = Field(ge=1)
    ny: int = Field(ge=1)
    nz: int = Field(ge=1)
    inner_axes: list[Literal["L", "W", "H"]] = Field(min_length=3, max_length=3)


class CandidateV3(_Wire):
    # Every v2 `Candidate` field (§6.2 there); `units_per_case` means
    # products per case here (spec §5.4).
    candidate_key: str
    rank: int = Field(ge=1)
    source: CandidateSource
    library_case_id: str | None = None
    arrangement: Arrangement
    units_per_case: int = Field(ge=1)
    inside_mm: Dims3
    outside_mm: Dims3
    blank_mm: _BlankMm
    board_area_m2: float = Field(ge=0)
    board_weight_kg: float = Field(ge=0)
    gross_weight_kg: float = Field(gt=0)
    case_fill: float = Field(ge=0)
    pallet_case: Case
    pallet: PalletSummary
    units_per_pallet: int = Field(ge=0)
    upper_bound_units: int = Field(ge=0)
    board_area_per_unit_m2: float = Field(ge=0)
    board_weight_per_unit_g: float = Field(ge=0)
    best_tradeoff: bool
    warnings: list[CandidateWarningV3] = Field(default_factory=list)
    # v3 additions (§5.3-5.4).
    inner: InnerRecord | None
    inners_per_case: int = Field(ge=1)
    case_arrangement: CaseArrangement
    paperboard_area_per_unit_m2: float = Field(ge=0)
    paperboard_weight_per_unit_g: float = Field(ge=0)
    corrugated_area_per_unit_m2: float = Field(ge=0)
    corrugated_weight_per_unit_g: float = Field(ge=0)


class CaseDesignMetaV3(_Wire):
    # Phase 2's `CaseDesignMeta` fields, plus `inner_shapes_raw`,
    # `inner_shapes_distinct` and `reason` extended with
    # `INNER_DOES_NOT_FIT` (spec §5.4).
    search_complete: bool
    raw_candidates: int = Field(ge=0)
    distinct_candidates: int = Field(ge=0)
    duplicates: int = Field(ge=0)
    solved: int = Field(ge=0)
    excluded_total: int = Field(ge=0)
    not_solved: int = Field(ge=0)
    best_unsolved_bound: int | None = None
    pool_degraded: bool = False
    filtered: dict[FilteredReasonV3, int] = Field(default_factory=dict)
    reason: Literal["PRODUCT_DOES_NOT_FIT", "INNER_DOES_NOT_FIT"] | None = None
    timings_ms: dict[str, float] = Field(default_factory=dict)
    inner_shapes_raw: int = Field(default=0, ge=0)
    inner_shapes_distinct: int = Field(default=0, ge=0)


class CaseDesignResultV3(_Wire):
    schema_version: Literal[3]
    solver_version: str
    candidates: list[CandidateV3] = Field(default_factory=list, max_length=climits.MAX_PALLET_SOLVES)
    excluded: list[Excluded] = Field(default_factory=list, max_length=climits.EXCLUDED_LIST_MAX)
    meta: CaseDesignMetaV3


__all__ = [
    "CandidateSource",
    "CandidateWarning",
    "CandidateWarningV3",
    "CaseArrangement",
    "CaseDesignInputsV3",
    "CaseDesignMetaV3",
    "CaseDesignResultV3",
    "CandidateV3",
    "DesignedInnerSizing",
    "FilteredReason",
    "FilteredReasonV3",
    "FixedInnerSizing",
    "InnerArrangement",
    "InnerBlank",
    "InnerClearance",
    "InnerRecord",
    "InnerSizing",
    "InnerSpec",
    "InnerStyle",
    "PaperBoard",
]
