"""users: add backup_codes_hash for TOTP 2FA

Revision ID: users_003_totp
Revises: dialogue_001
Create Date: 2026-08-03

The users table has carried two_factor_enabled / two_factor_secret since
core_000_initial_schema.py, but nothing ever wrote to them — POST
/auth/2fa/totp/setup and POST /auth/2fa/verify (api/routes/auth.py) now
populate them. This migration adds the one column that was genuinely
missing: hashed single-use backup codes. totp secrets are only written to
two_factor_secret after the user confirms setup with a real code — until
then the pending secret lives in Redis (totp_pending:{user_id}, TTL 600s),
never in this table.
"""
from alembic import op
import sqlalchemy as sa

revision = 'users_003_totp'
down_revision = 'dialogue_001'
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table('users') as batch_op:
        batch_op.add_column(sa.Column('backup_codes_hash', sa.JSON(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table('users') as batch_op:
        batch_op.drop_column('backup_codes_hash')
