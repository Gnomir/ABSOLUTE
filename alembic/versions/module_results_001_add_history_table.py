"""add module_results history table

Revision ID: module_results_001
Revises: merge_001_consolidate_heads
Create Date: 2026-05-09

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID

revision = 'module_results_001'
down_revision = ('identity_001', 'merge_001_consolidate_heads', 'users_002_profile')
branch_labels = None
depends_on = None


def upgrade() -> None:
    from sqlalchemy import text
    conn = op.get_bind()
    exists = conn.execute(text(
        "SELECT EXISTS (SELECT FROM information_schema.tables "
        "WHERE table_schema='public' AND table_name='module_results')"
    )).scalar()
    if exists:
        return

    op.create_table(
        'module_results',
        sa.Column('id', UUID(as_uuid=True), primary_key=True),
        sa.Column('user_id', sa.String(255), nullable=False),
        sa.Column('module', sa.String(50), nullable=False),
        sa.Column('operation', sa.String(100), nullable=False),
        sa.Column('label', sa.String(255), nullable=True),
        sa.Column('params', sa.JSON, nullable=True),
        sa.Column('result', sa.JSON, nullable=True),
        sa.Column('amplitude', sa.Float, nullable=True),
        sa.Column('certainty', sa.Float, nullable=True),
        sa.Column('engine', sa.String(50), nullable=True),
        sa.Column('qubits', sa.Integer, nullable=True),
        sa.Column('compute_ms', sa.Float, nullable=True),
        sa.Column('verified', sa.Boolean, default=False),
        sa.Column('cert_id', sa.String(255), nullable=True),
        sa.Column('starred', sa.Boolean, server_default='false'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index('ix_module_results_user_module', 'module_results', ['user_id', 'module'])
    op.create_index('ix_module_results_user_created', 'module_results', ['user_id', 'created_at'])
    op.create_index('ix_module_results_module', 'module_results', ['module'])
    op.create_index('ix_module_results_user_id', 'module_results', ['user_id'])


def downgrade() -> None:
    op.drop_table('module_results')
