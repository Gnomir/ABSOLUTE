"""Add client_llm_credentials table for BYOK Lab Assistant.

Revision ID: client_llm_credentials_001
Revises: merge_002_consolidate_heads
Create Date: 2026-08-07
"""

from alembic import op

revision = 'client_llm_credentials_001'
down_revision = 'merge_002_consolidate_heads'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE IF NOT EXISTS client_llm_credentials (
            id               SERIAL PRIMARY KEY,
            user_id          VARCHAR(128) NOT NULL,
            provider         VARCHAR(32)  NOT NULL,
            encrypted_key    TEXT         NOT NULL,
            key_last4        VARCHAR(8)   NOT NULL,
            model_override   VARCHAR(128),
            is_active        BOOLEAN      NOT NULL DEFAULT TRUE,
            created_at       TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
            updated_at       TIMESTAMPTZ  NOT NULL DEFAULT NOW()
        )
    """)
    op.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS idx_client_llm_cred_user_provider "
        "ON client_llm_credentials (user_id, provider)"
    )


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS client_llm_credentials")
