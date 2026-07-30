"""licenses: change max_qubits and max_n_elements to BIGINT

Revision ID: licenses_002_bigint_qubits
Revises: licenses_001_add_v2_columns
Create Date: 2026-05-01

Rationale: professional tier allows 5,000,000,000 qubits (WASM_MAX_QUBITS)
and max_n_elements can reach 2^63. INTEGER (max 2,147,483,647) silently
truncates or raises overflow on insert for professional/unlimited licenses.
"""
from alembic import op
import sqlalchemy as sa

revision = 'licenses_002_bigint_qubits'
down_revision = 'licenses_001_add_v2_columns'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column(
        'licenses', 'max_qubits',
        existing_type=sa.Integer(),
        type_=sa.BigInteger(),
        existing_nullable=False,
    )
    op.alter_column(
        'licenses', 'max_n_elements',
        existing_type=sa.Integer(),
        type_=sa.BigInteger(),
        existing_nullable=True,
    )


def downgrade() -> None:
    op.alter_column(
        'licenses', 'max_n_elements',
        existing_type=sa.BigInteger(),
        type_=sa.Integer(),
        existing_nullable=True,
    )
    op.alter_column(
        'licenses', 'max_qubits',
        existing_type=sa.BigInteger(),
        type_=sa.Integer(),
        existing_nullable=False,
    )
