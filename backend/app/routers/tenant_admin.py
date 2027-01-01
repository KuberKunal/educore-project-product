"""
EduCore SaaS ERP - Institution Self-Service Administration Router
Allows school/college admins to view their paid entitlements/usage and manage their own staff accounts.
"""

import secrets
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.dependencies import (
    AuthContext,
    check_quota,
    require_institution_context,
    require_roles,
)
from app.core.features import FEATURE_CATALOG
from app.core.security import get_password_hash
from app.db.session import get_db
from app.models.api_key import ApiKey
from app.models.governance import AuditLog
from app.models.staff import Staff
from app.models.student import Student
from app.models.user import User
from app.schemas.vendor import StaffUserCreate, StaffUserResponse, StaffUserUpdate
from app.services.audit import record_audit_log

router = APIRouter(prefix="/institution", tags=["Institution Administration"])


@router.get("/entitlements")
def get_my_institution_entitlements(
    current_user: AuthContext = Depends(require_institution_context),
    db: Session = Depends(get_db),
):
    """Return active commercial modules, limits, and current usage for the institution."""
    tid = current_user.tenant_id
    usage = {
        "students": int(
            db.execute(
                select(func.count(Student.id)).where(Student.tenant_id == tid, Student.is_archived == False)
            ).scalar_one()
            or 0
        ),
        "staff": int(
            db.execute(
                select(func.count(Staff.id)).where(Staff.tenant_id == tid, Staff.is_archived == False)
            ).scalar_one()
            or 0
        ),
        "users": int(
            db.execute(
                select(func.count(User.id)).where(User.tenant_id == tid, User.is_active == True)
            ).scalar_one()
            or 0
        ),
        "api_keys": int(
            db.execute(
                select(func.count(ApiKey.id)).where(ApiKey.tenant_id == tid, ApiKey.is_active == True)
            ).scalar_one()
            or 0
        ),
    }
    return {
        "tenant_uid": current_user.tenant_uid,
        "tenant_name": current_user.tenant_name,
        "institution_type": current_user.institution_type,
        "plan_code": current_user.plan_code,
        "subscription_status": current_user.subscription_status,
        "enabled_features": current_user.enabled_features,
        "enabled_feature_details": {
            k: FEATURE_CATALOG[k] for k in current_user.enabled_features if k in FEATURE_CATALOG
        },
        "quotas": current_user.quotas,
        "usage": usage,
    }


@router.get("/users", response_model=List[StaffUserResponse])
def list_my_staff_users(
    current_user: AuthContext = Depends(require_roles("institution_admin", "admin", "principal")),
    db: Session = Depends(get_db),
):
    return db.execute(
        select(User)
        .where(User.tenant_id == current_user.tenant_id, User.is_platform_owner == False)
        .order_by(User.id.asc())
    ).scalars().all()


@router.post("/users", response_model=StaffUserResponse, status_code=status.HTTP_201_CREATED)
def create_my_staff_user(
    payload: StaffUserCreate,
    request: Request,
    current_user: AuthContext = Depends(require_roles("institution_admin", "admin", "principal")),
    db: Session = Depends(get_db),
):
    """Create a staff account within the institution's paid user quota."""
    check_quota(db, current_user, "users")
    email_clean = payload.email.lower().strip()
    existing = db.execute(
        select(User).where(User.tenant_id == current_user.tenant_id, User.email == email_clean)
    ).scalars().first()
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="A staff account with this email already exists.")

    user = User(
        uid=f"usr_{secrets.token_hex(8)}",
        email=email_clean,
        hashed_password=get_password_hash(payload.password),
        name=payload.name.strip(),
        role=payload.role,
        is_platform_owner=False,
        status="approved",
        is_active=True,
        token_version=1,
        tenant_id=current_user.tenant_id,
    )
    db.add(user)
    record_audit_log(
        db,
        current_user,
        "institution.staff_user_created",
        "user",
        user.uid,
        details={"role": user.role, "email": user.email},
        request=request,
    )
    db.commit()
    db.refresh(user)
    return user


@router.patch("/users/{user_uid}", response_model=StaffUserResponse)
def update_my_staff_user(
    user_uid: str,
    payload: StaffUserUpdate,
    request: Request,
    current_user: AuthContext = Depends(require_roles("institution_admin", "admin", "principal")),
    db: Session = Depends(get_db),
):
    user = db.execute(
        select(User).where(
            User.tenant_id == current_user.tenant_id,
            User.uid == user_uid,
            User.is_platform_owner == False,
        )
    ).scalars().first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Staff user not found.")

    data = payload.model_dump(exclude_unset=True)
    reset_pw = data.pop("reset_password", None)
    for field, value in data.items():
        setattr(user, field, value)
    if reset_pw:
        user.hashed_password = get_password_hash(reset_pw)
        user.token_version += 1
    if data.get("is_active") is False or data.get("status") == "suspended" or "role" in data:
        user.token_version += 1

    record_audit_log(
        db,
        current_user,
        "institution.staff_user_updated",
        "user",
        user.uid,
        details=list(data.keys()),
        request=request,
    )
    db.commit()
    db.refresh(user)
    return user


@router.get("/audit-logs")
def list_my_audit_logs(
    limit: int = Query(default=100, ge=1, le=500),
    current_user: AuthContext = Depends(require_roles("institution_admin", "admin", "principal")),
    db: Session = Depends(get_db),
):
    logs = db.execute(
        select(AuditLog)
        .where(AuditLog.tenant_id == current_user.tenant_id)
        .order_by(AuditLog.id.desc())
        .limit(limit)
    ).scalars().all()
    return [
        {
            "id": l.id,
            "actor_uid": l.actor_uid,
            "actor_email": l.actor_email,
            "actor_role": l.actor_role,
            "action": l.action,
            "entity_type": l.entity_type,
            "entity_uid": l.entity_uid,
            "details": l.details,
            "created_at": l.created_at.isoformat() if l.created_at else None,
        }
        for l in logs
    ]
