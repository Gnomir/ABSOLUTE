"""Add developer_partner_applications table

Revision ID: partner_apps_001
Revises: unified_pipeline_amplitude_001
Create Date: 2026-09-30

K-442 (30.09.2026, site-wide adversarial-input audit): api/routes/
developer.py's partner-program endpoints (POST /developer/partners/apply,
GET .../status, GET /developer/partners, PUT .../review) stored every
application in a bare module-level Python dict (_PARTNER_APPS), never a
database table -- live-confirmed by reading the full endpoint chain, no
mock/test involved. Two real consequences: (1) every application is lost
on any process restart/redeploy (this project rebuilds the api container
routinely), and (2) production runs gunicorn with multiple workers
(docs/ARCHITECTURE.md) -- each worker has its OWN dict, so a partner's
application landing on one worker is invisible to an admin's review
request landing on another. This migration gives the feature the real
persistence its own changelog entry (cl-009 in developer.py) already
implies it has.
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = 'partner_apps_001'
down_revision = 'unified_pipeline_amplitude_001'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE IF NOT EXISTS developer_partner_applications (
            id                      VARCHAR(16)  PRIMARY KEY,
            user_id                 VARCHAR(255) NOT NULL UNIQUE,
            partner_tier            VARCHAR(20)  NOT NULL,
            company_name            VARCHAR(100) NOT NULL,
            website                 VARCHAR(500) NOT NULL,
            use_case                VARCHAR(1000) NOT NULL,
            estimated_monthly_calls INTEGER      NOT NULL DEFAULT 0,
            status                  VARCHAR(20)  NOT NULL DEFAULT 'pending',
            review_reason           VARCHAR(1000) NOT NULL DEFAULT '',
            benefits                JSONB        NOT NULL DEFAULT '[]',
            rev_share_pct           INTEGER      NOT NULL,
            created_at              TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
            reviewed_at             TIMESTAMPTZ
        )
    """)
    op.execute(
        "CREATE INDEX IF NOT EXISTS idx_partner_apps_user_id ON developer_partner_applications (user_id)")
    op.execute(
        "CREATE INDEX IF NOT EXISTS idx_partner_apps_status  ON developer_partner_applications (status)")


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS developer_partner_applications")
