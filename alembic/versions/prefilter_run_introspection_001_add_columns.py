"""Batch Grover Pre-Filter: run-introspection columns (audit hash + rejection log)

Revision ID: prefilter_run_introspection_001
Revises: prefilter_smarts_pains_001
Create Date: 2026-09-12

K-261/K-262 (12.09.2026, audit/findings/K.md): adapted from
13.04-20.04/filter/ЖУРНАЛ АУДИТУ.md §3/§4 best practices --
`audit_hash` (SHA-256 reproducibility fingerprint of a run's parameters +
top results, adapted from відсів-салоєд.md::prefilter_engine_v2.py::
_generate_run_id) and `rejection_log` (a bounded, opt-in per-compound
{stage, reason} list, adapted from про-фільтер=новий.md's rejection_details
logging), both additive/nullable -- neither changes any existing
accept/reject behavior of the cascade.
"""
from alembic import op
from sqlalchemy import text


revision = "prefilter_run_introspection_001"
down_revision = "prefilter_smarts_pains_001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    conn = op.get_bind()
    conn.execute(text("""
        ALTER TABLE prefilter_jobs
            ADD COLUMN IF NOT EXISTS audit_hash TEXT
    """))
    conn.execute(text("""
        ALTER TABLE prefilter_jobs
            ADD COLUMN IF NOT EXISTS rejection_log JSON
    """))


def downgrade() -> None:
    conn = op.get_bind()
    conn.execute(text("""
        ALTER TABLE prefilter_jobs DROP COLUMN IF EXISTS rejection_log
    """))
    conn.execute(text("""
        ALTER TABLE prefilter_jobs DROP COLUMN IF EXISTS audit_hash
    """))
