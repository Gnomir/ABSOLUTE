"""INNO-003: Immutable Security Audit Ledger

Revision ID: security_audit_001
Revises: param_config_001
Create Date: 2026-05-20

Append-only security event ledger with SHA-256 chain linking.
Supports EU AI Act Article 12 transparency requirements.

Table: security_audit_log
  - SHA-256 chain: previous_hash → entry_hash
  - event_type enum: threat_detected | coalition_activated | heal_completed |
                     audit_run | manual_trigger | system_startup | rate_limit_hit
  - 5 indexes for fast queries by event_type / actor_id / created_at / severity / entry_hash
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = 'security_audit_001'
down_revision = 'param_config_001'
branch_labels = None
depends_on = None


def _table_exists(conn, name: str) -> bool:
    return conn.execute(
        sa.text(
            "SELECT COUNT(*) FROM information_schema.tables "
            "WHERE table_name = :n"
        ),
        {"n": name},
    ).scalar() > 0


def upgrade() -> None:
    conn = op.get_bind()

    if not _table_exists(conn, "security_audit_log"):
        op.create_table(
            "security_audit_log",
            sa.Column("id",            postgresql.UUID(as_uuid=True), primary_key=True),
            sa.Column("previous_hash", sa.String(64),  nullable=False),
            sa.Column("entry_hash",    sa.String(64),  nullable=False),
            sa.Column("event_type",    sa.String(32),  nullable=False),
            sa.Column("actor_id",      sa.String(256), nullable=False),
            sa.Column("resource_id",   sa.String(256), nullable=True),
            sa.Column("severity",      sa.String(16),  nullable=False, server_default="INFO"),
            sa.Column("threat_score",  sa.Float(),     nullable=True),
            sa.Column("alliance",      sa.String(64),  nullable=True),
            sa.Column("verdict",       sa.String(64),  nullable=True),
            sa.Column("details",       postgresql.JSONB(), nullable=True),
            sa.Column("ts_ns",         sa.BigInteger(), nullable=False),
            sa.Column("created_at",    sa.DateTime(timezone=True),
                      server_default=sa.func.now(), nullable=False),
        )

    # Idempotent index creation
    _ensure_index(conn, "ix_audit_log_event_type",  "security_audit_log", ["event_type"])
    _ensure_index(conn, "ix_audit_log_actor_id",    "security_audit_log", ["actor_id"])
    _ensure_index(conn, "ix_audit_log_created_at",  "security_audit_log", ["created_at"])
    _ensure_index(conn, "ix_audit_log_severity",    "security_audit_log", ["severity"])
    _ensure_index(conn, "ix_audit_log_entry_hash",  "security_audit_log", ["entry_hash"],
                  unique=True)


def downgrade() -> None:
    conn = op.get_bind()
    if _table_exists(conn, "security_audit_log"):
        op.drop_table("security_audit_log")


def _ensure_index(conn, name: str, table: str, columns: list,
                  unique: bool = False) -> None:
    exists = conn.execute(
        sa.text(
            "SELECT COUNT(*) FROM pg_indexes "
            "WHERE tablename = :t AND indexname = :n"
        ),
        {"t": table, "n": name},
    ).scalar() > 0
    if not exists:
        op.create_index(name, table, columns, unique=unique)
