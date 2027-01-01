"""
EduCore SaaS ERP - Academics, Programs, Subjects, Gradebook & PDF Report Cards Router
Feature-gated ('academics', 'academics.ai_comments', 'academics.report_cards_pdf').
"""

import secrets
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.dependencies import AuthContext, require_feature_and_roles
from app.core.features import INSTITUTION_STAFF_ROLES
from app.db.session import get_db
from app.models.academics import AcademicProgram, GradeRecord, Subject
from app.models.student import Student
from app.models.tenant import Tenant
from app.schemas.academics import (
    GradeCreate,
    GradeResponse,
    GradeUpdate,
    ProgramCreate,
    ProgramResponse,
    SubjectCreate,
    SubjectResponse,
)
from app.services.ai_service import ai_service
from app.services.audit import record_audit_log
from app.services.pdf_service import render_document_pdf

router = APIRouter(prefix="/academics", tags=["Academics & Gradebook"])

ACADEMICS_VIEW_ROLES = tuple(sorted(INSTITUTION_STAFF_ROLES))
ACADEMICS_EDIT_ROLES = ("institution_admin", "admin", "principal", "registrar", "hod", "teacher")
ACADEMICS_SETUP_ROLES = ("institution_admin", "admin", "principal", "registrar", "hod")


def _to_response(grade: GradeRecord, student: Student) -> GradeResponse:
    return GradeResponse(
        id=grade.id,
        student_id=grade.student_id,
        student_uid=student.uid,
        student_name=student.name,
        subject=grade.subject,
        term=grade.term,
        exam_type=grade.exam_type,
        credits=grade.credits,
        score=grade.score,
        max_score=grade.max_score,
        teacher_comment=grade.teacher_comment,
    )


@router.get("/programs", response_model=List[ProgramResponse])
def list_programs(
    current_user: AuthContext = Depends(require_feature_and_roles("academics", *ACADEMICS_VIEW_ROLES)),
    db: Session = Depends(get_db),
):
    return db.execute(
        select(AcademicProgram)
        .where(AcademicProgram.tenant_id == current_user.tenant_id)
        .order_by(AcademicProgram.code.asc())
    ).scalars().all()


@router.post("/programs", response_model=ProgramResponse, status_code=status.HTTP_201_CREATED)
def create_program(
    payload: ProgramCreate,
    current_user: AuthContext = Depends(require_feature_and_roles("academics", *ACADEMICS_SETUP_ROLES)),
    db: Session = Depends(get_db),
):
    code_clean = payload.code.strip().upper()
    existing = db.execute(
        select(AcademicProgram).where(
            AcademicProgram.tenant_id == current_user.tenant_id,
            AcademicProgram.code == code_clean,
        )
    ).scalars().first()
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Program '{code_clean}' already exists.")

    prog = AcademicProgram(
        uid=f"prg_{secrets.token_hex(8)}",
        code=code_clean,
        name=payload.name.strip(),
        department=payload.department.strip(),
        level=payload.level,
        total_terms=payload.total_terms,
        tenant_id=current_user.tenant_id,
    )
    db.add(prog)
    db.commit()
    db.refresh(prog)
    return prog


@router.get("/subjects", response_model=List[SubjectResponse])
def list_subjects(
    current_user: AuthContext = Depends(require_feature_and_roles("academics", *ACADEMICS_VIEW_ROLES)),
    db: Session = Depends(get_db),
):
    return db.execute(
        select(Subject)
        .where(Subject.tenant_id == current_user.tenant_id)
        .order_by(Subject.code.asc())
    ).scalars().all()


@router.post("/subjects", response_model=SubjectResponse, status_code=status.HTTP_201_CREATED)
def create_subject(
    payload: SubjectCreate,
    current_user: AuthContext = Depends(require_feature_and_roles("academics", *ACADEMICS_SETUP_ROLES)),
    db: Session = Depends(get_db),
):
    code_clean = payload.code.strip().upper()
    existing = db.execute(
        select(Subject).where(Subject.tenant_id == current_user.tenant_id, Subject.code == code_clean)
    ).scalars().first()
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Subject '{code_clean}' already exists.")

    subj = Subject(
        uid=f"sub_{secrets.token_hex(8)}",
        code=code_clean,
        name=payload.name.strip(),
        program_id=payload.program_id,
        term_label=payload.term_label.strip(),
        credits=payload.credits,
        teacher_staff_id=payload.teacher_staff_id,
        tenant_id=current_user.tenant_id,
    )
    db.add(subj)
    db.commit()
    db.refresh(subj)
    return subj


@router.get("", response_model=List[GradeResponse])
def list_grades(
    response: Response,
    student_uid: Optional[str] = Query(default=None),
    term: Optional[str] = Query(default=None),
    limit: int = Query(default=200, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    current_user: AuthContext = Depends(require_feature_and_roles("academics", *ACADEMICS_VIEW_ROLES)),
    db: Session = Depends(get_db),
):
    filters = [GradeRecord.tenant_id == current_user.tenant_id]
    if student_uid:
        filters.append(Student.uid == student_uid)
    if term:
        filters.append(GradeRecord.term == term.strip())

    total = db.execute(
        select(func.count(GradeRecord.id))
        .join(Student, GradeRecord.student_id == Student.id)
        .where(*filters)
    ).scalar_one()
    response.headers["X-Total-Count"] = str(int(total or 0))

    stmt = (
        select(GradeRecord, Student)
        .join(Student, GradeRecord.student_id == Student.id)
        .where(*filters)
        .order_by(GradeRecord.id.desc())
        .limit(limit)
        .offset(offset)
    )
    return [_to_response(g, s) for g, s in db.execute(stmt).all()]


@router.post("", response_model=GradeResponse, status_code=status.HTTP_201_CREATED)
def record_grade(
    payload: GradeCreate,
    request: Request,
    current_user: AuthContext = Depends(require_feature_and_roles("academics", *ACADEMICS_EDIT_ROLES)),
    db: Session = Depends(get_db),
):
    if payload.score > payload.max_score:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Score cannot exceed max_score.",
        )

    if payload.generate_ai_comment and "academics.ai_comments" not in current_user.enabled_features:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Module 'academics.ai_comments' is disabled or not included in your institution's plan.",
        )

    student = db.execute(
        select(Student).where(
            Student.uid == payload.student_uid,
            Student.tenant_id == current_user.tenant_id,
            Student.is_archived == False,
        )
    ).scalars().first()
    if not student:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found.")

    subject_clean = payload.subject.strip()
    term_clean = payload.term.strip()

    existing = db.execute(
        select(GradeRecord).where(
            GradeRecord.tenant_id == current_user.tenant_id,
            GradeRecord.student_id == student.id,
            GradeRecord.subject == subject_clean,
            GradeRecord.term == term_clean,
            GradeRecord.exam_type == payload.exam_type,
        )
    ).scalars().first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Grade already recorded for {subject_clean} ({term_clean} - {payload.exam_type}). Update the existing record instead.",
        )

    comment = payload.teacher_comment
    if not comment and payload.generate_ai_comment:
        comment = ai_service.generate_report_comment(
            student_name=student.name,
            cohort_label=f"{student.program_name or student.grade} {student.section}".strip(),
            scores={subject_clean: float(payload.score)},
            max_score=payload.max_score,
        )

    record = GradeRecord(
        student_id=student.id,
        subject=subject_clean,
        term=term_clean,
        exam_type=payload.exam_type,
        credits=payload.credits,
        score=payload.score,
        max_score=payload.max_score,
        teacher_comment=comment,
        tenant_id=current_user.tenant_id,
    )
    db.add(record)

    # Store scores nested by term -> subject -> exam_type so terms never overwrite one another
    scores = dict(student.academic_scores or {})
    term_map = dict(scores.get(term_clean) or {}) if isinstance(scores.get(term_clean), dict) else {}
    term_map[f"{subject_clean}:{payload.exam_type}"] = float(payload.score)
    scores[term_clean] = term_map
    student.academic_scores = scores

    record_audit_log(
        db,
        current_user,
        "academics.grade_recorded",
        "grade",
        student.uid,
        details={"subject": subject_clean, "term": term_clean, "score": str(payload.score)},
        request=request,
    )
    db.commit()
    db.refresh(record)
    return _to_response(record, student)


@router.put("/{grade_id}", response_model=GradeResponse)
def update_grade(
    grade_id: int,
    payload: GradeUpdate,
    request: Request,
    current_user: AuthContext = Depends(require_feature_and_roles("academics", *ACADEMICS_EDIT_ROLES)),
    db: Session = Depends(get_db),
):
    row = db.execute(
        select(GradeRecord, Student)
        .join(Student, GradeRecord.student_id == Student.id)
        .where(GradeRecord.id == grade_id, GradeRecord.tenant_id == current_user.tenant_id)
    ).first()
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Grade record not found.")
    grade, student = row

    new_score = payload.score if payload.score is not None else grade.score
    new_max = payload.max_score if payload.max_score is not None else grade.max_score
    if new_score > new_max:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Score cannot exceed max_score.")

    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(grade, field, value)

    scores = dict(student.academic_scores or {})
    term_map = dict(scores.get(grade.term) or {}) if isinstance(scores.get(grade.term), dict) else {}
    term_map[f"{grade.subject}:{grade.exam_type}"] = float(grade.score)
    scores[grade.term] = term_map
    student.academic_scores = scores

    record_audit_log(
        db,
        current_user,
        "academics.grade_updated",
        "grade",
        str(grade.id),
        details={"score": str(grade.score)},
        request=request,
    )
    db.commit()
    db.refresh(grade)
    return _to_response(grade, student)


@router.delete("/{grade_id}")
def delete_grade(
    grade_id: int,
    request: Request,
    current_user: AuthContext = Depends(require_feature_and_roles("academics", *ACADEMICS_SETUP_ROLES)),
    db: Session = Depends(get_db),
):
    grade = db.execute(
        select(GradeRecord).where(GradeRecord.id == grade_id, GradeRecord.tenant_id == current_user.tenant_id)
    ).scalars().first()
    if not grade:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Grade record not found.")

    db.delete(grade)
    record_audit_log(db, current_user, "academics.grade_deleted", "grade", str(grade_id), request=request)
    db.commit()
    return {"success": True, "detail": f"Grade record {grade_id} deleted."}


@router.get("/report-card/{student_uid}/pdf")
def download_report_card_pdf(
    student_uid: str,
    term: Optional[str] = Query(default=None),
    current_user: AuthContext = Depends(
        require_feature_and_roles("academics.report_cards_pdf", *ACADEMICS_VIEW_ROLES)
    ),
    db: Session = Depends(get_db),
):
    """Generate and download a real PDF academic transcript / report card."""
    tenant = db.execute(select(Tenant).where(Tenant.id == current_user.tenant_id)).scalars().first()
    student = db.execute(
        select(Student).where(Student.uid == student_uid, Student.tenant_id == current_user.tenant_id)
    ).scalars().first()
    if not student or not tenant:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Learner not found.")

    stmt = select(GradeRecord).where(
        GradeRecord.tenant_id == current_user.tenant_id,
        GradeRecord.student_id == student.id,
    )
    if term:
        stmt = stmt.where(GradeRecord.term == term.strip())
    grades = db.execute(stmt.order_by(GradeRecord.term.asc(), GradeRecord.subject.asc())).scalars().all()

    lines = [
        f"Institution: {tenant.name} ({tenant.institution_type.title()} - {tenant.board_type})",
        f"Learner: {student.name} | Roll No: {student.roll_no}",
        f"Cohort: {student.program_name or student.grade} - {student.section} | Attendance: {student.attendance_pct:.1f}%",
        "",
        "Assessments:",
    ]
    if not grades:
        lines.append("No assessments recorded yet.")
    else:
        for g in grades:
            pct = (float(g.score) / float(g.max_score) * 100.0) if g.max_score else 0.0
            lines.append(
                f"  [{g.term} | {g.exam_type}] {g.subject}: {g.score}/{g.max_score} ({pct:.1f}%) - {g.teacher_comment or ''}"
            )

    pdf_bytes = render_document_pdf(
        title=f"{tenant.name} - Official Academic Report",
        subtitle=f"{student.name} ({student.roll_no})",
        lines=lines,
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{student.roll_no}_report_card.pdf"'},
    )
