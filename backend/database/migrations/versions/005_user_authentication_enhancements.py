"""Enhance users table with username, is_active, and authentication indexes

Revision ID: 005_user_authentication_enhancements
Revises: 004_create_activity_logs
Create Date: 2026-10-22
"""

from typing import Sequence, Union
import re
from alembic import op
import sqlalchemy as sa
from sqlalchemy.engine.reflection import Inspector

revision: str = "005_user_authentication_enhancements"
down_revision: Union[str, None] = "004_create_activity_logs"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = Inspector.from_engine(bind)
    existing_cols = {col["name"] for col in inspector.get_columns("users")}

    # Add username column if missing
    if "username" not in existing_cols:
        op.add_column("users", sa.Column("username", sa.String(length=100), nullable=True))

    # Add is_active column if missing
    if "is_active" not in existing_cols:
        op.add_column(
            "users",
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("1")),
        )

    # Populate unique usernames for existing users where username is null or empty
    connection = op.get_bind()
    users_data = connection.execute(sa.text("SELECT user_id, email, full_name FROM users")).fetchall()
    
    used_usernames = set()
    for row in users_data:
        uid = row[0]
        email = row[1] or ""
        
        # Derive username base from email prefix
        prefix = email.split("@")[0].lower() if "@" in email else f"user_{uid}"
        # Keep alphanumeric and underscores
        clean_prefix = re.sub(r"[^a-z0-9_]", "_", prefix).strip("_")
        if not clean_prefix:
            clean_prefix = f"user_{uid}"
            
        candidate = clean_prefix
        counter = 1
        while candidate in used_usernames:
            candidate = f"{clean_prefix}_{counter}"
            counter += 1
            
        used_usernames.add(candidate)
        connection.execute(
            sa.text("UPDATE users SET username = :username WHERE user_id = :uid AND (username IS NULL OR username = '')"),
            {"username": candidate, "uid": uid},
        )

    # Ensure indices
    existing_indexes = {idx["name"] for idx in inspector.get_indexes("users")}
    if "ix_users_username" not in existing_indexes:
        try:
            op.create_index("ix_users_username", "users", ["username"], unique=True)
        except Exception:
            pass

    if "ix_users_is_active" not in existing_indexes:
        try:
            op.create_index("ix_users_is_active", "users", ["is_active"], unique=False)
        except Exception:
            pass


def downgrade() -> None:
    bind = op.get_bind()
    inspector = Inspector.from_engine(bind)
    existing_cols = {col["name"] for col in inspector.get_columns("users")}

    if "username" in existing_cols:
        try:
            op.drop_index("ix_users_username", table_name="users")
        except Exception:
            pass
        op.drop_column("users", "username")

    if "is_active" in existing_cols:
        try:
            op.drop_index("ix_users_is_active", table_name="users")
        except Exception:
            pass
        op.drop_column("users", "is_active")
