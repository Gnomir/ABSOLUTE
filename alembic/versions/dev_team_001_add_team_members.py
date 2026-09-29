"""Add developer_team_members table

Revision ID: dev_team_001
Revises: dev_notif_001
Create Date: 2026-09-30

K-444 (30.09.2026, follow-up architectural review after K-442):
api/routes/developer.py's Team/Collaborators endpoints (GET/POST/DELETE/PUT
/developer/team*) stored every invite in a bare module-level Python dict
(_TEAM_MEMBERS), same pattern as K-442's _PARTNER_APPS -- lost on every
process restart and split across gunicorn workers in production.
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = 'dev_team_001'
down_revision = 'dev_notif_001'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE IF NOT EXISTS developer_team_members (
            id              VARCHAR(16)  PRIMARY KEY,
            owner_user_id   VARCHAR(255) NOT NULL,
            email           VARCHAR(200) NOT NULL,
            role            VARCHAR(20)  NOT NULL DEFAULT 'developer',
            note            VARCHAR(300) NOT NULL DEFAULT '',
            status          VARCHAR(20)  NOT NULL DEFAULT 'pending',
            invited_at      TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
            joined_at       TIMESTAMPTZ,
            UNIQUE (owner_user_id, email)
        )
    """)
    op.execute(
        "CREATE INDEX IF NOT EXISTS idx_team_members_owner ON developer_team_members (owner_user_id)")


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS developer_team_members")
