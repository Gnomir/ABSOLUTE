"""engine_preferences: add per-license engine selection preference table

Revision ID: engine_pref_001_add_engine_preferences
Revises: benchmark_001, config_001_system_config, industrial_001
Create Date: 2026-05-15

Adds engine_preferences table that stores per-license compute engine
override preferences. Allows clients to force Rust Native, WASM, or
Python fallback instead of the default Poincaré Disk auto-routing.

Idempotent: skips table creation if it already exists.
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import text

revision = 'engine_pref_001_add_engine_preferences'
down_revision = ('benchmark_001', 'config_001_system_config', 'industrial_001')
branch_labels = None
depends_on = None


def _table_exists(conn, table_name: str) -> bool:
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
    if _table_exists(conn, 'engine_preferences'):
        return

    op.create_table(
        'engine_preferences',
        sa.Column(
            'id',
            sa.Uuid(as_uuid=True),
            primary_key=True,
            server_default=sa.text('gen_random_uuid()'),
        ),
        sa.Column('license_key', sa.String(64), unique=True, nullable=False),
        sa.Column('mode', sa.String(20), nullable=False, server_default='auto'),
        sa.Column('preset', sa.String(20), nullable=True),
        sa.Column(
            'created_at',
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            'updated_at',
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=True,
        ),
    )
    op.create_index(
        'idx_engine_pref_license_key',
        'engine_preferences',
        ['license_key'],
    )


def downgrade() -> None:
    op.drop_index('idx_engine_pref_license_key', table_name='engine_preferences')
    op.drop_table('engine_preferences')
