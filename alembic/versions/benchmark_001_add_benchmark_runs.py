"""add benchmark_runs table

Revision ID: benchmark_001
Revises: module_results_001
Create Date: 2026-05-11

Stores engine benchmark results (Native Rust vs WASM) for historical
analysis and performance regression tracking.
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID

revision = 'benchmark_001'
down_revision = 'module_results_001'
branch_labels = None
depends_on = None


def upgrade() -> None:
    from sqlalchemy import text
    conn = op.get_bind()
    exists = conn.execute(text(
        "SELECT EXISTS (SELECT FROM information_schema.tables "
        "WHERE table_schema='public' AND table_name='benchmark_runs')"
    )).scalar()
    if exists:
        return

    op.create_table(
        'benchmark_runs',
        sa.Column('id', UUID(as_uuid=True), primary_key=True),
        sa.Column('run_type', sa.String(20), nullable=False, server_default='quick'),
        sa.Column('triggered_by', sa.String(50), nullable=False, server_default='api'),
        # Rust Native
        sa.Column('rust_avg_ops', sa.Float, nullable=True),
        sa.Column('rust_peak_ops', sa.Float, nullable=True),
        sa.Column('rust_avg_ms', sa.Float, nullable=True),
        sa.Column('rust_status', sa.String(20), nullable=False, server_default='ok'),
        # WASM Log-Scalar
        sa.Column('wasm_avg_ops', sa.Float, nullable=True),
        sa.Column('wasm_peak_ops', sa.Float, nullable=True),
        sa.Column('wasm_avg_ms', sa.Float, nullable=True),
        sa.Column('wasm_status', sa.String(20), nullable=False, server_default='ok'),
        # WASM Unlimited
        sa.Column('wasm3_avg_ops', sa.Float, nullable=True),
        sa.Column('wasm3_status', sa.String(20), nullable=False, server_default='ok'),
        # Speedup
        sa.Column('speedup_avg', sa.Float, nullable=True),
        sa.Column('speedup_peak', sa.Float, nullable=True),
        # Test parameters
        sa.Column('qubits', sa.Integer, nullable=False, server_default='1000'),
        sa.Column('batch_size', sa.Integer, nullable=False, server_default='1'),
        sa.Column('iterations', sa.Integer, nullable=False, server_default='100'),
        # Unitarity
        sa.Column('unitarity_rust_pass', sa.Boolean, nullable=True),
        sa.Column('unitarity_wasm_pass', sa.Boolean, nullable=True),
        sa.Column('unitarity_rust_error', sa.Float, nullable=True),
        sa.Column('unitarity_wasm_error', sa.Float, nullable=True),
        # Total time
        sa.Column('elapsed_s', sa.Float, nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index('ix_benchmark_runs_created_at', 'benchmark_runs', ['created_at'])
    op.create_index('ix_benchmark_runs_run_type', 'benchmark_runs', ['run_type'])


def downgrade() -> None:
    op.drop_index('ix_benchmark_runs_run_type', table_name='benchmark_runs')
    op.drop_index('ix_benchmark_runs_created_at', table_name='benchmark_runs')
    op.drop_table('benchmark_runs')
