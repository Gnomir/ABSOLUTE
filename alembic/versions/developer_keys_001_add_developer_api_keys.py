"""Add developer_api_keys table — Open AQOE Developer Platform Phase A

Revision ID: developer_keys_001
Revises: credits_001_quantum_credits
Create Date: 2026-05-17 00:00:00.000000
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = 'developer_keys_001'
down_revision = 'credits_001_quantum_credits'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE IF NOT EXISTS developer_api_keys (
            id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            user_id         VARCHAR(255) NOT NULL,
            key_prefix      VARCHAR(20)  NOT NULL,
            key_hash        VARCHAR(64)  NOT NULL UNIQUE,
            name            VARCHAR(100) NOT NULL DEFAULT 'Default Key',
            environment     VARCHAR(10)  NOT NULL DEFAULT 'live',
            tier            VARCHAR(20)  NOT NULL DEFAULT 'free',
            is_active       BOOLEAN      NOT NULL DEFAULT TRUE,
            rate_limit_per_min  INTEGER  NOT NULL DEFAULT 10,
            daily_call_limit    INTEGER  NOT NULL DEFAULT 1000,
            calls_today     INTEGER      NOT NULL DEFAULT 0,
            calls_total     BIGINT       NOT NULL DEFAULT 0,
            calls_today_reset_at TIMESTAMPTZ,
            ip_allowlist    JSONB,
            webhook_url     VARCHAR(500),
            webhook_secret  VARCHAR(64),
            last_used_at    TIMESTAMPTZ,
            expires_at      TIMESTAMPTZ,
            created_at      TIMESTAMPTZ  NOT NULL DEFAULT NOW()
        )
    """)
    op.execute(
        "CREATE INDEX IF NOT EXISTS idx_dev_keys_user_id    ON developer_api_keys (user_id)")
    op.execute(
        "CREATE INDEX IF NOT EXISTS idx_dev_keys_key_hash   ON developer_api_keys (key_hash)")
    op.execute(
        "CREATE INDEX IF NOT EXISTS idx_dev_keys_active     ON developer_api_keys (is_active)")
    op.execute(
        "CREATE INDEX IF NOT EXISTS idx_dev_keys_environment ON developer_api_keys (environment)")


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS developer_api_keys")
