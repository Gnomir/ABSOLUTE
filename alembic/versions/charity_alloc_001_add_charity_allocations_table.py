"""add charity_allocations table

Revision ID: charity_alloc_001
Revises: 
Create Date: 2026-04-22 22:13:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'charity_alloc_001'
down_revision = 'core_000_initial_schema'
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Create charity_allocations table for tracking 60% ZSU donations."""
    # Use raw SQL with IF NOT EXISTS to handle existing tables
    from sqlalchemy import text

    conn = op.get_bind()

    # Check if table already exists
    result = conn.execute(text("""
        SELECT EXISTS (
            SELECT FROM information_schema.tables 
            WHERE table_schema = 'public' 
            AND table_name = 'charity_allocations'
        )
    """))

    table_exists = result.scalar()

    if not table_exists:
        op.create_table(
            'charity_allocations',
            sa.Column('id', sa.Integer(), primary_key=True,
                      autoincrement=True),
            sa.Column('total_revenue', sa.Float(), nullable=False),
            sa.Column('charity_amount', sa.Float(), nullable=False),
            sa.Column('charity_percent', sa.Float(), server_default='0.60'),
            sa.Column('charity_fund', sa.String(length=255),
                      server_default='Come Back Alive Foundation'),
            sa.Column('allocation_date', sa.DateTime(
                timezone=True), server_default=sa.func.now()),
        )
        op.create_index('idx_charity_allocation_date',
                        'charity_allocations', ['allocation_date'])
    else:
        print("  ⚠️  charity_allocations table already exists, skipping")


def downgrade() -> None:
    """Remove charity_allocations table."""
    op.drop_index('idx_charity_allocation_date',
                  table_name='charity_allocations')
    op.drop_table('charity_allocations')
