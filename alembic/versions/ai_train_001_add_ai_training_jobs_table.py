"""add ai_training_jobs table

Revision ID: ai_train_001
Revises: synergy_001
Create Date: 2026-04-29 23:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'ai_train_001'
down_revision: Union[str, None] = 'synergy_001'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'ai_training_jobs',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('task_type', sa.String(50), nullable=False,
                  comment='weight_optimization|nas|hyperopt|pruning|curriculum'),
        sa.Column('model_name', sa.String(200), nullable=False),
        sa.Column('parameters', sa.BigInteger(), nullable=False,
                  comment='Кількість параметрів моделі'),
        sa.Column('qubits', sa.Integer(), nullable=False,
                  comment='log2(parameters)'),
        sa.Column('engine_type', sa.String(50), nullable=False,
                  comment='rust_native|wasm_log_tensor|wasm_unlimited'),
        sa.Column('amplitude', sa.Float(), nullable=False),
        sa.Column('iterations', sa.Integer(), nullable=False),
        sa.Column('execution_time_ms', sa.Float(), nullable=False),
        sa.Column('energy_multiplier', sa.Float(), nullable=True,
                  comment='Енергетичне зміщення vs GPU cluster'),
        sa.Column('cost_saved_usd', sa.Float(), nullable=True,
                  comment='Економія vs традиційного навчання'),
        sa.Column('result_json', sa.JSON(), nullable=True,
                  comment='Повний JSON результат навчання'),
        sa.Column('status', sa.String(20),
                  nullable=False, default='completed'),
        sa.Column('license_key', sa.String(100), nullable=True),
        sa.Column('user_id', sa.Integer(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False,
                  server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.Column('updated_at', sa.DateTime(), nullable=False,
                  server_default=sa.text('CURRENT_TIMESTAMP'),
                  onupdate=sa.text('CURRENT_TIMESTAMP')),
        sa.PrimaryKeyConstraint('id')
    )

    # Індекси для швидкого пошуку
    op.create_index('idx_ai_training_task_type',
                    'ai_training_jobs', ['task_type'])
    op.create_index('idx_ai_training_model',
                    'ai_training_jobs', ['model_name'])
    op.create_index('idx_ai_training_created',
                    'ai_training_jobs', ['created_at'])
    op.create_index('idx_ai_training_energy',
                    'ai_training_jobs', ['energy_multiplier'])

    # Коментар до таблиці
    op.execute("""
        COMMENT ON TABLE ai_training_jobs IS 
        'AI навчання через амплітудне підсилення — O(1) замість gradient descent'
    """)


def downgrade() -> None:
    op.drop_index('idx_ai_training_energy')
    op.drop_index('idx_ai_training_created')
    op.drop_index('idx_ai_training_model')
    op.drop_index('idx_ai_training_task_type')
    op.drop_table('ai_training_jobs')
