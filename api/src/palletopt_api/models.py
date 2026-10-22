"""Pydantic request/response models for the API, layered on the solver's
frozen, extra-forbid wire-format models (`Pallet`, `Inputs`). Pydantic v2
allows a subclass to add fields to a frozen/extra="forbid" base.
"""

from typing import Literal

from palletopt_solver import Inputs, Pallet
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


class ProjectIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=120)
    unit_system: Literal["imperial", "metric"]
    inputs: Inputs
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
