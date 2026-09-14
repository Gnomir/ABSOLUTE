"""Batch Grover Pre-Filter: Precognition pre-sample columns

Revision ID: prefilter_precognition_001
Revises: prefilter_eu_ai_act_001
Create Date: 2026-09-15

K-281 (15.09.2026, audit/findings/K.md, partner: "спробуємо підключити
прекогнішен до пре-фільтра"): opt-in phi-equidistant pre-sample
(core/precognition_sampling.py, same real O(1)/O(sqrt(N)) technique
already used by api/routes/pharma_discovery.py's ADMET path) applied
to the raw candidate list BEFORE Stage -1, for researchers who
explicitly choose approximate/representative screening over exhaustive
screening on very large libraries. Off by default, never silently
applied -- same pattern as cascade_depth (K-265). These two columns
disclose honestly whether it ran and what the real pre-sample total
was, mirroring how eu_ai_act_certificate/rejection_log are additive,
nullable audit fields.
"""
from alembic import op
from sqlalchemy import text


revision = "prefilter_precognition_001"
down_revision = "prefilter_eu_ai_act_001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    conn = op.get_bind()
    conn.execute(text("""
        ALTER TABLE prefilter_jobs
            ADD COLUMN IF NOT EXISTS precognition_applied BOOLEAN
    """))
    conn.execute(text("""
        ALTER TABLE prefilter_jobs
            ADD COLUMN IF NOT EXISTS precognition_original_total INTEGER
    """))


def downgrade() -> None:
    conn = op.get_bind()
    conn.execute(text("""
        ALTER TABLE prefilter_jobs DROP COLUMN IF EXISTS precognition_original_total
    """))
    conn.execute(text("""
        ALTER TABLE prefilter_jobs DROP COLUMN IF EXISTS precognition_applied
    """))
