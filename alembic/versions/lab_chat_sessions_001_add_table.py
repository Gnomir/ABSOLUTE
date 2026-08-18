"""Add lab_chat_sessions table for durable, resumable Lab Assistant chats.

Revision ID: lab_chat_sessions_001
Revises: merge_003_consolidate_heads
Create Date: 2026-08-15

Lab Assistant sessions previously lived only in api/utils/lab_agent.py's
in-memory _SESSIONS dict, backed by a Redis copy with a 24h TTL. Both are
lost on every API container restart (a real, repeated event this same
session -- 6+ rebuilds), and Redis's TTL means even an untouched
conversation eventually vanishes on its own. Client requirement: a chat
should persist as a named, resumable entry in the account until the user
explicitly marks it done -- that needs the same durable system of record
(PostgreSQL) already used for everything else user-facing in this app,
not a cache with an expiry.
"""
from alembic import op

revision = 'lab_chat_sessions_001'
down_revision = 'merge_003_consolidate_heads'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE IF NOT EXISTS lab_chat_sessions (
            session_id       VARCHAR(36)  PRIMARY KEY,
            user_id          VARCHAR(128) NOT NULL,
            account_id       VARCHAR(128) NOT NULL,
            mode             VARCHAR(16)  NOT NULL,
            user_level       VARCHAR(16)  NOT NULL,
            title            VARCHAR(120),
            status           VARCHAR(16)  NOT NULL DEFAULT 'active',
            history          JSONB        NOT NULL DEFAULT '[]'::jsonb,
            total_turns      INTEGER      NOT NULL DEFAULT 0,
            error_count      INTEGER      NOT NULL DEFAULT 0,
            created_at       TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
            updated_at       TIMESTAMPTZ  NOT NULL DEFAULT NOW()
        )
    """)
    op.execute(
        "CREATE INDEX IF NOT EXISTS idx_lab_chat_sessions_user "
        "ON lab_chat_sessions (user_id, updated_at DESC)"
    )


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS lab_chat_sessions")
