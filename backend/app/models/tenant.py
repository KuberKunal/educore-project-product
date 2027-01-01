"""
SQLAlchemy 2.0 Tenant Model for Multi-Tenant School & College ERP
Includes subscription tier, quotas, and per-tenant custom feature toggles/swaps.
"""

from datetime import datetime
from typing import List, Optional

from sqlalchemy import Boolean, DateTime, Integer, JSON, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Tenant(Base):
    __tablename__ = "tenants"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    tenant_uid: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    domain: Mapped[Optional[str]] = mapped_column(String(255), unique=True, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # School vs College support
    institution_type: Mapped[str] = mapped_column(String(32), default="school", nullable=False)
    board_type: Mapped[str] = mapped_column(String(64), default="CBSE", nullable=False)

    # Commercial licensing & pay-per-function toggles
    plan_code: Mapped[str] = mapped_column(String(32), default="basic", index=True, nullable=False)
    subscription_status: Mapped[str] = mapped_column(String(32), default="active", nullable=False)
    subscription_expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    max_students: Mapped[int] = mapped_column(Integer, default=300, nullable=False)
    max_staff: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    max_users: Mapped[int] = mapped_column(Integer, default=15, nullable=False)
    max_api_keys: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    enabled_features: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    disabled_features: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    settings: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)

    # Relationships
    users: Mapped[List["User"]] = relationship("User", back_populates="tenant", cascade="all, delete-orphan")
    api_keys: Mapped[List["ApiKey"]] = relationship("ApiKey", back_populates="tenant", cascade="all, delete-orphan")
