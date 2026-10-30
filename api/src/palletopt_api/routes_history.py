"""Saved lanes and quote history (Phase 6 spec §6).

Routes: `/api/lanes...` and `/api/quotes/history...`. Filled by task 8.
"""

from fastapi import APIRouter

router = APIRouter(prefix="/api", tags=["quote-history"])
