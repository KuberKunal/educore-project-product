"""
SQLAlchemy 2.0 Fee Invoice & Payment Transaction Ledger Models
"""

from datetime import date, datetime, timezone
from decimal import Decimal
from typing import List, Optional

from sqlalchemy import Date, DateTime, ForeignKey, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class FeeInvoice(Base):
    __tablename__ = "fee_invoices"
    __table_args__ = (
        UniqueConstraint("tenant_id", "invoice_no", name="uq_fee_invoices_tenant_invoice_no"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    invoice_no: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), index=True, nullable=False
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    paid_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"), nullable=False)
    due_date: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="pending", index=True, nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    tenant_id: Mapped[int] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"), index=True, nullable=False
    )
    student: Mapped["Student"] = relationship("Student")
    payments: Mapped[List["FeePayment"]] = relationship(
        "FeePayment", back_populates="invoice", cascade="all, delete-orphan"
    )


class FeePayment(Base):
    __tablename__ = "fee_payments"
    __table_args__ = (
        UniqueConstraint("tenant_id", "receipt_no", name="uq_fee_payments_tenant_receipt_no"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    receipt_no: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    invoice_id: Mapped[int] = mapped_column(
        ForeignKey("fee_invoices.id", ondelete="CASCADE"), index=True, nullable=False
    )
    tenant_id: Mapped[int] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"), index=True, nullable=False
    )
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    payment_method: Mapped[str] = mapped_column(String(32), default="cash", nullable=False)
    reference_no: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    received_by_uid: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    paid_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )

    invoice: Mapped["FeeInvoice"] = relationship("FeeInvoice", back_populates="payments")
