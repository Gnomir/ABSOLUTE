"""Batch Grover Pre-Filter cascade columns: funnel stats + delta_g

Revision ID: prefilter_cascade_001
Revises: prefilter_jobs_001
Create Date: 2026-09-11

K-253 (11.09.2026, audit/findings/K.md): wires K-250/K-251/K-252's
verified Zero-IO/Hilbert-Tree/Entropic-Tensor stages into K-249's
prefilter_jobs pipeline as a real 3-stage cascade (Zero-IO structural
gate -> Hilbert-Tree O(log N) score-bound pruning -> 3D Entropic
refinement), mirroring api/routes/pharma_cascade.py's own progressive-
narrowing design. Adds funnel transparency (how many candidates survived
each stage, not just the final count) and the real thermodynamic
delta_g_kcal_mol estimate the Entropic Tensor stage now computes.
"""
from alembic import op
from sqlalchemy import text


revision = "prefilter_cascade_001"
down_revision = "prefilter_jobs_001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    conn = op.get_bind()
    conn.execute(text("""
        ALTER TABLE prefilter_jobs
            ADD COLUMN IF NOT EXISTS stage0_survivors INTEGER,
            ADD COLUMN IF NOT EXISTS stage1_survivors INTEGER
    """))
    conn.execute(text("""
        ALTER TABLE prefilter_results
            ADD COLUMN IF NOT EXISTS delta_g_kcal_mol DOUBLE PRECISION
    """))


def downgrade() -> None:
    conn = op.get_bind()
    conn.execute(text("""
        ALTER TABLE prefilter_jobs
            DROP COLUMN IF EXISTS stage0_survivors,
            DROP COLUMN IF EXISTS stage1_survivors
    """))
    conn.execute(text("""
        ALTER TABLE prefilter_results DROP COLUMN IF EXISTS delta_g_kcal_mol
    """))
