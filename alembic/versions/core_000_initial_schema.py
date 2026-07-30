"""core: initial schema — users, licenses, compute_jobs, subscriptions, invoices

Revision ID: core_000_initial_schema
Revises:
Create Date: 2026-05-01

Creates the five core application tables that all subsequent migrations
depend on (column additions, index changes, etc.).

Idempotent: each table is created only if it does not already exist, so
this migration is safe to apply against databases that were bootstrapped
via initialize_database() or manual DDL.

Table state reflects the INITIAL schema — before any column-addition
migrations run:
  - licenses: no LicenseV2 columns (added by licenses_001_add_v2_columns)
  - subscriptions: no amount_cents (added by licenses_001_add_v2_columns)
  - users: no phone_verified (added by users_001_add_phone_verified)
  - licenses.max_qubits: INTEGER (converted to BIGINT by licenses_002_bigint_qubits)
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import text

revision = 'core_000_initial_schema'
down_revision = None
branch_labels = None
depends_on = None


def _exists(conn, table_name: str) -> bool:
    """Return True if table already exists in public schema."""
    result = conn.execute(text(
        "SELECT EXISTS ("
        "  SELECT FROM information_schema.tables"
        "  WHERE table_schema = 'public'"
        "  AND table_name = :t"
        ")"
    ), {"t": table_name})
    return bool(result.scalar())


def upgrade() -> None:
    conn = op.get_bind()

    # ── 1. users ──────────────────────────────────────────────────────────────
    if not _exists(conn, 'users'):
        op.create_table(
            'users',
            sa.Column('id', sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column('email', sa.String(255), unique=True, nullable=False),
            sa.Column('password_hash', sa.String(255), nullable=False),
            sa.Column('phone', sa.String(20), nullable=True),
            sa.Column('two_factor_enabled', sa.Boolean(), server_default='false'),
            sa.Column('two_factor_secret', sa.String(64), nullable=True),
            sa.Column('role', sa.String(20), server_default='user'),
            sa.Column('is_active', sa.Boolean(), server_default='true'),
            sa.Column('created_at', sa.DateTime(timezone=True),
                      server_default=sa.func.now()),
            sa.Column('last_login_at', sa.DateTime(timezone=True), nullable=True),
        )
        op.create_index('idx_users_email', 'users', ['email'])
    else:
        print('  ⚠  users table already exists, skipping')

    # ── 2. licenses ───────────────────────────────────────────────────────────
    # NOTE: LicenseV2 columns added by licenses_001_add_v2_columns.
    #       max_qubits promoted to BIGINT by licenses_002_bigint_qubits.
    if not _exists(conn, 'licenses'):
        op.create_table(
            'licenses',
            sa.Column('id', sa.Uuid(as_uuid=True), primary_key=True,
                      server_default=sa.text('gen_random_uuid()')),
            sa.Column('license_key', sa.String(64), unique=True, nullable=False),
            sa.Column('user_id', sa.String(255), nullable=True),
            sa.Column('plan_type', sa.String(50), nullable=False,
                      server_default='free'),
            sa.Column('status', sa.String(20), nullable=False,
                      server_default='active'),
            sa.Column('max_qubits', sa.Integer(), nullable=False,
                      server_default='1023'),
            sa.Column('max_jobs_per_day', sa.Integer(), nullable=False,
                      server_default='10'),
            sa.Column('created_at', sa.DateTime(timezone=True),
                      server_default=sa.func.now()),
            sa.Column('expires_at', sa.DateTime(timezone=True), nullable=True),
            sa.Column('last_validated_at', sa.DateTime(timezone=True),
                      nullable=True),
        )
        op.create_index('idx_licenses_user_id', 'licenses', ['user_id'])
        op.create_index('idx_licenses_status', 'licenses', ['status'])
        op.create_index('idx_licenses_license_key', 'licenses', ['license_key'])
    else:
        print('  ⚠  licenses table already exists, skipping')

    # ── 3. subscriptions ─────────────────────────────────────────────────────
    # NOTE: amount_cents column added by licenses_001_add_v2_columns.
    if not _exists(conn, 'subscriptions'):
        op.create_table(
            'subscriptions',
            sa.Column('id', sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column('user_id', sa.String(255), nullable=False),
            sa.Column('stripe_subscription_id', sa.String(255), unique=True,
                      nullable=True),
            sa.Column('stripe_customer_id', sa.String(255), nullable=True),
            sa.Column('plan', sa.String(50), nullable=False,
                      server_default='free'),
            sa.Column('billing_cycle', sa.String(20), server_default='monthly'),
            sa.Column('status', sa.String(50), server_default='active'),
            sa.Column('current_period_start', sa.DateTime(timezone=True),
                      nullable=True),
            sa.Column('current_period_end', sa.DateTime(timezone=True),
                      nullable=True),
            sa.Column('cancel_at_period_end', sa.Boolean(),
                      server_default='false'),
            sa.Column('created_at', sa.DateTime(timezone=True),
                      server_default=sa.func.now()),
            sa.Column('updated_at', sa.DateTime(timezone=True),
                      server_default=sa.func.now()),
        )
        op.create_index('idx_subscriptions_user_id', 'subscriptions', ['user_id'])
        op.create_index('idx_subscriptions_stripe_id', 'subscriptions',
                        ['stripe_subscription_id'])
        op.create_index('idx_subscriptions_status', 'subscriptions', ['status'])
    else:
        print('  ⚠  subscriptions table already exists, skipping')

    # ── 4. invoices ───────────────────────────────────────────────────────────
    if not _exists(conn, 'invoices'):
        op.create_table(
            'invoices',
            sa.Column('id', sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column('subscription_id', sa.Integer(),
                      sa.ForeignKey('subscriptions.id'), nullable=False),
            sa.Column('user_id', sa.String(255), nullable=False),
            sa.Column('stripe_invoice_id', sa.String(255), unique=True,
                      nullable=True),
            sa.Column('stripe_payment_intent_id', sa.String(255), nullable=True),
            sa.Column('amount', sa.Integer(), nullable=False),
            sa.Column('currency', sa.String(3), server_default='usd'),
            sa.Column('status', sa.String(20), server_default='pending'),
            sa.Column('paid_at', sa.DateTime(timezone=True), nullable=True),
            sa.Column('created_at', sa.DateTime(timezone=True),
                      server_default=sa.func.now()),
            sa.Column('invoice_url', sa.String(500), nullable=True),
        )
        op.create_index('idx_invoices_user_id', 'invoices', ['user_id'])
        op.create_index('idx_invoices_subscription_id', 'invoices',
                        ['subscription_id'])
        op.create_index('idx_invoices_status', 'invoices', ['status'])
    else:
        print('  ⚠  invoices table already exists, skipping')

    # ── 5. compute_jobs ───────────────────────────────────────────────────────
    if not _exists(conn, 'compute_jobs'):
        op.create_table(
            'compute_jobs',
            sa.Column('id', sa.Uuid(as_uuid=True), primary_key=True,
                      server_default=sa.text('gen_random_uuid()')),
            sa.Column('user_id', sa.String(255), nullable=False),
            sa.Column('license_key', sa.String(64), nullable=True),
            sa.Column('problem_type', sa.String(100), nullable=False),
            sa.Column('qubit_count', sa.Integer(), nullable=False),
            sa.Column('algorithm_params', sa.JSON(), nullable=True),
            sa.Column('engine_used', sa.String(50), nullable=True),
            sa.Column('performance_priority', sa.String(20),
                      server_default='balanced'),
            sa.Column('status', sa.String(50), nullable=False,
                      server_default='queued'),
            sa.Column('results', sa.JSON(), nullable=True),
            sa.Column('execution_time_ms', sa.Float(), nullable=True),
            sa.Column('ops_per_sec', sa.Float(), nullable=True),
            sa.Column('progress', sa.Integer(), server_default='0'),
            sa.Column('created_at', sa.DateTime(timezone=True),
                      server_default=sa.func.now()),
            sa.Column('started_at', sa.DateTime(timezone=True), nullable=True),
            sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
            sa.Column('error_message', sa.Text(), nullable=True),
        )
        op.create_index('idx_jobs_user_id', 'compute_jobs', ['user_id'])
        op.create_index('idx_jobs_status', 'compute_jobs', ['status'])
        op.create_index('idx_jobs_created_at', 'compute_jobs', ['created_at'])
        op.create_index('idx_jobs_license_key', 'compute_jobs', ['license_key'])
    else:
        print('  ⚠  compute_jobs table already exists, skipping')


def downgrade() -> None:
    op.drop_table('compute_jobs')
    op.drop_table('invoices')
    op.drop_table('subscriptions')
    op.drop_table('licenses')
    op.drop_table('users')
