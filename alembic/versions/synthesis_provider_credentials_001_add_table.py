"""Add synthesis_provider_credentials table for BYOK lab-provider API keys.

K-197 (01.09.2026, audit/findings/K.md): the Synthesis Executor stub
(core/synthesis_executor.py) previously only checked a single global,
server-wide STRATEOS_API_KEY/EMERALD_API_KEY env var -- no way for an
individual lab/scientist account to plug in their OWN Strateos/Emerald
credential. Partner (01.09.2026): "API постачальника - це і є
лабораторії в яких працюють науковці. Для них потрібно створити поле
для апі. Якщо не має то апі наше" -- each account should be able to
register their own provider key; if they haven't, fall back to the
platform's own (env-var) key.

Same shape as client_llm_credentials (client_llm_credentials_001) --
provider is restricted to {strateos, emerald} at the application layer
(core/synthesis_executor.py's _VALID_PROVIDERS), not by a DB constraint,
matching that table's own convention.

Revision ID: synthesis_provider_credentials_001
Revises: vqe_jobs_001
Create Date: 2026-09-01
"""

from alembic import op

revision = 'synthesis_provider_credentials_001'
down_revision = 'vqe_jobs_001'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE IF NOT EXISTS synthesis_provider_credentials (
            id               SERIAL PRIMARY KEY,
            account_id       VARCHAR(128) NOT NULL,
            provider         VARCHAR(32)  NOT NULL,
            encrypted_key    TEXT         NOT NULL,
            key_last4        VARCHAR(8)   NOT NULL,
            is_active        BOOLEAN      NOT NULL DEFAULT TRUE,
            created_at       TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
            updated_at       TIMESTAMPTZ  NOT NULL DEFAULT NOW()
        )
    """)
    op.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS idx_synthesis_cred_account_provider "
        "ON synthesis_provider_credentials (account_id, provider)"
    )


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS synthesis_provider_credentials")
