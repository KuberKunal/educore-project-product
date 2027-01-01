"""Add core ERP module tables (staff, attendance, fees, grades) and tenant-scoped constraints

Revision ID: 20261128_erp_core
Revises: 20261008_initial
Create Date: 2026-11-28 10:35:00.000000
"""

from alembic import op
import sqlalchemy as sa


revision = "20261128_erp_core"
down_revision = "20261008_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_unique_constraint("uq_students_tenant_roll_no", "students", ["tenant_id", "roll_no"])
    op.create_index("ix_students_tenant_id", "students", ["tenant_id"])
    op.create_index("ix_students_grade", "students", ["grade"])

    op.create_table(
        "staff",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("uid", sa.String(length=96), nullable=False, unique=True),
        sa.Column("employee_code", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("department", sa.String(length=100), nullable=False, server_default="Academics"),
        sa.Column("designation", sa.String(length=100), nullable=False, server_default="Teacher"),
        sa.Column("monthly_salary", sa.Numeric(12, 2), nullable=False, server_default="0.00"),
        sa.Column("joined_on", sa.Date(), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="active"),
        sa.Column("tenant_id", sa.Integer(), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.UniqueConstraint("tenant_id", "employee_code", name="uq_staff_tenant_employee_code"),
    )
    op.create_index("ix_staff_uid", "staff", ["uid"], unique=True)
    op.create_index("ix_staff_tenant_id", "staff", ["tenant_id"])

    op.create_table(
        "attendance_records",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("student_id", sa.Integer(), sa.ForeignKey("students.id", ondelete="CASCADE"), nullable=False),
        sa.Column("attendance_date", sa.Date(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="present"),
        sa.Column("remarks", sa.String(length=255), nullable=True),
        sa.Column("marked_by", sa.String(length=64), nullable=True),
        sa.Column("tenant_id", sa.Integer(), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.UniqueConstraint("tenant_id", "student_id", "attendance_date", name="uq_attendance_tenant_student_date"),
    )
    op.create_index("ix_attendance_records_tenant_id", "attendance_records", ["tenant_id"])
    op.create_index("ix_attendance_records_date", "attendance_records", ["attendance_date"])

    op.create_table(
        "fee_invoices",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("invoice_no", sa.String(length=64), nullable=False, unique=True),
        sa.Column("student_id", sa.Integer(), sa.ForeignKey("students.id", ondelete="CASCADE"), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("paid_amount", sa.Numeric(12, 2), nullable=False, server_default="0.00"),
        sa.Column("due_date", sa.Date(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="pending"),
        sa.Column("notes", sa.String(length=255), nullable=True),
        sa.Column("tenant_id", sa.Integer(), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
    )
    op.create_index("ix_fee_invoices_tenant_id", "fee_invoices", ["tenant_id"])
    op.create_index("ix_fee_invoices_student_id", "fee_invoices", ["student_id"])

    op.create_table(
        "grade_records",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("student_id", sa.Integer(), sa.ForeignKey("students.id", ondelete="CASCADE"), nullable=False),
        sa.Column("subject", sa.String(length=100), nullable=False),
        sa.Column("term", sa.String(length=64), nullable=False, server_default="Term 1"),
        sa.Column("score", sa.Numeric(6, 2), nullable=False),
        sa.Column("max_score", sa.Numeric(6, 2), nullable=False, server_default="100.00"),
        sa.Column("teacher_comment", sa.Text(), nullable=True),
        sa.Column("tenant_id", sa.Integer(), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
    )
    op.create_index("ix_grade_records_tenant_id", "grade_records", ["tenant_id"])
    op.create_index("ix_grade_records_student_id", "grade_records", ["student_id"])


def downgrade() -> None:
    op.drop_table("grade_records")
    op.drop_table("fee_invoices")
    op.drop_table("attendance_records")
    op.drop_table("staff")
    op.drop_index("ix_students_grade", table_name="students")
    op.drop_index("ix_students_tenant_id", table_name="students")
    op.drop_constraint("uq_students_tenant_roll_no", "students", type_="unique")
