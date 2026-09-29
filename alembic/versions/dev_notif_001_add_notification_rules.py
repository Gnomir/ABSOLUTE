"""Add developer_notification_rules table

Revision ID: dev_notif_001
Revises: partner_apps_001
Create Date: 2026-09-30

K-443 (30.09.2026, follow-up architectural review after K-442):
api/routes/developer.py's Alert Rules API (POST/GET /developer/
notifications, DELETE/PUT .../{id}) stored every rule in a bare
module-level Python dict (_NOTIFICATION_RULES), same pattern as
K-442's _PARTNER_APPS -- never a database table, lost on every
process restart and split across gunicorn workers in production.
Publicly announced in the platform's own changelog ("Alert Rules
(Notification) API").
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = 'dev_notif_001'
down_revision = 'partner_apps_001'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE IF NOT EXISTS developer_notification_rules (
            id              VARCHAR(16)  PRIMARY KEY,
            user_id         VARCHAR(255) NOT NULL,
            trigger_type    VARCHAR(20)  NOT NULL,
            threshold       DOUBLE PRECISION NOT NULL,
            channel         VARCHAR(10)  NOT NULL,
            destination     VARCHAR(500) NOT NULL,
            enabled         BOOLEAN      NOT NULL DEFAULT TRUE,
            created_at      TIMESTAMPTZ  NOT NULL DEFAULT NOW()
        )
    """)
    op.execute(
        "CREATE INDEX IF NOT EXISTS idx_notif_rules_user_id ON developer_notification_rules (user_id)")


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS developer_notification_rules")
