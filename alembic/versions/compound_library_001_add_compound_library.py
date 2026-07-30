"""Add compound_library table for Personal Compound Library feature.

Revision ID: compound_library_001
Revises: developer_keys_001
Create Date: 2026-05-18
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSON

revision = 'compound_library_001'
down_revision = 'developer_keys_001'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE IF NOT EXISTS compound_library (
            id               SERIAL PRIMARY KEY,
            user_id          VARCHAR(128) NOT NULL,
            library_id       VARCHAR(64)  NOT NULL,
            name             VARCHAR(256) NOT NULL,
            smiles           TEXT,
            formula          VARCHAR(128),
            mw               FLOAT,
            logp             FLOAT,
            hbd              INTEGER,
            hba              INTEGER,
            rotatable_bonds  INTEGER,
            tpsa             FLOAT,
            source           VARCHAR(256),
            notes            TEXT,
            tags             JSON,
            lipinski_pass    BOOLEAN,
            created_at       TIMESTAMPTZ NOT NULL DEFAULT NOW()
        )
    """)
    op.execute("CREATE INDEX IF NOT EXISTS idx_clib_user_lib ON compound_library (user_id, library_id)")
    op.execute("CREATE INDEX IF NOT EXISTS idx_clib_name     ON compound_library (name)")


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS compound_library")
