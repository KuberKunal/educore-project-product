"""
EduCore SaaS ERP - Audit Trail Helper
Records vendor & institution staff governance actions in PostgreSQL.
"""

from typing import Any, Dict, Optional

from fastapi import Request
from sqlalchemy.orm import Session

from app.core.dependencies import AuthContext
from app.models.governance import AuditLog


def record_audit_log(
    db: Session,
    actor: AuthContext,
    action: str,
    entity_type: str,
    entity_uid: Optional[str] = None,
    details: Optional[Dict[str, Any]] = None,
    tenant_id_override: Optional[int] = None,
    request: Optional[Request] = None,
) -> None:
    """Persist an immutable audit log entry inside the current transaction."""
    ip = None
    if request is not None and request.client is not None:
        ip = request.client.host

    log = AuditLog(
        tenant_id=tenant_id_override if tenant_id_override is not None else actor.tenant_id,
        actor_uid=actor.uid,
        actor_email=actor.email,
        actor_role=actor.role,
        action=action,
        entity_type=entity_type,
        entity_uid=entity_uid,
        details=details or {},
        ip_address=ip,
    )
    db.add(log)
