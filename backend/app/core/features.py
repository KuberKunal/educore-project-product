"""
EduCore SaaS ERP - Feature Entitlements, Subscription Plans & Staff Role Definitions
Enforces strict B2B boundaries (vendor + school/college staff only; zero parents/students)
and pay-per-function / custom module toggling & swapping.
"""

from datetime import datetime, timezone
from typing import Any, Dict, FrozenSet, List, Optional, Set

# Strictly staff & vendor roles only (students & parents are NEVER granted accounts)
PLATFORM_OWNER_ROLE = "platform_owner"
INSTITUTION_ADMIN_ROLES: FrozenSet[str] = frozenset({"institution_admin", "admin"})
INSTITUTION_STAFF_ROLES: FrozenSet[str] = frozenset(
    {
        "institution_admin",
        "admin",
        "principal",
        "registrar",
        "accountant",
        "hr_manager",
        "hod",
        "teacher",
        "staff",
    }
)
FORBIDDEN_PORTAL_ROLES: FrozenSet[str] = frozenset({"student", "parent", "guardian"})

FEATURE_CATALOG: Dict[str, Dict[str, Any]] = {
    "students": {
        "label": "Student / Learner Directory",
        "category": "Core",
        "parent": None,
        "description": "Learner admissions, directory profiles, and cohort/program assignment.",
    },
    "students.import_export": {
        "label": "Student CSV Export & Bulk Ops",
        "category": "Core",
        "parent": "students",
        "description": "Sanitized CSV directory exports and bulk learner actions.",
    },
    "teachers": {
        "label": "Faculty & Staff Directory",
        "category": "HR",
        "parent": None,
        "description": "Faculty/staff profiles, departments, and designations.",
    },
    "attendance": {
        "label": "Attendance Tracking",
        "category": "Operations",
        "parent": None,
        "description": "Daily class attendance and college subject/lecture attendance.",
    },
    "academics": {
        "label": "Academics & Gradebook",
        "category": "Academics",
        "parent": None,
        "description": "Programs, subjects/courses, exam scores, and gradebooks.",
    },
    "academics.ai_comments": {
        "label": "AI Report Commentary",
        "category": "Academics",
        "parent": "academics",
        "description": "Automated assessment remarks generated via LLM.",
    },
    "academics.report_cards_pdf": {
        "label": "PDF Report Cards & Transcripts",
        "category": "Academics",
        "parent": "academics",
        "description": "Downloadable PDF report cards and academic transcripts.",
    },
    "fees": {
        "label": "Fees & Billing Ledger",
        "category": "Finance",
        "parent": None,
        "description": "Student fee invoices, partial/full payments, receipts, and overdue tracking.",
    },
    "payroll": {
        "label": "Staff Payroll & Payslips",
        "category": "Finance",
        "parent": None,
        "description": "Monthly payroll runs, allowances/deductions, and staff salary payouts.",
    },
    "reports": {
        "label": "Governance & Analytics Reports",
        "category": "Analytics",
        "parent": None,
        "description": "Executive dashboard metrics and module CSV/report exports.",
    },
    "storage.documents": {
        "label": "Document Vault (S3)",
        "category": "Infrastructure",
        "parent": None,
        "description": "Tenant-isolated institutional document storage and presigned downloads.",
    },
    "integrations.api_keys": {
        "label": "Integration API Keys",
        "category": "Integrations",
        "parent": None,
        "description": "Programmatic X-API-Key access for external ERP/biometric systems.",
    },
}

ALL_FEATURE_KEYS: FrozenSet[str] = frozenset(FEATURE_CATALOG.keys())

PLAN_TEMPLATES: Dict[str, Dict[str, Any]] = {
    "basic": {
        "name": "Basic Plan",
        "price_monthly": 2999,
        "description": "Essential learner roster, attendance, and overview reports.",
        "features": ["students", "attendance", "reports"],
        "max_students": 300,
        "max_staff": 30,
        "max_users": 15,
        "max_api_keys": 0,
    },
    "standard": {
        "name": "Standard School & College Plan",
        "price_monthly": 7999,
        "description": "Full academic management, faculty roster, fees ledger, and PDF report cards.",
        "features": [
            "students",
            "students.import_export",
            "teachers",
            "attendance",
            "academics",
            "academics.report_cards_pdf",
            "fees",
            "reports",
        ],
        "max_students": 1500,
        "max_staff": 150,
        "max_users": 75,
        "max_api_keys": 2,
    },
    "premium": {
        "name": "Enterprise Campus Suite",
        "price_monthly": 14999,
        "description": "All modules including payroll, AI commentary, S3 document vault, and API keys.",
        "features": sorted(ALL_FEATURE_KEYS),
        "max_students": 10000,
        "max_staff": 1000,
        "max_users": 300,
        "max_api_keys": 10,
    },
    "custom": {
        "name": "Custom A-La-Carte Plan",
        "price_monthly": 0,
        "description": "Tailored feature selection configured per institution by the platform vendor.",
        "features": [],
        "max_students": 500,
        "max_staff": 50,
        "max_users": 25,
        "max_api_keys": 2,
    },
}


def compute_effective_features(
    plan_code: str,
    enabled_overrides: Optional[List[str]] = None,
    disabled_overrides: Optional[List[str]] = None,
) -> List[str]:
    """
    Compute effective enabled features from:
    (plan base features UNION enabled_overrides) MINUS disabled_overrides,
    automatically pruning any child sub-feature whose parent module is disabled.
    """
    plan = PLAN_TEMPLATES.get((plan_code or "basic").lower(), PLAN_TEMPLATES["basic"])
    base: Set[str] = set(plan["features"])
    added: Set[str] = {f for f in (enabled_overrides or []) if f in ALL_FEATURE_KEYS}
    removed: Set[str] = {f for f in (disabled_overrides or []) if f in ALL_FEATURE_KEYS}

    effective = (base | added) - removed

    # Enforce parent-child dependency: if parent module is disabled, disable its sub-features
    pruned: Set[str] = set()
    for feat in effective:
        parent = FEATURE_CATALOG[feat]["parent"]
        if parent is None or parent in effective:
            pruned.add(feat)
    return sorted(pruned)


def is_subscription_active(tenant: Any) -> tuple[bool, Optional[str]]:
    """Verify tenant active status, subscription status, and expiration timestamp."""
    if not getattr(tenant, "is_active", False):
        return False, "Institution workspace is deactivated."

    sub_status = (getattr(tenant, "subscription_status", "active") or "active").lower()
    if sub_status in {"suspended", "cancelled", "expired"}:
        return False, f"Institution subscription is {sub_status}. Please contact your vendor."

    expires_at: Optional[datetime] = getattr(tenant, "subscription_expires_at", None)
    if expires_at is not None:
        exp_utc = expires_at if expires_at.tzinfo else expires_at.replace(tzinfo=timezone.utc)
        if exp_utc < datetime.now(timezone.utc):
            return False, "Institution subscription has expired. Please renew with your vendor."

    return True, None


def build_entitlements_payload(tenant: Any) -> Dict[str, Any]:
    """Serialize tenant plan, quotas, status, and effective feature flags."""
    sub_active, reason = is_subscription_active(tenant)
    features = (
        compute_effective_features(
            tenant.plan_code,
            getattr(tenant, "enabled_features", None),
            getattr(tenant, "disabled_features", None),
        )
        if sub_active
        else []
    )
    return {
        "institution_type": getattr(tenant, "institution_type", "school"),
        "plan_code": getattr(tenant, "plan_code", "basic"),
        "subscription_status": getattr(tenant, "subscription_status", "active"),
        "subscription_active": sub_active,
        "subscription_message": reason,
        "subscription_expires_at": (
            tenant.subscription_expires_at.isoformat()
            if getattr(tenant, "subscription_expires_at", None)
            else None
        ),
        "enabled_features": features,
        "disabled_features": sorted(set(getattr(tenant, "disabled_features", None) or [])),
        "quotas": {
            "max_students": int(getattr(tenant, "max_students", 300)),
            "max_staff": int(getattr(tenant, "max_staff", 30)),
            "max_users": int(getattr(tenant, "max_users", 15)),
            "max_api_keys": int(getattr(tenant, "max_api_keys", 0)),
        },
    }
