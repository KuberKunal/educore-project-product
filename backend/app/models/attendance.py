"""
SQLAlchemy 2.0 Attendance Record Model
Supports both School Daily Attendance and College Subject/Lecture Slot Attendance.
"""

from datetime import date
from typing import Optional

from sqlalchemy import Date, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class AttendanceRecord(Base):
    __tablename__ = "attendance_records"
    __table_args__ = (
        UniqueConstraint(
            "tenant_id",
            "student_id",
            "attendance_date",
            "subject_code",
            "session_slot",
            name="uq_attendance_tenant_student_date_subject_slot",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), index=True, nullable=False
    )
    attendance_date: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    subject_code: Mapped[str] = mapped_column(String(32), default="", index=True, nullable=False)
    session_slot: Mapped[str] = mapped_column(String(32), default="daily", nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="present", nullable=False)  # present, absent, late, excused
    remarks: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    marked_by: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)

    tenant_id: Mapped[int] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"), index=True, nullable=False
    )
    student: Mapped["Student"] = relationship("Student")
