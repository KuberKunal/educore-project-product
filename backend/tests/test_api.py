"""
EduCore SaaS ERP - Comprehensive Production Readiness Integration Test Suite
Tests:
- Security headers, health probe safety, and production config validation
- Strict B2B Vendor ("me") vs. Staff-only roles (zero parent/student accounts, no public signup)
- Pay-per-function plans, custom feature toggles/swaps, quotas, and subscription expiry
- School & College workflows (programs, subjects, lecture attendance, slash roll numbers, PDFs)
- Fee ledger Decimal accuracy, Payroll runs, API key auth, JWT revocation, and Alembic schema sync
"""

from datetime import datetime, timedelta, timezone
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import Settings
from app.db.base import Base
from app.db.session import get_db
from app.main import _rate_buckets, app as fastapi_app
import app.models  # noqa: F401


@pytest.fixture()
def client():
    _rate_buckets.clear()
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    fastapi_app.dependency_overrides[get_db] = override_get_db
    with TestClient(fastapi_app) as c:
        yield c
    fastapi_app.dependency_overrides.clear()
    _rate_buckets.clear()


def _bootstrap_vendor(client: TestClient, email: str = "owner@vendor.io", password: str = "VendorPass123!"):
    res = client.post(
        "/api/v1/auth/bootstrap-owner",
        json={"name": "Platform Owner", "email": email, "password": password},
    )
    assert res.status_code == 201, res.text
    return res.json()


def _create_tenant(
    client: TestClient,
    vendor_token: str,
    tenant_uid: str,
    institution_type: str = "school",
    plan_code: str = "premium",
    admin_email: str = "admin@inst.edu",
    admin_password: str = "AdminPass123!",
    **extra,
):
    payload = {
        "tenant_uid": tenant_uid,
        "name": f"{tenant_uid.title()} Institution",
        "institution_type": institution_type,
        "board_type": "UGC" if institution_type == "college" else "CBSE",
        "plan_code": plan_code,
        "admin_name": "Institution Admin",
        "admin_email": admin_email,
        "admin_password": admin_password,
        **extra,
    }
    res = client.post(
        "/api/v1/vendor/tenants",
        json=payload,
        headers={"Authorization": f"Bearer {vendor_token}"},
    )
    assert res.status_code == 201, res.text
    return res.json()


def _login(client: TestClient, email: str, password: str, tenant_uid: str | None = None):
    res = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password, "tenant_uid": tenant_uid},
    )
    assert res.status_code == 200, res.text
    return res.json()


def test_health_no_secrets_and_security_headers(client: TestClient):
    r1 = client.get("/api/v1/health")
    assert r1.status_code == 200
    body = r1.json()
    assert body == {"status": "online", "database": "healthy"}
    assert "services" not in body
    assert r1.headers.get("X-Content-Type-Options") == "nosniff"
    assert r1.headers.get("X-Frame-Options") == "DENY"

    r2 = client.get("/api/v1/health/ready")
    assert r2.status_code == 200
    assert r2.json()["status"] == "ready"


def test_production_config_validation():
    with pytest.raises(RuntimeError):
        Settings(ENVIRONMENT="production", COOKIE_SECURE=False).validate_runtime()
    with pytest.raises(RuntimeError):
        Settings(
            ENVIRONMENT="production",
            JWT_SECRET_KEY="short",
            COOKIE_SECURE=True,
        ).validate_runtime()
    with pytest.raises(RuntimeError):
        Settings(
            ENVIRONMENT="production",
            JWT_SECRET_KEY="a" * 40,
            COOKIE_SECURE=True,
            POSTGRES_PASSWORD="password",
        ).validate_runtime()
    with pytest.raises(RuntimeError):
        Settings(
            ENVIRONMENT="production",
            JWT_SECRET_KEY="a" * 40,
            COOKIE_SECURE=True,
            DATABASE_URL="postgresql+psycopg://appuser:StrongDbPassword!99@db:5432/prod",
            BACKEND_CORS_ORIGINS=["*"],
        ).validate_runtime()


def test_strict_b2b_auth_no_public_register_no_students_and_token_revocation(client: TestClient):
    # Public self-registration is permanently disabled
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "name": "Stranger",
            "email": "stranger@evil.com",
            "password": "StrongPassword123!",
            "tenant_uid": "free-school",
            "role": "admin",
        },
    )
    assert reg.status_code == 403

    # Long >72-byte password hashes & authenticates cleanly (no bcrypt ValueError 500)
    long_pw = "SuperSecurePassphrase_1234567890_" * 3
    vendor = _bootstrap_vendor(client, "owner@educore.io", long_pw)
    v_token = vendor["access_token"]
    assert vendor["user"]["is_platform_owner"] is True

    # Bootstrap cannot be called a second time
    second_boot = client.post(
        "/api/v1/auth/bootstrap-owner",
        json={"name": "Attacker", "email": "atk@evil.com", "password": "Password123!"},
    )
    assert second_boot.status_code == 403

    # Onboard school
    _create_tenant(client, v_token, "greenwood-high", admin_email="principal@greenwood.edu", admin_password="StrongPassword1!")

    # Provisioning student or parent account is rejected
    bad_role = client.post(
        "/api/v1/vendor/tenants/greenwood-high/users",
        json={"name": "Student X", "email": "stu@greenwood.edu", "password": "StrongPassword1!", "role": "student"},
        headers={"Authorization": f"Bearer {v_token}"},
    )
    assert bad_role.status_code == 422
    bad_role2 = client.post(
        "/api/v1/vendor/tenants/greenwood-high/users",
        json={"name": "Parent Y", "email": "par@greenwood.edu", "password": "StrongPassword1!", "role": "parent"},
        headers={"Authorization": f"Bearer {v_token}"},
    )
    assert bad_role2.status_code == 422

    # School admin cannot access vendor endpoints
    adm_login = _login(client, "principal@greenwood.edu", "StrongPassword1!", "greenwood-high")
    adm_tok = adm_login["access_token"]
    assert client.get("/api/v1/vendor/tenants", headers={"Authorization": f"Bearer {adm_tok}"}).status_code == 403
    assert client.get("/api/v1/vendor/services", headers={"Authorization": f"Bearer {adm_tok}"}).status_code == 403

    # Logout immediately revokes Bearer token
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {adm_tok}"}).status_code == 200
    assert client.post("/api/v1/auth/logout", headers={"Authorization": f"Bearer {adm_tok}"}).status_code == 200
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {adm_tok}"}).status_code == 401

    # Re-login and change password invalidates old token via token_version
    adm_tok2 = _login(client, "principal@greenwood.edu", "StrongPassword1!", "greenwood-high")["access_token"]
    cp = client.post(
        "/api/v1/auth/change-password",
        json={"current_password": "StrongPassword1!", "new_password": "NewStrongPassword2!"},
        headers={"Authorization": f"Bearer {adm_tok2}"},
    )
    assert cp.status_code == 200
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {adm_tok2}"}).status_code == 401
    new_tok = cp.json()["access_token"]
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {new_tok}"}).status_code == 200


def test_pay_per_function_swaps_quotas_and_expiry(client: TestClient):
    v_tok = _bootstrap_vendor(client)["access_token"]
    v_hdr = {"Authorization": f"Bearer {v_tok}"}

    # Onboard Basic plan tenant with max_students=1
    _create_tenant(
        client,
        v_tok,
        "basic-school",
        plan_code="basic",
        max_students=1,
        admin_email="admin@basic.edu",
        admin_password="BasicPass123!",
    )
    adm = _login(client, "admin@basic.edu", "BasicPass123!", "basic-school")
    hdr = {"Authorization": f"Bearer {adm['access_token']}"}

    # Basic plan enables ONLY students, attendance, reports
    assert set(adm["user"]["entitlements"]["enabled_features"]) == {"attendance", "reports", "students"}

    # Paid/disabled modules return 403
    assert client.get("/api/v1/fees", headers=hdr).status_code == 403
    assert client.get("/api/v1/payroll/runs", headers=hdr).status_code == 403
    assert client.get("/api/v1/academics", headers=hdr).status_code == 403
    assert client.get("/api/v1/teachers", headers=hdr).status_code == 403
    assert client.get("/api/v1/api-keys", headers=hdr).status_code == 403
    assert client.get("/api/v1/reports/export/students.csv", headers=hdr).status_code == 403

    # Reports overview omits disabled module keys
    ov = client.get("/api/v1/reports/overview", headers=hdr).json()
    assert "students_total" in ov
    assert "fees_billed_total" not in ov
    assert "monthly_payroll_total" not in ov

    # Quota limit: 1 student allowed, 2nd blocked
    assert (
        client.post(
            "/api/v1/students",
            json={"name": "Stu One", "roll_no": "01", "grade": "10"},
            headers=hdr,
        ).status_code
        == 201
    )
    assert (
        client.post(
            "/api/v1/students",
            json={"name": "Stu Two", "roll_no": "02", "grade": "10"},
            headers=hdr,
        ).status_code
        == 403
    )

    # Vendor swaps OFF 'attendance' and turns ON 'fees' in its place
    swapped = client.patch(
        "/api/v1/vendor/tenants/basic-school",
        json={"swap_off": "attendance", "swap_on": "fees"},
        headers=v_hdr,
    )
    assert swapped.status_code == 200
    eff = swapped.json()["effective_features"]
    assert "attendance" not in eff
    assert "fees" in eff

    # Immediately attendance is blocked (403) and hidden in /auth/me, while fees becomes accessible (200)
    me_after = client.get("/api/v1/auth/me", headers=hdr).json()
    assert "attendance" not in me_after["user"]["entitlements"]["enabled_features"]
    assert "fees" in me_after["user"]["entitlements"]["enabled_features"]
    assert client.get("/api/v1/attendance", headers=hdr).status_code == 403
    assert client.get("/api/v1/fees", headers=hdr).status_code == 200

    # Expired subscription blocks access
    past = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()
    client.patch(
        "/api/v1/vendor/tenants/basic-school",
        json={"subscription_expires_at": past},
        headers=v_hdr,
    )
    assert client.get("/api/v1/students", headers=hdr).status_code == 403
    assert client.get("/api/v1/auth/me", headers=hdr).json()["user"]["entitlements"]["subscription_active"] is False


def test_college_workflows_staff_rbac_decimal_fees_payroll_and_apikeys(client: TestClient):
    v_tok = _bootstrap_vendor(client)["access_token"]
    v_hdr = {"Authorization": f"Bearer {v_tok}"}

    # Onboard a College on Premium plan
    _create_tenant(
        client,
        v_tok,
        "apex-college",
        institution_type="college",
        plan_code="premium",
        admin_email="dean@apex.edu",
        admin_password="DeanPass123!",
    )
    # Provision a teacher user
    client.post(
        "/api/v1/vendor/tenants/apex-college/users",
        json={"name": "Prof Rao", "email": "rao@apex.edu", "password": "TeacherPass1!", "role": "teacher"},
        headers=v_hdr,
    )

    dean_hdr = {"Authorization": f"Bearer {_login(client, 'dean@apex.edu', 'DeanPass123!', 'apex-college')['access_token']}"}
    teacher_hdr = {"Authorization": f"Bearer {_login(client, 'rao@apex.edu', 'TeacherPass1!', 'apex-college')['access_token']}"}

    # College Programs & Subjects
    prog = client.post(
        "/api/v1/academics/programs",
        json={"code": "BTECH-CS", "name": "B.Tech Computer Science", "department": "CSE", "level": "undergraduate", "total_terms": 8},
        headers=dean_hdr,
    )
    assert prog.status_code == 201
    subj = client.post(
        "/api/v1/academics/subjects",
        json={"code": "CS101", "name": "Data Structures", "program_id": prog.json()["id"], "term_label": "Sem 1", "credits": 4},
        headers=dean_hdr,
    )
    assert subj.status_code == 201

    # Student with '/' in roll_no works cleanly on GET/PUT
    stu = client.post(
        "/api/v1/students",
        json={"name": "=Aarav", "roll_no": "2026/CS/01", "grade": "Sem 1", "section": "B1", "department": "CSE", "program_name": "B.Tech CS"},
        headers=dean_hdr,
    )
    assert stu.status_code == 201
    stu_uid = stu.json()["uid"]
    assert "/" not in stu_uid
    assert client.get(f"/api/v1/students/{stu_uid}", headers=dean_hdr).status_code == 200

    # Staff creation & salary masking for teacher role
    stf = client.post(
        "/api/v1/teachers",
        json={"employee_code": "FAC/01", "name": "Prof Rao", "email": "rao@apex.edu", "department": "CSE", "designation": "Professor", "monthly_salary": "85000.00"},
        headers=dean_hdr,
    )
    assert stf.status_code == 201
    assert client.get("/api/v1/teachers", headers=dean_hdr).json()[0]["monthly_salary"] == "85000.00"
    assert client.get("/api/v1/teachers", headers=teacher_hdr).json()[0]["monthly_salary"] is None

    # Teacher blocked from fees, payroll, and API keys
    assert client.get("/api/v1/fees", headers=teacher_hdr).status_code == 403
    assert client.get("/api/v1/payroll/runs", headers=teacher_hdr).status_code == 403
    assert client.get("/api/v1/api-keys", headers=teacher_hdr).status_code == 403

    # College subject-wise lecture attendance (two slots on same date!)
    att_bulk = client.post(
        "/api/v1/attendance/bulk",
        json={
            "attendance_date": "2026-12-10",
            "subject_code": "CS101",
            "session_slot": "lecture-1",
            "items": [{"student_uid": stu_uid, "status": "present"}],
        },
        headers=teacher_hdr,
    )
    assert att_bulk.status_code == 201
    att_lab = client.post(
        "/api/v1/attendance",
        json={"student_uid": stu_uid, "attendance_date": "2026-12-10", "subject_code": "CS102", "session_slot": "lab-1", "status": "absent"},
        headers=teacher_hdr,
    )
    assert att_lab.status_code == 201
    assert client.get(f"/api/v1/students/{stu_uid}", headers=teacher_hdr).json()["attendance_pct"] == 50.0

    # Gradebook + PDF Report Card
    grd = client.post(
        "/api/v1/academics",
        json={"student_uid": stu_uid, "subject": "CS101", "term": "Sem 1", "exam_type": "midterm", "credits": 4, "score": "85.50", "max_score": "100.00", "generate_ai_comment": True},
        headers=teacher_hdr,
    )
    assert grd.status_code == 201
    pdf_rc = client.get(f"/api/v1/academics/report-card/{stu_uid}/pdf", headers=teacher_hdr)
    assert pdf_rc.status_code == 200
    assert pdf_rc.content.startswith(b"%PDF-1.4")

    # Partial Fee Payment Decimal accuracy & Receipt PDF
    inv = client.post(
        "/api/v1/fees",
        json={"student_uid": stu_uid, "title": "Semester Fee", "amount": "1000.10", "due_date": "2026-12-31"},
        headers=dean_hdr,
    )
    assert inv.status_code == 201
    inv_id = inv.json()["id"]
    p1 = client.post(f"/api/v1/fees/{inv_id}/pay", json={"amount": "0.30", "payment_method": "upi"}, headers=dean_hdr)
    assert p1.status_code == 200
    assert p1.json()["status"] == "partial"
    p2 = client.post(f"/api/v1/fees/{inv_id}/pay", json={"amount": "999.80", "payment_method": "bank_transfer"}, headers=dean_hdr)
    assert p2.status_code == 200
    assert p2.json()["status"] == "paid"
    assert len(p2.json()["payments"]) == 2
    rcpt_pdf = client.get(f"/api/v1/fees/{inv_id}/receipt/pdf", headers=dean_hdr)
    assert rcpt_pdf.status_code == 200
    assert rcpt_pdf.content.startswith(b"%PDF-1.4")

    # Payroll run generation & finalization
    pr = client.post("/api/v1/payroll/runs", json={"month": 12, "year": 2026}, headers=dean_hdr)
    assert pr.status_code == 201
    assert pr.json()["total_net"] == "85000.00"
    fin = client.post(f"/api/v1/payroll/runs/{pr.json()['id']}/finalize", headers=dean_hdr)
    assert fin.status_code == 200
    assert fin.json()["status"] == "paid"

    # Integration X-API-Key authentication works & respects feature toggles
    key_res = client.post("/api/v1/api-keys", json={"key_name": "ERP Sync", "role": "registrar"}, headers=dean_hdr)
    assert key_res.status_code == 201
    raw_key = key_res.json()["raw_key"]
    assert client.get("/api/v1/students", headers={"X-API-Key": raw_key}).status_code == 200

    # Turn off 'integrations.api_keys' -> X-API-Key immediately blocked!
    client.patch("/api/v1/vendor/tenants/apex-college", json={"swap_off": "integrations.api_keys"}, headers=v_hdr)
    assert client.get("/api/v1/students", headers={"X-API-Key": raw_key}).status_code == 403

    # Soft archive preserves invoice/grade integrity
    del_stu = client.delete(f"/api/v1/students/{stu_uid}", headers=dean_hdr)
    assert del_stu.status_code == 200
    assert client.get("/api/v1/fees", headers=dean_hdr).json()[0]["invoice_no"] == inv.json()["invoice_no"]

    # CSV Formula Injection sanitization
    csv_res = client.get("/api/v1/reports/export/students.csv?include_archived=false", headers=dean_hdr)
    assert csv_res.status_code == 200
    csv_fees = client.get("/api/v1/reports/export/fees.csv", headers=dean_hdr)
    assert csv_fees.status_code == 200
    assert "'=Aarav" in csv_fees.text


def test_alembic_metadata_sync():
    from alembic.config import Config
    from alembic.script import ScriptDirectory
    from app.db.base import Base

    # Verify all models are registered in Base.metadata
    expected_tables = {
        "tenants",
        "users",
        "api_keys",
        "students",
        "staff",
        "attendance_records",
        "academic_programs",
        "subjects",
        "grade_records",
        "fee_invoices",
        "fee_payments",
        "payroll_runs",
        "payroll_items",
        "audit_logs",
        "documents",
    }
    assert expected_tables.issubset(set(Base.metadata.tables.keys()))

    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    script = ScriptDirectory.from_config(cfg)
    heads = script.get_heads()
    assert heads == ["20261211_prod_saas"]


def test_multi_tenant_disambiguation_deactivation_and_rate_limit(client: TestClient):
    v_tok = _bootstrap_vendor(client)["access_token"]
    v_hdr = {"Authorization": f"Bearer {v_tok}"}

    # Same email across two different schools
    _create_tenant(client, v_tok, "school-one", admin_email="shared@staff.edu", admin_password="PasswordOne1!")
    _create_tenant(client, v_tok, "school-two", admin_email="shared@staff.edu", admin_password="PasswordTwo2!")

    # Without tenant_uid -> 400 disambiguation prompt
    r_ambig = client.post("/api/v1/auth/login", json={"email": "shared@staff.edu", "password": "PasswordTwo2!"})
    assert r_ambig.status_code == 400

    # With tenant_uid -> 200
    assert _login(client, "shared@staff.edu", "PasswordTwo2!", "school-two")["user"]["tenant_uid"] == "school-two"

    # Deactivate school-two -> login returns 403
    client.patch("/api/v1/vendor/tenants/school-two", json={"is_active": False}, headers=v_hdr)
    r_deact = client.post(
        "/api/v1/auth/login",
        json={"email": "shared@staff.edu", "password": "PasswordTwo2!", "tenant_uid": "school-two"},
    )
    assert r_deact.status_code == 403

    # Auth login rate limit hits 429 after AUTH_RATE_LIMIT_PER_MINUTE attempts
    statuses = [
        client.post(
            "/api/v1/auth/login",
            json={"email": "shared@staff.edu", "password": "wrong", "tenant_uid": "school-one"},
        ).status_code
        for _ in range(18)
    ]
    assert 429 in statuses
