"""Add patients and vcf_cases tables

Revision ID: 002_add_patients_and_vcf_cases
Revises: 001_initial_postgres_schema
Create Date: 2026-10-18
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "002_add_patients_and_vcf_cases"
down_revision: Union[str, None] = "001_initial_postgres_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Patients table
    op.create_table(
        "patients",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("patient_id", sa.String(length=50), nullable=False),
        sa.Column("lab_id", sa.Integer(), nullable=False),
        sa.Column("full_name", sa.String(length=150), nullable=False),
        sa.Column("dob", sa.String(length=20), nullable=True),
        sa.Column("age", sa.Integer(), nullable=True),
        sa.Column("gender", sa.String(length=30), nullable=True),
        sa.Column("clinical_indication", sa.Text(), nullable=False),
        sa.Column("symptoms_json", sa.Text(), nullable=True),
        sa.Column("family_history_json", sa.Text(), nullable=True),
        sa.Column("timeline_json", sa.Text(), nullable=True),
        sa.Column("sample_id", sa.String(length=50), nullable=True),
        sa.Column("accession_number", sa.String(length=50), nullable=True),
        sa.Column("default_vcf_name", sa.String(length=150), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["lab_id"], ["laboratories.lab_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("patient_id"),
    )
    op.create_index(op.f("ix_patients_patient_id"), "patients", ["patient_id"], unique=True)
    op.create_index(op.f("ix_patients_lab_id"), "patients", ["lab_id"], unique=False)
    op.create_index(op.f("ix_patients_sample_id"), "patients", ["sample_id"], unique=False)
    op.create_index(op.f("ix_patients_accession_number"), "patients", ["accession_number"], unique=False)
    op.create_index("idx_patients_lab_search", "patients", ["lab_id", "full_name"], unique=False)

    # VCF Cases table
    op.create_table(
        "vcf_cases",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("case_id", sa.String(length=50), nullable=False),
        sa.Column("patient_id", sa.String(length=50), nullable=False),
        sa.Column("lab_id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("vcf_filename", sa.String(length=255), nullable=False),
        sa.Column("file_storage_path", sa.String(length=500), nullable=True),
        sa.Column("file_hash_sha256", sa.String(length=64), nullable=True),
        sa.Column("file_size_bytes", sa.Integer(), nullable=True),
        sa.Column("reference_assembly", sa.String(length=50), nullable=False, server_default="GRCh38"),
        sa.Column("validation_status", sa.String(length=50), nullable=False, server_default="VALID"),
        sa.Column("analysis_status", sa.String(length=50), nullable=False, server_default="completed"),
        sa.Column("is_partial", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("total_variants", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("high_priority_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("standard_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("uncertain_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("conflict_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("summary_counts_json", sa.Text(), nullable=True),
        sa.Column("results_json", sa.Text(), nullable=True),
        sa.Column("evidence_sources_json", sa.Text(), nullable=True),
        sa.Column("manual_review_flags_json", sa.Text(), nullable=True),
        sa.Column("clinical_notes", sa.Text(), nullable=True),
        sa.Column("report_version", sa.String(length=50), nullable=False, server_default="1.0.0"),
        sa.Column("snapshot_json", sa.Text(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["patient_id"], ["patients.patient_id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["lab_id"], ["laboratories.lab_id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.user_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("case_id"),
    )
    op.create_index(op.f("ix_vcf_cases_case_id"), "vcf_cases", ["case_id"], unique=True)
    op.create_index(op.f("ix_vcf_cases_patient_id"), "vcf_cases", ["patient_id"], unique=False)
    op.create_index(op.f("ix_vcf_cases_lab_id"), "vcf_cases", ["lab_id"], unique=False)
    op.create_index(op.f("ix_vcf_cases_user_id"), "vcf_cases", ["user_id"], unique=False)
    op.create_index("idx_vcf_cases_lab_patient", "vcf_cases", ["lab_id", "patient_id"], unique=False)
    op.create_index("idx_vcf_cases_created", "vcf_cases", ["created_at"], unique=False)


def downgrade() -> None:
    op.drop_table("vcf_cases")
    op.drop_table("patients")
