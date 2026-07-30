"""add_hybrid_pipeline_jobs_table

Revision ID: f1f9dedb1161
Revises: compound_library_001
Create Date: 2026-05-18 14:03:48.969319

Adds table for tracking Two-Phase Crystalline Pipeline executions:
- Phase 1: Silicon Monolith (Architecture Search)
- Phase 2: Method A SGD (High-Precision Training)
"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'f1f9dedb1161'
down_revision = 'compound_library_001'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'hybrid_pipeline_jobs',
        sa.Column('id', sa.Integer(), primary_key=True, autoincrement=True),

        # Job Identification
        sa.Column('job_id', sa.String(64), unique=True, nullable=False),
        sa.Column('user_id', sa.Integer(), sa.ForeignKey(
            'users.id'), nullable=False),

        # Phase 1 Configuration (Silicon Monolith)
        sa.Column('monolith_epochs', sa.Integer(),
                  nullable=False, server_default='50'),
        sa.Column('monolith_K', sa.Integer(),
                  nullable=False, server_default='8'),
        sa.Column('target_symmetry', sa.Float(),
                  nullable=False, server_default='0.85'),

        # Phase 2 Configuration (Method A SGD)
        sa.Column('training_epochs', sa.Integer(),
                  nullable=False, server_default='50'),
        sa.Column('learning_rate', sa.Float(),
                  nullable=False, server_default='0.001'),
        sa.Column('batch_size', sa.Integer(),
                  nullable=False, server_default='32'),

        # Dataset Configuration
        sa.Column('n_samples', sa.BigInteger(),
                  nullable=False, server_default='10000'),
        sa.Column('n_features', sa.Integer(),
                  nullable=False, server_default='64'),

        # Execution Status
        sa.Column('status', sa.String(50), nullable=False,
                  server_default='queued'),
        sa.Column('progress', sa.Float(),
                  nullable=False, server_default='0.0'),
        sa.Column('current_epoch', sa.Integer(),
                  nullable=False, server_default='0'),

        # Phase 1 Results (Architecture)
        sa.Column('symmetry', sa.Float(), nullable=True),
        sa.Column('sparsity', sa.Float(), nullable=True),
        sa.Column('top_features', sa.Integer(), nullable=True),

        # Phase 2 Results (Training)
        sa.Column('final_accuracy', sa.Float(), nullable=True),
        sa.Column('final_loss', sa.Float(), nullable=True),
        sa.Column('quality_score', sa.Float(), nullable=True),

        # Timing Metrics
        sa.Column('phase1_time', sa.Float(), nullable=True),
        sa.Column('phase2_time', sa.Float(), nullable=True),
        sa.Column('total_time', sa.Float(), nullable=True),

        # Energy Metrics
        sa.Column('energy_kwh', sa.Float(), nullable=True),
        sa.Column('co2_saved_kg', sa.Float(), nullable=True),

        # Model & Results Storage
        sa.Column('model_path', sa.String(500), nullable=True),
        sa.Column('result_json', sa.JSON(), nullable=True),

        # Error Tracking
        sa.Column('error_message', sa.Text(), nullable=True),

        # Timestamps
        sa.Column('created_at', sa.DateTime(timezone=True),
                  server_default=sa.func.now()),
        sa.Column('started_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),

        # Indexes
        sa.Index('ix_hybrid_jobs_job_id', 'job_id'),
        sa.Index('ix_hybrid_jobs_user_id', 'user_id'),
        sa.Index('ix_hybrid_jobs_status', 'status'),
        sa.Index('ix_hybrid_jobs_created_at', 'created_at'),
    )


def downgrade() -> None:
    op.drop_table('hybrid_pipeline_jobs')
