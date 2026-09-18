"""Add contract paper-trail columns to licenses

Revision ID: contract_terms_001
Revises: unified_pipeline_admet_ml_001
Create Date: 2026-09-19

K-306 (19.09.2026, audit/findings/K.md): a "contract" license's own
paper-trail (contract number, signed date, governing law, NDA
survival, permitted use scope, signatory contact) was found missing
entirely -- AdminContractCreate.notes was accepted by the API,
written to one log line, and never persisted anywhere. Modeled on a
real, publicly-filed pharma software license agreement (Johnson &
Johnson / Diversinet Corp, SEC EDGAR exhibit 4.3, 2012). This
migration only adds the missing columns; the code fix (api/db/
models.py, api/routes/admin_contracts.py) ships alongside it.
"""
from alembic import op
from sqlalchemy import text


revision = "contract_terms_001"
down_revision = "unified_pipeline_admet_ml_001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    conn = op.get_bind()
    conn.execute(text("""
        ALTER TABLE licenses
        ADD COLUMN IF NOT EXISTS contract_number VARCHAR(100)
    """))
    conn.execute(text("""
        ALTER TABLE licenses
        ADD COLUMN IF NOT EXISTS signed_date TIMESTAMP WITH TIME ZONE
    """))
    conn.execute(text("""
        ALTER TABLE licenses
        ADD COLUMN IF NOT EXISTS governing_law VARCHAR(100)
    """))
    conn.execute(text("""
        ALTER TABLE licenses
        ADD COLUMN IF NOT EXISTS confidentiality_survives BOOLEAN
    """))
    conn.execute(text("""
        ALTER TABLE licenses
        ADD COLUMN IF NOT EXISTS permitted_use_scope TEXT
    """))
    conn.execute(text("""
        ALTER TABLE licenses
        ADD COLUMN IF NOT EXISTS signatory_contact VARCHAR(255)
    """))
    conn.execute(text("""
        ALTER TABLE licenses
        ADD COLUMN IF NOT EXISTS notes TEXT
    """))


def downgrade() -> None:
    conn = op.get_bind()
    for col in ("contract_number", "signed_date", "governing_law",
                "confidentiality_survives", "permitted_use_scope",
                "signatory_contact", "notes"):
        conn.execute(text(f"""
            ALTER TABLE licenses
            DROP COLUMN IF EXISTS {col}
        """))
