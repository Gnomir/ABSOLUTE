"""Add amplitude/amplitude_saturated/amplitude_note columns to unified_pipeline_jobs

Revision ID: unified_pipeline_amplitude_001
Revises: credit_packages_002
Create Date: 2026-09-23

K-399 (23.09.2026, audit/findings/K.md): score_and_enrich_compounds()
(api/routes/pharma_discovery.py, shared by the standalone Discovery
Pipeline AND the Unified 9-stage pipeline) computes DiscoveryResult.
amplitude_note -- an honest disclosure that the O(1) amplitude oracle
term saturates near 1.0 for realistic qubit counts and therefore does
not discriminate between compounds, so real ranking comes entirely from
the Lipinski/Veber descriptor terms. The standalone Discovery Pipeline
surfaces this to callers (api/routes/pharma_discovery.py). The Unified
pipeline (api/utils/unified_pipeline_jobs.py) computed the same
DiscoveryResult but never read amplitude/amplitude_saturated/
amplitude_note back off it -- no column existed to store them. This
migration only adds the missing columns; the code fix (api/utils/
unified_pipeline_jobs.py, api/routes/pharma_unified_pipeline.py,
medicine-portal's UnifiedJob type) ships alongside it.
"""
from alembic import op
from sqlalchemy import text


revision = "unified_pipeline_amplitude_001"
down_revision = "credit_packages_002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    conn = op.get_bind()
    conn.execute(text("""
        ALTER TABLE unified_pipeline_jobs
        ADD COLUMN IF NOT EXISTS amplitude DOUBLE PRECISION
    """))
    conn.execute(text("""
        ALTER TABLE unified_pipeline_jobs
        ADD COLUMN IF NOT EXISTS amplitude_saturated BOOLEAN
    """))
    conn.execute(text("""
        ALTER TABLE unified_pipeline_jobs
        ADD COLUMN IF NOT EXISTS amplitude_note TEXT
    """))


def downgrade() -> None:
    conn = op.get_bind()
    conn.execute(text("""
        ALTER TABLE unified_pipeline_jobs
        DROP COLUMN IF EXISTS amplitude
    """))
    conn.execute(text("""
        ALTER TABLE unified_pipeline_jobs
        DROP COLUMN IF EXISTS amplitude_saturated
    """))
    conn.execute(text("""
        ALTER TABLE unified_pipeline_jobs
        DROP COLUMN IF EXISTS amplitude_note
    """))
