# EduCore SaaS ERP — API Specification (`/api/v1`)

All endpoints enforce JWT session cookies/Bearer tokens or tenant `X-API-Key` credentials. Public registration and parent/student logins are disabled.

## 1. Authentication & Sessions (`/api/v1/auth`)
- `POST /auth/bootstrap-owner` — One-time initialization of the Platform Vendor (`platform_owner`) when none exists.
- `POST /auth/login` — Authenticate Vendor or provisioned Institution Staff (returns access & refresh HttpOnly cookies + entitlement list).
- `POST /auth/refresh` — Exchange HttpOnly refresh cookie for a new access token.
- `POST /auth/logout` — Revoke active `jti` tokens and clear cookies.
- `POST /auth/change-password` — Update password and invalidate older sessions via `token_version`.
- `GET /auth/me` — Return verified user profile, institution info, and active `enabled_features` / quotas.

## 2. Vendor Control Plane (`/api/v1/vendor` — Vendor Only)
- `GET /vendor/catalog` — List subscription plan templates and toggleable feature keys.
- `GET /vendor/services` — Inspect external provider configuration status.
- `GET /vendor/tenants` — List onboarded schools & colleges with live quota usage.
- `POST /vendor/tenants` — Onboard a school or college with plan, quotas, feature overrides, and initial `institution_admin`.
- `PATCH /vendor/tenants/{tenant_uid}` — Update plan, quotas, active status, feature toggles, or perform atomic `swap_off`/`swap_on`.
- `GET|POST /vendor/tenants/{tenant_uid}/users`, `PATCH /vendor/tenants/{tenant_uid}/users/{user_uid}` — Provision/manage staff accounts.
- `GET /vendor/audit-logs` — Inspect platform audit trail.

## 3. Institution Administration (`/api/v1/institution`)
- `GET /institution/entitlements` — View institution plan, active features, and quota usage.
- `GET|POST /institution/users`, `PATCH /institution/users/{user_uid}` — Manage institution staff logins (within `max_users`).
- `GET /institution/audit-logs` — View institution audit logs.

## 4. Feature-Gated ERP Modules
- **Students (`students`, `students.import_export`)**: `GET|POST /students`, `GET|PUT|DELETE /students/{uid}` (soft-archive).
- **Faculty & Staff (`teachers`)**: `GET|POST /teachers`, `PUT|DELETE /teachers/{uid}` (salary masked for non-HR/non-admin roles).
- **Attendance (`attendance`)**: `GET|POST /attendance`, `POST /attendance/bulk` (daily and college subject/lecture slots).
- **Academics (`academics`, `academics.ai_comments`, `academics.report_cards_pdf`)**: `GET|POST /academics/programs`, `GET|POST /academics/subjects`, `GET|POST /academics`, `PUT|DELETE /academics/{grade_id}`, `GET /academics/report-card/{student_uid}/pdf`.
- **Fees (`fees`)**: `GET|POST /fees`, `POST /fees/bulk`, `POST /fees/{invoice_id}/pay`, `POST /fees/{invoice_id}/void`, `GET /fees/{invoice_id}/receipt/pdf`.
- **Payroll (`payroll`)**: `GET|POST /payroll/runs`, `PATCH /payroll/items/{item_id}`, `POST /payroll/runs/{run_id}/finalize`.
- **Reports (`reports`)**: `GET /reports/overview`, `GET /reports/export/{students|attendance|fees|grades|payroll}.csv`.
- **Documents (`storage.documents`)**: `GET /documents`, `POST /documents/upload`, `GET /documents/{doc_uid}/download-url`.
- **Integration API Keys (`integrations.api_keys`)**: `GET|POST /api-keys`, `DELETE /api-keys/{key_id}`.
