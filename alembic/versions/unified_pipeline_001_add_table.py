"""Unified Discovery+Pre-Filter pipeline job tracker: unified_pipeline_jobs, unified_pipeline_results

Revision ID: unified_pipeline_001
Revises: prefilter_precognition_001
Create Date: 2026-09-15

K-294 (15.09.2026, audit/findings/K.md): partner: "Потрібно об'єднати
діскавері з пре-фільтром... це один інструмент з єтапами" -- combines
the Batch Grover Pre-Filter (api/routes/pharma_prefilter.py, Stage 0-2:
Zero-IO -> Hilbert-Tree -> Entropic Tensor, arbitrary-scale chunked CSV
input) with the Discovery Pipeline's rich downstream (api/routes/
pharma_discovery.py, Stage 3-8: O(1) oracle -> target-aware Tanimoto ->
composite scoring -> holomisha Ψ proof -> ADMET -> EU AI Act cert) into
ONE 9-stage job.

Deliberately a NEW table pair, not an ALTER on prefilter_jobs/
prefilter_results -- keeps the existing, already-tested schema/queries
for the standalone /pharma/prefilter/upload endpoint completely
untouched. Same shape/index convention as prefilter_jobs_001_add_table.py,
with the extra Discovery-side fields prefilter_results never needed
(admet_overall, ic50_nm, pic50, potency_class, herg_risk, cyp3a4_risk,
qed_score, sa_score, is_pareto_optimal) plus the holomisha/certificate
fields (holomisha_certainty, precision_proof_hash) on the job row.
"""
from alembic import op
from sqlalchemy import text


revision = "unified_pipeline_001"
down_revision = "prefilter_precognition_001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    conn = op.get_bind()

    conn.execute(text("""
        CREATE TABLE IF NOT EXISTS unified_pipeline_jobs (
            id                      VARCHAR(36)  PRIMARY KEY,
            account_id              VARCHAR(255) NOT NULL,
            status                  VARCHAR(20)  NOT NULL DEFAULT 'queued',
            source_filename         VARCHAR(512),
            target                  VARCHAR(128),
            min_score               DOUBLE PRECISION NOT NULL,
            top_k                   INT,
            pharmacophore_dim_n     DOUBLE PRECISION NOT NULL,
            qubits                  BIGINT,
            total_input             INT,
            stage0_survivors        INT,
            stage1_survivors        INT,
            stage2_survivors        INT,
            total_retained          INT,
            mean_score              DOUBLE PRECISION,
            p50_score               DOUBLE PRECISION,
            p90_score               DOUBLE PRECISION,
            p99_score               DOUBLE PRECISION,
            holomisha_certainty     DOUBLE PRECISION,
            precision_proof_hash    VARCHAR(128),
            audit_hash              VARCHAR(128),
            rejection_log           JSON,
            eu_ai_act_certificate   JSON,
            precognition_applied    BOOLEAN,
            precognition_original_total INT,
            pareto_optimal_count    INT,
            stage_times_ms          JSON,
            request_params          TEXT,
            error                   TEXT,
            created_at              TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
            started_at              TIMESTAMPTZ,
            completed_at            TIMESTAMPTZ
        )
    """))
    conn.execute(text("""
        CREATE INDEX IF NOT EXISTS idx_unified_pipeline_jobs_account
        ON unified_pipeline_jobs (account_id, created_at DESC)
    """))

    conn.execute(text("""
        CREATE TABLE IF NOT EXISTS unified_pipeline_results (
            id                      SERIAL PRIMARY KEY,
            job_id                  VARCHAR(36)  NOT NULL REFERENCES unified_pipeline_jobs(id) ON DELETE CASCADE,
            compound_id             VARCHAR(128) NOT NULL,
            smiles                  TEXT,
            score                   DOUBLE PRECISION NOT NULL,
            mw                      DOUBLE PRECISION,
            logp                    DOUBLE PRECISION,
            hbd                     INT,
            hba                     INT,
            rotatable_bonds         INT,
            tpsa                    DOUBLE PRECISION,
            pains_alert             JSON,
            structural_filter_alert JSON,
            delta_g_kcal_mol        DOUBLE PRECISION,
            target_similarity       DOUBLE PRECISION,
            binding_affinity_kcal_mol DOUBLE PRECISION,
            ic50_nm                 DOUBLE PRECISION,
            pic50                   DOUBLE PRECISION,
            potency_class           VARCHAR(32),
            herg_risk               VARCHAR(32),
            cyp3a4_risk             VARCHAR(32),
            qed_score               DOUBLE PRECISION,
            sa_score                DOUBLE PRECISION,
            admet                   JSON,
            is_pareto_optimal       BOOLEAN,
            created_at              TIMESTAMPTZ  NOT NULL DEFAULT NOW()
        )
    """))
    conn.execute(text("""
        CREATE INDEX IF NOT EXISTS idx_unified_pipeline_results_job
        ON unified_pipeline_results (job_id, score DESC)
    """))


def downgrade() -> None:
    conn = op.get_bind()
    conn.execute(text("DROP TABLE IF EXISTS unified_pipeline_results"))
    conn.execute(text("DROP TABLE IF EXISTS unified_pipeline_jobs"))
