"""users: add training_consent_bonus_claimed

Revision ID: users_005_bonus_claimed
Revises: free_trial_001
Create Date: 2026-08-03

Tracks whether the one-time credit bonus for opting into training_consent
(api/routes/auth.py::set_training_consent) has already been paid out, so
toggling consent off and back on doesn't re-earn it.
"""
from alembic import op
import sqlalchemy as sa

revision = 'users_005_bonus_claimed'
down_revision = 'free_trial_001'
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table('users') as batch_op:
        batch_op.add_column(
            sa.Column(
                'training_consent_bonus_claimed',
                sa.Boolean(),
                nullable=False,
                server_default='false',
            )
        )


def downgrade() -> None:
    with op.batch_alter_table('users') as batch_op:
        batch_op.drop_column('training_consent_bonus_claimed')
