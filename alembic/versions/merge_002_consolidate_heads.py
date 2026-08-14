"""Merge security_audit_001 and screening_jobs_001 heads

Revision ID: merge_002_consolidate_heads
Revises: security_audit_001, screening_jobs_001
Create Date: 2026-08-04

This is a merge migration — no schema changes.
Found 2026-08-04 during a Docker/DB infra audit: the live database was
stamped with BOTH security_audit_001 and screening_jobs_001 in
alembic_version simultaneously (two divergent branch heads, same failure
mode merge_001_consolidate_heads already fixed once for 3 earlier heads).
Neither branch's own migration ever depended on the other, so `alembic
upgrade head` was ambiguous and any new migration branching from either
head would have re-diverged. Consolidates back to a single head.
"""
from alembic import op

revision = 'merge_002_consolidate_heads'
down_revision = ('security_audit_001', 'screening_jobs_001')
branch_labels = None
depends_on = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
