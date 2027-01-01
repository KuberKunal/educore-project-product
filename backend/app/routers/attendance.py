"""
EduCore SaaS ERP - Attendance Router (School Daily & College Subject/Lecture Slots)
Feature-gated ('attendance'), supports bulk marking and paginated queries.
"""

from datetime import date
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.dependencies import AuthContext, require_feature_and_roles
from app.core.features import INSTITUTION_STAFF_ROLES
from app.db.session import get_db
from app.models.attendance import AttendanceRecord
from app.models.student import Student
from app.schemas.attendance import (
    AttendanceBulkMarkRequest,
    AttendanceMarkRequest,
    AttendanceResponse,
)

router = APIRouter(prefix="/attendance", tags=["Attendance"])

ATTENDANCE_VIEW_ROLES = tuple(sorted(INSTITUTION_STAFF_ROLES))
ATTENDANCE_MARK_ROLES = ("institution_admin", "admin", "principal", "registrar", "hod", "teacher")


def _to_response(record: AttendanceRecord, student: Student) -> AttendanceResponse:
    return AttendanceResponse(
        id=record.id,
        student_id=record.student_id,
        student_uid=student.uid,
        student_name=student.name,
        attendance_date=record.attendance_date,
        subject_code=record.subject_code,
        session_slot=record.session_slot,
        status=record.status,
        remarks=record.remarks,
        marked_by=record.marked_by,
    )


def _recalculate_student_attendance(db: Session, tenant_id: int, student: Student) -> None:
    all_records = db.execute(
        select(AttendanceRecord.status).where(
            AttendanceRecord.tenant_id == tenant_id,
            AttendanceRecord.student_id == student.id,
        )
    ).scalars().all()
    if all_records:
        present_count = sum(1 for s in all_records if s in {"present", "late", "excused"})
        student.attendance_pct = round((present_count / len(all_records)) * 100.0, 2)


@router.get("", response_model=List[AttendanceResponse])
def list_attendance(
    response: Response,
    attendance_date: Optional[date] = Query(default=None),
    subject_code: Optional[str] = Query(default=None),
    session_slot: Optional[str] = Query(default=None),
    student_uid: Optional[str] = Query(default=None),
    limit: int = Query(default=200, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    current_user: AuthContext = Depends(require_feature_and_roles("attendance", *ATTENDANCE_VIEW_ROLES)),
    db: Session = Depends(get_db),
):
    filters = [AttendanceRecord.tenant_id == current_user.tenant_id]
    if attendance_date:
        filters.append(AttendanceRecord.attendance_date == attendance_date)
    if subject_code is not None:
        filters.append(AttendanceRecord.subject_code == subject_code.strip().upper())
    if session_slot:
        filters.append(AttendanceRecord.session_slot == session_slot.strip())
    if student_uid:
        filters.append(Student.uid == student_uid)

    total = db.execute(
        select(func.count(AttendanceRecord.id))
        .join(Student, AttendanceRecord.student_id == Student.id)
        .where(*filters)
    ).scalar_one()
    response.headers["X-Total-Count"] = str(int(total or 0))

    stmt = (
        select(AttendanceRecord, Student)
        .join(Student, AttendanceRecord.student_id == Student.id)
        .where(*filters)
        .order_by(AttendanceRecord.attendance_date.desc(), Student.roll_no.asc())
        .limit(limit)
        .offset(offset)
    )
    rows = db.execute(stmt).all()
    return [_to_response(rec, stu) for rec, stu in rows]


@router.post("", response_model=AttendanceResponse, status_code=status.HTTP_201_CREATED)
def mark_attendance(
    payload: AttendanceMarkRequest,
    current_user: AuthContext = Depends(require_feature_and_roles("attendance", *ATTENDANCE_MARK_ROLES)),
    db: Session = Depends(get_db),
):
    student = db.execute(
        select(Student).where(
            Student.uid == payload.student_uid,
            Student.tenant_id == current_user.tenant_id,
            Student.is_archived == False,
        )
    ).scalars().first()
    if not student:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found.")

    subj_norm = payload.subject_code.strip().upper()
    slot_norm = payload.session_slot.strip().lower() or "daily"

    record = db.execute(
        select(AttendanceRecord).where(
            AttendanceRecord.tenant_id == current_user.tenant_id,
            AttendanceRecord.student_id == student.id,
            AttendanceRecord.attendance_date == payload.attendance_date,
            AttendanceRecord.subject_code == subj_norm,
            AttendanceRecord.session_slot == slot_norm,
        )
    ).scalars().first()

    if record:
        record.status = payload.status
        record.remarks = payload.remarks
        record.marked_by = current_user.uid
    else:
        record = AttendanceRecord(
            student_id=student.id,
            attendance_date=payload.attendance_date,
            subject_code=subj_norm,
            session_slot=slot_norm,
            status=payload.status,
            remarks=payload.remarks,
            marked_by=current_user.uid,
            tenant_id=current_user.tenant_id,
        )
        db.add(record)

    db.flush()
    _recalculate_student_attendance(db, current_user.tenant_id, student)
    db.commit()
    db.refresh(record)
    return _to_response(record, student)


@router.post("/bulk", response_model=List[AttendanceResponse], status_code=status.HTTP_201_CREATED)
def bulk_mark_attendance(
    payload: AttendanceBulkMarkRequest,
    current_user: AuthContext = Depends(require_feature_and_roles("attendance", *ATTENDANCE_MARK_ROLES)),
    db: Session = Depends(get_db),
):
    """Mark attendance for an entire class, grade, or college lecture batch in a single request."""
    subj_norm = payload.subject_code.strip().upper()
    slot_norm = payload.session_slot.strip().lower() or "daily"

    uids = [item.student_uid for item in payload.items]
    students = db.execute(
        select(Student).where(
            Student.tenant_id == current_user.tenant_id,
            Student.uid.in_(uids),
            Student.is_archived == False,
        )
    ).scalars().all()
    student_by_uid = {s.uid: s for s in students}
    if len(student_by_uid) != len(set(uids)):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="One or more learners were not found.")

    results: List[tuple[AttendanceRecord, Student]] = []
    for item in payload.items:
        stu = student_by_uid[item.student_uid]
        rec = db.execute(
            select(AttendanceRecord).where(
                AttendanceRecord.tenant_id == current_user.tenant_id,
                AttendanceRecord.student_id == stu.id,
                AttendanceRecord.attendance_date == payload.attendance_date,
                AttendanceRecord.subject_code == subj_norm,
                AttendanceRecord.session_slot == slot_norm,
            )
        ).scalars().first()
        if rec:
            rec.status = item.status
            rec.remarks = item.remarks
            rec.marked_by = current_user.uid
        else:
            rec = AttendanceRecord(
                student_id=stu.id,
                attendance_date=payload.attendance_date,
                subject_code=subj_norm,
                session_slot=slot_norm,
                status=item.status,
                remarks=item.remarks,
                marked_by=current_user.uid,
                tenant_id=current_user.tenant_id,
            )
            db.add(rec)
        results.append((rec, stu))

    db.flush()
    for stu in student_by_uid.values():
        _recalculate_student_attendance(db, current_user.tenant_id, stu)

    db.commit()
    for rec, _ in results:
        db.refresh(rec)
    return [_to_response(rec, stu) for rec, stu in results]
