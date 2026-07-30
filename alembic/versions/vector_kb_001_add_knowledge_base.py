"""add knowledge_base table with pgvector support

Revision ID: vector_kb_001
Revises: ai_train_001
Create Date: 2026-04-30 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

# pgvector is optional — only available when the extension is installed in PostgreSQL.
# In the Docker image (no torch/sentence-transformers), embeddings are always NULL,
# so we fall back to TEXT when VECTOR type is unavailable.
try:
    from pgvector.sqlalchemy import Vector as VECTOR
    _PGVECTOR_AVAILABLE = True
except ImportError:
    VECTOR = None
    _PGVECTOR_AVAILABLE = False


# revision identifiers, used by Alembic.
revision: str = 'vector_kb_001'
down_revision: Union[str, None] = 'ai_train_001'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Enable pgvector extension (skip when not available in PostgreSQL)
    if _PGVECTOR_AVAILABLE:
        op.execute('CREATE EXTENSION IF NOT EXISTS vector')

    # Create knowledge_base table
    op.create_table(
        'knowledge_base',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('title', sa.String(500), nullable=False,
                  comment='Title of knowledge entry'),
        sa.Column('content', sa.Text(), nullable=False,
                  comment='Full text content for embedding'),
        sa.Column('embedding',
                  VECTOR(768) if _PGVECTOR_AVAILABLE else sa.Text(),
                  nullable=True,
                  comment='Sentence-transformers embedding (768 dims); TEXT fallback when pgvector unavailable'),
        sa.Column('content_type', sa.String(50), nullable=False,
                  comment='training_result|report|analytics|insight|error_log'),
        sa.Column('source_id', sa.Integer(), nullable=True,
                  comment='Foreign key to ai_training_jobs.id'),
        sa.Column('metadata', JSONB(), nullable=True,
                  comment='Additional context, tags, model info'),
        sa.Column('tags', sa.ARRAY(sa.String(100)), nullable=True,
                  comment='Searchable tags'),
        sa.Column('created_at', sa.DateTime(), nullable=False,
                  server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.PrimaryKeyConstraint('id')
    )

    # HNSW index requires pgvector extension in PostgreSQL
    if _PGVECTOR_AVAILABLE:
        op.execute(
            "CREATE INDEX idx_knowledge_base_embedding "
            "ON knowledge_base USING hnsw (embedding vector_cosine_ops)"
        )

    # GIN index for metadata JSONB queries
    op.execute(
        "CREATE INDEX idx_knowledge_base_metadata "
        "ON knowledge_base USING GIN (metadata)"
    )

    # B-tree indexes for filtering
    op.create_index('idx_kb_content_type', 'knowledge_base', ['content_type'])
    op.create_index('idx_kb_source_id', 'knowledge_base', ['source_id'])
    op.create_index('idx_kb_created', 'knowledge_base', ['created_at'])

    # GIN index for tags array containment queries
    op.create_index('idx_kb_tags', 'knowledge_base', ['tags'],
                    postgresql_using='gin')


def downgrade() -> None:
    # Drop indexes
    op.drop_index('idx_kb_tags', table_name='knowledge_base')
    op.drop_index('idx_kb_created', table_name='knowledge_base')
    op.drop_index('idx_kb_source_id', table_name='knowledge_base')
    op.drop_index('idx_kb_content_type', table_name='knowledge_base')
    op.drop_index('idx_knowledge_base_metadata', table_name='knowledge_base')
    if _PGVECTOR_AVAILABLE:
        op.drop_index('idx_knowledge_base_embedding', table_name='knowledge_base')

    # Drop table
    op.drop_table('knowledge_base')

    # Note: DO NOT drop vector extension as it may be used by other tables
    # op.execute('DROP EXTENSION IF EXISTS vector')
