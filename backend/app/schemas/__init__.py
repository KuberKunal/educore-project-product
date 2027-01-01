"""Pydantic v2 schemas registration."""
from app.schemas.auth import (
    BootstrapOwnerRequest,
    ChangePasswordRequest,
    LoginRequest,
    RegisterRequest,
    TokenResponse,
)
from app.schemas.api_key import (
    ApiKeyCreate,
    ApiKeyResponse,
    ApiKeyCreatedResponse,
    ExternalServiceStatus,
    ServicesStatusResponse,
)
from app.schemas.student import StudentCreate, StudentUpdate, StudentResponse
from app.schemas.staff import StaffCreate, StaffUpdate, StaffResponse
from app.schemas.attendance import (
    AttendanceBulkMarkRequest,
    AttendanceMarkRequest,
    AttendanceResponse,
)
from app.schemas.fee import (
    FeeBulkInvoiceCreate,
    FeeInvoiceCreate,
    FeeInvoiceResponse,
    FeePaymentRequest,
    FeePaymentResponse,
)
from app.schemas.academics import (
    GradeCreate,
    GradeResponse,
    GradeUpdate,
    ProgramCreate,
    ProgramResponse,
    SubjectCreate,
    SubjectResponse,
)
from app.schemas.payroll import (
    PayrollItemResponse,
    PayrollItemUpdate,
    PayrollRunCreate,
    PayrollRunResponse,
)
from app.schemas.vendor import (
    StaffUserCreate,
    StaffUserResponse,
    StaffUserUpdate,
    TenantCreate,
    TenantEntitlementsUpdate,
    TenantSummaryResponse,
)

__all__ = [
    "BootstrapOwnerRequest",
    "ChangePasswordRequest",
    "LoginRequest",
    "RegisterRequest",
    "TokenResponse",
    "ApiKeyCreate",
    "ApiKeyResponse",
    "ApiKeyCreatedResponse",
    "ExternalServiceStatus",
    "ServicesStatusResponse",
    "StudentCreate",
    "StudentUpdate",
    "StudentResponse",
    "StaffCreate",
    "StaffUpdate",
    "StaffResponse",
    "AttendanceMarkRequest",
    "AttendanceBulkMarkRequest",
    "AttendanceResponse",
    "FeeInvoiceCreate",
    "FeeBulkInvoiceCreate",
    "FeePaymentRequest",
    "FeePaymentResponse",
    "FeeInvoiceResponse",
    "ProgramCreate",
    "ProgramResponse",
    "SubjectCreate",
    "SubjectResponse",
    "GradeCreate",
    "GradeUpdate",
    "GradeResponse",
    "PayrollRunCreate",
    "PayrollItemUpdate",
    "PayrollItemResponse",
    "PayrollRunResponse",
    "TenantCreate",
    "TenantEntitlementsUpdate",
    "TenantSummaryResponse",
    "StaffUserCreate",
    "StaffUserUpdate",
    "StaffUserResponse",
]
