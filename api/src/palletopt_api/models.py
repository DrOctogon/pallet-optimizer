"""Pydantic request/response models for the API, layered on the solver's
frozen, extra-forbid wire-format models (`Pallet`, `Inputs`). Pydantic v2
allows a subclass to add fields to a frozen/extra="forbid" base.
"""

from typing import Annotated, Literal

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
from palletopt_solver.vehicle import Vehicle
from pydantic import BaseModel, ConfigDict, Field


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


# A project's `inputs` is either a v1 `Inputs` (slice 1) or a v2
# `CaseDesignInputs` (Case Designer), discriminated on the shared `mode`
# field (design spec §7). `_row_to_project` in `routes_projects.py` peeks
# `(schema_version, mode)` itself before validating, so this annotation
# only needs to describe the wire shape for request/response bodies.
ProjectInputs = Annotated[Inputs | CaseDesignInputs, Field(discriminator="mode")]


class ProjectIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=120)
    unit_system: Literal["imperial", "metric"]
    inputs: ProjectInputs
    selected_solution_key: str | None = None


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
    """

    model_config = ConfigDict(extra="forbid")

    project_name: str | None = None
    unit_system: Literal["imperial", "metric"]
    inputs: Inputs
    solution_key: str
    snapshot_png_base64: str | None = None


class CaseDesignReportRequest(BaseModel):
    """Request body for `POST /api/case-design/report.pdf` (design spec §9;
    task P11). The server re-solves from `inputs` (via `design_cases`, then
    `solve()` on the chosen candidate's `pallet_case`) rather than trusting
    client-supplied geometry; `candidate_key` picks the case candidate,
    `pallet_solution_key` picks the pallet solution (null = the best one).
    """

    model_config = ConfigDict(extra="forbid")

    inputs: CaseDesignInputs
    candidate_key: str
    pallet_solution_key: str | None = None
    unit_system: Literal["imperial", "metric"]
