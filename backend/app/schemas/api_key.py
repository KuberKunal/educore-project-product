"""
Pydantic v2 Schemas for API Key Management and Services Status
"""

from datetime import datetime
from typing import Dict, List, Literal, Optional
from pydantic import BaseModel, ConfigDict, Field


class ApiKeyCreate(BaseModel):
    key_name: str = Field(..., min_length=2, max_length=100, description="Integration name (e.g. 'Biometric Sync')")
    role: Literal[
        "institution_admin",
        "principal",
        "registrar",
        "accountant",
        "hr_manager",
        "hod",
        "teacher",
        "staff",
    ] = "institution_admin"
    scopes: Optional[List[str]] = Field(default_factory=list)
    expires_in_days: Optional[int] = Field(default=None, ge=1, le=3650)


class ApiKeyResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    key_name: str
    key_prefix: str
    role: str
    scopes: List[str]
    is_active: bool
    created_at: datetime
    last_used_at: Optional[datetime] = None
    expires_at: Optional[datetime] = None


class ApiKeyCreatedResponse(BaseModel):
    success: bool = True
    raw_key: str = Field(..., description="Full secret API key. Visible ONLY ONCE upon creation.")
    key: ApiKeyResponse


class ExternalServiceStatus(BaseModel):
    configured: bool
    preview: Optional[str] = None


class ServicesStatusResponse(BaseModel):
    services: Dict[str, ExternalServiceStatus]
