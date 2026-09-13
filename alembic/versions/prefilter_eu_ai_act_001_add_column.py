"""Batch Grover Pre-Filter: EU AI Act Article 9 certification column

Revision ID: prefilter_eu_ai_act_001
Revises: prefilter_structural_filter_001
Create Date: 2026-09-14

K-276 (14.09.2026, audit/findings/K.md, Dissertation Recommendation
§9.4): opt-in EU AI Act Article 9 assessment/certificate for a
completed prefilter job, same infrastructure and pattern already used
by api/routes/pharma.py, pharma_cascade.py, pharma_chem.py,
pharma_discovery.py, universal_cascade.py (api/utils/eu_ai_act.py::
assess_article9/issue_certificate) -- additive/nullable, does not
change any existing accept/reject cascade behavior.
"""
from alembic import op
from sqlalchemy import text


revision = "prefilter_eu_ai_act_001"
down_revision = "prefilter_structural_filter_001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    conn = op.get_bind()
    conn.execute(text("""
        ALTER TABLE prefilter_jobs
            ADD COLUMN IF NOT EXISTS eu_ai_act_certificate JSON
    """))


def downgrade() -> None:
    conn = op.get_bind()
    conn.execute(text("""
        ALTER TABLE prefilter_jobs DROP COLUMN IF EXISTS eu_ai_act_certificate
    """))
