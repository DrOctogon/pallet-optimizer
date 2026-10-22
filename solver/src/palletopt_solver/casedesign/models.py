"""Wire Format v2 pydantic models for Case Designer (spec §4.1, §4.3, §4.3a,
§4.4; task P1). Mirrors slice 1's `models.py` conventions exactly: every
model is frozen and forbids unknown fields (`_Wire`), and cross-field
errors are raised as `pydantic_core.ValidationError.from_exception_data`
with an explicit `loc` so FastAPI's 422 shows a field path.

`Pallet`, `Constraints`, `Upright`, `Case`, `Family` and `Limiting` are
slice 1 types, imported (never copied, per global-constraints.md).
"""

from typing import Annotated, Literal

import pydantic_core
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from palletopt_solver.casedesign import limits as climits
from palletopt_solver.models import Case, Constraints, Family, Limiting, Pallet, Upright

CaseStyle = Literal["rsc", "fol", "wrap"]
CandidateSource = Literal["search", "fixed", "library"]
CandidateWarning = Literal["HEAVY_CASE", "DERIVED_BLANK", "PALLET_NOT_PROVEN"]
FilteredReason = Literal["OVER_MAX_INSIDE", "OVER_ASPECT_RATIO", "OVER_MAX_GROSS", "NO_ALLOWED_CASE_UPRIGHT"]


class _Wire(BaseModel):
    """Base for every v2 wire-format model: no unknown fields, immutable."""

    model_config = ConfigDict(extra="forbid", frozen=True)


def _no_duplicate_uprights(value: list[Upright]) -> list[Upright]:
    if len(set(value)) != len(value):
        raise ValueError("allowed_upright must not contain duplicates")
    return value


# --- §4.1 entities -----------------------------------------------------


class Product(_Wire):
    name: str | None = Field(default=None, max_length=80)
    length_mm: float = Field(ge=1, le=5000)
    width_mm: float = Field(ge=1, le=5000)
    height_mm: float = Field(ge=1, le=5000)
    weight_kg: float = Field(gt=0, le=1000)
    allowed_upright: list[Upright] = Field(default_factory=lambda: ["H"], min_length=1)

    @field_validator("allowed_upright")
    @classmethod
    def _validate_allowed_upright(cls, value: list[Upright]) -> list[Upright]:
        return _no_duplicate_uprights(value)


class Clearance(_Wire):
    length_mm: float = Field(default=0.0, ge=0)
    width_mm: float = Field(default=0.0, ge=0)
    height_mm: float = Field(default=0.0, ge=0)


class Board(_Wire):
    key: str = Field(min_length=1)
    name: str = Field(min_length=1)
    caliper_mm: float = Field(ge=0.1, le=20)
    grammage_gsm: float = Field(ge=50, le=3000)


class Allowances(_Wire):
    length_t: float = Field(ge=0, le=10)
    width_t: float = Field(ge=0, le=10)
    height_t: float = Field(ge=0, le=10)


class BlankParams(_Wire):
    joint_mm: float = Field(default=35.0, ge=0)
    flap_gap_mm: float = Field(default=3.0, ge=0)


class Dividers(_Wire):
    enabled: bool = False
    thickness_mm: float = Field(default=2.0, gt=0)
    grammage_gsm: float = Field(default=400.0, ge=50, le=3000)


class CaseSpec(_Wire):
    style: CaseStyle
    board: Board
    allowances: Allowances | None = None
    blank: BlankParams = Field(default_factory=BlankParams)
    dividers: Dividers = Field(default_factory=Dividers)
    rounding_mm: float = Field(default=1.0, ge=0, le=25.4)
    allowed_upright: list[Upright] = Field(default_factory=lambda: ["H"], min_length=1)

    @field_validator("allowed_upright")
    @classmethod
    def _validate_allowed_upright(cls, value: list[Upright]) -> list[Upright]:
        return _no_duplicate_uprights(value)


class Dims3(_Wire):
    """A required `{length, width, height}` triple in mm (e.g. a case's
    inside/outside dims, or a fixed/library case's `dims_mm`)."""

    length: float = Field(gt=0)
    width: float = Field(gt=0)
    height: float = Field(gt=0)


class _OptDims3(_Wire):
    """A nullable-per-axis `{length, width, height}` triple, e.g.
    `SearchLimits.max_inside_mm` (§4.1: "each null or >0")."""

    length: float | None = Field(default=None, gt=0)
    width: float | None = Field(default=None, gt=0)
    height: float | None = Field(default=None, gt=0)


class _BlankMm(_Wire):
    """A candidate's blank (flat sheet) size: `{length, height}` only — a
    blank has no "width" (§4.3)."""

    length: float = Field(ge=0)
    height: float = Field(ge=0)


# --- Sizing (discriminated on `kind`) -----------------------------------

_CountItem = Annotated[int, Field(ge=1, le=climits.MAX_COUNT)]


class FixedSizing(_Wire):
    kind: Literal["fixed"]
    basis: Literal["inside", "outside"] = "inside"
    dims_mm: Dims3


class SearchSizing(_Wire):
    kind: Literal["search"]
    counts: list[_CountItem] = Field(min_length=1, max_length=climits.MAX_COUNTS)


class LibrarySizing(_Wire):
    kind: Literal["library"]
    case_ids: list[str] = Field(min_length=1, max_length=climits.MAX_LIBRARY)


Sizing = Annotated[FixedSizing | SearchSizing | LibrarySizing, Field(discriminator="kind")]


class SearchLimits(_Wire):
    max_inside_mm: _OptDims3 = Field(default_factory=_OptDims3)
    max_case_gross_kg: float | None = Field(default=None, gt=0)
    warn_case_gross_kg: float = Field(default=23.0, gt=0)
    max_aspect_ratio: float | None = Field(default=None, ge=1)


class LibraryCase(_Wire):
    id: str = Field(min_length=1)
    name: str = Field(min_length=1, max_length=80)
    basis: Literal["inside", "outside"]
    dims_mm: Dims3
    style: CaseStyle
    board: Board
    allowances: Allowances | None = None
    blank: BlankParams
    dividers: Dividers
    rounding_mm: float = Field(ge=0, le=25.4)


class CaseDesignInputs(_Wire):
    schema_version: Literal[2]
    mode: Literal["case_design"]
    product: Product
    clearance: Clearance = Field(default_factory=Clearance)
    case: CaseSpec
    sizing: Sizing
    limits: SearchLimits = Field(default_factory=SearchLimits)
    library_cases: list[LibraryCase] = Field(default_factory=list)
    pallet: Pallet
    constraints: Constraints

    @model_validator(mode="after")
    def _cross_field_rules(self) -> "CaseDesignInputs":
        # Same checks, same locs, as slice 1's `Inputs` (models.py there).
        if self.constraints.max_load_height_mm <= self.pallet.height_mm:
            raise pydantic_core.ValidationError.from_exception_data(
                "CaseDesignInputs",
                [
                    {
                        "type": "value_error",
                        "loc": ("constraints", "max_load_height_mm"),
                        "input": self.constraints.max_load_height_mm,
                        "ctx": {
                            "error": ValueError("constraints.max_load_height_mm must exceed pallet.height_mm")
                        },
                    }
                ],
            )
        if self.constraints.max_gross_weight_kg <= self.pallet.weight_kg:
            raise pydantic_core.ValidationError.from_exception_data(
                "CaseDesignInputs",
                [
                    {
                        "type": "value_error",
                        "loc": ("constraints", "max_gross_weight_kg"),
                        "input": self.constraints.max_gross_weight_kg,
                        "ctx": {
                            "error": ValueError(
                                "constraints.max_gross_weight_kg must exceed pallet.weight_kg"
                            )
                        },
                    }
                ],
            )
        if self.sizing.kind == "library":
            resolved_ids = [case.id for case in self.library_cases]
            if resolved_ids != self.sizing.case_ids:
                raise pydantic_core.ValidationError.from_exception_data(
                    "CaseDesignInputs",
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
        # Request-size cap (spec §4.4), checked last, mirroring slice 1's
        # problem-size check running after the cross-field value checks
        # above. Reads `climits.MAX_RAW_CANDIDATES` through the module
        # (not a copied name) so tests can monkeypatch it.
        count = climits.raw_candidate_count(self)
        if count > climits.MAX_RAW_CANDIDATES:
            raise pydantic_core.ValidationError.from_exception_data(
                "CaseDesignInputs",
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


# --- Result (§6.2) -------------------------------------------------------


class Arrangement(_Wire):
    nx: int = Field(ge=1)
    ny: int = Field(ge=1)
    nz: int = Field(ge=1)
    product_axes: list[Literal["L", "W", "H"]] = Field(min_length=3, max_length=3)


class PalletSummary(_Wire):
    solution_key: str
    family: Family
    cases_per_layer: int = Field(ge=0)
    layers: int = Field(ge=0)
    cases_per_pallet: int = Field(ge=0)
    upright: Upright
    proven_optimal: bool
    cube_efficiency: float = Field(ge=0)
    load_height_mm: float = Field(ge=0)
    gross_weight_kg: float = Field(ge=0)
    limiting_factor: Limiting


class Candidate(_Wire):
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
    warnings: list[CandidateWarning] = Field(default_factory=list)


class Excluded(_Wire):
    candidate_key: str
    arrangement: Arrangement
    outside_mm: Dims3
    reason: Literal["PALLET_PROBLEM_TOO_LARGE", "NO_PALLET_FIT"]


class CaseDesignMeta(_Wire):
    search_complete: bool
    raw_candidates: int = Field(ge=0)
    distinct_candidates: int = Field(ge=0)
    duplicates: int = Field(ge=0)
    solved: int = Field(ge=0)
    excluded_total: int = Field(ge=0)
    not_solved: int = Field(ge=0)
    best_unsolved_bound: int | None = None
    pool_degraded: bool = False
    filtered: dict[FilteredReason, int] = Field(default_factory=dict)
    reason: Literal["PRODUCT_DOES_NOT_FIT"] | None = None
    timings_ms: dict[str, float] = Field(default_factory=dict)


class CaseDesignResult(_Wire):
    schema_version: Literal[2]
    solver_version: str
    candidates: list[Candidate] = Field(default_factory=list, max_length=climits.MAX_PALLET_SOLVES)
    excluded: list[Excluded] = Field(default_factory=list, max_length=climits.EXCLUDED_LIST_MAX)
    meta: CaseDesignMeta
