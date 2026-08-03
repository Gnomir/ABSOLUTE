"""add free_trial_grants table — one free-trial credit grant per phone

Revision ID: free_trial_001
Revises: agent_training_001
Create Date: 2026-08-03

Anti-abuse for the free-tier Lab Assistant credits (api/routes/auth.py::
verify_phone). phone_normalized is the primary key deliberately — dedup is
enforced at the database level, not just in application logic, so a race
between two concurrent verify-phone calls for the same number can't grant
twice (the second INSERT simply fails the PK constraint).
"""
from alembic import op
import sqlalchemy as sa

revision = 'free_trial_001'
down_revision = 'agent_training_001'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'free_trial_grants',
        sa.Column('phone_normalized', sa.String(20), primary_key=True),
        sa.Column('user_id', sa.String(255), nullable=False),
        sa.Column('granted_at', sa.DateTime(timezone=True),
                  server_default=sa.func.now()),
    )


def downgrade() -> None:
    op.drop_table('free_trial_grants')
