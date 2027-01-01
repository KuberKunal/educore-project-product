"""
Pydantic v2 Schemas for Faculty & Staff Management
"""

from datetime import date
from decimal import Decimal
from typing import Literal, Optional
from pydantic import BaseModel, ConfigDict, EmailStr, Field

StaffStatusLiteral = Literal["active", "on_leave", "inactive"]


class StaffCreate(BaseModel):
    employee_code: str = Field(..., min_length=2, max_length=60)
    name: str = Field(..., min_length=2, max_length=120)
    email: EmailStr
    department: str = Field("Academics", min_length=1, max_length=100)
    designation: str = Field("Teacher", min_length=1, max_length=100)
    monthly_salary: Decimal = Field(Decimal("0.00"), ge=0, decimal_places=2)
    joined_on: Optional[date] = None
    status: StaffStatusLiteral = "active"


class StaffUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=2, max_length=120)
    department: Optional[str] = Field(None, min_length=1, max_length=100)
    designation: Optional[str] = Field(None, min_length=1, max_length=100)
    monthly_salary: Optional[Decimal] = Field(None, ge=0, decimal_places=2)
    joined_on: Optional[date] = None
    status: Optional[StaffStatusLiteral] = None


class StaffResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    uid: str
    employee_code: str
    name: str
    email: str
    department: str
    designation: str
    monthly_salary: Optional[Decimal] = None
    joined_on: Optional[date] = None
    status: str
    is_archived: bool = False
