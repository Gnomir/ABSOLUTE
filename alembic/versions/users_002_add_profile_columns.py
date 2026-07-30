"""users: add full_name and company profile columns

Revision ID: users_002_profile
Revises: users_001_add_phone_verified
Create Date: 2026-05-08
"""
from alembic import op
import sqlalchemy as sa

revision = 'users_002_profile'
down_revision = 'users_001_add_phone_verified'
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table('users') as batch_op:
        batch_op.add_column(sa.Column('full_name', sa.String(128), nullable=True))
        batch_op.add_column(sa.Column('company', sa.String(128), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table('users') as batch_op:
        batch_op.drop_column('company')
        batch_op.drop_column('full_name')
