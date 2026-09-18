"""Add K-301 ADMET ML columns to unified_pipeline_results

Revision ID: unified_pipeline_admet_ml_001
Revises: prefilter_soft_margin_001
Create Date: 2026-09-18

K-304 (18.09.2026, audit/findings/K.md): the exact same gap as K-296
follow-up (novelty_score), found during the pre-deployment audit --
K-301 wired real hERG/DILI/CNS ADMET ML fields (herg_risk_source,
p_herg_blocker, hepatotoxicity_risk, p_dili, bbb_class, p_bbb_plus)
into api/routes/pharma_discovery.py's shared score_and_enrich_
compounds(), which the unified pipeline also calls for its own Stage
7 -- but api/utils/unified_pipeline_jobs.py's INSERT/SELECT predates
K-301 and never carried these 6 columns, so unified-pipeline job
results silently dropped them on the DB round-trip. This migration
only adds the missing columns; the code fix (api/utils/
unified_pipeline_jobs.py) ships alongside it.
"""
from alembic import op
from sqlalchemy import text


revision = "unified_pipeline_admet_ml_001"
down_revision = "prefilter_soft_margin_001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    conn = op.get_bind()
    conn.execute(text("""
        ALTER TABLE unified_pipeline_results
        ADD COLUMN IF NOT EXISTS herg_risk_source VARCHAR(16)
    """))
    conn.execute(text("""
        ALTER TABLE unified_pipeline_results
        ADD COLUMN IF NOT EXISTS p_herg_blocker DOUBLE PRECISION
    """))
    conn.execute(text("""
        ALTER TABLE unified_pipeline_results
        ADD COLUMN IF NOT EXISTS hepatotoxicity_risk VARCHAR(16)
    """))
    conn.execute(text("""
        ALTER TABLE unified_pipeline_results
        ADD COLUMN IF NOT EXISTS p_dili DOUBLE PRECISION
    """))
    conn.execute(text("""
        ALTER TABLE unified_pipeline_results
        ADD COLUMN IF NOT EXISTS bbb_class VARCHAR(8)
    """))
    conn.execute(text("""
        ALTER TABLE unified_pipeline_results
        ADD COLUMN IF NOT EXISTS p_bbb_plus DOUBLE PRECISION
    """))


def downgrade() -> None:
    conn = op.get_bind()
    for col in ("herg_risk_source", "p_herg_blocker", "hepatotoxicity_risk",
                "p_dili", "bbb_class", "p_bbb_plus"):
        conn.execute(text(f"""
            ALTER TABLE unified_pipeline_results
            DROP COLUMN IF EXISTS {col}
        """))
