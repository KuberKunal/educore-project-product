"""Routers module for FastAPI."""
from app.routers.auth import router as auth_router
from app.routers.vendor import router as vendor_router
from app.routers.tenant_admin import router as tenant_admin_router
from app.routers.api_keys import router as api_keys_router
from app.routers.health import router as health_router
from app.routers.students import router as students_router
from app.routers.teachers import router as teachers_router
from app.routers.attendance import router as attendance_router
from app.routers.academics import router as academics_router
from app.routers.fees import router as fees_router
from app.routers.payroll import router as payroll_router
from app.routers.reports import router as reports_router
from app.routers.documents import router as documents_router

__all__ = [
    "auth_router",
    "vendor_router",
    "tenant_admin_router",
    "api_keys_router",
    "health_router",
    "students_router",
    "teachers_router",
    "attendance_router",
    "academics_router",
    "fees_router",
    "payroll_router",
    "reports_router",
    "documents_router",
]
