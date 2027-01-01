"""
EduCore SaaS ERP - Students / Learners Router (School & College Ready)
Feature-gated ('students'), quota-checked, paginated, and soft-archived on removal.
"""

import secrets
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.dependencies import (
    AuthContext,
    check_quota,
    require_feature_and_roles,
)
from app.core.features import INSTITUTION_STAFF_ROLES
from app.db.session import get_db
from app.models.student import Student
from app.schemas.student import StudentCreate, StudentResponse, StudentUpdate
from app.services.audit import record_audit_log

router = APIRouter(prefix="/students", tags=["Students & Learners"])

STUDENT_VIEW_ROLES = tuple(sorted(INSTITUTION_STAFF_ROLES))
STUDENT_EDIT_ROLES = ("institution_admin", "admin", "principal", "registrar", "hod", "teacher")
STUDENT_DELETE_ROLES = ("institution_admin", "admin", "principal", "registrar")


@router.get("", response_model=List[StudentResponse])
def list_students(
    response: Response,
    search: Optional[str] = Query(default=None),
    grade: Optional[str] = Query(default=None),
    department: Optional[str] = Query(default=None),
    include_archived: bool = Query(default=False),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    current_user: AuthContext = Depends(require_feature_and_roles("students", *STUDENT_VIEW_ROLES)),
    db: Session = Depends(get_db),
):
    filters = [Student.tenant_id == current_user.tenant_id]
    if not include_archived:
        filters.append(Student.is_archived == False)
    if grade:
        filters.append(Student.grade == grade.strip())
    if department:
        filters.append(Student.department == department.strip())
    if search:
        pattern = f"%{search.strip()}%"
        filters.append(Student.name.ilike(pattern) | Student.roll_no.ilike(pattern))

    total = db.execute(select(func.count(Student.id)).where(*filters)).scalar_one()
    response.headers["X-Total-Count"] = str(int(total or 0))

    stmt = select(Student).where(*filters).order_by(Student.roll_no.asc()).limit(limit).offset(offset)
    return db.execute(stmt).scalars().all()


@router.post("", response_model=StudentResponse, status_code=status.HTTP_201_CREATED)
def create_student(
    payload: StudentCreate,
    request: Request,
    current_user: AuthContext = Depends(require_feature_and_roles("students", *STUDENT_EDIT_ROLES)),
    db: Session = Depends(get_db),
):
    check_quota(db, current_user, "students")
    roll_clean = payload.roll_no.strip()
    existing = db.execute(
        select(Student).where(
            Student.tenant_id == current_user.tenant_id,
            Student.roll_no == roll_clean,
        )
    ).scalars().first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Learner with roll/registration number '{roll_clean}' already exists in this institution.",
        )

    student = Student(
        uid=f"std_{secrets.token_hex(8)}",
        name=payload.name.strip(),
        roll_no=roll_clean,
        grade=payload.grade.strip(),
        section=payload.section.strip(),
        department=payload.department.strip() if payload.department else None,
        program_name=payload.program_name.strip() if payload.program_name else None,
        program_id=payload.program_id,
        academic_year=payload.academic_year.strip() if payload.academic_year else None,
        contact_email=payload.contact_email,
        contact_phone=payload.contact_phone.strip() if payload.contact_phone else None,
        attendance_pct=payload.attendance_pct,
        fee_status=payload.fee_status,
        tenant_id=current_user.tenant_id,
    )
    db.add(student)
    record_audit_log(
        db,
        current_user,
        "students.created",
        "student",
        student.uid,
        details={"roll_no": roll_clean, "grade": student.grade},
        request=request,
    )
    db.commit()
    db.refresh(student)
    return student


@router.get("/{uid}", response_model=StudentResponse)
def get_student(
    uid: str,
    current_user: AuthContext = Depends(require_feature_and_roles("students", *STUDENT_VIEW_ROLES)),
    db: Session = Depends(get_db),
):
    student = db.execute(
        select(Student).where(Student.uid == uid, Student.tenant_id == current_user.tenant_id)
    ).scalars().first()
    if not student:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found.")
    return student


@router.put("/{uid}", response_model=StudentResponse)
def update_student(
    uid: str,
    payload: StudentUpdate,
    request: Request,
    current_user: AuthContext = Depends(require_feature_and_roles("students", *STUDENT_EDIT_ROLES)),
    db: Session = Depends(get_db),
):
    student = db.execute(
        select(Student).where(Student.uid == uid, Student.tenant_id == current_user.tenant_id)
    ).scalars().first()
    if not student:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found.")

    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        if isinstance(value, str):
            value = value.strip()
        setattr(student, field, value)

    record_audit_log(
        db,
        current_user,
        "students.updated",
        "student",
        student.uid,
        details={"fields": list(updates.keys())},
        request=request,
    )
    db.commit()
    db.refresh(student)
    return student


@router.delete("/{uid}")
def archive_student(
    uid: str,
    request: Request,
    current_user: AuthContext = Depends(require_feature_and_roles("students", *STUDENT_DELETE_ROLES)),
    db: Session = Depends(get_db),
):
    """Soft-archive student record to preserve financial fee and academic history."""
    student = db.execute(
        select(Student).where(Student.uid == uid, Student.tenant_id == current_user.tenant_id)
    ).scalars().first()
    if not student:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found.")

    student.is_archived = True
    record_audit_log(
        db,
        current_user,
        "students.archived",
        "student",
        student.uid,
        details={"roll_no": student.roll_no},
        request=request,
    )
    db.commit()
    return {"success": True, "detail": f"Learner {uid} archived."}
