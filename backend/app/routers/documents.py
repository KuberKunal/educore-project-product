"""
EduCore SaaS ERP - Document Vault Router
Feature-gated ('storage.documents'), enforces tenant prefix isolation, size limits, and MIME allowlist.
"""

import io
import secrets
from typing import List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.dependencies import AuthContext, require_feature_and_roles
from app.core.features import INSTITUTION_STAFF_ROLES
from app.db.session import get_db
from app.models.governance import DocumentRecord
from app.services.audit import record_audit_log
from app.services.storage import (
    ALLOWED_CONTENT_TYPES,
    MAX_UPLOAD_BYTES,
    sanitize_filename,
    storage_service,
)

router = APIRouter(prefix="/documents", tags=["Document Vault"])

DOC_VIEW_ROLES = tuple(sorted(INSTITUTION_STAFF_ROLES))
DOC_UPLOAD_ROLES = ("institution_admin", "admin", "principal", "registrar", "hr_manager", "accountant")


@router.get("")
def list_documents(
    entity_type: Optional[str] = Query(default=None),
    entity_uid: Optional[str] = Query(default=None),
    current_user: AuthContext = Depends(require_feature_and_roles("storage.documents", *DOC_VIEW_ROLES)),
    db: Session = Depends(get_db),
):
    stmt = select(DocumentRecord).where(DocumentRecord.tenant_id == current_user.tenant_id)
    if entity_type:
        stmt = stmt.where(DocumentRecord.entity_type == entity_type)
    if entity_uid:
        stmt = stmt.where(DocumentRecord.entity_uid == entity_uid)
    rows = db.execute(stmt.order_by(DocumentRecord.id.desc()).limit(200)).scalars().all()
    return [
        {
            "uid": d.uid,
            "entity_type": d.entity_type,
            "entity_uid": d.entity_uid,
            "filename": d.filename,
            "content_type": d.content_type,
            "size_bytes": d.size_bytes,
            "uploaded_by_uid": d.uploaded_by_uid,
            "created_at": d.created_at.isoformat() if d.created_at else None,
        }
        for d in rows
    ]


@router.post("/upload", status_code=status.HTTP_201_CREATED)
async def upload_document(
    request: Request,
    entity_type: str = Form("institution"),
    entity_uid: str = Form("general"),
    file: UploadFile = File(...),
    current_user: AuthContext = Depends(require_feature_and_roles("storage.documents", *DOC_UPLOAD_ROLES)),
    db: Session = Depends(get_db),
):
    content_type = file.content_type or "application/octet-stream"
    if content_type not in ALLOWED_CONTENT_TYPES:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=f"Unsupported file type '{content_type}'. Allowed: PDF, PNG, JPEG, CSV, DOCX, XLSX.",
        )

    data = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="File exceeds 10 MB upload limit.",
        )

    uid = f"doc_{secrets.token_hex(8)}"
    safe_name = sanitize_filename(file.filename or "document")
    assert current_user.tenant_uid is not None
    obj_key = storage_service.build_tenant_object_key(
        tenant_uid=current_user.tenant_uid,
        entity_type=entity_type,
        uid=uid,
        filename=safe_name,
    )
    try:
        storage_service.upload_file(io.BytesIO(data), current_user.tenant_uid, obj_key, content_type=content_type)
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))

    record = DocumentRecord(
        uid=uid,
        tenant_id=current_user.tenant_id,
        entity_type=entity_type,
        entity_uid=entity_uid,
        filename=safe_name,
        content_type=content_type,
        size_bytes=len(data),
        object_key=obj_key,
        uploaded_by_uid=current_user.uid,
    )
    db.add(record)
    record_audit_log(
        db,
        current_user,
        "documents.uploaded",
        "document",
        uid,
        details={"filename": safe_name, "size_bytes": len(data)},
        request=request,
    )
    db.commit()
    return {"uid": uid, "filename": safe_name, "size_bytes": len(data), "object_key": obj_key}


@router.get("/{doc_uid}/download-url")
def get_document_download_url(
    doc_uid: str,
    current_user: AuthContext = Depends(require_feature_and_roles("storage.documents", *DOC_VIEW_ROLES)),
    db: Session = Depends(get_db),
):
    doc = db.execute(
        select(DocumentRecord).where(
            DocumentRecord.uid == doc_uid, DocumentRecord.tenant_id == current_user.tenant_id
        )
    ).scalars().first()
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")
    assert current_user.tenant_uid is not None
    try:
        url = storage_service.generate_presigned_url(current_user.tenant_uid, doc.object_key)
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))
    return {"uid": doc.uid, "filename": doc.filename, "download_url": url}
