"""Merge lab_chat_sessions_001 and notification_alerts_001 heads

Revision ID: merge_004_consolidate_heads
Revises: lab_chat_sessions_001, notification_alerts_001
Create Date: 2026-08-19

This is a merge migration -- no schema changes.

Found 2026-08-19 while committing lab_chat_sessions_001 (written 2026-08-15,
sat uncommitted): that migration's own down_revision points only to
merge_003_consolidate_heads, but notification_alerts_001 (merged into the
codebase separately, commit 7c57710) was never folded into that merge --
`alembic heads` showed 2 divergent heads again, same recurring failure mode
merge_001/002/003 already fixed. Both branches' schema changes are
independent (lab_chat_sessions vs notification-alert dedup columns), so this
is a pure graph consolidation, not a data migration.
"""
from alembic import op

revision = 'merge_004_consolidate_heads'
down_revision = ('lab_chat_sessions_001', 'notification_alerts_001')
branch_labels = None
depends_on = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
