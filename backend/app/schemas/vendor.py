"""
Pydantic v2 Schemas for Platform Vendor ("Me") Tenant, Entitlement & Staff Provisioning
"""

from datetime import datetime
from typing import Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.core.features import ALL_FEATURE_KEYS
from app.core.security import validate_password_strength

StaffRoleLiteral = Literal[
    "institution_admin",
    "principal",
    "registrar",
    "accountant",
    "hr_manager",
    "hod",
    "teacher",
    "staff",
]
PlanCodeLiteral = Literal["basic", "standard", "premium", "custom"]
SubscriptionStatusLiteral = Literal["active", "trial", "past_due", "suspended", "cancelled"]
InstitutionTypeLiteral = Literal["school", "college"]


def _validate_features(values: Optional[List[str]]) -> Optional[List[str]]:
    if values is None:
        return None
    invalid = [v for v in values if v not in ALL_FEATURE_KEYS]
    if invalid:
        raise ValueError(f"Unknown feature keys: {', '.join(invalid)}")
    return sorted(set(values))


class TenantCreate(BaseModel):
    tenant_uid: str = Field(..., min_length=3, max_length=64, pattern=r"^[a-z0-9][a-z0-9-]{2,60}$")
    name: str = Field(..., min_length=2, max_length=255)
    institution_type: InstitutionTypeLiteral = "school"
    board_type: str = Field("CBSE", min_length=2, max_length=64)
    domain: Optional[str] = Field(None, max_length=255)
    plan_code: PlanCodeLiteral = "basic"
    subscription_status: SubscriptionStatusLiteral = "active"
    subscription_expires_at: Optional[datetime] = None
    max_students: Optional[int] = Field(None, ge=1, le=1000000)
    max_staff: Optional[int] = Field(None, ge=1, le=100000)
    max_users: Optional[int] = Field(None, ge=1, le=100000)
    max_api_keys: Optional[int] = Field(None, ge=0, le=1000)
    enabled_features: List[str] = Field(default_factory=list)
    disabled_features: List[str] = Field(default_factory=list)

    # Initial institution admin account provisioned by vendor
    admin_name: str = Field(..., min_length=2, max_length=120)
    admin_email: EmailStr
    admin_password: str = Field(..., min_length=8, max_length=256)

    @field_validator("enabled_features", "disabled_features")
    @classmethod
    def check_features(cls, v: List[str]) -> List[str]:
        return _validate_features(v) or []

    @field_validator("admin_password")
    @classmethod
    def check_admin_pw(cls, v: str) -> str:
        validate_password_strength(v)
        return v


class TenantEntitlementsUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=2, max_length=255)
    institution_type: Optional[InstitutionTypeLiteral] = None
    board_type: Optional[str] = Field(None, min_length=2, max_length=64)
    is_active: Optional[bool] = None
    plan_code: Optional[PlanCodeLiteral] = None
    subscription_status: Optional[SubscriptionStatusLiteral] = None
    subscription_expires_at: Optional[datetime] = None
    max_students: Optional[int] = Field(None, ge=1, le=1000000)
    max_staff: Optional[int] = Field(None, ge=1, le=100000)
    max_users: Optional[int] = Field(None, ge=1, le=100000)
    max_api_keys: Optional[int] = Field(None, ge=0, le=1000)
    enabled_features: Optional[List[str]] = None
    disabled_features: Optional[List[str]] = None
    swap_off: Optional[str] = None
    swap_on: Optional[str] = None

    @field_validator("enabled_features", "disabled_features")
    @classmethod
    def check_features(cls, v: Optional[List[str]]) -> Optional[List[str]]:
        return _validate_features(v)

    @field_validator("swap_off", "swap_on")
    @classmethod
    def check_swap(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and v not in ALL_FEATURE_KEYS:
            raise ValueError(f"Unknown feature key: {v}")
        return v


class TenantSummaryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    tenant_uid: str
    name: str
    domain: Optional[str] = None
    is_active: bool
    institution_type: str
    board_type: str
    plan_code: str
    subscription_status: str
    subscription_expires_at: Optional[datetime] = None
    max_students: int
    max_staff: int
    max_users: int
    max_api_keys: int
    enabled_features: List[str]
    disabled_features: List[str]
    effective_features: List[str] = Field(default_factory=list)
    usage: Dict[str, int] = Field(default_factory=dict)


class StaffUserCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=256)
    role: StaffRoleLiteral = "teacher"

    @field_validator("password")
    @classmethod
    def check_pw(cls, v: str) -> str:
        validate_password_strength(v)
        return v


class StaffUserUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=2, max_length=120)
    role: Optional[StaffRoleLiteral] = None
    status: Optional[Literal["approved", "suspended"]] = None
    is_active: Optional[bool] = None
    reset_password: Optional[str] = Field(None, min_length=8, max_length=256)

    @field_validator("reset_password")
    @classmethod
    def check_pw(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            validate_password_strength(v)
        return v


class StaffUserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    uid: str
    email: str
    name: str
    role: str
    status: str
    is_active: bool
    last_login_at: Optional[datetime] = None
