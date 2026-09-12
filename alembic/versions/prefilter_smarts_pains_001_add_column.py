"""Batch Grover Pre-Filter: real SMARTS-substructure PAINS alert column

Revision ID: prefilter_smarts_pains_001
Revises: prefilter_target_aware_001
Create Date: 2026-09-12

K-259 (12.09.2026, audit/findings/K.md): adds an ADDITIONAL, separate
signal alongside the existing pains_alert (property-based approximation,
api/routes/pharma.py::_pains_alert) -- the real RDKit FilterCatalog PAINS
check (480 real Baell & Holloway 2010 SMARTS patterns,
api/utils/cheminformatics.py::compute_smarts_pains_alert). Does not
replace or modify pains_alert's existing meaning anywhere it's already
used; a researcher can see both verdicts and judge disagreements
themselves (e.g. gefitinib: property-based flags it, real SMARTS does not).
"""
from alembic import op
from sqlalchemy import text


revision = "prefilter_smarts_pains_001"
down_revision = "prefilter_target_aware_001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    conn = op.get_bind()
    conn.execute(text("""
        ALTER TABLE prefilter_results
            ADD COLUMN IF NOT EXISTS pains_smarts_alert JSON
    """))


def downgrade() -> None:
    conn = op.get_bind()
    conn.execute(text("""
        ALTER TABLE prefilter_results DROP COLUMN IF EXISTS pains_smarts_alert
    """))
