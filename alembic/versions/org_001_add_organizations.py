"""Team/Organization accounts: organizations + organization_members

Revision ID: org_001_add_organizations
Revises: users_005_bonus_claimed
Create Date: 2026-08-03

Shared credits and shared compound libraries for teams (e.g. university labs).
Reuses credit_accounts/compound_library unchanged via the `org:{org_id}`
account-id convention (both tables key on a bare VARCHAR user_id with no FK
constraint to users — see credits_001_quantum_credits.py /
compound_library_001_add_compound_library.py).
"""
from alembic import op
from sqlalchemy import text


revision = "org_001_add_organizations"
down_revision = "users_005_bonus_claimed"
branch_labels = None
depends_on = None


def upgrade() -> None:
    conn = op.get_bind()

    conn.execute(text("""
        CREATE TABLE IF NOT EXISTS organizations (
            id             VARCHAR(36)  PRIMARY KEY,
            name           VARCHAR(256) NOT NULL,
            owner_user_id  VARCHAR(255) NOT NULL,
            created_at     TIMESTAMPTZ  NOT NULL DEFAULT NOW()
        )
    """))

    conn.execute(text("""
        CREATE TABLE IF NOT EXISTS organization_members (
            id         SERIAL PRIMARY KEY,
            org_id     VARCHAR(36)  NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            user_id    VARCHAR(255) NOT NULL,
            role       VARCHAR(20)  NOT NULL DEFAULT 'member',
            joined_at  TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
            UNIQUE(org_id, user_id)
        )
    """))
    conn.execute(text("""
        CREATE INDEX IF NOT EXISTS idx_org_members_user
        ON organization_members (user_id)
    """))


def downgrade() -> None:
    conn = op.get_bind()
    conn.execute(text("DROP TABLE IF EXISTS organization_members"))
    conn.execute(text("DROP TABLE IF EXISTS organizations"))
