"""
EduCore SaaS ERP - Platform Vendor ("Me") Control Plane Router
Manages schools & colleges, subscription tiers, pay-per-function toggles, feature swaps,
resource quotas, institution staff provisioning, and global service diagnostics.
"""

import secrets
from typing import Dict, List

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.api_keys import api_key_manager
from app.core.dependencies import AuthContext, require_platform_owner
from app.core.features import (
    FEATURE_CATALOG,
    PLAN_TEMPLATES,
    compute_effective_features,
)
from app.core.security import get_password_hash
from app.db.session import get_db
from app.models.api_key import ApiKey
from app.models.governance import AuditLog
from app.models.staff import Staff
from app.models.student import Student
from app.models.tenant import Tenant
from app.models.user import User
from app.schemas.api_key import ServicesStatusResponse
from app.schemas.vendor import (
    StaffUserCreate,
    StaffUserResponse,
    StaffUserUpdate,
    TenantCreate,
    TenantEntitlementsUpdate,
    TenantSummaryResponse,
)
from app.services.audit import record_audit_log

router = APIRouter(prefix="/vendor", tags=["Vendor Control Plane"])


def _tenant_usage(db: Session, tenant_id: int) -> Dict[str, int]:
    students = db.execute(
        select(func.count(Student.id)).where(Student.tenant_id == tenant_id, Student.is_archived == False)
    ).scalar_one()
    staff = db.execute(
        select(func.count(Staff.id)).where(Staff.tenant_id == tenant_id, Staff.is_archived == False)
    ).scalar_one()
    users = db.execute(
        select(func.count(User.id)).where(User.tenant_id == tenant_id, User.is_active == True)
    ).scalar_one()
    api_keys = db.execute(
        select(func.count(ApiKey.id)).where(ApiKey.tenant_id == tenant_id, ApiKey.is_active == True)
    ).scalar_one()
    return {
        "students": int(students or 0),
        "staff": int(staff or 0),
        "users": int(users or 0),
        "api_keys": int(api_keys or 0),
    }


def _to_tenant_summary(db: Session, t: Tenant) -> TenantSummaryResponse:
    return TenantSummaryResponse(
        id=t.id,
        tenant_uid=t.tenant_uid,
        name=t.name,
        domain=t.domain,
        is_active=t.is_active,
        institution_type=t.institution_type,
        board_type=t.board_type,
        plan_code=t.plan_code,
        subscription_status=t.subscription_status,
        subscription_expires_at=t.subscription_expires_at,
        max_students=t.max_students,
        max_staff=t.max_staff,
        max_users=t.max_users,
        max_api_keys=t.max_api_keys,
        enabled_features=list(t.enabled_features or []),
        disabled_features=list(t.disabled_features or []),
        effective_features=compute_effective_features(t.plan_code, t.enabled_features, t.disabled_features),
        usage=_tenant_usage(db, t.id),
    )


@router.get("/catalog")
def get_commercial_catalog(_: AuthContext = Depends(require_platform_owner)):
    """Return available subscription plans and toggleable ERP feature keys."""
    return {
        "plans": PLAN_TEMPLATES,
        "features": FEATURE_CATALOG,
    }


@router.get("/services", response_model=ServicesStatusResponse)
def get_platform_services_status(_: AuthContext = Depends(require_platform_owner)):
    """Vendor-only view of configured infrastructure & AI/notification providers."""
    return {"services": api_key_manager.list_services_status()}


@router.get("/tenants", response_model=List[TenantSummaryResponse])
def list_institutions(
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    _: AuthContext = Depends(require_platform_owner),
    db: Session = Depends(get_db),
):
    tenants = db.execute(
        select(Tenant).order_by(Tenant.id.desc()).limit(limit).offset(offset)
    ).scalars().all()
    return [_to_tenant_summary(db, t) for t in tenants]


@router.post("/tenants", response_model=TenantSummaryResponse, status_code=status.HTTP_201_CREATED)
def onboard_institution(
    payload: TenantCreate,
    request: Request,
    current_user: AuthContext = Depends(require_platform_owner),
    db: Session = Depends(get_db),
):
    """Onboard a paying school or college with paid plan limits, custom features, and initial admin."""
    slug = payload.tenant_uid.strip().lower()
    existing = db.execute(select(Tenant).where(Tenant.tenant_uid == slug)).scalars().first()
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Institution tenant_uid already exists.")

    plan = PLAN_TEMPLATES[payload.plan_code]
    tenant = Tenant(
        tenant_uid=slug,
        name=payload.name.strip(),
        domain=payload.domain.strip().lower() if payload.domain else None,
        is_active=True,
        institution_type=payload.institution_type,
        board_type=payload.board_type.strip(),
        plan_code=payload.plan_code,
        subscription_status=payload.subscription_status,
        subscription_expires_at=payload.subscription_expires_at,
        max_students=payload.max_students if payload.max_students is not None else plan["max_students"],
        max_staff=payload.max_staff if payload.max_staff is not None else plan["max_staff"],
        max_users=payload.max_users if payload.max_users is not None else plan["max_users"],
        max_api_keys=payload.max_api_keys if payload.max_api_keys is not None else plan["max_api_keys"],
        enabled_features=payload.enabled_features,
        disabled_features=payload.disabled_features,
    )
    db.add(tenant)
    db.flush()

    admin_user = User(
        uid=f"usr_{secrets.token_hex(8)}",
        email=payload.admin_email.lower().strip(),
        hashed_password=get_password_hash(payload.admin_password),
        name=payload.admin_name.strip(),
        role="institution_admin",
        is_platform_owner=False,
        status="approved",
        is_active=True,
        token_version=1,
        tenant_id=tenant.id,
    )
    db.add(admin_user)
    record_audit_log(
        db,
        current_user,
        "vendor.tenant_created",
        "tenant",
        tenant.tenant_uid,
        details={"plan_code": tenant.plan_code, "institution_type": tenant.institution_type},
        tenant_id_override=tenant.id,
        request=request,
    )
    db.commit()
    db.refresh(tenant)
    return _to_tenant_summary(db, tenant)


@router.patch("/tenants/{tenant_uid}", response_model=TenantSummaryResponse)
def update_institution_entitlements(
    tenant_uid: str,
    payload: TenantEntitlementsUpdate,
    request: Request,
    current_user: AuthContext = Depends(require_platform_owner),
    db: Session = Depends(get_db),
):
    """
    Update subscription plan, quotas, active status, or toggle/swap individual features.
    Turned-off features immediately disappear from UI and return 403 across backend routes.
    """
    tenant = db.execute(select(Tenant).where(Tenant.tenant_uid == tenant_uid)).scalars().first()
    if not tenant:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Institution not found.")

    data = payload.model_dump(exclude_unset=True)
    swap_off = data.pop("swap_off", None)
    swap_on = data.pop("swap_on", None)

    if "plan_code" in data and data["plan_code"] != tenant.plan_code:
        plan_defaults = PLAN_TEMPLATES[data["plan_code"]]
        if "max_students" not in data:
            tenant.max_students = plan_defaults["max_students"]
        if "max_staff" not in data:
            tenant.max_staff = plan_defaults["max_staff"]
        if "max_users" not in data:
            tenant.max_users = plan_defaults["max_users"]
        if "max_api_keys" not in data:
            tenant.max_api_keys = plan_defaults["max_api_keys"]

    for field, value in data.items():
        setattr(tenant, field, value)

    # Atomic swap / toggle helper: turn off `swap_off` and enable `swap_on` in its place
    enabled_set = set(tenant.enabled_features or [])
    disabled_set = set(tenant.disabled_features or [])
    if swap_off:
        enabled_set.discard(swap_off)
        disabled_set.add(swap_off)
    if swap_on:
        disabled_set.discard(swap_on)
        enabled_set.add(swap_on)
    if swap_off or swap_on:
        tenant.enabled_features = sorted(enabled_set)
        tenant.disabled_features = sorted(disabled_set)

    record_audit_log(
        db,
        current_user,
        "vendor.entitlements_updated",
        "tenant",
        tenant.tenant_uid,
        details={
            "plan_code": tenant.plan_code,
            "subscription_status": tenant.subscription_status,
            "effective_features": compute_effective_features(
                tenant.plan_code, tenant.enabled_features, tenant.disabled_features
            ),
        },
        tenant_id_override=tenant.id,
        request=request,
    )
    db.commit()
    db.refresh(tenant)
    return _to_tenant_summary(db, tenant)


@router.get("/tenants/{tenant_uid}/users", response_model=List[StaffUserResponse])
def list_institution_staff_users(
    tenant_uid: str,
    _: AuthContext = Depends(require_platform_owner),
    db: Session = Depends(get_db),
):
    tenant = db.execute(select(Tenant).where(Tenant.tenant_uid == tenant_uid)).scalars().first()
    if not tenant:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Institution not found.")

    return db.execute(
        select(User).where(User.tenant_id == tenant.id).order_by(User.id.asc())
    ).scalars().all()


@router.post("/tenants/{tenant_uid}/users", response_model=StaffUserResponse, status_code=status.HTTP_201_CREATED)
def provision_institution_staff_user(
    tenant_uid: str,
    payload: StaffUserCreate,
    request: Request,
    current_user: AuthContext = Depends(require_platform_owner),
    db: Session = Depends(get_db),
):
    """Provision a staff user account inside an institution (no student/parent roles)."""
    tenant = db.execute(select(Tenant).where(Tenant.tenant_uid == tenant_uid)).scalars().first()
    if not tenant:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Institution not found.")

    email_clean = payload.email.lower().strip()
    existing = db.execute(
        select(User).where(User.tenant_id == tenant.id, User.email == email_clean)
    ).scalars().first()
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Staff email already exists in this institution.")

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
        tenant_id=tenant.id,
    )
    db.add(user)
    record_audit_log(
        db,
        current_user,
        "vendor.staff_user_created",
        "user",
        user.uid,
        details={"role": user.role, "email": user.email},
        tenant_id_override=tenant.id,
        request=request,
    )
    db.commit()
    db.refresh(user)
    return user


@router.patch("/tenants/{tenant_uid}/users/{user_uid}", response_model=StaffUserResponse)
def update_institution_staff_user(
    tenant_uid: str,
    user_uid: str,
    payload: StaffUserUpdate,
    request: Request,
    current_user: AuthContext = Depends(require_platform_owner),
    db: Session = Depends(get_db),
):
    tenant = db.execute(select(Tenant).where(Tenant.tenant_uid == tenant_uid)).scalars().first()
    if not tenant:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Institution not found.")

    user = db.execute(
        select(User).where(User.tenant_id == tenant.id, User.uid == user_uid)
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
        "vendor.staff_user_updated",
        "user",
        user.uid,
        details=list(data.keys()),
        tenant_id_override=tenant.id,
        request=request,
    )
    db.commit()
    db.refresh(user)
    return user


@router.get("/audit-logs")
def list_platform_audit_logs(
    tenant_uid: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    _: AuthContext = Depends(require_platform_owner),
    db: Session = Depends(get_db),
):
    stmt = select(AuditLog).order_by(AuditLog.id.desc()).limit(limit)
    if tenant_uid:
        t = db.execute(select(Tenant).where(Tenant.tenant_uid == tenant_uid)).scalars().first()
        if t:
            stmt = stmt.where(AuditLog.tenant_id == t.id)
    logs = db.execute(stmt).scalars().all()
    return [
        {
            "id": l.id,
            "tenant_id": l.tenant_id,
            "actor_uid": l.actor_uid,
            "actor_email": l.actor_email,
            "actor_role": l.actor_role,
            "action": l.action,
            "entity_type": l.entity_type,
            "entity_uid": l.entity_uid,
            "details": l.details,
            "ip_address": l.ip_address,
            "created_at": l.created_at.isoformat() if l.created_at else None,
        }
        for l in logs
    ]
