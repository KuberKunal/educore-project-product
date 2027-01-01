"""
Pydantic v2 Schemas for Daily & College Subject/Lecture Attendance
"""

from datetime import date
from typing import List, Literal, Optional
from pydantic import BaseModel, ConfigDict, Field

AttendanceStatusLiteral = Literal["present", "absent", "late", "excused"]


class AttendanceMarkRequest(BaseModel):
    student_uid: str = Field(..., min_length=2)
    attendance_date: date
    subject_code: str = Field("", max_length=32)
    session_slot: str = Field("daily", min_length=1, max_length=32)
    status: AttendanceStatusLiteral = "present"
    remarks: Optional[str] = Field(None, max_length=255)


class AttendanceBulkItem(BaseModel):
    student_uid: str = Field(..., min_length=2)
    status: AttendanceStatusLiteral = "present"
    remarks: Optional[str] = Field(None, max_length=255)


class AttendanceBulkMarkRequest(BaseModel):
    attendance_date: date
    subject_code: str = Field("", max_length=32)
    session_slot: str = Field("daily", min_length=1, max_length=32)
    items: List[AttendanceBulkItem] = Field(..., min_length=1, max_length=500)


class AttendanceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    student_id: int
    student_uid: Optional[str] = None
    student_name: Optional[str] = None
    attendance_date: date
    subject_code: str = ""
    session_slot: str = "daily"
    status: str
    remarks: Optional[str] = None
    marked_by: Optional[str] = None
