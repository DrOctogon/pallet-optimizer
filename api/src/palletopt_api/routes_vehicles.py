"""`/api/vehicle-load` and `/api/vehicles` endpoints (design spec §6, §7;
task A2). The CRUD routes mirror `routes_pallets.py`; `/api/vehicle-load`
mirrors `routes_casedesign.py`'s pool-injection and `_replace_degraded_pool`
handling for `/api/case-design`.
"""

import json
import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, HTTPException, Request
from palletopt_solver.vehicle import (
    VEHICLE_PRESETS,
    Vehicle,
    VehicleLoadInputs,
    VehicleLoadResult,
    load_vehicle,
)

from . import db
from .models import CustomVehicle, VehiclesResponse

router = APIRouter(prefix="/api", tags=["vehicles"])


def _db_path(request: Request):
    return request.app.state.db_path


def _replace_degraded_pool(app) -> None:
    """§5.2 "crashed worker", same handling as `routes_casedesign.py`'s
    helper of the same name: once a request's result comes back with
    `meta.pool_degraded`, swap in a fresh pool for later requests.
    Imports `main` lazily to avoid a `main` <-> `routes_vehicles` cycle.
    """
    from . import main as _main

    old_executor = app.state.case_executor
    app.state.case_executor = _main._build_case_executor()
    if old_executor is not None:
        old_executor.shutdown(wait=False, cancel_futures=True)


@router.post("/vehicle-load", response_model=VehicleLoadResult)
def vehicle_load_endpoint(inputs: VehicleLoadInputs, request: Request) -> VehicleLoadResult:
    executor = request.app.state.case_executor
    result = load_vehicle(inputs, executor=executor)
    if result.meta.pool_degraded and executor is not None:
        _replace_degraded_pool(request.app)
    return result


@router.get("/vehicles", response_model=VehiclesResponse)
def list_vehicles(request: Request) -> VehiclesResponse:
    with db.connect(_db_path(request)) as conn:
        rows = db.list_custom_vehicles(conn)
    custom = [CustomVehicle(id=row["id"], **json.loads(row["spec_json"])) for row in rows]
    return VehiclesResponse(presets=list(VEHICLE_PRESETS), custom=custom)


@router.post("/vehicles", status_code=201, response_model=CustomVehicle)
def create_vehicle(vehicle: Vehicle, request: Request) -> CustomVehicle:
    custom = CustomVehicle(id=uuid.uuid4().hex, **vehicle.model_dump())
    row = {
        "id": custom.id,
        "name": custom.name,
        "spec_json": json.dumps(vehicle.model_dump(mode="json")),
        "created_at": datetime.now(UTC).isoformat(),
    }
    with db.connect(_db_path(request)) as conn:
        db.insert_custom_vehicle(conn, row)
    return custom


@router.delete("/vehicles/{vehicle_id}", status_code=204)
def delete_vehicle(vehicle_id: str, request: Request) -> None:
    with db.connect(_db_path(request)) as conn:
        deleted = db.delete_custom_vehicle(conn, vehicle_id)
    if not deleted:
        raise HTTPException(status_code=404, detail={"error": "not_found"})
    return None
