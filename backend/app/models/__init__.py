"""SQLAlchemy models registration."""
from app.db.base import Base
from app.models.tenant import Tenant
from app.models.user import User
from app.models.api_key import ApiKey
from app.models.student import Student
from app.models.staff import Staff
from app.models.attendance import AttendanceRecord
from app.models.fee import FeeInvoice, FeePayment
from app.models.academics import AcademicProgram, Subject, GradeRecord
from app.models.payroll import PayrollRun, PayrollItem
from app.models.governance import AuditLog, DocumentRecord

__all__ = [
    "Base",
    "Tenant",
    "User",
    "ApiKey",
    "Student",
    "Staff",
    "AttendanceRecord",
    "FeeInvoice",
    "FeePayment",
    "AcademicProgram",
    "Subject",
    "GradeRecord",
    "PayrollRun",
    "PayrollItem",
    "AuditLog",
    "DocumentRecord",
]
