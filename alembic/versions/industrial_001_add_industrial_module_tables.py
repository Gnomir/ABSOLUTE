"""Add industrial module tables: configs, dashboard stats, parameter history, utilization metrics

Revision ID: industrial_001
Revises: module_results_001
Create Date: 2026-05-10
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = 'industrial_001'
down_revision = 'module_results_001'
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Create industrial_module_configs table with comprehensive parameter tracking."""
    op.create_table(
        'industrial_module_configs',
        sa.Column('id', sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column('user_id', sa.Integer(), sa.ForeignKey('users.id'), nullable=False, index=True),
        sa.Column('module', sa.String(50), nullable=False, index=True),
        sa.Column('endpoint', sa.String(100), nullable=False),
        sa.Column('job_id', sa.String(255), unique=True, nullable=True, index=True),
        sa.Column('status', sa.String(50), nullable=False, server_default='completed'),
        sa.Column('input_parameters', postgresql.JSON(), nullable=False),
        sa.Column('dataset_size', sa.BigInteger(), nullable=True),
        sa.Column('engine_type', sa.String(50), nullable=True),
        sa.Column('qubits_used', sa.BigInteger(), nullable=True),
        sa.Column('precision', sa.Integer(), nullable=True, server_default='20'),
        sa.Column('license_key', sa.String(64), nullable=True, index=True),
        sa.Column('license_tier', sa.String(50), nullable=True),
        sa.Column('license_restrictions', postgresql.JSON(), nullable=True),
        sa.Column('computation_time_ms', sa.Float(), nullable=True),
        sa.Column('memory_usage_mb', sa.Float(), nullable=True),
        sa.Column('throughput_ops', sa.Float(), nullable=True),
        sa.Column('cpu_usage_pct', sa.Float(), nullable=True),
        sa.Column('result_summary', postgresql.JSON(), nullable=True),
        sa.Column('output_count', sa.Integer(), nullable=True),
        sa.Column('success', sa.Boolean(), nullable=False, server_default='true'),
        sa.Column('error_message', sa.Text(), nullable=True),
        sa.Column('warning_count', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('project_name', sa.String(255), nullable=True, index=True),
        sa.Column('tags', postgresql.JSON(), nullable=True),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), index=True),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now()),
        sa.Index('ix_industrial_configs_user_module', 'user_id', 'module'),
        sa.Index('ix_industrial_configs_user_created', 'user_id', 'created_at'),
        sa.Index('ix_industrial_configs_status', 'status'),
        sa.Index('ix_industrial_configs_project', 'project_name'),
        sa.Index('ix_industrial_configs_license', 'license_key'),
    )

    """Create scientist_dashboard_stats table with comprehensive metrics."""
    op.create_table(
        'scientist_dashboard_stats',
        sa.Column('id', sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column('user_id', sa.Integer(), sa.ForeignKey('users.id'), unique=True, nullable=False, index=True),
        sa.Column('total_executions', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('total_computation_time_ms', sa.Float(), nullable=False, server_default='0.0'),
        sa.Column('total_items_processed', sa.BigInteger(), nullable=False, server_default='0'),
        sa.Column('success_rate', sa.Float(), nullable=False, server_default='100.0'),
        sa.Column('module_stats', postgresql.JSON(), nullable=True),
        sa.Column('engine_usage', postgresql.JSON(), nullable=True),
        sa.Column('daily_stats', postgresql.JSON(), nullable=True),
        sa.Column('avg_computation_time_ms', sa.Float(), nullable=True),
        sa.Column('peak_throughput_ops', sa.Float(), nullable=True),
        sa.Column('avg_throughput_ops', sa.Float(), nullable=True),
        sa.Column('avg_memory_usage_mb', sa.Float(), nullable=True),
        sa.Column('peak_memory_usage_mb', sa.Float(), nullable=True),
        sa.Column('avg_qubits_used', sa.Float(), nullable=True),
        sa.Column('avg_cpu_usage_pct', sa.Float(), nullable=True),
        sa.Column('total_errors', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('total_warnings', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('license_tier', sa.String(50), nullable=True),
        sa.Column('tier_usage_stats', postgresql.JSON(), nullable=True),
        sa.Column('project_stats', postgresql.JSON(), nullable=True),
        sa.Column('most_used_module', sa.String(50), nullable=True),
        sa.Column('most_used_engine', sa.String(50), nullable=True),
        sa.Column('favorite_parameters', postgresql.JSON(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now()),
        sa.Column('last_execution_at', sa.DateTime(timezone=True), nullable=True),
        sa.Index('ix_scientist_stats_user', 'user_id'),
    )

    """Create parameter_history table for audit trail."""
    op.create_table(
        'parameter_history',
        sa.Column('id', sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column('user_id', sa.Integer(), sa.ForeignKey('users.id'), nullable=False, index=True),
        sa.Column('module', sa.String(50), nullable=False, index=True),
        sa.Column('endpoint', sa.String(100), nullable=False),
        sa.Column('config_id', sa.Integer(), sa.ForeignKey('industrial_module_configs.id'), nullable=True, index=True),
        sa.Column('parameter_name', sa.String(255), nullable=False, index=True),
        sa.Column('old_value', postgresql.JSON(), nullable=True),
        sa.Column('new_value', postgresql.JSON(), nullable=False),
        sa.Column('change_type', sa.String(50), nullable=False),
        sa.Column('change_reason', sa.String(255), nullable=True),
        sa.Column('changed_by', sa.String(255), nullable=True),
        sa.Column('license_tier_at_change', sa.String(50), nullable=True),
        sa.Column('changed_at', sa.DateTime(timezone=True), server_default=sa.func.now(), index=True),
        sa.Index('ix_parameter_history_user_module', 'user_id', 'module'),
        sa.Index('ix_parameter_history_config', 'config_id'),
        sa.Index('ix_parameter_history_changed_at', 'changed_at'),
        sa.Index('ix_parameter_history_param_name', 'parameter_name'),
    )

    """Create module_utilization_metrics table for real-time load tracking."""
    op.create_table(
        'module_utilization_metrics',
        sa.Column('id', sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column('module', sa.String(50), nullable=False, index=True),
        sa.Column('endpoint', sa.String(100), nullable=False),
        sa.Column('metric_date', sa.DateTime(timezone=True), nullable=False, index=True),
        sa.Column('metric_hour', sa.Integer(), nullable=False),
        sa.Column('total_requests', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('successful_requests', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('failed_requests', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('avg_response_time_ms', sa.Float(), nullable=True),
        sa.Column('p95_response_time_ms', sa.Float(), nullable=True),
        sa.Column('p99_response_time_ms', sa.Float(), nullable=True),
        sa.Column('avg_memory_mb', sa.Float(), nullable=True),
        sa.Column('peak_memory_mb', sa.Float(), nullable=True),
        sa.Column('avg_cpu_pct', sa.Float(), nullable=True),
        sa.Column('peak_cpu_pct', sa.Float(), nullable=True),
        sa.Column('total_qubit_hours', sa.Float(), nullable=True),
        sa.Column('avg_throughput_ops', sa.Float(), nullable=True),
        sa.Column('peak_throughput_ops', sa.Float(), nullable=True),
        sa.Column('total_items_processed', sa.BigInteger(), nullable=False, server_default='0'),
        sa.Column('error_breakdown', postgresql.JSON(), nullable=True),
        sa.Column('tier_distribution', postgresql.JSON(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Index('ix_utilization_module_date', 'module', 'metric_date'),
        sa.Index('ix_utilization_date_hour', 'metric_date', 'metric_hour'),
    )


def downgrade() -> None:
    """Drop industrial module tables."""
    op.drop_table('module_utilization_metrics')
    op.drop_table('parameter_history')
    op.drop_table('scientist_dashboard_stats')
    op.drop_table('industrial_module_configs')
