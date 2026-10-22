"""`/api/cases` endpoints: optimistic-concurrency CRUD for the saved case
library (design spec §7; global-constraints.md "CustomCase shape").
"""

import json
import logging
import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, HTTPException, Request

from . import db
from .models import CustomCase, CustomCaseIn, CustomCaseUpdate

logger = logging.getLogger("palletopt_api")

router = APIRouter(prefix="/api/cases", tags=["cases"])


def _db_path(request: Request):
    return request.app.state.db_path


def _spec_json(case: CustomCaseIn) -> str:
    """Everything but `name` and `dims_mm`, which get their own columns
    (design spec §7: `inside_l`, `inside_w`, `inside_h`)."""
    return json.dumps(
        {
            "basis": case.basis,
            "style": case.style,
            "board": case.board.model_dump(mode="json"),
            "allowances": case.allowances.model_dump(mode="json") if case.allowances else None,
            "blank": case.blank.model_dump(mode="json"),
            "dividers": case.dividers.model_dump(mode="json"),
            "rounding_mm": case.rounding_mm,
        }
    )


def _row_to_case(row) -> CustomCase:
    spec = json.loads(row["spec_json"])
    return CustomCase(
        id=row["id"],
        name=row["name"],
        basis=spec["basis"],
        dims_mm={"length": row["inside_l"], "width": row["inside_w"], "height": row["inside_h"]},
        style=spec["style"],
        board=spec["board"],
        allowances=spec["allowances"],
        blank=spec["blank"],
        dividers=spec["dividers"],
        rounding_mm=spec["rounding_mm"],
        version=row["version"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


@router.get("", response_model=list[CustomCase])
def list_cases(request: Request) -> list[CustomCase]:
    with db.connect(_db_path(request)) as conn:
        rows = db.list_cases(conn)
    return [_row_to_case(row) for row in rows]


@router.post("", status_code=201, response_model=CustomCase)
def create_case(case_in: CustomCaseIn, request: Request) -> CustomCase:
    now = datetime.now(UTC).isoformat()
    case = CustomCase(id=uuid.uuid4().hex, version=1, created_at=now, updated_at=now, **case_in.model_dump())
    row = {
        "id": case.id,
        "name": case.name,
        "inside_l": case.dims_mm.length,
        "inside_w": case.dims_mm.width,
        "inside_h": case.dims_mm.height,
        "spec_json": _spec_json(case),
        "version": case.version,
        "created_at": case.created_at,
        "updated_at": case.updated_at,
    }
    with db.connect(_db_path(request)) as conn:
        db.create_case(conn, row)
    return case


@router.put("/{case_id}", response_model=CustomCase)
def update_case(case_id: str, update: CustomCaseUpdate, request: Request) -> CustomCase:
    """Optimistic-concurrency update, the same atomic
    `UPDATE ... WHERE id = ? AND version = ?` pattern as `routes_projects.py`.
    """
    now = datetime.now(UTC).isoformat()
    with db.connect(_db_path(request)) as conn:
        rowcount = db.update_case(
            conn,
            {
                "id": case_id,
                "name": update.name,
                "inside_l": update.dims_mm.length,
                "inside_w": update.dims_mm.width,
                "inside_h": update.dims_mm.height,
                "spec_json": _spec_json(update),
                "updated_at": now,
                "expected_version": update.version,
            },
        )
        if rowcount == 0:
            current = db.get_case(conn, case_id)
            if current is None:
                raise HTTPException(status_code=404, detail={"error": "not_found"})
            raise HTTPException(
                status_code=409,
                detail={"error": "version_conflict", "current_version": current["version"]},
            )
        row = db.get_case(conn, case_id)
    return _row_to_case(row)


@router.delete("/{case_id}", status_code=204)
def delete_case(case_id: str, request: Request) -> None:
    with db.connect(_db_path(request)) as conn:
        deleted = db.delete_case(conn, case_id)
    if not deleted:
        raise HTTPException(status_code=404, detail={"error": "not_found"})
    return None
