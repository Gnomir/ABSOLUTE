"""add agent_training_examples table — opt-in-only Lab Assistant corpus

Revision ID: agent_training_001
Revises: users_004_training_consent
Create Date: 2026-08-03

Append-only log of Lab Assistant (api/utils/lab_agent.py) conversation
turns, written ONLY when the owning user's users.training_consent is TRUE
at the moment of the turn (checked live per-turn in agent_respond(), not
cached at session start). No cross-user aggregation/index is provided
beyond per-user lookup — mirrors the pharma domain's no-shared-cache
isolation principle (engines/pharma_adapter.py::PharmaEngineAdapter).

user_id here is the email string used as the JWT subject throughout this
codebase (see api/routes/auth.py::LoginRequest.user_id), not users.id —
consistent with how AgentSession/Redis session keys already identify users.
"""
from alembic import op
import sqlalchemy as sa

revision = 'agent_training_001'
down_revision = 'users_004_training_consent'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'agent_training_examples',
        sa.Column('id', sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column('user_id', sa.String(255), nullable=False),
        sa.Column('session_id', sa.String(36), nullable=False),
        sa.Column('mode', sa.String(20), nullable=False),
        sa.Column('user_level', sa.String(20), nullable=False),
        sa.Column('turn_role', sa.String(20), nullable=False),
        sa.Column('content', sa.Text(), nullable=False),
        sa.Column('tool_calls_json', sa.JSON(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True),
                  server_default=sa.func.now()),
    )
    op.create_index(
        'idx_agent_training_user_id', 'agent_training_examples', ['user_id']
    )
    op.create_index(
        'idx_agent_training_session_id', 'agent_training_examples', ['session_id']
    )


def downgrade() -> None:
    op.drop_index('idx_agent_training_session_id', table_name='agent_training_examples')
    op.drop_index('idx_agent_training_user_id', table_name='agent_training_examples')
    op.drop_table('agent_training_examples')
