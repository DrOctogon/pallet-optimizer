"""`/api/projects` endpoints: optimistic-concurrency CRUD over SQLite
(design spec §6, §7).
"""

import json
import logging
import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, HTTPException, Request
from palletopt_solver import Inputs
from palletopt_solver.casedesign.models import CaseDesignInputs
from palletopt_solver.innerdesign.models import CaseDesignInputsV3
from palletopt_solver.mixed import MixedPalletInputs
from pydantic import ValidationError

from . import db
from .models import Project, ProjectIn, ProjectSummary, ProjectUpdate, VehicleSettings

logger = logging.getLogger("palletopt_api")

router = APIRouter(prefix="/api/projects", tags=["projects"])


def _db_path(request: Request):
    return request.app.state.db_path


# Maps the stored `(schema_version, mode)` pair to the model that
# validates it (design spec §7). Unknown pairs are 500
# `unsupported_project_schema`, same as an unknown/garbled JSON body.
_INPUTS_MODELS_BY_SCHEMA_AND_MODE = {
    (1, "single_sku_case"): Inputs,
    (2, "case_design"): CaseDesignInputs,
    (3, "case_design"): CaseDesignInputsV3,
    (4, "mixed_pallet"): MixedPalletInputs,
}


def _row_to_project(row, vehicle_load_json: str | None) -> Project:
    try:
        raw = json.loads(row["inputs_json"])
        model = _INPUTS_MODELS_BY_SCHEMA_AND_MODE.get((raw.get("schema_version"), raw.get("mode")))
        if model is None:
            raise ValueError(f"unsupported (schema_version, mode) pair: {raw!r}")
        inputs = model.model_validate(raw)
        vehicle_load = (
            VehicleSettings.model_validate(json.loads(vehicle_load_json)) if vehicle_load_json else None
        )
    except (ValueError, TypeError, ValidationError, json.JSONDecodeError):
        logger.exception("stored project %s has an unsupported inputs schema", row["id"])
        raise HTTPException(status_code=500, detail={"error": "unsupported_project_schema"}) from None
    return Project(
        id=row["id"],
        name=row["name"],
        unit_system=row["unit_system"],
        inputs=inputs,
        selected_solution_key=row["selected_solution_key"],
        vehicle_load=vehicle_load,
        version=row["version"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


@router.get("", response_model=list[ProjectSummary])
def list_projects(request: Request) -> list[ProjectSummary]:
    with db.connect(_db_path(request)) as conn:
        rows = db.list_projects(conn)
    return [ProjectSummary(id=row["id"], name=row["name"], updated_at=row["updated_at"]) for row in rows]


@router.post("", status_code=201, response_model=Project)
def create_project(project_in: ProjectIn, request: Request) -> Project:
    now = datetime.now(UTC).isoformat()
    project = Project(
        id=uuid.uuid4().hex,
        version=1,
        created_at=now,
        updated_at=now,
        **project_in.model_dump(),
    )
    row = {
        "id": project.id,
        "name": project.name,
        "unit_system": project.unit_system,
        "inputs_json": project.inputs.model_dump_json(),
        "selected_solution_key": project.selected_solution_key,
        "version": project.version,
        "created_at": project.created_at,
        "updated_at": project.updated_at,
    }
    vehicle_load_json = project.vehicle_load.model_dump_json() if project.vehicle_load is not None else None
    with db.connect(_db_path(request)) as conn:
        db.insert_project(conn, row, vehicle_load_json)
    return project


@router.get("/{project_id}", response_model=Project)
def get_project(project_id: str, request: Request) -> Project:
    with db.connect(_db_path(request)) as conn:
        row = db.get_project(conn, project_id)
        if row is None:
            raise HTTPException(status_code=404, detail={"error": "not_found"})
        vehicle_load_json = db.get_project_vehicle(conn, project_id)
    return _row_to_project(row, vehicle_load_json)


@router.put("/{project_id}", response_model=Project)
def update_project(project_id: str, update: ProjectUpdate, request: Request) -> Project:
    """Optimistic-concurrency update. The version check and the write are
    one atomic `UPDATE ... WHERE id = ? AND version = ?` (see `db.py`), so
    two concurrent PUTs racing on the same stale version can never both
    succeed: at most one `rowcount == 1`, the other gets 0 and a 409.
    `project_vehicle` is written/deleted in that same transaction.
    """
    now = datetime.now(UTC).isoformat()
    vehicle_load_json = update.vehicle_load.model_dump_json() if update.vehicle_load is not None else None
    with db.connect(_db_path(request)) as conn:
        rowcount = db.update_project(
            conn,
            {
                "id": project_id,
                "name": update.name,
                "unit_system": update.unit_system,
                "inputs_json": update.inputs.model_dump_json(),
                "selected_solution_key": update.selected_solution_key,
                "updated_at": now,
                "expected_version": update.version,
            },
            vehicle_load_json,
        )
        if rowcount == 0:
            current = db.get_project(conn, project_id)
            if current is None:
                raise HTTPException(status_code=404, detail={"error": "not_found"})
            raise HTTPException(
                status_code=409,
                detail={"error": "version_conflict", "current_version": current["version"]},
            )
        row = db.get_project(conn, project_id)
        vehicle_load_json = db.get_project_vehicle(conn, project_id)
    return _row_to_project(row, vehicle_load_json)


@router.delete("/{project_id}", status_code=204)
def delete_project(project_id: str, request: Request) -> None:
    with db.connect(_db_path(request)) as conn:
        deleted = db.delete_project(conn, project_id)
    if not deleted:
        raise HTTPException(status_code=404, detail={"error": "not_found"})
    return None
