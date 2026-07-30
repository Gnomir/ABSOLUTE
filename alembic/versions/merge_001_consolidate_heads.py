"""Merge all branch heads into a single head

Revision ID: merge_001_consolidate_heads
Revises: vector_kb_001, users_001_add_phone_verified, licenses_002_bigint_qubits
Create Date: 2026-05-01

This is a merge migration — no schema changes.
Consolidates 3 parallel branch heads so that `alembic upgrade head`
works without requiring `alembic upgrade heads` (plural).
"""
from alembic import op

revision = 'merge_001_consolidate_heads'
down_revision = ('vector_kb_001', 'users_001_add_phone_verified', 'licenses_002_bigint_qubits')
branch_labels = None
depends_on = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
