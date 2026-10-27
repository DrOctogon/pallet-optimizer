"""Pydantic request/response models for the API, layered on the solver's
frozen, extra-forbid wire-format models (`Pallet`, `Inputs`). Pydantic v2
allows a subclass to add fields to a frozen/extra="forbid" base.
"""

from typing import Annotated, Literal

import pydantic_core
from palletopt_solver import Inputs, Pallet
from palletopt_solver.casedesign.models import (
    Allowances,
    BlankParams,
    Board,
    CaseDesignInputs,
    CaseStyle,
    Dims3,
    Dividers,
)
from palletopt_solver.innerdesign.models import CaseDesignInputsV3
from palletopt_solver.mixed import MixedPalletInputs
from palletopt_solver.vehicle import Vehicle
from pydantic import BaseModel, ConfigDict, Field, model_validator


class PresetPallet(Pallet):
    key: str


class CustomPallet(Pallet):
    id: str
    created_at: str


class PalletsResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    presets: list[PresetPallet]
    custom: list[CustomPallet]


# --- vehicles (design spec §6, §7, §8; task A2) -----------------------------
#
# Unlike `CustomPallet`, `CustomVehicle` has no `created_at` field:
# `web/src/lib/vehicleApi.ts`'s `customVehicleSchema` is `vehicleSchema`
# (itself `.strict()`) extended with only `id`, so a `created_at` key
# would fail the client's zod parse. `Vehicle` already carries its own
# `key`, unlike `Pallet`, so there is no separate `PresetVehicle`.


class CustomVehicle(Vehicle):
    id: str


class VehiclesResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    presets: list[Vehicle]
    custom: list[CustomVehicle]


class VehicleSettings(BaseModel):
    """Shared by share payloads, projects and PDF requests (design spec
    §6, §7, §8, global-constraints.md Wire Formats): a `Vehicle` plus the
    vehicle-load request knobs. PDF requests ignore `rank_by_vehicle`."""

    model_config = ConfigDict(extra="forbid")

    vehicle: Vehicle
    gap_mm: float = Field(ge=0, le=200)
    allow_rotation: bool
    rank_by_vehicle: bool


# v2 and v3 share mode="case_design"; schema_version distinguishes all
# four project input formats, including the original pallet tool and
# the mixed-pallet v4 tool (task A1; seams §2.2).
ProjectInputs = Annotated[
    Inputs | CaseDesignInputs | CaseDesignInputsV3 | MixedPalletInputs, Field(discriminator="schema_version")
]


class ProjectIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=120)
    unit_system: Literal["imperial", "metric"]
    inputs: ProjectInputs
    selected_solution_key: str | None = None
    vehicle_load: VehicleSettings | None = None

    @model_validator(mode="after")
    def _mixed_pallet_has_no_vehicle_load(self) -> "ProjectIn":
        # §6/§7: `project_vehicle` stays unused for v4 projects -- a
        # mixed-pallet order has no vehicle-load feed (unlike case
        # design), so a non-null `vehicle_load` alongside v4 `inputs` is
        # rejected rather than silently ignored.
        if isinstance(self.inputs, MixedPalletInputs) and self.vehicle_load is not None:
            raise pydantic_core.ValidationError.from_exception_data(
                "ProjectIn",
                [
                    {
                        "type": "value_error",
                        "loc": ("vehicle_load",),
                        "input": self.vehicle_load.model_dump(mode="json"),
                        "ctx": {
                            "error": ValueError("vehicle_load must be null for a mixed-pallet (v4) project")
                        },
                    }
                ],
            )
        return self


class ProjectUpdate(ProjectIn):
    version: int


class Project(ProjectIn):
    id: str
    version: int
    created_at: str
    updated_at: str


class ProjectSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    name: str
    updated_at: str


# --- case library (global-constraints.md "CustomCase shape", design spec
# §7). Mirrors `casedesign.models.LibraryCase` except `allowances` is
# nullable here (a saved case can omit allowances, same as `CaseSpec`). ---


class CustomCaseIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=80)
    basis: Literal["inside", "outside"]
    dims_mm: Dims3
    style: CaseStyle
    board: Board
    allowances: Allowances | None = None
    blank: BlankParams
    dividers: Dividers
    rounding_mm: float = Field(ge=0, le=25.4)


class CustomCaseUpdate(CustomCaseIn):
    version: int


class CustomCase(CustomCaseIn):
    id: str
    version: int
    created_at: str
    updated_at: str


class ReportRequest(BaseModel):
    """Request body for `POST /api/report.pdf` (design spec §9). The server
    re-solves from `inputs` rather than trusting client-supplied geometry;
    `solution_key` picks which of the fresh solutions to report on.
    `vehicle_load` (design spec §10, R13) is optional: when set, the PDF
    gains a vehicle page built from a fresh server-side `load_vehicle()`
    call, never from client-supplied counts.
    """

    model_config = ConfigDict(extra="forbid")

    project_name: str | None = None
    unit_system: Literal["imperial", "metric"]
    inputs: Inputs
    solution_key: str
    snapshot_png_base64: str | None = None
    vehicle_load: VehicleSettings | None = None


# design spec §7: the report endpoint accepts v2 or v3 case-design inputs,
# discriminated the same way `/api/case-design` and `ProjectInputs` are
# (R13/task-A4-brief.md: a v3 request with an inner must report on it).
CaseDesignReportInputs = Annotated[
    CaseDesignInputs | CaseDesignInputsV3, Field(discriminator="schema_version")
]


class CaseDesignReportRequest(BaseModel):
    """Request body for `POST /api/case-design/report.pdf` (design spec §9,
    §10; task P11, A4). The server re-solves from `inputs` (via
    `design_cases`/`design_cases_v3`, then `solve()` on the chosen
    candidate's `pallet_case`) rather than trusting client-supplied
    geometry; `candidate_key` picks the case candidate, `pallet_solution_key`
    picks the pallet solution (null = the best one). `vehicle_load` (R13)
    is optional, same as `ReportRequest`'s.
    """

    model_config = ConfigDict(extra="forbid")

    inputs: CaseDesignReportInputs
    candidate_key: str
    pallet_solution_key: str | None = None
    unit_system: Literal["imperial", "metric"]
    vehicle_load: VehicleSettings | None = None
