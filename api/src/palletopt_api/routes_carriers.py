"""`/api/carriers...` (Phase 6 spec §3.3): connect, test and disconnect carrier accounts. Filled by task 4.

Every route uses `Depends(get_org_id)` and `Depends(origin_guard)`; no response ever contains a secret.
"""

from fastapi import APIRouter

router = APIRouter(prefix="/api", tags=["carriers"])
