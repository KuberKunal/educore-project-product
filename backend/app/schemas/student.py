"""
Pydantic v2 Schemas for Student / Learner Directory (School & College Ready)
"""

from typing import Any, Dict, Literal, Optional
from pydantic import BaseModel, ConfigDict, EmailStr, Field

FeeStatusLiteral = Literal["paid", "pending", "partial", "overdue"]


class StudentCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    roll_no: str = Field(..., min_length=1, max_length=60)
    grade: str = Field(..., min_length=1, max_length=64, description="Class/Grade (School) or Year/Semester (College)")
    section: str = Field("A", min_length=1, max_length=32, description="Section (School) or Batch/Division (College)")
    department: Optional[str] = Field(None, max_length=120)
    program_name: Optional[str] = Field(None, max_length=120)
    program_id: Optional[int] = None
    academic_year: Optional[str] = Field(None, max_length=32)
    contact_email: Optional[EmailStr] = None
    contact_phone: Optional[str] = Field(None, max_length=32)
    attendance_pct: float = Field(100.0, ge=0.0, le=100.0)
    fee_status: FeeStatusLiteral = "paid"


class StudentUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=2, max_length=120)
    grade: Optional[str] = Field(None, min_length=1, max_length=64)
    section: Optional[str] = Field(None, min_length=1, max_length=32)
    department: Optional[str] = Field(None, max_length=120)
    program_name: Optional[str] = Field(None, max_length=120)
    program_id: Optional[int] = None
    academic_year: Optional[str] = Field(None, max_length=32)
    contact_email: Optional[EmailStr] = None
    contact_phone: Optional[str] = Field(None, max_length=32)
    attendance_pct: Optional[float] = Field(None, ge=0.0, le=100.0)
    fee_status: Optional[FeeStatusLiteral] = None


class StudentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    uid: str
    name: str
    roll_no: str
    grade: str
    section: str
    department: Optional[str] = None
    program_name: Optional[str] = None
    program_id: Optional[int] = None
    academic_year: Optional[str] = None
    contact_email: Optional[str] = None
    contact_phone: Optional[str] = None
    attendance_pct: float
    academic_scores: Dict[str, Any] = {}
    fee_status: str
    is_archived: bool = False
