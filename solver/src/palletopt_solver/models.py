"""Pydantic wire-format models shared across the solver (and, via the API,
the web client). Field names match the design spec's Wire Format exactly.

All models forbid unknown fields and are immutable (`frozen=True`): once
built, an `Inputs`/`SolveResult` instance is a plain, hashable-by-identity
value object that should never be mutated in place.
"""

from typing import Literal

import pydantic_core
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from palletopt_solver.limits import check_problem_size

Upright = Literal["H", "W", "L"]
Family = Literal["column", "two_block", "pinwheel", "guillotine", "optimized"]
StackMode = Literal["column", "interlock"]
Transform = Literal["rotate_180", "mirror_length", "mirror_width"]
Limiting = Literal["height", "weight", "max_layers"]
Reason = Literal["NO_FIT", "CASE_TOO_TALL", "LAYER_TOO_HEAVY", "ALL_HIDDEN_BY_UNDERHANG"]


class _Wire(BaseModel):
    """Base for every wire-format model: no unknown fields, immutable."""

    model_config = ConfigDict(extra="forbid", frozen=True)


class Case(_Wire):
    id: str | None = None
    length_mm: float = Field(ge=1, le=20000)
    width_mm: float = Field(ge=1, le=20000)
    height_mm: float = Field(ge=1, le=20000)
    weight_kg: float = Field(gt=0, le=10000)
    allowed_upright: list[Upright] = Field(default_factory=lambda: ["H"], min_length=1)

    @field_validator("allowed_upright")
    @classmethod
    def _no_duplicate_uprights(cls, value: list[Upright]) -> list[Upright]:
        if len(set(value)) != len(value):
            raise ValueError("allowed_upright must not contain duplicates")
        return value


class Pallet(_Wire):
    name: str = Field(min_length=1, max_length=80)
    length_mm: float = Field(ge=1, le=20000)
    width_mm: float = Field(ge=1, le=20000)
    height_mm: float = Field(ge=1, le=20000)
    weight_kg: float = Field(ge=0, le=10000)


class AxisPair(_Wire):
    """A required per-axis {length, width} pair, e.g. `max_overhang_mm`."""

    length: float = Field(ge=0, le=20000)
    width: float = Field(ge=0, le=20000)


class OptAxisPair(_Wire):
    """A nullable-per-axis {length, width} pair, e.g. `max_underhang_mm`."""

    length: float | None = Field(default=None, ge=0, le=20000)
    width: float | None = Field(default=None, ge=0, le=20000)


class Constraints(_Wire):
    max_load_height_mm: float = Field(gt=0, le=20000)
    max_gross_weight_kg: float = Field(gt=0)
    max_overhang_mm: AxisPair = Field(default_factory=lambda: AxisPair(length=0, width=0))
    max_underhang_mm: OptAxisPair = Field(default_factory=OptAxisPair)
    max_layers: int | None = Field(default=None, ge=1)


class Inputs(_Wire):
    schema_version: Literal[1]
    mode: Literal["single_sku_case"]
    case: Case
    pallet: Pallet
    constraints: Constraints

    @model_validator(mode="after")
    def _cross_field_rules(self) -> "Inputs":
        # Raised as a pydantic_core.ValidationError (== pydantic.ValidationError
        # in v2) with an explicit `loc`, rather than a plain ValueError, so the
        # field path survives through FastAPI's request-body validation: a
        # bare ValueError from a model-level `mode="after"` validator has no
        # loc of its own, so FastAPI's 422 detail would show loc=["body"]
        # with no field (verified against spec §4.3 "Violations -> HTTP 422
        # with field paths").
        if self.constraints.max_load_height_mm <= self.pallet.height_mm:
            raise pydantic_core.ValidationError.from_exception_data(
                "Inputs",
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
                "Inputs",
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
        # Problem-size limits (spec §4.3 amendment, commit bb757d6):
        # checked last, after the height/weight cross-field rules above,
        # so a request that fails those gets that message, not this one.
        violations = check_problem_size(self)
        if violations:
            loc, message = violations[0]
            raise pydantic_core.ValidationError.from_exception_data(
                "Inputs",
                [
                    {
                        "type": "value_error",
                        "loc": (loc,),
                        "input": self.case.model_dump(),
                        "ctx": {"error": ValueError(message)},
                    }
                ],
            )
        return self


# `SolveRequest` is `Inputs` under another name (§4.2).
SolveRequest = Inputs


class Placement(_Wire):
    x_mm: float
    y_mm: float
    dx_mm: float
    dy_mm: float


class LengthWidth(_Wire):
    """An unconstrained computed {length, width} pair (solution overhang can
    be negative, so it cannot reuse `AxisPair`'s `ge=0` bound).
    """

    length: float
    width: float


class Solution(_Wire):
    solution_key: str
    upright: Upright
    family: Family
    stack_mode: StackMode
    interlock_transform: Transform | None
    cases_per_layer: int
    layers: int
    cases_per_pallet: int
    load_length_mm: float
    load_width_mm: float
    load_height_mm: float
    gross_weight_kg: float
    overhang_mm: LengthWidth
    underhang_mm: LengthWidth
    area_efficiency: float
    cube_efficiency: float
    bridging_ratio: float
    limiting_factor: Limiting
    layer_upper_bound: int
    proven_optimal: bool
    layer_a: list[Placement]
    layer_b: list[Placement] | None
    layer_sequence: list[Literal["A", "B"]]


class Infeasible(_Wire):
    upright: Upright
    reason: Reason


class Meta(_Wire):
    search_complete: bool
    hidden_by_underhang: int
    infeasible: list[Infeasible]
    timings_ms: dict[str, float]


class SolveResult(_Wire):
    schema_version: Literal[1]
    solver_version: str
    solutions: list[Solution]
    meta: Meta
