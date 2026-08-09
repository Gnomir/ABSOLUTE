"""Dedup columns for scheduled low-balance / subscription-expiry email alerts

Revision ID: notification_alerts_001
Revises: user_preferences_001
Create Date: 2026-08-09

Supports api/utils/notification_scheduler.py:
- credit_accounts.low_balance_alerted_at: cooldown timestamp — the scheduled
  job re-alerts a still-low balance at most once per 7 days, not every run.
- subscriptions.expiry_alerted_for: stores the exact current_period_end value
  already alerted for. Self-resetting: any renewal changes current_period_end,
  so the next expiry naturally re-arms the alert with no extra bookkeeping.
"""
from alembic import op
from sqlalchemy import text


revision = "notification_alerts_001"
down_revision = "user_preferences_001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    conn = op.get_bind()
    conn.execute(text("""
        ALTER TABLE credit_accounts
        ADD COLUMN IF NOT EXISTS low_balance_alerted_at TIMESTAMPTZ
    """))
    conn.execute(text("""
        ALTER TABLE subscriptions
        ADD COLUMN IF NOT EXISTS expiry_alerted_for TIMESTAMPTZ
    """))


def downgrade() -> None:
    conn = op.get_bind()
    conn.execute(text("ALTER TABLE credit_accounts DROP COLUMN IF EXISTS low_balance_alerted_at"))
    conn.execute(text("ALTER TABLE subscriptions DROP COLUMN IF EXISTS expiry_alerted_for"))
