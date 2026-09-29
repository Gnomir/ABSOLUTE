"""Add developer_settings table

Revision ID: dev_settings_001
Revises: dev_ratelimit_001
Create Date: 2026-09-30

K-447 (30.09.2026, follow-up architectural review after K-442):
api/routes/developer.py's GET/PUT /developer/settings stored every
user's preferences in a bare module-level Python dict
(_DEVELOPER_SETTINGS), same pattern as K-442's _PARTNER_APPS -- lost on
every process restart and split across gunicorn workers in production.
"""
from alembic import op
import sqlalchemy as sa

revision = 'dev_settings_001'
down_revision = 'dev_ratelimit_001'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE IF NOT EXISTS developer_settings (
            user_id                 VARCHAR(255) PRIMARY KEY,
            notification_email      VARCHAR(200) NOT NULL DEFAULT '',
            default_engine          VARCHAR(20)  NOT NULL DEFAULT 'auto',
            timezone                VARCHAR(50)  NOT NULL DEFAULT 'UTC',
            webhook_retry_count     INTEGER      NOT NULL DEFAULT 3,
            key_expiry_alert_days   INTEGER      NOT NULL DEFAULT 7,
            rate_limit_alert_pct    INTEGER      NOT NULL DEFAULT 80,
            updated_at              TIMESTAMPTZ  NOT NULL DEFAULT NOW()
        )
    """)


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS developer_settings")
