"""User theme/language/notification preferences: user_preferences

Revision ID: user_preferences_001
Revises: client_llm_credentials_001
Create Date: 2026-08-09

Brings api/db/models.py::UserPreferences to a working state — the model
previously lived at api/db/models/user_preferences.py, a sibling directory
shadowed by api/db/models.py under Python's import resolution (a plain
module and a same-named package can't coexist), so it was never importable
and this table never existed. See GET/PUT /preferences (api/routes/preferences.py).
"""
from alembic import op
from sqlalchemy import text


revision = "user_preferences_001"
down_revision = "client_llm_credentials_001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    conn = op.get_bind()

    conn.execute(text("""
        CREATE TABLE IF NOT EXISTS user_preferences (
            id                    SERIAL PRIMARY KEY,
            user_id               INTEGER NOT NULL UNIQUE REFERENCES users(id),
            theme                 VARCHAR(20) NOT NULL DEFAULT 'system',
            language              VARCHAR(10) NOT NULL DEFAULT 'en',
            email_notifications   BOOLEAN NOT NULL DEFAULT TRUE,
            job_completion_alerts BOOLEAN NOT NULL DEFAULT TRUE,
            security_alerts       BOOLEAN NOT NULL DEFAULT TRUE,
            billing_notifications BOOLEAN NOT NULL DEFAULT TRUE,
            ui_settings           JSON,
            created_at            TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            updated_at            TIMESTAMPTZ NOT NULL DEFAULT NOW()
        )
    """))
    conn.execute(text("""
        CREATE INDEX IF NOT EXISTS ix_user_preferences_user_id
        ON user_preferences (user_id)
    """))


def downgrade() -> None:
    conn = op.get_bind()
    conn.execute(text("DROP TABLE IF EXISTS user_preferences"))
