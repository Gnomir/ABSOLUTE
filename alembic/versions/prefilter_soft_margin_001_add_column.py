"""Add soft_margin_multiplier column to prefilter_results

Revision ID: prefilter_soft_margin_001
Revises: unified_pipeline_novelty_001
Create Date: 2026-09-18

K-298 (18.09.2026, audit/findings/K.md): Soft-Margin Gating -- an opt-in
continuous alternative to Stage 0's hard Lipinski cutoff (core/
zero_io_prefilter.py::soft_margin_multiplier). The real multiplier is
computed and applied to score_p in api/utils/prefilter_jobs.py, but the
prefilter_results table (and mark_completed/get_job's INSERT/SELECT)
predates this feature and never carried the column -- same class of gap
as unified_pipeline_novelty_001, found and fixed in the same pass this
time rather than after a live-verification surprise.
"""
from alembic import op
from sqlalchemy import text


revision = "prefilter_soft_margin_001"
down_revision = "unified_pipeline_novelty_001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    conn = op.get_bind()
    conn.execute(text("""
        ALTER TABLE prefilter_results
        ADD COLUMN IF NOT EXISTS soft_margin_multiplier DOUBLE PRECISION
    """))


def downgrade() -> None:
    conn = op.get_bind()
    conn.execute(text("""
        ALTER TABLE prefilter_results
        DROP COLUMN IF EXISTS soft_margin_multiplier
    """))
