"""`POST /api/shipping/estimate` (Phase 6 spec §2.5). No credentials needed. Filled by task 7."""

from fastapi import APIRouter

router = APIRouter(prefix="/api", tags=["shipping"])
