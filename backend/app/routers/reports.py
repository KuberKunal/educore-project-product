"""
EduCore SaaS ERP - Module-Gated Governance Reports & Sanitized CSV Exports Router
Strictly hides metrics & blocks exports for modules turned off or unauthorized for caller's role.
"""

import csv
from decimal import Decimal
import io
from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.dependencies import AuthContext, require_feature_and_roles
from app.core.features import INSTITUTION_STAFF_ROLES
from app.db.session import get_db
from app.models.academics import GradeRecord
from app.models.attendance import AttendanceRecord
from app.models.fee import FeeInvoice
from app.models.payroll import PayrollItem, PayrollRun
from app.models.staff import Staff
from app.models.student import Student

router = APIRouter(prefix="/reports", tags=["Reports & Analytics"])

REPORT_VIEW_ROLES = tuple(sorted(INSTITUTION_STAFF_ROLES))
FINANCE_VIEW_ROLES = {"platform_owner", "institution_admin", "admin", "principal", "accountant", "registrar"}
PAYROLL_VIEW_ROLES = {"platform_owner", "institution_admin", "admin", "principal", "hr_manager", "accountant"}


def _safe_csv_cell(value: object) -> str:
    text = "" if value is None else str(value)
    if text and text[0] in ("=", "+", "-", "@", "\t", "\r"):
        return f"'{text}"
    return text


def _stream_csv(headers: list[str], rows: list[list[object]], filename: str) -> StreamingResponse:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(headers)
    for row in rows:
        writer.writerow([_safe_csv_cell(cell) for cell in row])
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/overview")
def get_overview_metrics(
    current_user: AuthContext = Depends(require_feature_and_roles("reports", *REPORT_VIEW_ROLES)),
    db: Session = Depends(get_db),
):
    """Aggregate tenant-scoped metrics strictly filtered by enabled modules and staff RBAC."""
    tid = current_user.tenant_id
    feats = set(current_user.enabled_features)
    can_view_finance = current_user.is_platform_owner or (current_user.role in FINANCE_VIEW_ROLES)
    can_view_payroll = current_user.is_platform_owner or (current_user.role in PAYROLL_VIEW_ROLES)

    payload: Dict[str, Any] = {
        "tenant_uid": current_user.tenant_uid,
        "institution_type": current_user.institution_type,
        "plan_code": current_user.plan_code,
        "enabled_features": sorted(feats),
    }

    if "students" in feats:
        student_count = db.execute(
            select(func.count(Student.id)).where(Student.tenant_id == tid, Student.is_archived == False)
        ).scalar_one()
        avg_attendance = db.execute(
            select(func.avg(Student.attendance_pct)).where(Student.tenant_id == tid, Student.is_archived == False)
        ).scalar_one()
        payload["students_total"] = int(student_count or 0)
        payload["avg_attendance_pct"] = round(float(avg_attendance or 0.0), 2)

    if "teachers" in feats:
        staff_count = db.execute(
            select(func.count(Staff.id)).where(
                Staff.tenant_id == tid, Staff.is_archived == False, Staff.status == "active"
            )
        ).scalar_one()
        payload["staff_total"] = int(staff_count or 0)

    if ("payroll" in feats or "teachers" in feats) and can_view_payroll:
        monthly_payroll = db.execute(
            select(func.sum(Staff.monthly_salary)).where(
                Staff.tenant_id == tid, Staff.is_archived == False, Staff.status == "active"
            )
        ).scalar_one()
        payroll_dec = Decimal(monthly_payroll or 0).quantize(Decimal("0.01"))
        payload["monthly_payroll_total"] = float(payroll_dec)

    if "fees" in feats and can_view_finance:
        total_billed = db.execute(
            select(func.sum(FeeInvoice.amount)).where(
                FeeInvoice.tenant_id == tid, FeeInvoice.status != "void"
            )
        ).scalar_one()
        total_collected = db.execute(
            select(func.sum(FeeInvoice.paid_amount)).where(
                FeeInvoice.tenant_id == tid, FeeInvoice.status != "void"
            )
        ).scalar_one()
        open_invoices = db.execute(
            select(func.count(FeeInvoice.id)).where(
                FeeInvoice.tenant_id == tid, FeeInvoice.status.in_(["pending", "partial"])
            )
        ).scalar_one()
        billed_dec = Decimal(total_billed or 0).quantize(Decimal("0.01"))
        collected_dec = Decimal(total_collected or 0).quantize(Decimal("0.01"))
        pending_dec = (billed_dec - collected_dec).quantize(Decimal("0.01"))
        payload["fees_billed_total"] = float(billed_dec)
        payload["fees_collected_total"] = float(collected_dec)
        payload["fees_pending_total"] = float(pending_dec)
        payload["open_invoices"] = int(open_invoices or 0)

    if "academics" in feats:
        grade_count = db.execute(
            select(func.count(GradeRecord.id)).where(GradeRecord.tenant_id == tid)
        ).scalar_one()
        payload["grades_recorded"] = int(grade_count or 0)

    return payload


@router.get("/export/students.csv")
def export_students_csv(
    current_user: AuthContext = Depends(require_feature_and_roles("students.import_export", *REPORT_VIEW_ROLES)),
    db: Session = Depends(get_db),
):
    if "reports" not in current_user.enabled_features:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Reports module is disabled.")

    students = db.execute(
        select(Student)
        .where(Student.tenant_id == current_user.tenant_id, Student.is_archived == False)
        .order_by(Student.roll_no.asc())
    ).scalars().all()

    rows = [
        [
            s.uid,
            s.roll_no,
            s.name,
            s.program_name or s.grade,
            s.section,
            s.department or "",
            s.contact_email or "",
            s.attendance_pct,
            s.fee_status,
        ]
        for s in students
    ]
    return _stream_csv(
        ["UID", "Roll No", "Name", "Program / Grade", "Section / Batch", "Department", "Contact Email", "Attendance %", "Fee Status"],
        rows,
        f"{current_user.tenant_uid}_students.csv",
    )


@router.get("/export/attendance.csv")
def export_attendance_csv(
    current_user: AuthContext = Depends(require_feature_and_roles("attendance", *REPORT_VIEW_ROLES)),
    db: Session = Depends(get_db),
):
    if "reports" not in current_user.enabled_features:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Reports module is disabled.")

    records = db.execute(
        select(AttendanceRecord, Student)
        .join(Student, AttendanceRecord.student_id == Student.id)
        .where(AttendanceRecord.tenant_id == current_user.tenant_id)
        .order_by(AttendanceRecord.attendance_date.desc(), Student.roll_no.asc())
    ).all()
    rows = [
        [r.attendance_date, stu.roll_no, stu.name, r.subject_code or "DAILY", r.session_slot, r.status, r.remarks or ""]
        for r, stu in records
    ]
    return _stream_csv(
        ["Date", "Roll No", "Student", "Subject Code", "Session Slot", "Status", "Remarks"],
        rows,
        f"{current_user.tenant_uid}_attendance.csv",
    )


@router.get("/export/fees.csv")
def export_fees_csv(
    current_user: AuthContext = Depends(
        require_feature_and_roles("fees", "institution_admin", "admin", "principal", "accountant", "registrar")
    ),
    db: Session = Depends(get_db),
):
    if "reports" not in current_user.enabled_features:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Reports module is disabled.")

    invoices = db.execute(
        select(FeeInvoice, Student)
        .join(Student, FeeInvoice.student_id == Student.id)
        .where(FeeInvoice.tenant_id == current_user.tenant_id)
        .order_by(FeeInvoice.id.desc())
    ).all()
    rows = [
        [inv.invoice_no, stu.roll_no, stu.name, inv.title, inv.amount, inv.paid_amount, inv.due_date, inv.status]
        for inv, stu in invoices
    ]
    return _stream_csv(
        ["Invoice No", "Roll No", "Student", "Title", "Amount", "Paid", "Due Date", "Status"],
        rows,
        f"{current_user.tenant_uid}_fees.csv",
    )


@router.get("/export/grades.csv")
def export_grades_csv(
    current_user: AuthContext = Depends(require_feature_and_roles("academics", *REPORT_VIEW_ROLES)),
    db: Session = Depends(get_db),
):
    if "reports" not in current_user.enabled_features:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Reports module is disabled.")

    grades = db.execute(
        select(GradeRecord, Student)
        .join(Student, GradeRecord.student_id == Student.id)
        .where(GradeRecord.tenant_id == current_user.tenant_id)
        .order_by(GradeRecord.id.desc())
    ).all()
    rows = [
        [stu.roll_no, stu.name, g.term, g.exam_type, g.subject, g.score, g.max_score, g.credits, g.teacher_comment or ""]
        for g, stu in grades
    ]
    return _stream_csv(
        ["Roll No", "Student", "Term", "Exam Type", "Subject", "Score", "Max Score", "Credits", "Remarks"],
        rows,
        f"{current_user.tenant_uid}_grades.csv",
    )


@router.get("/export/payroll.csv")
def export_payroll_csv(
    current_user: AuthContext = Depends(
        require_feature_and_roles("payroll", "institution_admin", "admin", "principal", "hr_manager", "accountant")
    ),
    db: Session = Depends(get_db),
):
    if "reports" not in current_user.enabled_features:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Reports module is disabled.")

    items = db.execute(
        select(PayrollItem, PayrollRun, Staff)
        .join(PayrollRun, PayrollItem.payroll_run_id == PayrollRun.id)
        .join(Staff, PayrollItem.staff_id == Staff.id)
        .where(PayrollItem.tenant_id == current_user.tenant_id)
        .order_by(PayrollRun.year.desc(), PayrollRun.month.desc(), Staff.employee_code.asc())
    ).all()
    rows = [
        [
            f"{run.year}-{run.month:02d}",
            st.employee_code,
            st.name,
            st.department,
            it.base_salary,
            it.allowances,
            it.deductions,
            it.net_salary,
            it.payment_status,
        ]
        for it, run, st in items
    ]
    return _stream_csv(
        ["Period", "Employee Code", "Name", "Department", "Base", "Allowances", "Deductions", "Net Salary", "Status"],
        rows,
        f"{current_user.tenant_uid}_payroll.csv",
    )
