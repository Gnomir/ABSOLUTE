"""users: add training_consent for AI agent opt-in learning

Revision ID: users_004_training_consent
Revises: users_003_totp
Create Date: 2026-08-03

Explicit, persistent, client-controlled flag: does this user allow their
Lab Assistant agent sessions (api/utils/lab_agent.py) to be copied into the
agent_training_examples corpus (see agent_training_001 migration)? Defaults
to FALSE (opt-in, not opt-out) — no session content is ever collected
unless the client has explicitly turned this on via
PUT /auth/training-consent (api/routes/auth.py).
"""
from alembic import op
import sqlalchemy as sa

revision = 'users_004_training_consent'
down_revision = 'users_003_totp'
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table('users') as batch_op:
        batch_op.add_column(
            sa.Column(
                'training_consent',
                sa.Boolean(),
                nullable=False,
                server_default='false',
            )
        )


def downgrade() -> None:
    with op.batch_alter_table('users') as batch_op:
        batch_op.drop_column('training_consent')
