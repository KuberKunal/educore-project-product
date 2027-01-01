"""
EduCore SaaS ERP - Authentication & Session Lifecycle Router
Strictly permits Platform Owner ("me") and provisioned School/College Staff ONLY.
Public registration and student/parent logins are permanently disabled.
"""

from datetime import datetime, timezone
import secrets
from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.dependencies import AuthContext, get_current_user
from app.core.features import (
    ALL_FEATURE_KEYS,
    FEATURE_CATALOG,
    FORBIDDEN_PORTAL_ROLES,
    PLATFORM_OWNER_ROLE,
    build_entitlements_payload,
)
from app.core.security import (
    clear_auth_cookie,
    create_access_token,
    decode_token,
    extract_token_from_request,
    get_password_hash,
    revoke_token_jti,
    set_auth_cookie,
    verify_password,
)
from app.db.session import get_db
from app.models.tenant import Tenant
from app.models.user import User
from app.schemas.auth import (
    BootstrapOwnerRequest,
    ChangePasswordRequest,
    LoginRequest,
    RegisterRequest,
    TokenResponse,
)
from app.services.audit import record_audit_log

router = APIRouter(prefix="/auth", tags=["Authentication & Sessions"])


def _build_user_payload(user: User, tenant: Tenant | None) -> Dict[str, Any]:
    if user.is_platform_owner and user.role == PLATFORM_OWNER_ROLE:
        return {
            "uid": user.uid,
            "email": user.email,
            "name": user.name,
            "role": user.role,
            "is_platform_owner": True,
            "tenant_uid": None,
            "tenant_name": "EduCore Vendor Platform",
            "status": user.status,
            "entitlements": {
                "institution_type": "platform",
                "plan_code": "vendor",
                "subscription_status": "active",
                "subscription_active": True,
                "subscription_message": None,
                "enabled_features": sorted(ALL_FEATURE_KEYS),
                "disabled_features": [],
                "quotas": {},
            },
        }

    assert tenant is not None
    ent = build_entitlements_payload(tenant)
    return {
        "uid": user.uid,
        "email": user.email,
        "name": user.name,
        "role": user.role,
        "is_platform_owner": False,
        "tenant_uid": tenant.tenant_uid,
        "tenant_name": tenant.name,
        "status": user.status,
        "entitlements": ent,
    }


@router.post("/bootstrap-owner", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def bootstrap_platform_owner(
    payload: BootstrapOwnerRequest,
    response: Response,
    db: Session = Depends(get_db),
):
    """One-time setup endpoint to create the Platform Owner ('me') when none exists."""
    existing_owner = db.execute(
        select(User.id).where(User.is_platform_owner == True)
    ).first()
    if existing_owner is not None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Platform owner already initialized.",
        )

    owner = User(
        uid=f"vnd_{secrets.token_hex(8)}",
        email=payload.email.lower().strip(),
        hashed_password=get_password_hash(payload.password),
        name=payload.name.strip(),
        role=PLATFORM_OWNER_ROLE,
        is_platform_owner=True,
        status="approved",
        is_active=True,
        token_version=1,
        tenant_id=None,
        last_login_at=datetime.now(timezone.utc),
    )
    db.add(owner)
    db.commit()
    db.refresh(owner)

    claims = {
        "uid": owner.uid,
        "email": owner.email,
        "role": owner.role,
        "is_platform_owner": True,
        "tv": owner.token_version,
    }
    access_token = create_access_token(claims, token_type="access")
    refresh_token = create_access_token(claims, token_type="refresh")
    set_auth_cookie(response, access_token, refresh_token)

    return {
        "access_token": access_token,
        "token_type": "bearer",
        "expires_in": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        "user": _build_user_payload(owner, None),
    }


@router.post("/register", status_code=status.HTTP_403_FORBIDDEN)
def disabled_public_registration(_: RegisterRequest):
    """Public self-registration is permanently disabled for B2B staff-only security."""
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Public self-registration is disabled. Accounts are provisioned by your institution administrator or platform vendor.",
    )


@router.post("/login", response_model=TokenResponse)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    """Authenticate Platform Owner or provisioned School/College Staff."""
    email_clean = payload.email.lower().strip()
    tenant_uid_clean = payload.tenant_uid.strip() if payload.tenant_uid else None

    user: User | None = None
    tenant: Tenant | None = None

    if tenant_uid_clean:
        row = db.execute(
            select(User, Tenant)
            .join(Tenant, User.tenant_id == Tenant.id)
            .where(User.email == email_clean, Tenant.tenant_uid == tenant_uid_clean)
        ).first()
        if row:
            user, tenant = row
    else:
        # Check Platform Owner first when no institution tenant ID is provided
        owner = db.execute(
            select(User).where(User.email == email_clean, User.is_platform_owner == True)
        ).scalars().first()
        if owner:
            user = owner
        else:
            matches = db.execute(
                select(User, Tenant)
                .join(Tenant, User.tenant_id == Tenant.id)
                .where(User.email == email_clean)
            ).all()
            if len(matches) > 1:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Multiple institutions found for this email. Please specify your Institution Tenant ID.",
                )
            if len(matches) == 1:
                user, tenant = matches[0]

    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    if user.role in FORBIDDEN_PORTAL_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Student and parent portal logins are disabled.",
        )

    if not user.is_active or user.status != "approved":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is inactive or suspended.",
        )

    if not user.is_platform_owner:
        if not tenant or not tenant.is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Institution workspace is deactivated. Contact your platform vendor.",
            )

    user.last_login_at = datetime.now(timezone.utc)
    db.commit()

    claims = {
        "uid": user.uid,
        "email": user.email,
        "role": user.role,
        "is_platform_owner": user.is_platform_owner,
        "tenant_uid": tenant.tenant_uid if tenant else None,
        "tv": user.token_version,
    }
    access_token = create_access_token(claims, token_type="access")
    refresh_token = create_access_token(claims, token_type="refresh")
    set_auth_cookie(response, access_token, refresh_token)

    ctx_temp = AuthContext(
        uid=user.uid,
        email=user.email,
        name=user.name,
        role=user.role,
        is_platform_owner=user.is_platform_owner,
        tenant_id=tenant.id if tenant else None,
        tenant_uid=tenant.tenant_uid if tenant else None,
    )
    record_audit_log(db, ctx_temp, "auth.login", "user", user.uid, request=request)
    db.commit()

    return {
        "access_token": access_token,
        "token_type": "bearer",
        "expires_in": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        "user": _build_user_payload(user, tenant),
    }


@router.post("/refresh", response_model=TokenResponse)
def refresh_session(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    """Exchange a valid HttpOnly refresh token for a fresh access token."""
    raw_refresh = request.cookies.get(settings.REFRESH_COOKIE_NAME)
    if not raw_refresh:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token missing.")

    claims = decode_token(raw_refresh, expected_type="refresh")
    user = db.execute(select(User).where(User.uid == claims.get("uid"))).scalars().first()
    if not user or not user.is_active or user.status != "approved":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid user session.")
    if int(claims.get("tv", 1)) != int(user.token_version):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session invalidated.")

    tenant = None
    if not user.is_platform_owner:
        tenant = db.execute(select(Tenant).where(Tenant.id == user.tenant_id)).scalars().first()
        if not tenant or not tenant.is_active:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Institution inactive.")

    new_claims = {
        "uid": user.uid,
        "email": user.email,
        "role": user.role,
        "is_platform_owner": user.is_platform_owner,
        "tenant_uid": tenant.tenant_uid if tenant else None,
        "tv": user.token_version,
    }
    access_token = create_access_token(new_claims, token_type="access")
    set_auth_cookie(response, access_token)

    return {
        "access_token": access_token,
        "token_type": "bearer",
        "expires_in": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        "user": _build_user_payload(user, tenant),
    }


@router.post("/logout")
def logout(request: Request, response: Response):
    """Revoke access and refresh JWTs and clear HttpOnly cookies."""
    access_token = extract_token_from_request(request)
    if access_token:
        try:
            claims = decode_token(access_token, expected_type=None)
            revoke_token_jti(claims.get("jti", ""), claims.get("exp"))
        except HTTPException:
            pass

    refresh_token = request.cookies.get(settings.REFRESH_COOKIE_NAME)
    if refresh_token:
        try:
            r_claims = decode_token(refresh_token, expected_type="refresh")
            revoke_token_jti(r_claims.get("jti", ""), r_claims.get("exp"))
        except HTTPException:
            pass

    clear_auth_cookie(response)
    return {"success": True, "detail": "Logged out successfully."}


@router.post("/change-password")
def change_password(
    payload: ChangePasswordRequest,
    request: Request,
    response: Response,
    current_user: AuthContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Change user password and invalidate all prior JWT sessions via token_version bump."""
    if current_user.auth_method != "jwt":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="API keys cannot change passwords.")

    user = db.execute(select(User).where(User.uid == current_user.uid)).scalars().first()
    if not user or not verify_password(payload.current_password, user.hashed_password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Current password is incorrect.")

    user.hashed_password = get_password_hash(payload.new_password)
    user.token_version += 1

    old_token = extract_token_from_request(request)
    if old_token:
        try:
            old_claims = decode_token(old_token, expected_type=None)
            revoke_token_jti(old_claims.get("jti", ""), old_claims.get("exp"))
        except HTTPException:
            pass

    record_audit_log(db, current_user, "auth.password_changed", "user", user.uid, request=request)
    db.commit()

    tenant = None
    if user.tenant_id:
        tenant = db.execute(select(Tenant).where(Tenant.id == user.tenant_id)).scalars().first()

    new_claims = {
        "uid": user.uid,
        "email": user.email,
        "role": user.role,
        "is_platform_owner": user.is_platform_owner,
        "tenant_uid": tenant.tenant_uid if tenant else None,
        "tv": user.token_version,
    }
    access_token = create_access_token(new_claims, token_type="access")
    refresh_token = create_access_token(new_claims, token_type="refresh")
    set_auth_cookie(response, access_token, refresh_token)

    return {"success": True, "access_token": access_token, "detail": "Password updated across sessions."}


@router.get("/me")
def get_current_user_profile(current_user: AuthContext = Depends(get_current_user)):
    """Fetch verified current user profile, active institution, and commercial feature entitlements."""
    entitlements = {
        "institution_type": "platform" if current_user.is_platform_owner and not current_user.tenant_uid else current_user.institution_type,
        "plan_code": "vendor" if current_user.is_platform_owner and not current_user.tenant_uid else current_user.plan_code,
        "subscription_status": "active" if current_user.is_platform_owner and not current_user.tenant_uid else current_user.subscription_status,
        "subscription_active": current_user.subscription_active,
        "subscription_message": current_user.subscription_message,
        "enabled_features": (
            sorted(ALL_FEATURE_KEYS)
            if current_user.is_platform_owner and not current_user.tenant_uid
            else current_user.enabled_features
        ),
        "quotas": current_user.quotas,
    }
    return {
        "user": {
            "uid": current_user.uid,
            "email": current_user.email,
            "name": current_user.name,
            "role": current_user.role,
            "is_platform_owner": current_user.is_platform_owner,
            "tenant_uid": current_user.tenant_uid,
            "tenant_name": current_user.tenant_name,
            "entitlements": entitlements,
        },
        "feature_catalog": FEATURE_CATALOG if current_user.is_platform_owner else None,
    }
