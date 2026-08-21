"""Synthesis executor job tracker: synthesis_jobs

Revision ID: synthesis_jobs_001
Revises: merge_004_consolidate_heads
Create Date: 2026-08-21

Tracks worklist-export jobs created by core/synthesis_executor.py (a STUB --
no real Strateos/Emerald Cloud Lab client exists yet, see that module's
docstring). Same shape/index convention as screening_jobs
(alembic/versions/screening_jobs_001_add_table.py), plus fields specific to
this stub: provider, n_skipped_no_smiles, provider_configured.
"""
from alembic import op
from sqlalchemy import text


revision = "synthesis_jobs_001"
down_revision = "merge_004_consolidate_heads"
branch_labels = None
depends_on = None


def upgrade() -> None:
    conn = op.get_bind()

    conn.execute(text("""
        CREATE TABLE IF NOT EXISTS synthesis_jobs (
            id                      VARCHAR(36)  PRIMARY KEY,
            account_id              VARCHAR(255) NOT NULL,
            provider                VARCHAR(20)  NOT NULL,
            status                  VARCHAR(20)  NOT NULL DEFAULT 'queued',
            worklist                TEXT         NOT NULL,
            n_entries               INT          NOT NULL,
            n_skipped_no_smiles     INT          NOT NULL DEFAULT 0,
            provider_configured     BOOLEAN      NOT NULL DEFAULT FALSE,
            reproducibility_receipt TEXT,
            callback_url            TEXT,
            created_at              TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
            updated_at              TIMESTAMPTZ  NOT NULL DEFAULT NOW()
        )
    """))
    conn.execute(text("""
        CREATE INDEX IF NOT EXISTS idx_synthesis_jobs_account
        ON synthesis_jobs (account_id, created_at DESC)
    """))


def downgrade() -> None:
    conn = op.get_bind()
    conn.execute(text("DROP TABLE IF EXISTS synthesis_jobs"))
