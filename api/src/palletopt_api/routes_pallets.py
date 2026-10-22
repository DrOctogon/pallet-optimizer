"""`/api/pallets` endpoints: read-only presets plus user-created custom
pallets (design spec §6).
"""

import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, HTTPException, Request
from palletopt_solver import Pallet

from . import db
from .models import CustomPallet, PalletsResponse
from .presets import PRESET_PALLETS

router = APIRouter(prefix="/api/pallets", tags=["pallets"])


def _db_path(request: Request):
    return request.app.state.db_path


@router.get("", response_model=PalletsResponse)
def list_pallets(request: Request) -> PalletsResponse:
    with db.connect(_db_path(request)) as conn:
        rows = db.list_custom_pallets(conn)
    custom = [
        CustomPallet(
            id=row["id"],
            name=row["name"],
            length_mm=row["length_mm"],
            width_mm=row["width_mm"],
            height_mm=row["height_mm"],
            weight_kg=row["weight_kg"],
            created_at=row["created_at"],
        )
        for row in rows
    ]
    return PalletsResponse(presets=PRESET_PALLETS, custom=custom)


@router.post("", status_code=201, response_model=CustomPallet)
def create_pallet(pallet: Pallet, request: Request) -> CustomPallet:
    custom = CustomPallet(
        id=uuid.uuid4().hex,
        created_at=datetime.now(UTC).isoformat(),
        name=pallet.name,
        length_mm=pallet.length_mm,
        width_mm=pallet.width_mm,
        height_mm=pallet.height_mm,
        weight_kg=pallet.weight_kg,
    )
    with db.connect(_db_path(request)) as conn:
        db.insert_custom_pallet(conn, custom.model_dump())
    return custom


@router.delete("/{pallet_id}", status_code=204)
def delete_pallet(pallet_id: str, request: Request) -> None:
    with db.connect(_db_path(request)) as conn:
        deleted = db.delete_custom_pallet(conn, pallet_id)
    if not deleted:
        raise HTTPException(status_code=404, detail={"error": "not_found"})
    return None
