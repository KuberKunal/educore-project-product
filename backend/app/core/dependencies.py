"""
EduCore SaaS ERP - Authentication, Tenant Isolation, Staff RBAC, API Keys & Entitlement Dependencies
"""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Callable, List, Optional
from urllib.parse import urlparse

from fastapi import Depends, Header, HTTPException, Request, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.api_keys import api_key_manager
from app.core.config import settings
from app.core.features import (
    FORBIDDEN_PORTAL_ROLES,
    INSTITUTION_STAFF_ROLES,
    PLATFORM_OWNER_ROLE,
    build_entitlements_payload,
)
from app.core.security import decode_token, extract_token_from_request
from app.db.session import get_db
from app.models.api_key import ApiKey
from app.models.staff import Staff
from app.models.student import Student
from app.models.tenant import Tenant
from app.models.user import User


@dataclass
class AuthContext:
    uid: str
    email: str
    name: str
    role: str
    is_platform_owner: bool = False
    tenant_id: Optional[int] = None
    tenant_uid: Optional[str] = None
    tenant_name: Optional[str] = None
    institution_type: Optional[str] = None
    plan_code: Optional[str] = None
    subscription_status: Optional[str] = None
    subscription_active: bool = True
    subscription_message: Optional[str] = None
    enabled_features: List[str] = field(default_factory=list)
    quotas: dict = field(default_factory=dict)
    auth_method: str = "jwt"
    api_key_scopes: List[str] = field(default_factory=list)


def _enforce_csrf_origin_if_cookie(request: Request) -> None:
    """Verify Origin/Referer on unsafe HTTP methods when authenticated solely via cookie."""
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return
    if request.headers.get("Authorization") or request.headers.get("X-API-Key"):
        return
    if not request.cookies.get(settings.COOKIE_NAME):
        return

    origin = request.headers.get("Origin")
    if not origin:
        referer = request.headers.get("Referer")
        if referer:
            parsed = urlparse(referer)
            origin = f"{parsed.scheme}://{parsed.netloc}" if parsed.scheme and parsed.netloc else None
    if origin:
        host = request.headers.get("Host")
        allowed = set(settings.BACKEND_CORS_ORIGINS)
        if host:
            allowed.add(f"http://{host}")
            allowed.add(f"https://{host}")
        if origin not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cross-site request blocked by CSRF origin policy.",
            )


def _authenticate_api_key(raw_key: str, db: Session, request: Request) -> AuthContext:
    """Authenticate an external integration call via X-API-Key."""
    parts = raw_key.strip().split("_")
    if len(parts) < 3:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid API key format.")
    prefix = f"{parts[0]}_{parts[1]}"

    candidates = db.execute(
        select(ApiKey).where(ApiKey.key_prefix == prefix, ApiKey.is_active == True)
    ).scalars().all()
    matched: Optional[ApiKey] = None
    for cand in candidates:
        if api_key_manager.verify_tenant_api_key(raw_key, cand.hashed_key):
            matched = cand
            break

    if not matched:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or revoked API key.")

    now = datetime.now(timezone.utc)
    if matched.expires_at is not None:
        exp = matched.expires_at if matched.expires_at.tzinfo else matched.expires_at.replace(tzinfo=timezone.utc)
        if exp < now:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="API key has expired.")

    if matched.role in FORBIDDEN_PORTAL_ROLES or matched.role not in INSTITUTION_STAFF_ROLES:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="API key role is not permitted.")

    tenant = db.execute(select(Tenant).where(Tenant.id == matched.tenant_id)).scalars().first()
    if not tenant:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Tenant workspace not found.")

    ent = build_entitlements_payload(tenant)
    if not ent["subscription_active"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=ent["subscription_message"] or "Subscription inactive.",
        )
    if "integrations.api_keys" not in ent["enabled_features"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Integration API keys module is disabled for this institution.",
        )

    matched.last_used_at = now
    db.commit()

    request.state.tenant_uid = tenant.tenant_uid
    request.state.user_uid = f"apikey:{matched.key_prefix}"

    return AuthContext(
        uid=f"apikey:{matched.id}",
        email=f"apikey+{matched.key_prefix}@{tenant.tenant_uid}.local",
        name=matched.key_name,
        role=matched.role,
        is_platform_owner=False,
        tenant_id=tenant.id,
        tenant_uid=tenant.tenant_uid,
        tenant_name=tenant.name,
        institution_type=tenant.institution_type,
        plan_code=tenant.plan_code,
        subscription_status=tenant.subscription_status,
        subscription_active=ent["subscription_active"],
        subscription_message=ent["subscription_message"],
        enabled_features=ent["enabled_features"],
        quotas=ent["quotas"],
        auth_method="api_key",
        api_key_scopes=list(matched.scopes or []),
    )


def get_current_user(
    request: Request,
    x_school_tenant: Optional[str] = Header(default=None, alias="X-School-Tenant"),
    x_api_key: Optional[str] = Header(default=None, alias="X-API-Key"),
    db: Session = Depends(get_db),
) -> AuthContext:
    """
    Authenticate caller via Bearer JWT, HttpOnly cookie, or X-API-Key.
    Strictly permits ONLY Platform Owner ("me") and School/College Staff.
    """
    if x_api_key:
        ctx = _authenticate_api_key(x_api_key, db, request)
        if x_school_tenant and x_school_tenant != ctx.tenant_uid:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cross-tenant access is forbidden for API keys.",
            )
        return ctx

    _enforce_csrf_origin_if_cookie(request)
    token = extract_token_from_request(request)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Please log in.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    claims = decode_token(token, expected_type="access")
    uid = claims.get("uid")
    if not uid:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication claims.",
        )

    user = db.execute(select(User).where(User.uid == uid)).scalars().first()
    if not user or not user.is_active or user.status != "approved":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account is inactive or no longer valid.",
        )

    if int(claims.get("tv", 1)) != int(user.token_version):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session invalidated. Please log in again.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if user.role in FORBIDDEN_PORTAL_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Portal access is restricted to vendor and institution staff only.",
        )

    # 1. Platform Owner ("Me") context
    if user.is_platform_owner and user.role == PLATFORM_OWNER_ROLE:
        target_tenant: Optional[Tenant] = None
        ent = {
            "institution_type": None,
            "plan_code": None,
            "subscription_status": None,
            "subscription_active": True,
            "subscription_message": None,
            "enabled_features": [],
            "quotas": {},
        }
        if x_school_tenant:
            target_tenant = db.execute(
                select(Tenant).where(Tenant.tenant_uid == x_school_tenant.strip())
            ).scalars().first()
            if not target_tenant:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Target institution not found.")
            ent = build_entitlements_payload(target_tenant)

        request.state.tenant_uid = target_tenant.tenant_uid if target_tenant else "platform"
        request.state.user_uid = user.uid

        return AuthContext(
            uid=user.uid,
            email=user.email,
            name=user.name,
            role=user.role,
            is_platform_owner=True,
            tenant_id=target_tenant.id if target_tenant else None,
            tenant_uid=target_tenant.tenant_uid if target_tenant else None,
            tenant_name=target_tenant.name if target_tenant else None,
            institution_type=target_tenant.institution_type if target_tenant else None,
            plan_code=target_tenant.plan_code if target_tenant else None,
            subscription_status=target_tenant.subscription_status if target_tenant else None,
            subscription_active=ent["subscription_active"],
            subscription_message=ent["subscription_message"],
            enabled_features=ent["enabled_features"],
            quotas=ent["quotas"],
            auth_method="jwt",
        )

    # 2. Institution Staff context
    if user.role not in INSTITUTION_STAFF_ROLES or user.tenant_id is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User does not hold a valid school or college staff assignment.",
        )

    tenant = db.execute(select(Tenant).where(Tenant.id == user.tenant_id)).scalars().first()
    if not tenant:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Institution workspace not found.")

    if x_school_tenant and x_school_tenant.strip() != tenant.tenant_uid:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cross-tenant access is forbidden for institution staff.",
        )

    ent = build_entitlements_payload(tenant)
    request.state.tenant_uid = tenant.tenant_uid
    request.state.user_uid = user.uid

    return AuthContext(
        uid=user.uid,
        email=user.email,
        name=user.name,
        role=user.role,
        is_platform_owner=False,
        tenant_id=tenant.id,
        tenant_uid=tenant.tenant_uid,
        tenant_name=tenant.name,
        institution_type=tenant.institution_type,
        plan_code=tenant.plan_code,
        subscription_status=tenant.subscription_status,
        subscription_active=ent["subscription_active"],
        subscription_message=ent["subscription_message"],
        enabled_features=ent["enabled_features"],
        quotas=ent["quotas"],
        auth_method="jwt",
    )


def require_platform_owner(current_user: AuthContext = Depends(get_current_user)) -> AuthContext:
    """Strictly allow ONLY the SaaS platform vendor ('me')."""
    if not current_user.is_platform_owner or current_user.role != PLATFORM_OWNER_ROLE:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Platform vendor privileges required.",
        )
    return current_user


def require_institution_context(current_user: AuthContext = Depends(get_current_user)) -> AuthContext:
    """Ensure request is bound to an active, paid/active-subscription school or college."""
    if current_user.tenant_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Select an institution via X-School-Tenant header to access tenant operations.",
        )
    if not current_user.subscription_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=current_user.subscription_message or "Institution subscription is inactive.",
        )
    return current_user


def require_roles(*allowed_roles: str) -> Callable[[AuthContext], AuthContext]:
    """Enforce staff RBAC inside an active institution context."""

    def _checker(current_user: AuthContext = Depends(require_institution_context)) -> AuthContext:
        if current_user.is_platform_owner:
            return current_user
        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{current_user.role}' is not permitted to perform this action.",
            )
        return current_user

    return _checker


def require_feature(feature_key: str) -> Callable[[AuthContext], AuthContext]:
    """
    Enforce commercial module/function entitlement for the current institution.
    Disabled or unpaid features return 403 Forbidden and cannot be accessed directly.
    """

    def _checker(current_user: AuthContext = Depends(require_institution_context)) -> AuthContext:
        if feature_key not in current_user.enabled_features:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Module '{feature_key}' is disabled or not included in your institution's plan.",
            )
        return current_user

    return _checker


def require_feature_and_roles(feature_key: str, *allowed_roles: str) -> Callable[[AuthContext], AuthContext]:
    """Combined dependency checking active institution subscription, feature entitlement, and staff RBAC."""

    def _checker(current_user: AuthContext = Depends(require_feature(feature_key))) -> AuthContext:
        if current_user.is_platform_owner:
            return current_user
        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{current_user.role}' is not permitted to perform this action.",
            )
        return current_user

    return _checker


def check_quota(db: Session, ctx: AuthContext, resource: str) -> None:
    """Enforce paid-tier resource limits (students, staff, users, api_keys)."""
    assert ctx.tenant_id is not None
    if resource == "students":
        limit = int(ctx.quotas.get("max_students", 0))
        count = db.execute(
            select(func.count(Student.id)).where(
                Student.tenant_id == ctx.tenant_id, Student.is_archived == False
            )
        ).scalar_one()
    elif resource == "staff":
        limit = int(ctx.quotas.get("max_staff", 0))
        count = db.execute(
            select(func.count(Staff.id)).where(
                Staff.tenant_id == ctx.tenant_id, Staff.is_archived == False
            )
        ).scalar_one()
    elif resource == "users":
        limit = int(ctx.quotas.get("max_users", 0))
        count = db.execute(
            select(func.count(User.id)).where(User.tenant_id == ctx.tenant_id, User.is_active == True)
        ).scalar_one()
    elif resource == "api_keys":
        limit = int(ctx.quotas.get("max_api_keys", 0))
        count = db.execute(
            select(func.count(ApiKey.id)).where(ApiKey.tenant_id == ctx.tenant_id, ApiKey.is_active == True)
        ).scalar_one()
    else:
        return

    if limit >= 0 and int(count) >= limit:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Plan quota reached for {resource} ({count}/{limit}). Upgrade plan or ask vendor to increase limit.",
        )
