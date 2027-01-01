"""
EduCore SaaS ERP - Fees, Bulk Invoicing, Payment Ledger & Receipts Router
Feature-gated ('fees'), strictly restricted to admin/principal/accountant/registrar staff.
"""

from datetime import date
from decimal import Decimal
import secrets
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.dependencies import AuthContext, require_feature_and_roles
from app.db.session import get_db
from app.models.fee import FeeInvoice, FeePayment
from app.models.student import Student
from app.models.tenant import Tenant
from app.schemas.fee import (
    FeeBulkInvoiceCreate,
    FeeInvoiceCreate,
    FeeInvoiceResponse,
    FeePaymentRequest,
    FeePaymentResponse,
)
from app.services.audit import record_audit_log
from app.services.pdf_service import render_document_pdf

router = APIRouter(prefix="/fees", tags=["Fees & Finance"])

FEE_VIEW_ROLES = ("institution_admin", "admin", "principal", "accountant", "registrar")
FEE_WRITE_ROLES = ("institution_admin", "admin", "principal", "accountant")


def _to_response(inv: FeeInvoice, student: Student) -> FeeInvoiceResponse:
    today = date.today()
    is_overdue = inv.status in {"pending", "partial"} and inv.due_date < today
    return FeeInvoiceResponse(
        id=inv.id,
        invoice_no=inv.invoice_no,
        student_id=inv.student_id,
        student_uid=student.uid,
        student_name=student.name,
        title=inv.title,
        amount=inv.amount,
        paid_amount=inv.paid_amount,
        due_date=inv.due_date,
        status=inv.status,
        is_overdue=is_overdue,
        notes=inv.notes,
        payments=[FeePaymentResponse.model_validate(p) for p in sorted(inv.payments, key=lambda x: x.id)],
    )


def _generate_invoice_no(db: Session, tenant_id: int) -> str:
    for _ in range(5):
        candidate = f"INV-{secrets.token_hex(6).upper()}"
        exists = db.execute(
            select(FeeInvoice.id).where(
                FeeInvoice.tenant_id == tenant_id, FeeInvoice.invoice_no == candidate
            )
        ).first()
        if not exists:
            return candidate
    raise HTTPException(status_code=500, detail="Unable to allocate unique invoice number.")


def _sync_student_fee_status(db: Session, tenant_id: int, student: Student) -> None:
    open_invoices = db.execute(
        select(FeeInvoice).where(
            FeeInvoice.tenant_id == tenant_id,
            FeeInvoice.student_id == student.id,
            FeeInvoice.status.in_(["pending", "partial"]),
        )
    ).scalars().all()
    if not open_invoices:
        student.fee_status = "paid"
    elif any(inv.due_date < date.today() for inv in open_invoices):
        student.fee_status = "overdue"
    elif any(inv.status == "partial" for inv in open_invoices):
        student.fee_status = "partial"
    else:
        student.fee_status = "pending"


@router.get("", response_model=List[FeeInvoiceResponse])
def list_invoices(
    response: Response,
    status_filter: Optional[str] = Query(default=None, alias="status"),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    current_user: AuthContext = Depends(require_feature_and_roles("fees", *FEE_VIEW_ROLES)),
    db: Session = Depends(get_db),
):
    filters = [FeeInvoice.tenant_id == current_user.tenant_id]
    if status_filter == "overdue":
        filters.append(FeeInvoice.status.in_(["pending", "partial"]))
        filters.append(FeeInvoice.due_date < date.today())
    elif status_filter:
        filters.append(FeeInvoice.status == status_filter)

    total = db.execute(select(func.count(FeeInvoice.id)).where(*filters)).scalar_one()
    response.headers["X-Total-Count"] = str(int(total or 0))

    stmt = (
        select(FeeInvoice, Student)
        .join(Student, FeeInvoice.student_id == Student.id)
        .options(selectinload(FeeInvoice.payments))
        .where(*filters)
        .order_by(FeeInvoice.id.desc())
        .limit(limit)
        .offset(offset)
    )
    return [_to_response(inv, stu) for inv, stu in db.execute(stmt).all()]


@router.post("", response_model=FeeInvoiceResponse, status_code=status.HTTP_201_CREATED)
def create_invoice(
    payload: FeeInvoiceCreate,
    request: Request,
    current_user: AuthContext = Depends(require_feature_and_roles("fees", *FEE_WRITE_ROLES)),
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

    invoice = FeeInvoice(
        invoice_no=_generate_invoice_no(db, current_user.tenant_id),
        student_id=student.id,
        title=payload.title.strip(),
        amount=payload.amount,
        paid_amount=Decimal("0.00"),
        due_date=payload.due_date,
        status="pending",
        notes=payload.notes,
        tenant_id=current_user.tenant_id,
    )
    db.add(invoice)
    db.flush()
    _sync_student_fee_status(db, current_user.tenant_id, student)
    record_audit_log(
        db,
        current_user,
        "fees.invoice_created",
        "fee_invoice",
        invoice.invoice_no,
        details={"student_uid": student.uid, "amount": str(payload.amount)},
        request=request,
    )
    db.commit()
    db.refresh(invoice)
    return _to_response(invoice, student)


@router.post("/bulk", response_model=List[FeeInvoiceResponse], status_code=status.HTTP_201_CREATED)
def bulk_create_invoices(
    payload: FeeBulkInvoiceCreate,
    request: Request,
    current_user: AuthContext = Depends(require_feature_and_roles("fees", *FEE_WRITE_ROLES)),
    db: Session = Depends(get_db),
):
    """Issue fee invoices to all active learners in a target grade/semester & optional section."""
    filters = [
        Student.tenant_id == current_user.tenant_id,
        Student.is_archived == False,
        Student.grade == payload.grade.strip(),
    ]
    if payload.section:
        filters.append(Student.section == payload.section.strip())

    students = db.execute(select(Student).where(*filters)).scalars().all()
    if not students:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No active learners matched that cohort.")

    created: List[tuple[FeeInvoice, Student]] = []
    for stu in students:
        inv = FeeInvoice(
            invoice_no=_generate_invoice_no(db, current_user.tenant_id),
            student_id=stu.id,
            title=payload.title.strip(),
            amount=payload.amount,
            paid_amount=Decimal("0.00"),
            due_date=payload.due_date,
            status="pending",
            notes=payload.notes,
            tenant_id=current_user.tenant_id,
        )
        db.add(inv)
        created.append((inv, stu))

    db.flush()
    for _, stu in created:
        _sync_student_fee_status(db, current_user.tenant_id, stu)

    record_audit_log(
        db,
        current_user,
        "fees.bulk_invoices_created",
        "fee_invoice",
        payload.grade,
        details={"count": len(created), "amount": str(payload.amount)},
        request=request,
    )
    db.commit()
    for inv, _ in created:
        db.refresh(inv)
    return [_to_response(inv, stu) for inv, stu in created]


@router.post("/{invoice_id}/pay", response_model=FeeInvoiceResponse)
def pay_invoice(
    invoice_id: int,
    payload: FeePaymentRequest,
    request: Request,
    current_user: AuthContext = Depends(require_feature_and_roles("fees", *FEE_WRITE_ROLES)),
    db: Session = Depends(get_db),
):
    stmt = (
        select(FeeInvoice)
        .options(selectinload(FeeInvoice.payments))
        .where(FeeInvoice.id == invoice_id, FeeInvoice.tenant_id == current_user.tenant_id)
    )
    if db.bind and db.bind.dialect.name == "postgresql":
        stmt = stmt.with_for_update()

    invoice = db.execute(stmt).scalars().first()
    if not invoice:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invoice not found.")
    if invoice.status == "void":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot pay a voided invoice.")

    student = db.execute(
        select(Student).where(Student.id == invoice.student_id, Student.tenant_id == current_user.tenant_id)
    ).scalars().first()
    assert student is not None

    new_paid = (Decimal(invoice.paid_amount) + Decimal(payload.amount)).quantize(Decimal("0.01"))
    total_due = Decimal(invoice.amount).quantize(Decimal("0.01"))
    if new_paid > total_due:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Payment amount exceeds remaining invoice balance.",
        )

    payment = FeePayment(
        receipt_no=f"RCP-{secrets.token_hex(6).upper()}",
        invoice_id=invoice.id,
        tenant_id=current_user.tenant_id,
        amount=Decimal(payload.amount).quantize(Decimal("0.01")),
        payment_method=payload.payment_method,
        reference_no=payload.reference_no,
        notes=payload.notes,
        received_by_uid=current_user.uid,
    )
    db.add(payment)

    invoice.paid_amount = new_paid
    invoice.status = "paid" if new_paid == total_due else "partial"
    if payload.notes:
        invoice.notes = payload.notes

    db.flush()
    _sync_student_fee_status(db, current_user.tenant_id, student)
    record_audit_log(
        db,
        current_user,
        "fees.payment_recorded",
        "fee_payment",
        payment.receipt_no,
        details={"invoice_no": invoice.invoice_no, "amount": str(payment.amount), "method": payment.payment_method},
        request=request,
    )
    db.commit()
    db.refresh(invoice)
    return _to_response(invoice, student)


@router.post("/{invoice_id}/void", response_model=FeeInvoiceResponse)
def void_invoice(
    invoice_id: int,
    request: Request,
    current_user: AuthContext = Depends(require_feature_and_roles("fees", *FEE_WRITE_ROLES)),
    db: Session = Depends(get_db),
):
    invoice = db.execute(
        select(FeeInvoice)
        .options(selectinload(FeeInvoice.payments))
        .where(FeeInvoice.id == invoice_id, FeeInvoice.tenant_id == current_user.tenant_id)
    ).scalars().first()
    if not invoice:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invoice not found.")
    if Decimal(invoice.paid_amount) > Decimal("0.00"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot void an invoice with recorded payments.")

    student = db.execute(
        select(Student).where(Student.id == invoice.student_id, Student.tenant_id == current_user.tenant_id)
    ).scalars().first()
    assert student is not None

    invoice.status = "void"
    db.flush()
    _sync_student_fee_status(db, current_user.tenant_id, student)
    record_audit_log(db, current_user, "fees.invoice_voided", "fee_invoice", invoice.invoice_no, request=request)
    db.commit()
    db.refresh(invoice)
    return _to_response(invoice, student)


@router.get("/{invoice_id}/receipt/pdf")
def download_fee_receipt_pdf(
    invoice_id: int,
    current_user: AuthContext = Depends(require_feature_and_roles("fees", *FEE_VIEW_ROLES)),
    db: Session = Depends(get_db),
):
    tenant = db.execute(select(Tenant).where(Tenant.id == current_user.tenant_id)).scalars().first()
    row = db.execute(
        select(FeeInvoice, Student)
        .join(Student, FeeInvoice.student_id == Student.id)
        .options(selectinload(FeeInvoice.payments))
        .where(FeeInvoice.id == invoice_id, FeeInvoice.tenant_id == current_user.tenant_id)
    ).first()
    if not row or not tenant:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invoice not found.")
    inv, stu = row

    balance = Decimal(inv.amount) - Decimal(inv.paid_amount)
    lines = [
        f"Institution: {tenant.name}",
        f"Invoice No: {inv.invoice_no} | Status: {inv.status.upper()}",
        f"Learner: {stu.name} ({stu.roll_no}) | {stu.grade} - {stu.section}",
        f"Fee Item: {inv.title}",
        f"Total Billed: INR {inv.amount} | Paid: INR {inv.paid_amount} | Balance: INR {balance}",
        f"Due Date: {inv.due_date}",
        "",
        "Payment Transactions:",
    ]
    if not inv.payments:
        lines.append("  No payments recorded yet.")
    else:
        for p in inv.payments:
            lines.append(f"  {p.receipt_no} | {p.paid_at.date()} | {p.payment_method.upper()} | INR {p.amount}")

    pdf_bytes = render_document_pdf(
        title=f"{tenant.name} - Fee Receipt",
        subtitle=f"Invoice {inv.invoice_no}",
        lines=lines,
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{inv.invoice_no}_receipt.pdf"'},
    )
