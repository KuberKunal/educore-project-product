# EduCore SaaS ERP

A multi-tenant B2B educational ERP platform built strictly for **schools, colleges, their staff, and the platform vendor ("me")**. Public self-registration and student/parent portal access are permanently disabled, and every institution gets only the exact modules and quotas it pays for.

---

## Core Business & Security Model

- **Vendor & Staff Only (Zero Parent / Student Portals):**
  - **Platform Vendor (`platform_owner`)**: Operates at the global platform level (`is_platform_owner=True`, `tenant_id=NULL`) via `/vendor` and `/api/v1/vendor/*`.
  - **Institution Staff (`institution_admin`, `principal`, `registrar`, `accountant`, `hr_manager`, `hod`, `teacher`, `staff`)**: Provisioned strictly by the vendor or an institution administrator. Student and parent roles (`student`, `parent`, `guardian`) are rejected across auth, API, and UI.
  - **Closed Onboarding:** `POST /api/v1/auth/register` returns `403 Forbidden`.
- **Pay-Per-Function Licensing & Custom Feature Swaps:**
  - Institutions are assigned a base plan (`basic`, `standard`, `premium`, or `custom`), resource quotas (`max_students`, `max_staff`, `max_users`, `max_api_keys`), subscription status, and expiration date.
  - The vendor can toggle any individual feature **ON** or **OFF** per tenant or perform atomic **feature swaps** (`swap_off` / `swap_on` — turn off one function and enable another in its place).
  - Turned-off modules are **completely hidden from navigation, dashboard cards, and routes in the UI** and return **`403 Forbidden` across all backend APIs, CSV exports, and AI hooks**.
- **Built for Both Schools & Colleges:**
  - Supports `institution_type: "school"` (K-12 grades, sections, daily attendance, term exams) and `institution_type: "college"` (programs/degrees, departments, semesters, batches, course credits, exam types, and subject/lecture-slot attendance).

---

## Plans & Feature Keys

### Subscription Plans (`backend/app/core/features.py`)

| Plan Code | Default Quotas (Students / Staff / Users / API Keys) | Included Features |
| :--- | :--- | :--- |
| `basic` | `300 / 30 / 15 / 0` | `students`, `attendance`, `reports` |
| `standard` | `1500 / 150 / 75 / 2` | `students`, `students.import_export`, `teachers`, `attendance`, `academics`, `academics.report_cards_pdf`, `fees`, `reports` |
| `premium` | `10000 / 1000 / 300 / 10` | All 12 modules and sub-features |
| `custom` | `500 / 50 / 25 / 2` | Vendor-selected à-la-carte combination (`enabled_features` / `disabled_features`) |

### Toggleable Feature Keys

| Key | Parent | Scope |
| :--- | :--- | :--- |
| `students` | — | Learner directory, enrollment, cohort tracking, soft-archival |
| `students.import_export` | `students` | Sanitized learner CSV export |
| `teachers` | — | Faculty & staff directory (salaries masked for non-HR/non-admin roles) |
| `attendance` | — | Single & bulk daily or college subject/lecture-slot attendance |
| `academics` | — | Programs, subjects/courses, credits, gradebook |
| `academics.ai_comments` | `academics` | LLM academic transcript remarks (Gemini + deterministic fallback) |
| `academics.report_cards_pdf` | `academics` | Downloadable PDF report cards & transcripts |
| `fees` | — | Single & bulk fee invoicing, partial/full Decimal payments, overdue tracking, PDF receipts |
| `payroll` | — | Monthly payroll runs, allowances/deductions, payslip finalization |
| `reports` | — | Role- and module-gated executive overview & CSV exports |
| `storage.documents` | — | Tenant-isolated (`tenants/{tenant_uid}/...`) S3/MinIO document vault |
| `integrations.api_keys` | — | Tenant `X-API-Key` generation, expiration, revocation, and API auth |

---

## Architecture & Directory Structure

```text
educore-p/
├── backend/
│   ├── alembic/                 # PostgreSQL schema migrations (head: 20261211_prod_saas)
│   ├── app/
│   │   ├── core/                # Config, security (SHA-256+bcrypt, JWT/jti), features, RBAC, API keys
│   │   ├── db/                  # SQLAlchemy 2.0 Base & session pooling
│   │   ├── models/              # 15 tables: tenants, users, students, staff, attendance, academics, fees, payroll, audit, documents
│   │   ├── routers/             # auth, vendor, institution, students, teachers, attendance, academics, fees, payroll, reports, documents, api_keys, health
│   │   ├── schemas/             # Pydantic v2 validation & staff/vendor schemas
│   │   ├── services/            # AI commentary, S3 storage, pure-Python PDF generator, audit logging
│   │   └── workers/             # Celery async tasks (PDF report archival, email alerts, subscription expiry)
│   ├── tests/                   # Pytest integration suite
│   ├── Dockerfile
│   ├── entrypoint.sh            # Runs `alembic upgrade head` before starting Uvicorn
│   └── requirements.txt
├── frontend/
│   ├── app/
│   │   ├── api/v1/[...path]/    # Dynamic runtime proxy to backend API_URL (keeps HttpOnly cookies first-party)
│   │   ├── vendor/              # Platform Owner ("me") control plane
│   │   ├── dashboard/           # Entitlement-filtered operations overview
│   │   ├── students/            # School & college learner management
│   │   ├── teachers/            # Faculty & staff management
│   │   ├── attendance/          # Daily & subject/lecture attendance + bulk marking
│   │   ├── academics/           # Programs, courses, gradebook, AI remarks & PDF report cards
│   │   ├── fees/                # Invoices, bulk billing, partial payments, PDF receipts
│   │   ├── payroll/             # Monthly payroll runs & disbursement
│   │   ├── reports/             # Module-gated KPIs & CSV exports
│   │   ├── settings/            # Plan quotas, staff user management, API keys, password update
│   │   └── login/               # Staff/Vendor sign-in + one-time Vendor initialization
│   ├── components/              # Responsive ModuleShell + FeatureGuard
│   ├── lib/                     # Auth context, API client, exact Decimal money helper
│   ├── public/                  # Static assets (icon.svg)
│   ├── next.config.mjs          # Standalone output build
│   └── Dockerfile
├── docs/                        # Setup & API specifications
├── docker-compose.yml           # PostgreSQL, Redis, MinIO, Backend, Celery Worker, Frontend
├── .env.example                 # Production environment template
└── .github/workflows/ci.yml     # Automated CI checks
```

---

## Quick Start (Local Development)

### Prerequisites
- Python 3.12+
- Node.js 20+
- PostgreSQL 16+ and Redis 7+ (or SQLite for unit tests)

### 1. Environment Setup
Review `.env.example` and configure `.env` for your environment. Never commit real production secrets to version control.

### 2. Backend

```bash
cd backend
.venv/bin/alembic upgrade head
.venv/bin/uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

### 3. Frontend

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:3000`.

### 4. First-Time Vendor Setup & Institution Onboarding
1. Visit `http://localhost:3000/login` and select **First-Time Setup** (calls `POST /api/v1/auth/bootstrap-owner`), or set `PLATFORM_OWNER_EMAIL` + `PLATFORM_OWNER_PASSWORD` in `.env` before booting the backend. Once one platform owner exists, `bootstrap-owner` permanently returns `403`.
2. Sign in as the Platform Owner (leave **Institution Tenant ID** blank) to open `/vendor`.
3. Create a **School** or **College**, choose its paid plan or custom feature toggles, and provision its initial `institution_admin` credentials.
4. Institution staff sign in at `/login` using their Institution Tenant ID, email, and password.

---

## Production Deployment (Docker Compose)

1. Copy `.env.example` to `.env` and set strong values for:
   - `JWT_SECRET_KEY` (at least 32 unique random characters)
   - `POSTGRES_PASSWORD`, `REDIS_PASSWORD`, `S3_ACCESS_KEY_ID`, `S3_SECRET_ACCESS_KEY`
   - `ENVIRONMENT=production`, `DEBUG=False`, `COOKIE_SECURE=True`
   - `BACKEND_CORS_ORIGINS=["https://your-domain.com"]`
2. Build and start all services behind your TLS reverse proxy (Nginx / Caddy / Traefik forwarding HTTPS traffic to `127.0.0.1:3000`):

```bash
docker compose up --build -d
```

> **Note:** In production (`ENVIRONMENT=production`), `backend/app/core/config.py` refuses to start if `JWT_SECRET_KEY`, `DATABASE_URL` / `POSTGRES_PASSWORD`, `COOKIE_SECURE=True`, `DEBUG=False`, or `BACKEND_CORS_ORIGINS` fail production validation. Swagger (`/docs`, `/redoc`, `/openapi.json`) is automatically disabled in production.

---

## Running Tests & Build Verification

### Backend

```bash
cd backend
.venv/bin/python -m compileall -q app tests
.venv/bin/python -m pytest -v
.venv/bin/alembic upgrade head --sql >/dev/null
```

### Frontend

```bash
cd frontend
npm run lint
npm run build
```

---

## Security Highlights

- **Passwords:** Minimum 8 characters (uppercase, lowercase, digit), SHA-256 pre-hashed before `bcrypt` (eliminates bcrypt's 72-byte limit crash).
- **Sessions & Revocation:** Short-lived access JWT + HttpOnly refresh cookie (`POST /api/v1/auth/refresh`), `jti` revocation on logout (`Redis` + bounded memory fallback), and `token_version` invalidation on password change or user suspension.
- **API & Network Protection:** Redis-backed + bounded-LRU rate limiting (with stricter limits on `/api/v1/auth/login`), CSRF origin verification on cookie writes, security response headers (`nosniff`, `DENY`, `Referrer-Policy`, `Permissions-Policy`, `HSTS` in prod), and sanitized CSV formula-injection exports.
- **Data Integrity:** Soft-archival on students and staff (`is_archived=True`), row-locked `Numeric(12,2)` fee payment ledger, and immutable `audit_logs`.

---

## Further Documentation

- [Documentation Index](docs/README.md)
- [Setup & Deployment Guide](docs/setup.md)
- [API Endpoint Reference](docs/api.md)
# educore-project-product
# educore-project-product
# educore-project-product
