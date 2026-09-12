"""Batch Grover Pre-Filter: optional Target-Aware Tanimoto boost column

Revision ID: prefilter_target_aware_001
Revises: prefilter_cascade_001
Create Date: 2026-09-12

K-257 (12.09.2026, audit/findings/K.md): adds the optional "Target-Aware
Tanimoto" boost -- a researcher-supplied set of known reference active
SMILES re-ranks Stage-2 survivors by max 2D Tanimoto similarity
(core/target_reference_screening.py::custom_reference_similarity_scores_batch,
real Morgan fingerprints, RDKit) blended into the final score. Off by
default (the researcher must supply reference actives to opt in) -- see
PR/K-257 for the full design rationale.
"""
from alembic import op
from sqlalchemy import text


revision = "prefilter_target_aware_001"
down_revision = "prefilter_cascade_001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    conn = op.get_bind()
    conn.execute(text("""
        ALTER TABLE prefilter_results
            ADD COLUMN IF NOT EXISTS target_similarity DOUBLE PRECISION
    """))


def downgrade() -> None:
    conn = op.get_bind()
    conn.execute(text("""
        ALTER TABLE prefilter_results DROP COLUMN IF EXISTS target_similarity
    """))
