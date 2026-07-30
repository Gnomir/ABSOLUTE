"""users: add phone_verified column

Revision ID: users_001_add_phone_verified
Revises: licenses_001_add_v2_columns
Create Date: 2026-04-30

Adds phone_verified flag to the users table so the /auth/verify-phone
endpoint can persist verification state to PostgreSQL (replaces the
per-process SQLite ALTER TABLE workaround).
"""
from alembic import op
import sqlalchemy as sa

revision = 'users_001_add_phone_verified'
down_revision = 'licenses_001_add_v2_columns'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        'users',
        sa.Column(
            'phone_verified',
            sa.Boolean(),
            nullable=False,
            server_default='false',
        ),
    )


def downgrade() -> None:
    op.drop_column('users', 'phone_verified')
