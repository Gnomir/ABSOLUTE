"""Add contract-tier columns to licenses + make max_qubits nullable.

K-245 (06.09.2026): partner asked for a real "Контракт" tier (admin-only,
never self-service, hidden from /billing) whose limits every field of --
qubits, tools, credits, rate -- start unconfigured (NULL) until an admin
fills them in via api/routes/admin_contracts.py, and for the existing
standard tiers' declared-but-never-enforced fields (calls_per_day,
requests_per_minute, search_credits, cert_credits, allowed_tools -- see
K-244, audit/findings/K.md) to actually be read per-account instead of
one hardcoded static dict shared by every account of a tier.

max_qubits changes from NOT NULL (default 1023) to NULLable: a fresh
contract row needs it NULL so LicenseV2.is_configured is False; existing
rows keep their current value unchanged (ALTER COLUMN DROP NOT NULL does
not touch data).

Revision ID: licenses_contract_tier_001
Revises: client_error_reports_001
Create Date: 2026-09-06
"""

from alembic import op

revision = 'licenses_contract_tier_001'
down_revision = 'client_error_reports_001'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE licenses ALTER COLUMN max_qubits DROP NOT NULL")
    op.execute("ALTER TABLE licenses ADD COLUMN IF NOT EXISTS calls_per_day INTEGER")
    op.execute("ALTER TABLE licenses ADD COLUMN IF NOT EXISTS requests_per_minute INTEGER")
    op.execute("ALTER TABLE licenses ADD COLUMN IF NOT EXISTS search_credits INTEGER")
    op.execute("ALTER TABLE licenses ADD COLUMN IF NOT EXISTS cert_credits INTEGER")
    op.execute("ALTER TABLE licenses ADD COLUMN IF NOT EXISTS allowed_tools JSONB")


def downgrade() -> None:
    op.execute("ALTER TABLE licenses DROP COLUMN IF EXISTS allowed_tools")
    op.execute("ALTER TABLE licenses DROP COLUMN IF EXISTS cert_credits")
    op.execute("ALTER TABLE licenses DROP COLUMN IF EXISTS search_credits")
    op.execute("ALTER TABLE licenses DROP COLUMN IF EXISTS requests_per_minute")
    op.execute("ALTER TABLE licenses DROP COLUMN IF EXISTS calls_per_day")
    # Restore NOT NULL -- only safe if no NULLs exist (contract rows would
    # violate this; downgrade is best-effort for dev use, not production).
    op.execute("UPDATE licenses SET max_qubits = 1023 WHERE max_qubits IS NULL")
    op.execute("ALTER TABLE licenses ALTER COLUMN max_qubits SET NOT NULL")
