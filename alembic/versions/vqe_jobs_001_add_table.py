"""Universal VQE job tracker: vqe_jobs

Revision ID: vqe_jobs_001
Revises: synthesis_jobs_001
Create Date: 2026-08-22

Tracks async POST /pharma/vqe/universal/jobs runs
(engines/universal_vqe_engine.py — real SMILES->RDKit->PySCF->OpenFermion->
UCCSD VQE, distinct from the heuristic 24-molecule-table /pharma/vqe).
Same shape/index convention as screening_jobs
(alembic/versions/screening_jobs_001_add_table.py), plus fields specific to
this job type: smiles, basis_set, n_qubits_used, and the two energies
(VQE result + independent exact-diagonalization reference) surfaced
directly on the row for list_jobs() without needing to parse the result blob.
"""
from alembic import op
from sqlalchemy import text


revision = "vqe_jobs_001"
down_revision = "synthesis_jobs_001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    conn = op.get_bind()

    conn.execute(text("""
        CREATE TABLE IF NOT EXISTS vqe_jobs (
            id                                 VARCHAR(36)  PRIMARY KEY,
            account_id                         VARCHAR(255) NOT NULL,
            status                              VARCHAR(20)  NOT NULL DEFAULT 'queued',
            smiles                              TEXT         NOT NULL,
            basis_set                           VARCHAR(20)  NOT NULL,
            n_qubits_used                       INT,
            ground_state_energy_hartree         DOUBLE PRECISION,
            exact_ground_state_energy_hartree   DOUBLE PRECISION,
            vqe_error_hartree                   DOUBLE PRECISION,
            request_params                      TEXT,
            result                              TEXT,
            error                                TEXT,
            created_at                          TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
            started_at                          TIMESTAMPTZ,
            completed_at                        TIMESTAMPTZ
        )
    """))
    conn.execute(text("""
        CREATE INDEX IF NOT EXISTS idx_vqe_jobs_account
        ON vqe_jobs (account_id, created_at DESC)
    """))


def downgrade() -> None:
    conn = op.get_bind()
    conn.execute(text("DROP TABLE IF EXISTS vqe_jobs"))
