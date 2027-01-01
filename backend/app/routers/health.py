"""
EduCore SaaS ERP - Health & Readiness Check Router
Exposes only safe operational probes without leaking configuration or secret previews.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db.session import get_db

router = APIRouter(prefix="/health", tags=["Health & Diagnostics"])


@router.get("")
def health_check(db: Session = Depends(get_db)):
    """Public liveness probe (no secrets or raw exception details exposed)."""
    db_status = "healthy"
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        db_status = "unhealthy"

    return {
        "status": "online",
        "database": db_status,
    }


@router.get("/ready")
def readiness_check(db: Session = Depends(get_db)):
    """Strict readiness probe for orchestrators/load balancers (503 when DB is down)."""
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database connection is not ready.",
        )
    return {"status": "ready", "database": "healthy"}
