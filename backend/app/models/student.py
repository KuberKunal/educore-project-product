"""
SQLAlchemy 2.0 Student / Learner Profile Model (Internal Institution Records Only)
"""

from typing import Optional

from sqlalchemy import Boolean, Float, ForeignKey, JSON, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Student(Base):
    __tablename__ = "students"
    __table_args__ = (
        UniqueConstraint("tenant_id", "roll_no", name="uq_students_tenant_roll_no"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    uid: Mapped[str] = mapped_column(String(96), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    roll_no: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    grade: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    section: Mapped[str] = mapped_column(String(32), default="A", nullable=False)
    department: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    program_name: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    program_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("academic_programs.id", ondelete="SET NULL"), index=True, nullable=True
    )
    academic_year: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    contact_email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    contact_phone: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    attendance_pct: Mapped[float] = mapped_column(Float, default=100.0, nullable=False)
    academic_scores: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    fee_status: Mapped[str] = mapped_column(String(32), default="paid", nullable=False)
    is_archived: Mapped[bool] = mapped_column(Boolean, default=False, index=True, nullable=False)

    tenant_id: Mapped[int] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"), index=True, nullable=False
    )
