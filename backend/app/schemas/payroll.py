"""
Pydantic v2 Schemas for Payroll Runs & Payslips
"""

from datetime import datetime
from decimal import Decimal
from typing import List, Literal, Optional
from pydantic import BaseModel, ConfigDict, Field


class PayrollRunCreate(BaseModel):
    month: int = Field(..., ge=1, le=12)
    year: int = Field(..., ge=2020, le=2100)


class PayrollItemUpdate(BaseModel):
    allowances: Optional[Decimal] = Field(None, ge=0, decimal_places=2)
    deductions: Optional[Decimal] = Field(None, ge=0, decimal_places=2)
    payment_status: Optional[Literal["pending", "paid"]] = None
    notes: Optional[str] = Field(None, max_length=255)


class PayrollItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    staff_id: int
    staff_uid: Optional[str] = None
    employee_code: Optional[str] = None
    staff_name: Optional[str] = None
    department: Optional[str] = None
    base_salary: Decimal
    allowances: Decimal
    deductions: Decimal
    net_salary: Decimal
    payment_status: str
    paid_at: Optional[datetime] = None
    notes: Optional[str] = None


class PayrollRunResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    uid: str
    month: int
    year: int
    status: str
    total_gross: Decimal
    total_deductions: Decimal
    total_net: Decimal
    processed_at: Optional[datetime] = None
    items: List[PayrollItemResponse] = Field(default_factory=list)
