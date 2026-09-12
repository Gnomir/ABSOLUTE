"""Batch Grover Pre-Filter: structural_filter_alert column (K-265)

Revision ID: prefilter_structural_filter_001
Revises: prefilter_run_introspection_001
Create Date: 2026-09-12

K-265 (12.09.2026, audit/findings/K.md): a researcher can choose any of
RDKit's 11 real, named FilterCatalogs (PAINS/BRENK/NIH/ZINC/ChEMBL-*) as
the structural signal shown on each Stage-2 survivor -- stored separately
from the fixed pains_smarts_alert (which always reports PAINS
specifically, for backward compatibility with K-259/K-263 callers).
"""
from alembic import op
from sqlalchemy import text


revision = "prefilter_structural_filter_001"
down_revision = "prefilter_run_introspection_001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    conn = op.get_bind()
    conn.execute(text("""
        ALTER TABLE prefilter_results
            ADD COLUMN IF NOT EXISTS structural_filter_alert JSON
    """))


def downgrade() -> None:
    conn = op.get_bind()
    conn.execute(text("""
        ALTER TABLE prefilter_results DROP COLUMN IF EXISTS structural_filter_alert
    """))
