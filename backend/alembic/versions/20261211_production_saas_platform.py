"""Production B2B SaaS platform schema: vendor controls, entitlements, college modules, payroll, ledger & audit

Revision ID: 20261211_prod_saas
Revises: 20261128_erp_core
Create Date: 2026-12-11 00:30:00.000000
"""

from alembic import op
import sqlalchemy as sa


revision = "20261211_prod_saas"
down_revision = "20261128_erp_core"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # 1. Tenants: institution_type + subscription + feature gating
    op.add_column("tenants", sa.Column("institution_type", sa.String(length=32), nullable=False, server_default="school"))
    op.add_column("tenants", sa.Column("plan_code", sa.String(length=32), nullable=False, server_default="basic"))
    op.add_column("tenants", sa.Column("subscription_status", sa.String(length=32), nullable=False, server_default="active"))
    op.add_column("tenants", sa.Column("subscription_expires_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("tenants", sa.Column("max_students", sa.Integer(), nullable=False, server_default="300"))
    op.add_column("tenants", sa.Column("max_staff", sa.Integer(), nullable=False, server_default="30"))
    op.add_column("tenants", sa.Column("max_users", sa.Integer(), nullable=False, server_default="15"))
    op.add_column("tenants", sa.Column("max_api_keys", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("tenants", sa.Column("enabled_features", sa.JSON(), nullable=False, server_default=sa.text("'[]'")))
    op.add_column("tenants", sa.Column("disabled_features", sa.JSON(), nullable=False, server_default=sa.text("'[]'")))
    op.create_index("ix_tenants_plan_code", "tenants", ["plan_code"])

    # 2. Users: platform owner support, token_version, last_login_at, unique (tenant_id, email)
    op.alter_column("users", "tenant_id", existing_type=sa.Integer(), nullable=True)
    op.add_column("users", sa.Column("is_platform_owner", sa.Boolean(), nullable=False, server_default=sa.text("false")))
    op.add_column("users", sa.Column("token_version", sa.Integer(), nullable=False, server_default="1"))
    op.add_column("users", sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True))
    op.create_index("ix_users_tenant_id", "users", ["tenant_id"])
    op.create_unique_constraint("uq_users_tenant_email", "users", ["tenant_id", "email"])

    # 3. College/School Academic Programs & Subjects
    op.create_table(
        "academic_programs",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("uid", sa.String(length=64), nullable=False, unique=True),
        sa.Column("code", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("department", sa.String(length=120), nullable=False, server_default="General"),
        sa.Column("level", sa.String(length=32), nullable=False, server_default="school_grade"),
        sa.Column("total_terms", sa.Integer(), nullable=False, server_default="2"),
        sa.Column("tenant_id", sa.Integer(), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.UniqueConstraint("tenant_id", "code", name="uq_programs_tenant_code"),
    )
    op.create_index("ix_academic_programs_uid", "academic_programs", ["uid"], unique=True)
    op.create_index("ix_academic_programs_code", "academic_programs", ["code"])
    op.create_index("ix_academic_programs_tenant_id", "academic_programs", ["tenant_id"])

    op.create_table(
        "subjects",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("uid", sa.String(length=64), nullable=False, unique=True),
        sa.Column("code", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("program_id", sa.Integer(), sa.ForeignKey("academic_programs.id", ondelete="SET NULL"), nullable=True),
        sa.Column("term_label", sa.String(length=64), nullable=False, server_default="Term 1"),
        sa.Column("credits", sa.Numeric(4, 2), nullable=False, server_default="0.00"),
        sa.Column("teacher_staff_id", sa.Integer(), sa.ForeignKey("staff.id", ondelete="SET NULL"), nullable=True),
        sa.Column("tenant_id", sa.Integer(), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.UniqueConstraint("tenant_id", "code", name="uq_subjects_tenant_code"),
    )
    op.create_index("ix_subjects_uid", "subjects", ["uid"], unique=True)
    op.create_index("ix_subjects_code", "subjects", ["code"])
    op.create_index("ix_subjects_program_id", "subjects", ["program_id"])
    op.create_index("ix_subjects_teacher_staff_id", "subjects", ["teacher_staff_id"])
    op.create_index("ix_subjects_tenant_id", "subjects", ["tenant_id"])

    # 4. Students: align column widths, rename parent_* -> contact_*, add college/archive columns
    op.alter_column("students", "uid", existing_type=sa.String(length=64), type_=sa.String(length=96))
    op.alter_column("students", "grade", existing_type=sa.String(length=32), type_=sa.String(length=64))
    op.alter_column("students", "section", existing_type=sa.String(length=16), type_=sa.String(length=32))
    op.alter_column("students", "parent_email", new_column_name="contact_email", existing_type=sa.String(length=255), existing_nullable=True)
    op.alter_column("students", "parent_phone", new_column_name="contact_phone", existing_type=sa.String(length=32), existing_nullable=True)
    op.add_column("students", sa.Column("department", sa.String(length=120), nullable=True))
    op.add_column("students", sa.Column("program_name", sa.String(length=120), nullable=True))
    op.add_column("students", sa.Column("program_id", sa.Integer(), sa.ForeignKey("academic_programs.id", ondelete="SET NULL"), nullable=True))
    op.add_column("students", sa.Column("academic_year", sa.String(length=32), nullable=True))
    op.add_column("students", sa.Column("is_archived", sa.Boolean(), nullable=False, server_default=sa.text("false")))
    op.create_index("ix_students_program_id", "students", ["program_id"])
    op.create_index("ix_students_is_archived", "students", ["is_archived"])

    # 5. Staff: soft-archive + indexes + tenant email uniqueness
    op.add_column("staff", sa.Column("is_archived", sa.Boolean(), nullable=False, server_default=sa.text("false")))
    op.create_index("ix_staff_employee_code", "staff", ["employee_code"])
    op.create_index("ix_staff_email", "staff", ["email"])
    op.create_index("ix_staff_status", "staff", ["status"])
    op.create_index("ix_staff_is_archived", "staff", ["is_archived"])
    op.create_unique_constraint("uq_staff_tenant_email", "staff", ["tenant_id", "email"])

    # 6. Attendance: subject/lecture slot support
    op.add_column("attendance_records", sa.Column("subject_code", sa.String(length=32), nullable=False, server_default=""))
    op.add_column("attendance_records", sa.Column("session_slot", sa.String(length=32), nullable=False, server_default="daily"))
    op.drop_constraint("uq_attendance_tenant_student_date", "attendance_records", type_="unique")
    op.create_unique_constraint(
        "uq_attendance_tenant_student_date_subject_slot",
        "attendance_records",
        ["tenant_id", "student_id", "attendance_date", "subject_code", "session_slot"],
    )
    op.create_index("ix_attendance_records_student_id", "attendance_records", ["student_id"])
    op.create_index("ix_attendance_records_subject_code", "attendance_records", ["subject_code"])

    # 7. Fees: tenant-scoped invoice_no + indexes + FeePayment ledger
    op.drop_constraint("fee_invoices_invoice_no_key", "fee_invoices", type_="unique")
    op.create_index("ix_fee_invoices_invoice_no", "fee_invoices", ["invoice_no"])
    op.create_unique_constraint("uq_fee_invoices_tenant_invoice_no", "fee_invoices", ["tenant_id", "invoice_no"])
    op.create_index("ix_fee_invoices_due_date", "fee_invoices", ["due_date"])
    op.create_index("ix_fee_invoices_status", "fee_invoices", ["status"])

    op.create_table(
        "fee_payments",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("receipt_no", sa.String(length=64), nullable=False),
        sa.Column("invoice_id", sa.Integer(), sa.ForeignKey("fee_invoices.id", ondelete="CASCADE"), nullable=False),
        sa.Column("tenant_id", sa.Integer(), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("payment_method", sa.String(length=32), nullable=False, server_default="cash"),
        sa.Column("reference_no", sa.String(length=120), nullable=True),
        sa.Column("notes", sa.String(length=255), nullable=True),
        sa.Column("received_by_uid", sa.String(length=64), nullable=True),
        sa.Column("paid_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.UniqueConstraint("tenant_id", "receipt_no", name="uq_fee_payments_tenant_receipt_no"),
    )
    op.create_index("ix_fee_payments_receipt_no", "fee_payments", ["receipt_no"])
    op.create_index("ix_fee_payments_invoice_id", "fee_payments", ["invoice_id"])
    op.create_index("ix_fee_payments_tenant_id", "fee_payments", ["tenant_id"])

    # 8. Gradebook: exam_type, credits, uniqueness & missing indexes
    op.add_column("grade_records", sa.Column("exam_type", sa.String(length=32), nullable=False, server_default="term"))
    op.add_column("grade_records", sa.Column("credits", sa.Numeric(4, 2), nullable=False, server_default="0.00"))
    op.create_index("ix_grade_records_subject", "grade_records", ["subject"])
    op.create_index("ix_grade_records_term", "grade_records", ["term"])
    op.create_unique_constraint(
        "uq_grade_tenant_student_subj_term_exam",
        "grade_records",
        ["tenant_id", "student_id", "subject", "term", "exam_type"],
    )

    # 9. Payroll Runs & Items
    op.create_table(
        "payroll_runs",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("uid", sa.String(length=64), nullable=False, unique=True),
        sa.Column("tenant_id", sa.Integer(), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("month", sa.Integer(), nullable=False),
        sa.Column("year", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="draft"),
        sa.Column("total_gross", sa.Numeric(14, 2), nullable=False, server_default="0.00"),
        sa.Column("total_deductions", sa.Numeric(14, 2), nullable=False, server_default="0.00"),
        sa.Column("total_net", sa.Numeric(14, 2), nullable=False, server_default="0.00"),
        sa.Column("processed_by_uid", sa.String(length=64), nullable=True),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.UniqueConstraint("tenant_id", "month", "year", name="uq_payroll_runs_tenant_month_year"),
    )
    op.create_index("ix_payroll_runs_uid", "payroll_runs", ["uid"], unique=True)
    op.create_index("ix_payroll_runs_tenant_id", "payroll_runs", ["tenant_id"])
    op.create_index("ix_payroll_runs_status", "payroll_runs", ["status"])

    op.create_table(
        "payroll_items",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("payroll_run_id", sa.Integer(), sa.ForeignKey("payroll_runs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("tenant_id", sa.Integer(), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("staff_id", sa.Integer(), sa.ForeignKey("staff.id", ondelete="CASCADE"), nullable=False),
        sa.Column("base_salary", sa.Numeric(12, 2), nullable=False),
        sa.Column("allowances", sa.Numeric(12, 2), nullable=False, server_default="0.00"),
        sa.Column("deductions", sa.Numeric(12, 2), nullable=False, server_default="0.00"),
        sa.Column("net_salary", sa.Numeric(12, 2), nullable=False),
        sa.Column("payment_status", sa.String(length=32), nullable=False, server_default="pending"),
        sa.Column("paid_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("notes", sa.String(length=255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.UniqueConstraint("payroll_run_id", "staff_id", name="uq_payroll_items_run_staff"),
    )
    op.create_index("ix_payroll_items_payroll_run_id", "payroll_items", ["payroll_run_id"])
    op.create_index("ix_payroll_items_tenant_id", "payroll_items", ["tenant_id"])
    op.create_index("ix_payroll_items_staff_id", "payroll_items", ["staff_id"])

    # 10. Audit Logs & Document Vault
    op.create_table(
        "audit_logs",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("tenant_id", sa.Integer(), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=True),
        sa.Column("actor_uid", sa.String(length=64), nullable=False),
        sa.Column("actor_email", sa.String(length=255), nullable=False),
        sa.Column("actor_role", sa.String(length=32), nullable=False),
        sa.Column("action", sa.String(length=64), nullable=False),
        sa.Column("entity_type", sa.String(length=64), nullable=False),
        sa.Column("entity_uid", sa.String(length=96), nullable=True),
        sa.Column("details", sa.JSON(), nullable=False, server_default=sa.text("'{}'")),
        sa.Column("ip_address", sa.String(length=64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
    )
    op.create_index("ix_audit_logs_tenant_id", "audit_logs", ["tenant_id"])
    op.create_index("ix_audit_logs_actor_uid", "audit_logs", ["actor_uid"])
    op.create_index("ix_audit_logs_action", "audit_logs", ["action"])
    op.create_index("ix_audit_logs_entity_type", "audit_logs", ["entity_type"])

    op.create_table(
        "documents",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("uid", sa.String(length=64), nullable=False, unique=True),
        sa.Column("tenant_id", sa.Integer(), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("entity_type", sa.String(length=32), nullable=False),
        sa.Column("entity_uid", sa.String(length=96), nullable=False),
        sa.Column("filename", sa.String(length=255), nullable=False),
        sa.Column("content_type", sa.String(length=120), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("object_key", sa.String(length=512), nullable=False, unique=True),
        sa.Column("uploaded_by_uid", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
    )
    op.create_index("ix_documents_uid", "documents", ["uid"], unique=True)
    op.create_index("ix_documents_tenant_id", "documents", ["tenant_id"])
    op.create_index("ix_documents_entity_type", "documents", ["entity_type"])
    op.create_index("ix_documents_entity_uid", "documents", ["entity_uid"])


def downgrade() -> None:
    op.drop_table("documents")
    op.drop_table("audit_logs")
    op.drop_table("payroll_items")
    op.drop_table("payroll_runs")

    op.drop_constraint("uq_grade_tenant_student_subj_term_exam", "grade_records", type_="unique")
    op.drop_index("ix_grade_records_term", table_name="grade_records")
    op.drop_index("ix_grade_records_subject", table_name="grade_records")
    op.drop_column("grade_records", "credits")
    op.drop_column("grade_records", "exam_type")

    op.drop_table("fee_payments")
    op.drop_index("ix_fee_invoices_status", table_name="fee_invoices")
    op.drop_index("ix_fee_invoices_due_date", table_name="fee_invoices")
    op.drop_constraint("uq_fee_invoices_tenant_invoice_no", "fee_invoices", type_="unique")
    op.drop_index("ix_fee_invoices_invoice_no", table_name="fee_invoices")
    op.create_unique_constraint("fee_invoices_invoice_no_key", "fee_invoices", ["invoice_no"])

    op.drop_index("ix_attendance_records_subject_code", table_name="attendance_records")
    op.drop_index("ix_attendance_records_student_id", table_name="attendance_records")
    op.drop_constraint("uq_attendance_tenant_student_date_subject_slot", "attendance_records", type_="unique")
    op.create_unique_constraint(
        "uq_attendance_tenant_student_date",
        "attendance_records",
        ["tenant_id", "student_id", "attendance_date"],
    )
    op.drop_column("attendance_records", "session_slot")
    op.drop_column("attendance_records", "subject_code")

    op.drop_constraint("uq_staff_tenant_email", "staff", type_="unique")
    op.drop_index("ix_staff_is_archived", table_name="staff")
    op.drop_index("ix_staff_status", table_name="staff")
    op.drop_index("ix_staff_email", table_name="staff")
    op.drop_index("ix_staff_employee_code", table_name="staff")
    op.drop_column("staff", "is_archived")

    op.drop_index("ix_students_is_archived", table_name="students")
    op.drop_index("ix_students_program_id", table_name="students")
    op.drop_column("students", "is_archived")
    op.drop_column("students", "academic_year")
    op.drop_column("students", "program_id")
    op.drop_column("students", "program_name")
    op.drop_column("students", "department")
    op.alter_column("students", "contact_phone", new_column_name="parent_phone", existing_type=sa.String(length=32), existing_nullable=True)
    op.alter_column("students", "contact_email", new_column_name="parent_email", existing_type=sa.String(length=255), existing_nullable=True)
    op.alter_column("students", "section", existing_type=sa.String(length=32), type_=sa.String(length=16))
    op.alter_column("students", "grade", existing_type=sa.String(length=64), type_=sa.String(length=32))
    op.alter_column("students", "uid", existing_type=sa.String(length=96), type_=sa.String(length=64))

    op.drop_table("subjects")
    op.drop_table("academic_programs")

    op.drop_constraint("uq_users_tenant_email", "users", type_="unique")
    op.drop_index("ix_users_tenant_id", table_name="users")
    op.drop_column("users", "last_login_at")
    op.drop_column("users", "token_version")
    op.drop_column("users", "is_platform_owner")
    op.alter_column("users", "tenant_id", existing_type=sa.Integer(), nullable=False)

    op.drop_index("ix_tenants_plan_code", table_name="tenants")
    op.drop_column("tenants", "disabled_features")
    op.drop_column("tenants", "enabled_features")
    op.drop_column("tenants", "max_api_keys")
    op.drop_column("tenants", "max_users")
    op.drop_column("tenants", "max_staff")
    op.drop_column("tenants", "max_students")
    op.drop_column("tenants", "subscription_expires_at")
    op.drop_column("tenants", "subscription_status")
    op.drop_column("tenants", "plan_code")
    op.drop_column("tenants", "institution_type")
