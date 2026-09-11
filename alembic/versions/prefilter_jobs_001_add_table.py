"""Batch Grover Pre-Filter job tracker: prefilter_jobs, prefilter_results

Revision ID: prefilter_jobs_001
Revises: licenses_contract_tier_001
Create Date: 2026-09-11

K-249 (11.09.2026, audit/findings/K.md): partner had a two-month-old
design spec (D:\\A.B.S.O.L.U.T.E\\13.04-20.04\\префільтер_фінал.md) for a
standalone "batch Grover pre-filter" prototype -- never physically
implemented, using SQLite+Parquet, isolated from production Postgres
("я не знаю як підключати базу даних"). This migration gives the real
integration (api/routes/pharma_prefilter.py) its own Postgres-backed
job queue, same shape/index convention as vqe_jobs
(alembic/versions/vqe_jobs_001_add_table.py).

prefilter_jobs: one row per uploaded CSV/CSV.gz batch run.
prefilter_results: only the min_score/top_k-surviving candidates from
each job (not the raw input batch, which can be up to ~100k rows per
the 10MB upload cap) -- mirrors the prototype's own SQLite behavior of
persisting filtered survivors only, keeping this table's growth bounded
by top_k rather than input size.
"""
from alembic import op
from sqlalchemy import text


revision = "prefilter_jobs_001"
down_revision = "licenses_contract_tier_001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    conn = op.get_bind()

    conn.execute(text("""
        CREATE TABLE IF NOT EXISTS prefilter_jobs (
            id                    VARCHAR(36)  PRIMARY KEY,
            account_id            VARCHAR(255) NOT NULL,
            status                VARCHAR(20)  NOT NULL DEFAULT 'queued',
            source_filename       VARCHAR(512),
            min_score             DOUBLE PRECISION NOT NULL,
            top_k                 INT,
            pharmacophore_dim_n   DOUBLE PRECISION NOT NULL,
            total_input           INT,
            total_retained        INT,
            mean_score            DOUBLE PRECISION,
            p50_score             DOUBLE PRECISION,
            p90_score             DOUBLE PRECISION,
            p99_score             DOUBLE PRECISION,
            request_params        TEXT,
            error                 TEXT,
            created_at            TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
            started_at            TIMESTAMPTZ,
            completed_at          TIMESTAMPTZ
        )
    """))
    conn.execute(text("""
        CREATE INDEX IF NOT EXISTS idx_prefilter_jobs_account
        ON prefilter_jobs (account_id, created_at DESC)
    """))

    conn.execute(text("""
        CREATE TABLE IF NOT EXISTS prefilter_results (
            id                 SERIAL PRIMARY KEY,
            job_id             VARCHAR(36)  NOT NULL REFERENCES prefilter_jobs(id) ON DELETE CASCADE,
            compound_id        VARCHAR(128) NOT NULL,
            smiles             TEXT,
            score_p            DOUBLE PRECISION NOT NULL,
            mw                 DOUBLE PRECISION,
            logp               DOUBLE PRECISION,
            hbd                INT,
            hba                INT,
            rotatable_bonds    INT,
            pains_alert        JSON,
            created_at         TIMESTAMPTZ  NOT NULL DEFAULT NOW()
        )
    """))
    conn.execute(text("""
        CREATE INDEX IF NOT EXISTS idx_prefilter_results_job
        ON prefilter_results (job_id, score_p DESC)
    """))


def downgrade() -> None:
    conn = op.get_bind()
    conn.execute(text("DROP TABLE IF EXISTS prefilter_results"))
    conn.execute(text("DROP TABLE IF EXISTS prefilter_jobs"))
