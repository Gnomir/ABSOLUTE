"""Batch Grover Pre-Filter: Computation Integrity Receipt column

Revision ID: prefilter_integrity_receipt_001
Revises: dev_settings_001
Create Date: 2026-10-08

K-467 (08.10.2026, audit/findings/K.md): opt-in-by-default receipt
attached to a completed prefilter job, combining
core/reproducibility_receipt.py's existing SHA-256 input/output hash
with core/amplitude_unitarity_canary.py's (K-465) hardware/numerical
integrity canary delta captured during that specific job's run. Same
additive/nullable pattern already used by
prefilter_eu_ai_act_001_add_column.py for eu_ai_act_certificate --
does not change any existing accept/reject cascade behavior.
"""
from alembic import op
from sqlalchemy import text


revision = "prefilter_integrity_receipt_001"
down_revision = "dev_settings_001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    conn = op.get_bind()
    conn.execute(text("""
        ALTER TABLE prefilter_jobs
            ADD COLUMN IF NOT EXISTS integrity_receipt JSON
    """))


def downgrade() -> None:
    conn = op.get_bind()
    conn.execute(text("""
        ALTER TABLE prefilter_jobs DROP COLUMN IF EXISTS integrity_receipt
    """))
