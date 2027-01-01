"""
EduCore SaaS ERP - Faculty & Staff Directory Router
Feature-gated ('teachers'), quota-checked, salary-masked for non-HR/non-admin roles, and soft-archived.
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
from app.models.staff import Staff
from app.schemas.staff import StaffCreate, StaffResponse, StaffUpdate
from app.services.audit import record_audit_log

router = APIRouter(prefix="/teachers", tags=["Faculty & Staff"])

STAFF_VIEW_ROLES = tuple(sorted(INSTITUTION_STAFF_ROLES))
STAFF_MANAGE_ROLES = ("institution_admin", "admin", "principal", "hr_manager")
SALARY_VISIBLE_ROLES = {"platform_owner", "institution_admin", "admin", "principal", "hr_manager", "accountant"}


def _serialize_staff(member: Staff, include_salary: bool) -> StaffResponse:
    return StaffResponse(
        id=member.id,
        uid=member.uid,
        employee_code=member.employee_code,
        name=member.name,
        email=member.email,
        department=member.department,
        designation=member.designation,
        monthly_salary=member.monthly_salary if include_salary else None,
        joined_on=member.joined_on,
        status=member.status,
        is_archived=member.is_archived,
    )


@router.get("", response_model=List[StaffResponse])
def list_staff(
    response: Response,
    search: Optional[str] = Query(default=None),
    include_archived: bool = Query(default=False),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    current_user: AuthContext = Depends(require_feature_and_roles("teachers", *STAFF_VIEW_ROLES)),
    db: Session = Depends(get_db),
):
    filters = [Staff.tenant_id == current_user.tenant_id]
    if not include_archived:
        filters.append(Staff.is_archived == False)
    if search:
        pattern = f"%{search.strip()}%"
        filters.append(Staff.name.ilike(pattern) | Staff.employee_code.ilike(pattern))

    total = db.execute(select(func.count(Staff.id)).where(*filters)).scalar_one()
    response.headers["X-Total-Count"] = str(int(total or 0))

    rows = db.execute(
        select(Staff).where(*filters).order_by(Staff.employee_code.asc()).limit(limit).offset(offset)
    ).scalars().all()

    show_salary = current_user.is_platform_owner or (current_user.role in SALARY_VISIBLE_ROLES)
    return [_serialize_staff(m, show_salary) for m in rows]


@router.post("", response_model=StaffResponse, status_code=status.HTTP_201_CREATED)
def create_staff(
    payload: StaffCreate,
    request: Request,
    current_user: AuthContext = Depends(require_feature_and_roles("teachers", *STAFF_MANAGE_ROLES)),
    db: Session = Depends(get_db),
):
    check_quota(db, current_user, "staff")
    code = payload.employee_code.strip()
    email_clean = payload.email.lower().strip()

    existing_code = db.execute(
        select(Staff).where(Staff.tenant_id == current_user.tenant_id, Staff.employee_code == code)
    ).scalars().first()
    if existing_code:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Staff member with employee code '{code}' already exists.",
        )

    existing_email = db.execute(
        select(Staff).where(Staff.tenant_id == current_user.tenant_id, Staff.email == email_clean)
    ).scalars().first()
    if existing_email:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Staff member with email '{email_clean}' already exists.",
        )

    member = Staff(
        uid=f"stf_{secrets.token_hex(8)}",
        employee_code=code,
        name=payload.name.strip(),
        email=email_clean,
        department=payload.department.strip(),
        designation=payload.designation.strip(),
        monthly_salary=payload.monthly_salary,
        joined_on=payload.joined_on,
        status=payload.status,
        tenant_id=current_user.tenant_id,
    )
    db.add(member)
    record_audit_log(
        db,
        current_user,
        "staff.created",
        "staff",
        member.uid,
        details={"employee_code": code, "designation": member.designation},
        request=request,
    )
    db.commit()
    db.refresh(member)
    return _serialize_staff(member, True)


@router.put("/{uid}", response_model=StaffResponse)
def update_staff(
    uid: str,
    payload: StaffUpdate,
    request: Request,
    current_user: AuthContext = Depends(require_feature_and_roles("teachers", *STAFF_MANAGE_ROLES)),
    db: Session = Depends(get_db),
):
    member = db.execute(
        select(Staff).where(Staff.uid == uid, Staff.tenant_id == current_user.tenant_id)
    ).scalars().first()
    if not member:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Staff member not found.")

    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        if isinstance(value, str):
            value = value.strip()
        setattr(member, field, value)

    record_audit_log(
        db,
        current_user,
        "staff.updated",
        "staff",
        member.uid,
        details={"fields": list(updates.keys())},
        request=request,
    )
    db.commit()
    db.refresh(member)
    return _serialize_staff(member, True)


@router.delete("/{uid}")
def archive_staff(
    uid: str,
    request: Request,
    current_user: AuthContext = Depends(require_feature_and_roles("teachers", *STAFF_MANAGE_ROLES)),
    db: Session = Depends(get_db),
):
    """Soft-archive staff member and mark inactive so historical payroll records remain intact."""
    member = db.execute(
        select(Staff).where(Staff.uid == uid, Staff.tenant_id == current_user.tenant_id)
    ).scalars().first()
    if not member:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Staff member not found.")

    member.is_archived = True
    member.status = "inactive"
    record_audit_log(
        db,
        current_user,
        "staff.archived",
        "staff",
        member.uid,
        details={"employee_code": member.employee_code},
        request=request,
    )
    db.commit()
    return {"success": True, "detail": f"Staff member {uid} archived."}
