"""create business tables for PostgreSQL migration

Revision ID: business_001_initial
Revises: charity_alloc_001
Create Date: 2026-04-23 04:30:00.000000

This migration creates all business tables required for the PostgreSQL
migration, replacing the development-time schema initialization in
business/db_handler.py with production-ready Alembic migrations.

Tables created:
- customers: Customer accounts with subscription tracking
- usage_logs: API usage tracking with customer association
- billing: Billing records with payment status
- charity_allocations: 60% ZSU donation tracking (if not exists)
- missions: Mission logs for quantum computations
- verification_logs: Verification results with mission association

Indexes created:
- idx_usage_customer: Fast lookup by customer_id
- idx_usage_timestamp: Time-range queries on usage
- idx_billing_customer: Customer billing history
- idx_mission: Verification logs by mission
- idx_verification_timestamp: Time-range queries on verifications
"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'business_001_initial'
down_revision = 'charity_alloc_001'
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Create all business tables with PostgreSQL-compatible syntax."""

    # 1. Create customers table
    op.create_table(
        'customers',
        sa.Column('id', sa.Integer(), sa.Identity(), primary_key=True),
        sa.Column('customer_id', sa.String(length=255),
                  unique=True, nullable=False),
        sa.Column('company_name', sa.String(length=255), nullable=False),
        sa.Column('contact_email', sa.String(length=255), nullable=False),
        sa.Column('plan_type', sa.String(length=50), server_default='beta'),
        sa.Column('monthly_revenue', sa.Float(), server_default='0.0'),
        sa.Column('created_at', sa.DateTime(timezone=True),
                  server_default=sa.func.now()),
        sa.Column('status', sa.String(length=50), server_default='active'),
    )

    # 2. Create usage_logs table
    op.create_table(
        'usage_logs',
        sa.Column('id', sa.Integer(), sa.Identity(), primary_key=True),
        sa.Column('customer_id', sa.String(length=255), nullable=False),
        sa.Column('endpoint', sa.String(length=255), nullable=False),
        sa.Column('qubit_count', sa.Integer(), nullable=False),
        sa.Column('computation_time', sa.Float(), nullable=False),
        sa.Column('timestamp', sa.DateTime(timezone=True),
                  server_default=sa.func.now()),
        sa.ForeignKeyConstraint(['customer_id'], ['customers.customer_id'], ),
    )

    # 3. Create billing table
    op.create_table(
        'billing',
        sa.Column('id', sa.Integer(), sa.Identity(), primary_key=True),
        sa.Column('customer_id', sa.String(length=255), nullable=False),
        sa.Column('amount', sa.Float(), nullable=False),
        sa.Column('currency', sa.String(length=10), server_default='USD'),
        sa.Column('billing_period', sa.String(length=50), nullable=False),
        sa.Column('paid', sa.Boolean(), server_default='false'),
        sa.Column('created_at', sa.DateTime(timezone=True),
                  server_default=sa.func.now()),
        sa.ForeignKeyConstraint(['customer_id'], ['customers.customer_id'], ),
    )

    # 4. Create charity_allocations table (if not exists from previous migration)
    # Use inspector to check — try/except aborts the PG transaction on duplicate table
    conn = op.get_bind()
    if not conn.dialect.has_table(conn, 'charity_allocations'):
        op.create_table(
            'charity_allocations',
            sa.Column('id', sa.Integer(), sa.Identity(), primary_key=True),
            sa.Column('total_revenue', sa.Float(), nullable=False),
            sa.Column('charity_amount', sa.Float(), nullable=False),
            sa.Column('charity_percent', sa.Float(), server_default='0.60'),
            sa.Column('charity_fund', sa.String(length=255),
                      server_default='Come Back Alive Foundation'),
            sa.Column('allocation_date', sa.DateTime(
                timezone=True), server_default=sa.func.now()),
        )

    # 5. Create missions table
    op.create_table(
        'missions',
        sa.Column('id', sa.Integer(), sa.Identity(), primary_key=True),
        sa.Column('mission_id', sa.String(length=255),
                  unique=True, nullable=False),
        sa.Column('qubits', sa.Integer(), nullable=False),
        sa.Column('target_count', sa.Integer(), nullable=False),
        sa.Column('timestamp', sa.String(length=50), nullable=False),
        sa.Column('status', sa.String(length=50), server_default='running'),
    )

    # 6. Create verification_logs table
    op.create_table(
        'verification_logs',
        sa.Column('id', sa.Integer(), sa.Identity(), primary_key=True),
        sa.Column('mission_id', sa.String(length=255), nullable=False),
        sa.Column('agent_name', sa.String(length=255), nullable=False),
        sa.Column('probability', sa.Float(), nullable=True),
        sa.Column('shadow_amplitude', sa.Float(), nullable=True),
        sa.Column('light_amplitude', sa.Float(), nullable=True),
        sa.Column('unitarity_verified', sa.Boolean(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True),
                  server_default=sa.func.now()),
        sa.ForeignKeyConstraint(['mission_id'], ['missions.mission_id'], ),
    )

    # Create indexes for query optimization

    # Usage logs indexes
    op.create_index('idx_usage_customer', 'usage_logs', ['customer_id'])
    op.create_index('idx_usage_timestamp', 'usage_logs', ['timestamp'])

    # Billing index
    op.create_index('idx_billing_customer', 'billing', ['customer_id'])

    # Verification logs indexes
    op.create_index('idx_mission', 'verification_logs', ['mission_id'])
    op.create_index('idx_verification_timestamp',
                    'verification_logs', ['created_at'])

    # Charity allocation index (if table was created in this migration, not by charity_alloc_001)
    conn = op.get_bind()
    existing = conn.dialect.get_indexes(conn, 'charity_allocations')
    existing_names = {idx['name'] for idx in existing}
    if 'idx_charity_allocation_date' not in existing_names:
        op.create_index('idx_charity_allocation_date',
                        'charity_allocations', ['allocation_date'])


def downgrade() -> None:
    """Drop all business tables and indexes in reverse dependency order."""
    # Drop indexes first
    op.drop_index('idx_verification_timestamp', table_name='verification_logs')
    op.drop_index('idx_mission', table_name='verification_logs')
    op.drop_index('idx_billing_customer', table_name='billing')
    op.drop_index('idx_usage_timestamp', table_name='usage_logs')
    op.drop_index('idx_usage_customer', table_name='usage_logs')

    # Try to drop charity index (may not exist if table from charity_alloc_001)
    try:
        op.drop_index('idx_charity_allocation_date',
                      table_name='charity_allocations')
    except Exception:
        pass

    # Drop tables in reverse dependency order
    op.drop_table('verification_logs')
    op.drop_table('missions')
    op.drop_table('charity_allocations')
    op.drop_table('billing')
    op.drop_table('usage_logs')
    op.drop_table('customers')
