"""
Pydantic v2 Schemas for Fee Invoices & Payment Transactions
"""

from datetime import date, datetime
from decimal import Decimal
from typing import List, Literal, Optional
from pydantic import BaseModel, ConfigDict, Field


class FeeInvoiceCreate(BaseModel):
    student_uid: str = Field(..., min_length=2)
    title: str = Field(..., min_length=2, max_length=200)
    amount: Decimal = Field(..., gt=0, decimal_places=2)
    due_date: date
    notes: Optional[str] = Field(None, max_length=255)


class FeeBulkInvoiceCreate(BaseModel):
    grade: str = Field(..., min_length=1, max_length=64)
    section: Optional[str] = Field(None, max_length=32)
    title: str = Field(..., min_length=2, max_length=200)
    amount: Decimal = Field(..., gt=0, decimal_places=2)
    due_date: date
    notes: Optional[str] = Field(None, max_length=255)


class FeePaymentRequest(BaseModel):
    amount: Decimal = Field(..., gt=0, decimal_places=2)
    payment_method: Literal["cash", "bank_transfer", "upi", "card", "cheque"] = "cash"
    reference_no: Optional[str] = Field(None, max_length=120)
    notes: Optional[str] = Field(None, max_length=255)


class FeePaymentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    receipt_no: str
    amount: Decimal
    payment_method: str
    reference_no: Optional[str] = None
    notes: Optional[str] = None
    received_by_uid: Optional[str] = None
    paid_at: datetime


class FeeInvoiceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    invoice_no: str
    student_id: int
    student_uid: Optional[str] = None
    student_name: Optional[str] = None
    title: str
    amount: Decimal
    paid_amount: Decimal
    due_date: date
    status: str
    is_overdue: bool = False
    notes: Optional[str] = None
    payments: List[FeePaymentResponse] = Field(default_factory=list)
