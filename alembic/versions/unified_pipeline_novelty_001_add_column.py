"""Add novelty_score column to unified_pipeline_results

Revision ID: unified_pipeline_novelty_001
Revises: unified_pipeline_001
Create Date: 2026-09-18

K-296 (16.09.2026, audit/findings/K.md): novelty_score (core/
approved_drug_novelty.py -- 1 - max Tanimoto similarity to any of 2111
known approved drugs) was wired into api/routes/pharma_discovery.py's
shared score_and_enrich_compounds() and INTO the standalone Discovery
Pipeline's response, but the K-294 unified_pipeline_results table (and
api/utils/unified_pipeline_jobs.py's INSERT/SELECT) predates K-296 and
never carried this column -- found live-checking the unified pipeline's
own response shape before a follow-up live-verification run. This
migration only adds the missing column; the code fix (api/utils/
unified_pipeline_jobs.py) ships alongside it.
"""
from alembic import op
from sqlalchemy import text


revision = "unified_pipeline_novelty_001"
down_revision = "unified_pipeline_001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    conn = op.get_bind()
    conn.execute(text("""
        ALTER TABLE unified_pipeline_results
        ADD COLUMN IF NOT EXISTS novelty_score DOUBLE PRECISION
    """))


def downgrade() -> None:
    conn = op.get_bind()
    conn.execute(text("""
        ALTER TABLE unified_pipeline_results
        DROP COLUMN IF EXISTS novelty_score
    """))
