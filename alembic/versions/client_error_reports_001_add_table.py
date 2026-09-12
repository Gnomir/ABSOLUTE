"""Add client_error_reports table for browser-side JS error reports.

K-227 (02.09.2026, audit/findings/K.md): partner wants a "натисни тут"
popup when a script hits an error, so users hitting non-obvious bugs
(wrong browser, missing extension, environment quirk) can report it the
moment it happens with real context attached. A global window.onerror /
unhandledrejection catcher in medicine-portal shows a modal offering to
send this report, or open the AI assistant with the same context
pre-filled (K-226's /assistant?q= mechanism, reused as-is) -- honest
scope: this is a real, durable report queue an admin reviews at
/admin/monitoring, not a live auto-fix pipeline.

Revision ID: client_error_reports_001
Revises: synthesis_provider_credentials_001
Create Date: 2026-09-02
"""

from alembic import op

revision = 'client_error_reports_001'
down_revision = 'synthesis_provider_credentials_001'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE IF NOT EXISTS client_error_reports (
            id             SERIAL PRIMARY KEY,
            user_id        VARCHAR(128) NOT NULL,
            page_url       VARCHAR(500),
            error_message  TEXT         NOT NULL,
            error_stack    TEXT,
            user_agent     VARCHAR(500),
            viewport       VARCHAR(32),
            user_note      TEXT,
            status         VARCHAR(20)  NOT NULL DEFAULT 'new',
            created_at     TIMESTAMPTZ  NOT NULL DEFAULT NOW()
        )
    """)
    op.execute(
        "CREATE INDEX IF NOT EXISTS idx_error_reports_user ON client_error_reports (user_id)"
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS idx_error_reports_created ON client_error_reports (created_at)"
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS idx_error_reports_status ON client_error_reports (status)"
    )


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS client_error_reports")
