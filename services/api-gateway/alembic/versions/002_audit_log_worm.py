"""002 — Create audit_log table with WORM enforcement (M1-T4).

Creates the append-only audit_log table and revokes UPDATE/DELETE
privileges from the application DB user (chronoscope_app), making it
a genuine write-once-read-many log at the database level.

Revision ID: 002_audit_log_worm
Revises: 001_initial
Create Date: 2024-01-02 00:00:00.000000
"""

from typing import Sequence, Union
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
from alembic import op

revision: str = "002_audit_log_worm"
down_revision: Union[str, None] = "001_initial"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_APP_ROLE = "chronoscope_app"


def upgrade() -> None:
    """Create audit_log table and enforce WORM at DB level."""
    op.create_table(
        "audit_log",
        sa.Column("id", postgresql.UUID(as_uuid=False), primary_key=True),
        sa.Column("actor_id", sa.String(36), nullable=True),
        sa.Column("actor_email", sa.String(255), nullable=True),
        sa.Column("action", sa.String(100), nullable=False),
        sa.Column("resource_type", sa.String(100), nullable=True),
        sa.Column("resource_id", sa.String(36), nullable=True),
        sa.Column("request_hash", sa.String(64), nullable=True),
        sa.Column("detail", sa.Text, nullable=True),
        sa.Column(
            "timestamp",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index("ix_audit_log_action", "audit_log", ["action"])
    op.create_index("ix_audit_log_resource_id", "audit_log", ["resource_id"])
    op.create_index("ix_audit_log_timestamp", "audit_log", ["timestamp"])

    # WORM enforcement: revoke UPDATE and DELETE from the app role.
    # The superuser / migration role retains these (for ops emergencies only,
    # with a separate audit trail at the Postgres level via pg_audit).
    op.execute(f"GRANT INSERT, SELECT ON audit_log TO {_APP_ROLE};")
    op.execute(f"REVOKE UPDATE, DELETE ON audit_log FROM {_APP_ROLE};")


def downgrade() -> None:
    """Restore UPDATE/DELETE and drop audit_log table."""
    op.execute(f"GRANT UPDATE, DELETE ON audit_log TO {_APP_ROLE};")
    op.drop_table("audit_log")
