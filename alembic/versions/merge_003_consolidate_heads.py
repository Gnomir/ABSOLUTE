"""Merge client_llm_credentials_001, engine_pref_001, users_005_bonus_claimed heads

Revision ID: merge_003_consolidate_heads
Revises: client_llm_credentials_001, engine_pref_001_add_engine_preferences, users_005_bonus_claimed
Create Date: 2026-08-15

This is a merge migration — no schema changes.
Found 2026-08-15 while adding lab_chat_sessions_001: same recurring failure
mode merge_001/merge_002 already fixed twice before (3 heads, then 2) — three
more independent branches had diverged again with no migration depending on
another. The live database's alembic_version table only carried one of the
three stamps (notification_alerts_001, itself downstream of
client_llm_credentials_001's sibling chain), while all three branches'
actual schema changes were already present in the live DB (client_llm_
credentials and engine_preferences tables, users.training_consent_bonus_
claimed column) — applied out-of-band via direct SQL, same pattern already
documented for the credits tables, just never re-consolidated in the
migration graph itself. Consolidates back to a single head so the next
migration (lab_chat_sessions_001) has one unambiguous parent.
"""
from alembic import op

revision = 'merge_003_consolidate_heads'
down_revision = ('client_llm_credentials_001', 'engine_pref_001_add_engine_preferences', 'users_005_bonus_claimed')
branch_labels = None
depends_on = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
