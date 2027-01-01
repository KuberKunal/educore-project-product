"""
Pydantic v2 Schemas for Academic Programs, Subjects & Gradebook
"""

from decimal import Decimal
from typing import Literal, Optional
from pydantic import BaseModel, ConfigDict, Field

ExamTypeLiteral = Literal["term", "internal", "midterm", "practical", "final", "assignment"]


class ProgramCreate(BaseModel):
    code: str = Field(..., min_length=1, max_length=32)
    name: str = Field(..., min_length=2, max_length=160)
    department: str = Field("General", min_length=1, max_length=120)
    level: Literal["school_grade", "diploma", "undergraduate", "postgraduate"] = "school_grade"
    total_terms: int = Field(2, ge=1, le=20)


class ProgramResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    uid: str
    code: str
    name: str
    department: str
    level: str
    total_terms: int


class SubjectCreate(BaseModel):
    code: str = Field(..., min_length=1, max_length=32)
    name: str = Field(..., min_length=2, max_length=160)
    program_id: Optional[int] = None
    term_label: str = Field("Term 1", min_length=1, max_length=64)
    credits: Decimal = Field(Decimal("0.00"), ge=0, le=40, decimal_places=2)
    teacher_staff_id: Optional[int] = None


class SubjectResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    uid: str
    code: str
    name: str
    program_id: Optional[int] = None
    term_label: str
    credits: Decimal
    teacher_staff_id: Optional[int] = None


class GradeCreate(BaseModel):
    student_uid: str = Field(..., min_length=2)
    subject: str = Field(..., min_length=2, max_length=100)
    term: str = Field("Term 1", min_length=1, max_length=64)
    exam_type: ExamTypeLiteral = "term"
    credits: Decimal = Field(Decimal("0.00"), ge=0, le=40, decimal_places=2)
    score: Decimal = Field(..., ge=0, decimal_places=2)
    max_score: Decimal = Field(Decimal("100.00"), gt=0, decimal_places=2)
    generate_ai_comment: bool = False
    teacher_comment: Optional[str] = Field(None, max_length=1000)


class GradeUpdate(BaseModel):
    score: Optional[Decimal] = Field(None, ge=0, decimal_places=2)
    max_score: Optional[Decimal] = Field(None, gt=0, decimal_places=2)
    credits: Optional[Decimal] = Field(None, ge=0, le=40, decimal_places=2)
    teacher_comment: Optional[str] = Field(None, max_length=1000)


class GradeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    student_id: int
    student_uid: Optional[str] = None
    student_name: Optional[str] = None
    subject: str
    term: str
    exam_type: str
    credits: Decimal
    score: Decimal
    max_score: Decimal
    teacher_comment: Optional[str] = None
