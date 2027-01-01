"""
EduCore SaaS ERP - Celery Asynchronous Task Worker
Handles background report archival, subscription expiry checks, and staff notifications.
"""

from datetime import datetime, timezone
import io

from celery import Celery
import httpx
from sqlalchemy import select

from app.core.api_keys import get_api_key
from app.core.config import settings
from app.core.logging import logger
from app.db.session import SessionLocal
from app.models.academics import GradeRecord
from app.models.student import Student
from app.models.tenant import Tenant
from app.services.pdf_service import render_document_pdf
from app.services.storage import storage_service

celery_app = Celery(
    "educore_worker",
    broker=settings.celery_broker,
    backend=settings.celery_backend,
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_time_limit=1800,
    worker_prefetch_multiplier=1,
)


@celery_app.task(name="tasks.generate_student_report_card_pdf")
def generate_student_report_card_pdf(tenant_uid: str, student_uid: str, term: str) -> dict:
    """Render PDF report card from database grades and archive it in S3 if configured."""
    db = SessionLocal()
    try:
        tenant = db.execute(select(Tenant).where(Tenant.tenant_uid == tenant_uid)).scalars().first()
        if not tenant:
            return {"status": "failed", "error": "Tenant not found"}

        student = db.execute(
            select(Student).where(Student.tenant_id == tenant.id, Student.uid == student_uid)
        ).scalars().first()
        if not student:
            return {"status": "failed", "error": "Student not found"}

        grades = db.execute(
            select(GradeRecord).where(
                GradeRecord.tenant_id == tenant.id,
                GradeRecord.student_id == student.id,
                GradeRecord.term == term,
            )
        ).scalars().all()

        lines = [
            f"Institution: {tenant.name} ({tenant.institution_type.title()})",
            f"Learner: {student.name} | Roll No: {student.roll_no}",
            f"Cohort: {student.grade} - {student.section} | Attendance: {student.attendance_pct:.1f}%",
            f"Term: {term}",
            "",
        ]
        for g in grades:
            lines.append(f"- {g.subject} ({g.exam_type}): {g.score} / {g.max_score} | {g.teacher_comment or ''}")

        pdf_bytes = render_document_pdf(
            title=f"{tenant.name} - Academic Transcript",
            subtitle=f"{student.name} ({student.roll_no}) - {term}",
            lines=lines,
        )

        if get_api_key("s3_access_key") and get_api_key("s3_secret_key"):
            key = storage_service.build_tenant_object_key(
                tenant_uid=tenant.tenant_uid,
                entity_type="report_card",
                uid=student.uid,
                filename=f"{term}.pdf",
            )
            storage_service.upload_file(io.BytesIO(pdf_bytes), tenant.tenant_uid, key, content_type="application/pdf")
            return {"status": "completed", "object_key": key, "bytes": len(pdf_bytes)}

        return {"status": "generated", "bytes": len(pdf_bytes), "archived": False}
    finally:
        db.close()


@celery_app.task(name="tasks.send_staff_notification")
def send_staff_notification(channel: str, recipient: str, subject: str, message: str) -> dict:
    """Dispatch internal staff operational notifications via configured provider (Resend email)."""
    if channel == "email":
        resend_key = get_api_key("resend")
        if not resend_key:
            return {"status": "skipped", "reason": "RESEND_API_KEY not configured"}
        try:
            resp = httpx.post(
                "https://api.resend.com/emails",
                headers={"Authorization": f"Bearer {resend_key}"},
                json={
                    "from": settings.RESEND_FROM_EMAIL,
                    "to": [recipient],
                    "subject": subject,
                    "text": message,
                },
                timeout=10.0,
            )
            resp.raise_for_status()
            return {"status": "sent", "channel": "email", "recipient": recipient}
        except Exception as exc:
            logger.error(f"Staff notification failed: {exc}")
            return {"status": "failed", "error": str(exc)}

    return {"status": "unsupported", "channel": channel}


@celery_app.task(name="tasks.expire_subscriptions")
def expire_subscriptions() -> dict:
    """Mark elapsed tenant subscriptions as expired."""
    db = SessionLocal()
    updated = 0
    try:
        now = datetime.now(timezone.utc)
        tenants = db.execute(
            select(Tenant).where(
                Tenant.subscription_expires_at != None,
                Tenant.subscription_status.in_(["active", "trial"]),
            )
        ).scalars().all()
        for t in tenants:
            exp = t.subscription_expires_at
            if exp is not None:
                exp_utc = exp if exp.tzinfo else exp.replace(tzinfo=timezone.utc)
                if exp_utc < now:
                    t.subscription_status = "expired"
                    updated += 1
        db.commit()
        return {"status": "ok", "expired_count": updated}
    finally:
        db.close()
