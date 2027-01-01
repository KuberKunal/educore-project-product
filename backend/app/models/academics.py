"""
SQLAlchemy 2.0 Academic Programs, Subjects & Gradebook Models (School & College Ready)
"""

from decimal import Decimal
from typing import Optional

from sqlalchemy import ForeignKey, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class AcademicProgram(Base):
    __tablename__ = "academic_programs"
    __table_args__ = (
        UniqueConstraint("tenant_id", "code", name="uq_programs_tenant_code"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    uid: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    code: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    department: Mapped[str] = mapped_column(String(120), default="General", nullable=False)
    level: Mapped[str] = mapped_column(String(32), default="school_grade", nullable=False)
    total_terms: Mapped[int] = mapped_column(Integer, default=2, nullable=False)

    tenant_id: Mapped[int] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"), index=True, nullable=False
    )


class Subject(Base):
    __tablename__ = "subjects"
    __table_args__ = (
        UniqueConstraint("tenant_id", "code", name="uq_subjects_tenant_code"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    uid: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    code: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    program_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("academic_programs.id", ondelete="SET NULL"), index=True, nullable=True
    )
    term_label: Mapped[str] = mapped_column(String(64), default="Term 1", nullable=False)
    credits: Mapped[Decimal] = mapped_column(Numeric(4, 2), default=Decimal("0.00"), nullable=False)
    teacher_staff_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("staff.id", ondelete="SET NULL"), index=True, nullable=True
    )

    tenant_id: Mapped[int] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"), index=True, nullable=False
    )


class GradeRecord(Base):
    __tablename__ = "grade_records"
    __table_args__ = (
        UniqueConstraint(
            "tenant_id",
            "student_id",
            "subject",
            "term",
            "exam_type",
            name="uq_grade_tenant_student_subj_term_exam",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), index=True, nullable=False
    )
    subject: Mapped[str] = mapped_column(String(100), index=True, nullable=False)
    term: Mapped[str] = mapped_column(String(64), default="Term 1", index=True, nullable=False)
    exam_type: Mapped[str] = mapped_column(String(32), default="term", nullable=False)
    credits: Mapped[Decimal] = mapped_column(Numeric(4, 2), default=Decimal("0.00"), nullable=False)
    score: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False)
    max_score: Mapped[Decimal] = mapped_column(Numeric(6, 2), default=Decimal("100.00"), nullable=False)
    teacher_comment: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    tenant_id: Mapped[int] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"), index=True, nullable=False
    )
    student: Mapped["Student"] = relationship("Student")
