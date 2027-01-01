"""
EduCore SaaS ERP - Tenant Integration API Keys Router
Feature-gated ('integrations.api_keys'), quota-checked, and scoped strictly to tenant staff roles.
"""

from datetime import datetime, timedelta, timezone
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.api_keys import api_key_manager
from app.core.dependencies import (
    AuthContext,
    check_quota,
    require_feature_and_roles,
)
from app.db.session import get_db
from app.models.api_key import ApiKey
from app.schemas.api_key import (
    ApiKeyCreate,
    ApiKeyCreatedResponse,
    ApiKeyResponse,
)
from app.services.audit import record_audit_log

router = APIRouter(prefix="/api-keys", tags=["API Keys & Integrations"])


@router.get("", response_model=List[ApiKeyResponse])
def list_tenant_api_keys(
    current_user: AuthContext = Depends(
        require_feature_and_roles("integrations.api_keys", "institution_admin", "admin")
    ),
    db: Session = Depends(get_db),
):
    """List active integration API keys for the current authenticated institution."""
    stmt = (
        select(ApiKey)
        .where(ApiKey.tenant_id == current_user.tenant_id, ApiKey.is_active == True)
        .order_by(ApiKey.created_at.desc())
    )
    return db.execute(stmt).scalars().all()


@router.post("", response_model=ApiKeyCreatedResponse, status_code=status.HTTP_201_CREATED)
def create_tenant_api_key(
    payload: ApiKeyCreate,
    request: Request,
    current_user: AuthContext = Depends(
        require_feature_and_roles("integrations.api_keys", "institution_admin", "admin")
    ),
    db: Session = Depends(get_db),
):
    """Generate a new integration API key within the institution's paid quota."""
    check_quota(db, current_user, "api_keys")
    generated = api_key_manager.generate_tenant_api_key(
        name=payload.key_name,
        role=payload.role,
    )
    expires_at = (
        datetime.now(timezone.utc) + timedelta(days=payload.expires_in_days)
        if payload.expires_in_days
        else None
    )

    new_key = ApiKey(
        tenant_id=current_user.tenant_id,
        key_name=payload.key_name.strip(),
        key_prefix=generated["key_prefix"],
        hashed_key=generated["key_hash"],
        role=payload.role,
        scopes=payload.scopes or ["students:read", "reports:read"],
        is_active=True,
        expires_at=expires_at,
    )
    db.add(new_key)
    record_audit_log(
        db,
        current_user,
        "api_keys.created",
        "api_key",
        generated["key_prefix"],
        details={"role": payload.role, "key_name": new_key.key_name},
        request=request,
    )
    db.commit()
    db.refresh(new_key)

    return {
        "success": True,
        "raw_key": generated["raw_key"],
        "key": new_key,
    }


@router.delete("/{key_id}")
def revoke_tenant_api_key(
    key_id: int,
    request: Request,
    current_user: AuthContext = Depends(
        require_feature_and_roles("integrations.api_keys", "institution_admin", "admin")
    ),
    db: Session = Depends(get_db),
):
    """Revoke an active API key belonging to the current institution."""
    key_record = db.execute(
        select(ApiKey).where(
            ApiKey.id == key_id,
            ApiKey.tenant_id == current_user.tenant_id,
        )
    ).scalars().first()
    if not key_record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"API key with ID {key_id} not found.",
        )

    key_record.is_active = False
    record_audit_log(
        db,
        current_user,
        "api_keys.revoked",
        "api_key",
        key_record.key_prefix,
        request=request,
    )
    db.commit()
    return {"success": True, "detail": f"API key {key_record.key_prefix} revoked."}
