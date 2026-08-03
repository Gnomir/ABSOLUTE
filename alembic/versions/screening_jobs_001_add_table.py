"""Async job queue for large compound-library screens: screening_jobs

Revision ID: screening_jobs_001
Revises: org_001_add_organizations
Create Date: 2026-08-03

job_id + polling (+ optional webhook on completion) — the root-cause fix
for the documented, physically-unreachable enterprise-tier screening
ceiling (MAX_PAYLOAD_SIZE=10MB caps inline /pharma/screen around
100-150K compounds). account_id follows the same `org:{id}` convention as
credit_accounts/compound_library (see org_001_add_organizations.py) — a
job submitted with an active X-Organization-Id context is owned by the
organization, not the individual submitter.
"""
from alembic import op
from sqlalchemy import text


revision = "screening_jobs_001"
down_revision = "org_001_add_organizations"
branch_labels = None
depends_on = None


def upgrade() -> None:
    conn = op.get_bind()

    conn.execute(text("""
        CREATE TABLE IF NOT EXISTS screening_jobs (
            id              VARCHAR(36)  PRIMARY KEY,
            account_id      VARCHAR(255) NOT NULL,
            status          VARCHAR(20)  NOT NULL DEFAULT 'queued',
            request_params  TEXT         NOT NULL,
            result          TEXT,
            error           TEXT,
            callback_url    TEXT,
            created_at      TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
            started_at      TIMESTAMPTZ,
            completed_at    TIMESTAMPTZ
        )
    """))
    conn.execute(text("""
        CREATE INDEX IF NOT EXISTS idx_screening_jobs_account
        ON screening_jobs (account_id, created_at DESC)
    """))


def downgrade() -> None:
    conn = op.get_bind()
    conn.execute(text("DROP TABLE IF EXISTS screening_jobs"))
