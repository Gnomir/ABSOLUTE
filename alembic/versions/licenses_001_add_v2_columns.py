"""licenses: add LicenseV2 columns + subscriptions.amount_cents

Revision ID: licenses_001_add_v2_columns
Revises: business_001_initial
Create Date: 2026-04-29

Migrates columns from license_server.db (SQLite) to PostgreSQL licenses table:
  - verify_credits, max_n_elements, coalition_tier, chip_slots,
    tier_allowed, sovereign_mode
Also adds amount_cents to subscriptions table.
"""
from alembic import op
import sqlalchemy as sa

revision = 'licenses_001_add_v2_columns'
down_revision = 'business_001_initial'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ── licenses table ───────────────────────────────────────────────────
    op.add_column('licenses', sa.Column('verify_credits', sa.Integer(), nullable=True))
    op.add_column('licenses', sa.Column('max_n_elements', sa.Integer(), nullable=True))
    op.add_column('licenses', sa.Column('coalition_tier', sa.String(50), nullable=True))
    op.add_column('licenses', sa.Column('chip_slots', sa.Integer(), nullable=True))
    op.add_column('licenses', sa.Column('tier_allowed', sa.JSON(), nullable=True,
                                        server_default='[]'))
    op.add_column('licenses', sa.Column('sovereign_mode', sa.Boolean(), nullable=False,
                                        server_default='false'))

    # ── subscriptions table ──────────────────────────────────────────────
    op.add_column('subscriptions', sa.Column('amount_cents', sa.Integer(),
                                             nullable=False, server_default='0'))


def downgrade() -> None:
    op.drop_column('subscriptions', 'amount_cents')
    op.drop_column('licenses', 'sovereign_mode')
    op.drop_column('licenses', 'tier_allowed')
    op.drop_column('licenses', 'chip_slots')
    op.drop_column('licenses', 'coalition_tier')
    op.drop_column('licenses', 'max_n_elements')
    op.drop_column('licenses', 'verify_credits')
