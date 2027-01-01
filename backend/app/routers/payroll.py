"""
EduCore SaaS ERP - Monthly Staff Payroll & Payslips Router
Feature-gated ('payroll') and strictly restricted to Admin, Principal, HR Manager, and Accountant.
"""

from datetime import datetime, timezone
from decimal import Decimal
import secrets
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.dependencies import AuthContext, require_feature_and_roles
from app.db.session import get_db
from app.models.payroll import PayrollItem, PayrollRun
from app.models.staff import Staff
from app.schemas.payroll import (
    PayrollItemResponse,
    PayrollItemUpdate,
    PayrollRunCreate,
    PayrollRunResponse,
)
from app.services.audit import record_audit_log

router = APIRouter(prefix="/payroll", tags=["HR & Payroll"])

PAYROLL_ROLES = ("institution_admin", "admin", "principal", "hr_manager", "accountant")


def _to_run_response(run: PayrollRun, staff_map: dict[int, Staff]) -> PayrollRunResponse:
    items = []
    for it in sorted(run.items, key=lambda x: x.id):
        st = staff_map.get(it.staff_id) or it.staff
        items.append(
            PayrollItemResponse(
                id=it.id,
                staff_id=it.staff_id,
                staff_uid=st.uid if st else None,
                employee_code=st.employee_code if st else None,
                staff_name=st.name if st else None,
                department=st.department if st else None,
                base_salary=it.base_salary,
                allowances=it.allowances,
                deductions=it.deductions,
                net_salary=it.net_salary,
                payment_status=it.payment_status,
                paid_at=it.paid_at,
                notes=it.notes,
            )
        )
    return PayrollRunResponse(
        id=run.id,
        uid=run.uid,
        month=run.month,
        year=run.year,
        status=run.status,
        total_gross=run.total_gross,
        total_deductions=run.total_deductions,
        total_net=run.total_net,
        processed_at=run.processed_at,
        items=items,
    )


def _recompute_run_totals(run: PayrollRun) -> None:
    gross = Decimal("0.00")
    ded = Decimal("0.00")
    net = Decimal("0.00")
    for it in run.items:
        gross += Decimal(it.base_salary) + Decimal(it.allowances)
        ded += Decimal(it.deductions)
        net += Decimal(it.net_salary)
    run.total_gross = gross.quantize(Decimal("0.01"))
    run.total_deductions = ded.quantize(Decimal("0.01"))
    run.total_net = net.quantize(Decimal("0.01"))


@router.get("/runs", response_model=List[PayrollRunResponse])
def list_payroll_runs(
    current_user: AuthContext = Depends(require_feature_and_roles("payroll", *PAYROLL_ROLES)),
    db: Session = Depends(get_db),
):
    runs = db.execute(
        select(PayrollRun)
        .options(selectinload(PayrollRun.items).selectinload(PayrollItem.staff))
        .where(PayrollRun.tenant_id == current_user.tenant_id)
        .order_by(PayrollRun.year.desc(), PayrollRun.month.desc())
    ).scalars().all()
    return [_to_run_response(r, {}) for r in runs]


@router.post("/runs", response_model=PayrollRunResponse, status_code=status.HTTP_201_CREATED)
def generate_payroll_run(
    payload: PayrollRunCreate,
    request: Request,
    current_user: AuthContext = Depends(require_feature_and_roles("payroll", *PAYROLL_ROLES)),
    db: Session = Depends(get_db),
):
    """Generate a monthly payroll run for all active, non-archived staff."""
    existing = db.execute(
        select(PayrollRun).where(
            PayrollRun.tenant_id == current_user.tenant_id,
            PayrollRun.month == payload.month,
            PayrollRun.year == payload.year,
        )
    ).scalars().first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Payroll run for {payload.month:02d}/{payload.year} already exists.",
        )

    active_staff = db.execute(
        select(Staff).where(
            Staff.tenant_id == current_user.tenant_id,
            Staff.is_archived == False,
            Staff.status == "active",
        )
    ).scalars().all()
    if not active_staff:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No active staff found to generate payroll.",
        )

    run = PayrollRun(
        uid=f"pay_{secrets.token_hex(8)}",
        tenant_id=current_user.tenant_id,
        month=payload.month,
        year=payload.year,
        status="draft",
    )
    db.add(run)
    db.flush()

    staff_map: dict[int, Staff] = {}
    for st in active_staff:
        staff_map[st.id] = st
        base = Decimal(st.monthly_salary).quantize(Decimal("0.01"))
        item = PayrollItem(
            payroll_run_id=run.id,
            tenant_id=current_user.tenant_id,
            staff_id=st.id,
            base_salary=base,
            allowances=Decimal("0.00"),
            deductions=Decimal("0.00"),
            net_salary=base,
            payment_status="pending",
        )
        db.add(item)
        run.items.append(item)

    _recompute_run_totals(run)
    record_audit_log(
        db,
        current_user,
        "payroll.run_generated",
        "payroll_run",
        run.uid,
        details={"month": payload.month, "year": payload.year, "headcount": len(active_staff)},
        request=request,
    )
    db.commit()
    db.refresh(run)
    return _to_run_response(run, staff_map)


@router.patch("/items/{item_id}", response_model=PayrollItemResponse)
def update_payroll_item(
    item_id: int,
    payload: PayrollItemUpdate,
    request: Request,
    current_user: AuthContext = Depends(require_feature_and_roles("payroll", *PAYROLL_ROLES)),
    db: Session = Depends(get_db),
):
    item = db.execute(
        select(PayrollItem)
        .options(selectinload(PayrollItem.staff), selectinload(PayrollItem.payroll_run).selectinload(PayrollRun.items))
        .where(PayrollItem.id == item_id, PayrollItem.tenant_id == current_user.tenant_id)
    ).scalars().first()
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Payroll item not found.")

    if item.payroll_run.status == "paid":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot edit a finalized/paid payroll run.")

    if payload.allowances is not None:
        item.allowances = payload.allowances
    if payload.deductions is not None:
        item.deductions = payload.deductions
    if payload.notes is not None:
        item.notes = payload.notes

    net = (Decimal(item.base_salary) + Decimal(item.allowances) - Decimal(item.deductions)).quantize(Decimal("0.01"))
    if net < Decimal("0.00"):
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Net salary cannot be negative.")
    item.net_salary = net

    if payload.payment_status is not None:
        item.payment_status = payload.payment_status
        item.paid_at = datetime.now(timezone.utc) if payload.payment_status == "paid" else None

    _recompute_run_totals(item.payroll_run)
    record_audit_log(
        db,
        current_user,
        "payroll.item_updated",
        "payroll_item",
        str(item.id),
        details={"net_salary": str(item.net_salary), "payment_status": item.payment_status},
        request=request,
    )
    db.commit()
    db.refresh(item)
    st = item.staff
    return PayrollItemResponse(
        id=item.id,
        staff_id=item.staff_id,
        staff_uid=st.uid if st else None,
        employee_code=st.employee_code if st else None,
        staff_name=st.name if st else None,
        department=st.department if st else None,
        base_salary=item.base_salary,
        allowances=item.allowances,
        deductions=item.deductions,
        net_salary=item.net_salary,
        payment_status=item.payment_status,
        paid_at=item.paid_at,
        notes=item.notes,
    )


@router.post("/runs/{run_id}/finalize", response_model=PayrollRunResponse)
def finalize_payroll_run(
    run_id: int,
    request: Request,
    current_user: AuthContext = Depends(require_feature_and_roles("payroll", *PAYROLL_ROLES)),
    db: Session = Depends(get_db),
):
    run = db.execute(
        select(PayrollRun)
        .options(selectinload(PayrollRun.items).selectinload(PayrollItem.staff))
        .where(PayrollRun.id == run_id, PayrollRun.tenant_id == current_user.tenant_id)
    ).scalars().first()
    if not run:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Payroll run not found.")

    now = datetime.now(timezone.utc)
    run.status = "paid"
    run.processed_by_uid = current_user.uid
    run.processed_at = now
    for it in run.items:
        it.payment_status = "paid"
        if it.paid_at is None:
            it.paid_at = now

    _recompute_run_totals(run)
    record_audit_log(
        db,
        current_user,
        "payroll.run_finalized",
        "payroll_run",
        run.uid,
        details={"total_net": str(run.total_net)},
        request=request,
    )
    db.commit()
    db.refresh(run)
    return _to_run_response(run, {})
