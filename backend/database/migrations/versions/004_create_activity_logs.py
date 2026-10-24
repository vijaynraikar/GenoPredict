"""Add persistent activity_logs table for audit and event tracking

Revision ID: 004_create_activity_logs
Revises: 003_relational_genomic_files_and_variants
Create Date: 2026-10-20
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "004_create_activity_logs"
down_revision: Union[str, None] = "003_relational_genomic_files_and_variants"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "activity_logs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("activity_id", sa.String(length=64), nullable=False),
        sa.Column("lab_id", sa.Integer(), nullable=True),
        sa.Column("user_id", sa.Integer(), nullable=True),
        sa.Column("actor_email", sa.String(length=100), nullable=True),
        sa.Column("actor_name", sa.String(length=100), nullable=True),
        sa.Column("action_type", sa.String(length=100), nullable=False),
        sa.Column("entity_type", sa.String(length=50), nullable=True),
        sa.Column("entity_id", sa.String(length=100), nullable=True),
        sa.Column("patient_id", sa.String(length=50), nullable=True),
        sa.Column("case_id", sa.String(length=50), nullable=True),
        sa.Column("status", sa.String(length=30), nullable=False, server_default="SUCCESS"),
        sa.Column("error_category", sa.String(length=100), nullable=True),
        sa.Column("metadata_json", sa.Text(), nullable=True),
        sa.Column("ip_address", sa.String(length=50), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["lab_id"], ["laboratories.lab_id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.user_id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("activity_id"),
    )
    op.create_index(op.f("ix_activity_logs_activity_id"), "activity_logs", ["activity_id"], unique=True)
    op.create_index(op.f("ix_activity_logs_lab_id"), "activity_logs", ["lab_id"], unique=False)
    op.create_index(op.f("ix_activity_logs_user_id"), "activity_logs", ["user_id"], unique=False)
    op.create_index(op.f("ix_activity_logs_actor_email"), "activity_logs", ["actor_email"], unique=False)
    op.create_index(op.f("ix_activity_logs_action_type"), "activity_logs", ["action_type"], unique=False)
    op.create_index(op.f("ix_activity_logs_entity_type"), "activity_logs", ["entity_type"], unique=False)
    op.create_index(op.f("ix_activity_logs_entity_id"), "activity_logs", ["entity_id"], unique=False)
    op.create_index(op.f("ix_activity_logs_patient_id"), "activity_logs", ["patient_id"], unique=False)
    op.create_index(op.f("ix_activity_logs_case_id"), "activity_logs", ["case_id"], unique=False)
    op.create_index(op.f("ix_activity_logs_status"), "activity_logs", ["status"], unique=False)
    op.create_index(op.f("ix_activity_logs_created_at"), "activity_logs", ["created_at"], unique=False)
    op.create_index("idx_activity_logs_lab_time", "activity_logs", ["lab_id", "created_at"], unique=False)
    op.create_index("idx_activity_logs_action_time", "activity_logs", ["action_type", "created_at"], unique=False)
    op.create_index("idx_activity_logs_patient_case", "activity_logs", ["patient_id", "case_id"], unique=False)


def downgrade() -> None:
    op.drop_table("activity_logs")
