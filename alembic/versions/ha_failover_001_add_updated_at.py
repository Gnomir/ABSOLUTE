"""Add updated_at to licenses/users/module_results for last-write-wins reconciliation

Revision ID: ha_failover_001
Revises: engine_pref_002_add_wasm_unlimited
Create Date: 2026-09-19

K-328 (19.09.2026, audit/findings/K.md): the planned Postgres -> local
SQLite failover mirror needs a real "last modified" timestamp on every
mirrored table to do last-write-wins reconciliation after an outage.
Subscription already has updated_at (api/db/models.py:386); License and
User had none at all, and ModuleResult only had created_at -- without
this column, there is no way to tell whether a row changed locally during
an outage or in Postgres before it, which is exactly the comparison
last-write-wins needs. Nullable + server_default=NOW() so existing rows
get a real value immediately, not NULL.
"""
from alembic import op
from sqlalchemy import text


revision = "ha_failover_001"
down_revision = "engine_pref_002_add_wasm_unlimited"
branch_labels = None
depends_on = None


def upgrade() -> None:
    conn = op.get_bind()
    conn.execute(text("""
        ALTER TABLE licenses
        ADD COLUMN IF NOT EXISTS updated_at TIMESTAMP WITH TIME ZONE
        DEFAULT NOW()
    """))
    conn.execute(text("""
        ALTER TABLE users
        ADD COLUMN IF NOT EXISTS updated_at TIMESTAMP WITH TIME ZONE
        DEFAULT NOW()
    """))
    conn.execute(text("""
        ALTER TABLE module_results
        ADD COLUMN IF NOT EXISTS updated_at TIMESTAMP WITH TIME ZONE
        DEFAULT NOW()
    """))


def downgrade() -> None:
    conn = op.get_bind()
    for table in ("licenses", "users", "module_results"):
        conn.execute(text(f"""
            ALTER TABLE {table}
            DROP COLUMN IF EXISTS updated_at
        """))
