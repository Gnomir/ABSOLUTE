"""add dialogue_sessions table for AQUA dialogue history

Revision ID: dialogue_001
Revises: vector_kb_001
Create Date: 2026-07-18 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, ARRAY


# revision identifiers, used by Alembic.
revision: str = 'dialogue_001'
down_revision: Union[str, None] = 'vector_kb_001'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Create dialogue_sessions table
    op.create_table(
        'dialogue_sessions',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('session_id', sa.String(36), nullable=False, unique=True,
                  comment='UUID for dialogue session'),
        sa.Column('user_id', sa.Integer(), nullable=True,
                  comment='Foreign key to users.id (NULL for anonymous)'),
        sa.Column('tokens', JSONB(), nullable=False,
                  comment='Array of token IDs for dialogue history'),
        sa.Column('token_count', sa.Integer(), nullable=False, default=0,
                  comment='Total number of tokens in session'),
        sa.Column('metadata', JSONB(), nullable=True,
                  comment='Session metadata (model info, parameters)'),
        sa.Column('created_at', sa.DateTime(), nullable=False,
                  server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.Column('updated_at', sa.DateTime(), nullable=False,
                  server_default=sa.text('CURRENT_TIMESTAMP'),
                  onupdate=sa.text('CURRENT_TIMESTAMP')),
        sa.PrimaryKeyConstraint('id')
    )

    # Indexes for efficient queries
    op.create_index('idx_dialogue_session_id', 'dialogue_sessions', ['session_id'])
    op.create_index('idx_dialogue_user_id', 'dialogue_sessions', ['user_id'])
    op.create_index('idx_dialogue_created', 'dialogue_sessions', ['created_at'])

    # GIN index for metadata JSONB queries
    op.execute(
        "CREATE INDEX idx_dialogue_metadata "
        "ON dialogue_sessions USING GIN (metadata)"
    )


def downgrade() -> None:
    # Drop indexes
    op.drop_index('idx_dialogue_metadata', table_name='dialogue_sessions')
    op.drop_index('idx_dialogue_created', table_name='dialogue_sessions')
    op.drop_index('idx_dialogue_user_id', table_name='dialogue_sessions')
    op.drop_index('idx_dialogue_session_id', table_name='dialogue_sessions')

    # Drop table
    op.drop_table('dialogue_sessions')
