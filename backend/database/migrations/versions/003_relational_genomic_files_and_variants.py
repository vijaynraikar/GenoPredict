"""Add relational genomic_files, case_variants, and audit_logs tables

Revision ID: 003_relational_genomic_files_and_variants
Revises: 002_add_patients_and_vcf_cases
Create Date: 2026-10-20
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "003_relational_genomic_files_and_variants"
down_revision: Union[str, None] = "002_add_patients_and_vcf_cases"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Genomic Files table
    op.create_table(
        "genomic_files",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("file_id", sa.String(length=50), nullable=False),
        sa.Column("case_id", sa.String(length=50), nullable=True),
        sa.Column("patient_id", sa.String(length=50), nullable=True),
        sa.Column("lab_id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=True),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("file_storage_path", sa.String(length=500), nullable=False),
        sa.Column("file_format", sa.String(length=20), nullable=False, server_default="VCF"),
        sa.Column("file_size_bytes", sa.Integer(), nullable=False),
        sa.Column("file_hash_sha256", sa.String(length=64), nullable=False),
        sa.Column("reference_assembly", sa.String(length=50), nullable=False, server_default="GRCh38"),
        sa.Column("validation_status", sa.String(length=50), nullable=False, server_default="VALID"),
        sa.Column("is_orphaned", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["case_id"], ["vcf_cases.case_id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["patient_id"], ["patients.patient_id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["lab_id"], ["laboratories.lab_id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.user_id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("file_id"),
    )
    op.create_index(op.f("ix_genomic_files_file_id"), "genomic_files", ["file_id"], unique=True)
    op.create_index(op.f("ix_genomic_files_case_id"), "genomic_files", ["case_id"], unique=False)
    op.create_index(op.f("ix_genomic_files_patient_id"), "genomic_files", ["patient_id"], unique=False)
    op.create_index(op.f("ix_genomic_files_lab_id"), "genomic_files", ["lab_id"], unique=False)
    op.create_index(op.f("ix_genomic_files_user_id"), "genomic_files", ["user_id"], unique=False)
    op.create_index(op.f("ix_genomic_files_file_hash_sha256"), "genomic_files", ["file_hash_sha256"], unique=False)
    op.create_index("idx_genomic_files_lab_case", "genomic_files", ["lab_id", "case_id"], unique=False)

    # 2. Case Variants table
    op.create_table(
        "case_variants",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("variant_key", sa.String(length=100), nullable=True),
        sa.Column("case_id", sa.String(length=50), nullable=False),
        sa.Column("file_id", sa.Integer(), nullable=True),
        sa.Column("patient_id", sa.String(length=50), nullable=True),
        sa.Column("chromosome", sa.String(length=50), nullable=True),
        sa.Column("position", sa.Integer(), nullable=True),
        sa.Column("ref", sa.String(length=255), nullable=True),
        sa.Column("alt", sa.String(length=255), nullable=True),
        sa.Column("gene", sa.String(length=100), nullable=True),
        sa.Column("variant_name", sa.String(length=255), nullable=True),
        sa.Column("consequence", sa.String(length=100), nullable=True),
        sa.Column("zygosity", sa.String(length=50), nullable=True),
        sa.Column("clinical_significance", sa.String(length=100), nullable=True),
        sa.Column("clinvar_id", sa.String(length=50), nullable=True),
        sa.Column("clinvar_stars", sa.Integer(), nullable=True),
        sa.Column("priority_tier", sa.String(length=50), nullable=True),
        sa.Column("conflicting_evidence", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("acmg_rules_json", sa.Text(), nullable=True),
        sa.Column("evidence_json", sa.Text(), nullable=True),
        sa.Column("annotation_json", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["case_id"], ["vcf_cases.case_id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["file_id"], ["genomic_files.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["patient_id"], ["patients.patient_id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_case_variants_case_id"), "case_variants", ["case_id"], unique=False)
    op.create_index(op.f("ix_case_variants_file_id"), "case_variants", ["file_id"], unique=False)
    op.create_index(op.f("ix_case_variants_patient_id"), "case_variants", ["patient_id"], unique=False)
    op.create_index(op.f("ix_case_variants_gene"), "case_variants", ["gene"], unique=False)
    op.create_index(op.f("ix_case_variants_chromosome"), "case_variants", ["chromosome"], unique=False)
    op.create_index(op.f("ix_case_variants_position"), "case_variants", ["position"], unique=False)
    op.create_index(op.f("ix_case_variants_priority_tier"), "case_variants", ["priority_tier"], unique=False)
    op.create_index(op.f("ix_case_variants_clinical_significance"), "case_variants", ["clinical_significance"], unique=False)
    op.create_index(op.f("ix_case_variants_clinvar_id"), "case_variants", ["clinvar_id"], unique=False)
    op.create_index("idx_case_variants_case_gene", "case_variants", ["case_id", "gene"], unique=False)
    op.create_index("idx_case_variants_pos", "case_variants", ["chromosome", "position"], unique=False)

    # 3. Audit Logs table
    op.create_table(
        "audit_logs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("event_type", sa.String(length=100), nullable=False),
        sa.Column("entity_type", sa.String(length=50), nullable=False),
        sa.Column("entity_id", sa.String(length=100), nullable=True),
        sa.Column("lab_id", sa.Integer(), nullable=True),
        sa.Column("user_id", sa.Integer(), nullable=True),
        sa.Column("actor_email", sa.String(length=100), nullable=True),
        sa.Column("action_details_json", sa.Text(), nullable=True),
        sa.Column("ip_address", sa.String(length=50), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["lab_id"], ["laboratories.lab_id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.user_id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_audit_logs_event_type"), "audit_logs", ["event_type"], unique=False)
    op.create_index(op.f("ix_audit_logs_entity_type"), "audit_logs", ["entity_type"], unique=False)
    op.create_index(op.f("ix_audit_logs_entity_id"), "audit_logs", ["entity_id"], unique=False)
    op.create_index(op.f("ix_audit_logs_lab_id"), "audit_logs", ["lab_id"], unique=False)
    op.create_index(op.f("ix_audit_logs_user_id"), "audit_logs", ["user_id"], unique=False)
    op.create_index(op.f("ix_audit_logs_created_at"), "audit_logs", ["created_at"], unique=False)
    op.create_index("idx_audit_logs_event_time", "audit_logs", ["event_type", "created_at"], unique=False)


def downgrade() -> None:
    op.drop_table("audit_logs")
    op.drop_table("case_variants")
    op.drop_table("genomic_files")
