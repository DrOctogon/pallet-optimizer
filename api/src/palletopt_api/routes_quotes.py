"""`POST /api/quotes/parcel` and `POST /api/quotes/freight` (Phase 6 spec §4.3). Filled by task 7."""

from fastapi import APIRouter

router = APIRouter(prefix="/api", tags=["quotes"])
