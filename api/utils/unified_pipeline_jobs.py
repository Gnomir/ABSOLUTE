"""
Async job queue for the UNIFIED Discovery + Batch Grover Pre-Filter pipeline
(api/routes/pharma_unified_pipeline.py).

K-294 (15.09.2026, audit/findings/K.md): partner: "Потрібно об'єднати
діскавері з пре-фільтром." Clarified same turn: "це один інструмент з
єтапами" -- ONE tool, sequential stages, not two independent tools a
researcher chooses between (the existing /pharma/prefilter/* and
/pharma/discovery/* endpoints, unchanged, still exist side by side).

Real motivation (not just a UX preference): each existing system has a
real, complementary gap the other one fills.
  - Batch Grover Pre-Filter (api/routes/pharma_prefilter.py) scales to
    arbitrary input (chunked, up to 5M CSV rows) but has no ADMET, no
    IC50/pIC50/QED/potency-class, no holomisha proof, no Pareto selection.
  - Discovery Pipeline (api/routes/pharma_discovery.py) has all of that,
    but its target-aware Tanimoto ranking is capped at
    _MAX_LIBRARY_FOR_TARGET_SCORING=50_000 -- above that it silently falls
    back to generic (non-target-aware) scoring. K-290/K-291 (audit/
    findings/K.md) measured the real cost of this trade-off: the
    Pre-Filter's own Stage 0-2 gates lose ~27% of true actives BEFORE any
    target-aware scoring sees them (clean AUC 0.74-0.76 vs Discovery's
    0.98 on the same DUD-E benchmark).

This module wires them into ONE 9-stage job:
  Stage 0  Zero-IO gate            (core/zero_io_prefilter.py, as-is)
  Stage 1  Hilbert-Tree pruning    (core/hilbert_tree_prefilter.py, as-is)
  Stage 2  Entropic Tensor 3D      (core/entropic_tensor_prefilter.py, as-is)
  Stage 3  O(1) oracle amplitude   (api/routes/_engine_shared._amplitude)
  Stage 4  Target-aware Tanimoto   (core/target_reference_screening.py --
                                    the SAME function both systems already
                                    shared, called ONCE here on the
                                    already-narrowed Stage-2 survivors, not
                                    per-chunk like the standalone pre-filter
                                    job does -- see the docstring on
                                    run_unified_pipeline_job below for why
                                    the standalone Stage 3 boost is
                                    deliberately NOT reused verbatim)
  Stage 5  Composite scoring       (api/routes/pharma_discovery.py's
                                    _score_compound_library, as-is)
  Stage 6  holomisha Ψ proof       (api/routes/_engine_shared._precision_proof)
  Stage 7  ADMET (rich)            (api/routes/pharma_discovery.py's Stage 5
                                    ADMET/IC50/pIC50/QED/potency/hERG/
                                    CYP3A4/SA-score block, as-is)
  Stage 8  EU AI Act cert          (optional, api/utils/eu_ai_act.py, as-is)

Stages 0-2 reuse api.utils.prefilter_jobs.run_cascade_stages() verbatim
(K-294's own extraction of that cascade). Stages 5-8 reuse api.routes.
pharma_discovery.score_and_enrich_compounds() verbatim (K-294's own
extraction of Discovery's scoring tail). Neither existing standalone
endpoint (/pharma/prefilter/upload, /pharma/discovery/screen) is changed
in behavior -- both extractions are regression-proven (tests/unit/
test_pharma_prefilter.py, tests/unit/test_pharma_discovery.py stay green
unchanged).
"""
from __future__ import annotations

import json
import logging
import time
import uuid
from typing import Any, Dict, List, Optional, Tuple

from core.precognition_sampling import coverage_disclosure as _coverage_disclosure

from sqlalchemy import text

from api.db.database import AsyncSessionLocal
from api.routes._engine_shared import _amplitude, _dominant
from api.utils.cheminformatics import calculate_tpsa
from api.utils.prefilter_jobs import run_cascade_stages

logger = logging.getLogger(__name__)


def _isoformat(dt) -> Optional[str]:
    return dt.isoformat() if dt else None


async def create_job(
    account_id: str,
    source_filename: Optional[str],
    target: Optional[str],
    min_score: float,
    top_k: Optional[int],
    pharmacophore_dim_n: float,
    qubits: int,
    request_params: Dict[str, Any],
) -> str:
    job_id = str(uuid.uuid4())
    async with AsyncSessionLocal() as session:
        await session.execute(text("""
            INSERT INTO unified_pipeline_jobs
              (id, account_id, status, source_filename, target, min_score, top_k,
               pharmacophore_dim_n, qubits, request_params)
            VALUES
              (:id, :account_id, 'queued', :source_filename, :target, :min_score, :top_k,
               :pharmacophore_dim_n, :qubits, :params)
        """), {
            "id": job_id,
            "account_id": account_id,
            "source_filename": source_filename,
            "target": target,
            "min_score": min_score,
            "top_k": top_k,
            "pharmacophore_dim_n": pharmacophore_dim_n,
            "qubits": qubits,
            "params": json.dumps(request_params),
        })
        await session.commit()
    return job_id


async def mark_running(job_id: str) -> None:
    async with AsyncSessionLocal() as session:
        await session.execute(text("""
            UPDATE unified_pipeline_jobs SET status = 'running', started_at = NOW()
            WHERE id = :id
        """), {"id": job_id})
        await session.commit()


async def mark_completed(job_id: str, stats: Dict[str, Any], results: List[Dict[str, Any]]) -> None:
    async with AsyncSessionLocal() as session:
        if results:
            await session.execute(text("""
                INSERT INTO unified_pipeline_results
                  (job_id, compound_id, smiles, score, mw, logp, hbd, hba,
                   rotatable_bonds, tpsa, pains_alert, structural_filter_alert,
                   delta_g_kcal_mol, target_similarity, binding_affinity_kcal_mol,
                   ic50_nm, pic50, potency_class, herg_risk, cyp3a4_risk,
                   qed_score, sa_score, novelty_score, admet, is_pareto_optimal,
                   herg_risk_source, p_herg_blocker, hepatotoxicity_risk, p_dili,
                   bbb_class, p_bbb_plus)
                VALUES
                  (:job_id, :compound_id, :smiles, :score, :mw, :logp, :hbd, :hba,
                   :rotatable_bonds, :tpsa, :pains_alert, :structural_filter_alert,
                   :delta_g_kcal_mol, :target_similarity, :binding_affinity_kcal_mol,
                   :ic50_nm, :pic50, :potency_class, :herg_risk, :cyp3a4_risk,
                   :qed_score, :sa_score, :novelty_score, :admet, :is_pareto_optimal,
                   :herg_risk_source, :p_herg_blocker, :hepatotoxicity_risk, :p_dili,
                   :bbb_class, :p_bbb_plus)
            """), [
                {
                    "job_id": job_id,
                    "compound_id": r["compound_id"],
                    "smiles": r.get("smiles"),
                    "score": r["score"],
                    "mw": r.get("mw"), "logp": r.get("logp"),
                    "hbd": r.get("hbd"), "hba": r.get("hba"),
                    "rotatable_bonds": r.get("rotatable_bonds"),
                    "tpsa": r.get("tpsa"),
                    "pains_alert": json.dumps(r.get("pains_alert")) if r.get("pains_alert") is not None else None,
                    "structural_filter_alert": json.dumps(r.get("structural_filter_alert")) if r.get("structural_filter_alert") is not None else None,
                    "delta_g_kcal_mol": r.get("delta_g_kcal_mol"),
                    "target_similarity": r.get("target_similarity"),
                    "binding_affinity_kcal_mol": r.get("binding_affinity_kcal_mol"),
                    "ic50_nm": r.get("ic50_nm"), "pic50": r.get("pic50"),
                    "potency_class": r.get("potency_class"),
                    "herg_risk": r.get("herg_risk"), "cyp3a4_risk": r.get("cyp3a4_risk"),
                    "qed_score": r.get("qed_score"), "sa_score": r.get("sa_score"),
                    "novelty_score": r.get("novelty_score"),
                    "admet": json.dumps(r.get("admet")) if r.get("admet") is not None else None,
                    "is_pareto_optimal": r.get("is_pareto_optimal"),
                    "herg_risk_source": r.get("herg_risk_source"),
                    "p_herg_blocker": r.get("p_herg_blocker"),
                    "hepatotoxicity_risk": r.get("hepatotoxicity_risk"),
                    "p_dili": r.get("p_dili"),
                    "bbb_class": r.get("bbb_class"),
                    "p_bbb_plus": r.get("p_bbb_plus"),
                }
                for r in results
            ])

        await session.execute(text("""
            UPDATE unified_pipeline_jobs
            SET status = 'completed', completed_at = NOW(),
                total_input = :total_input,
                stage0_survivors = :stage0_survivors, stage1_survivors = :stage1_survivors,
                stage2_survivors = :stage2_survivors, total_retained = :total_retained,
                mean_score = :mean_score, p50_score = :p50_score,
                p90_score = :p90_score, p99_score = :p99_score,
                holomisha_certainty = :holomisha_certainty,
                precision_proof_hash = :precision_proof_hash,
                audit_hash = :audit_hash, rejection_log = :rejection_log,
                eu_ai_act_certificate = :eu_ai_act_certificate,
                precognition_applied = :precognition_applied,
                precognition_original_total = :precognition_original_total,
                pareto_optimal_count = :pareto_optimal_count,
                stage_times_ms = :stage_times_ms,
                amplitude = :amplitude, amplitude_saturated = :amplitude_saturated,
                amplitude_note = :amplitude_note
            WHERE id = :id
        """), {
            "id": job_id,
            "total_input": stats.get("total_input"),
            "stage0_survivors": stats.get("stage0_survivors"),
            "stage1_survivors": stats.get("stage1_survivors"),
            "stage2_survivors": stats.get("stage2_survivors"),
            "total_retained": stats.get("total_retained"),
            "mean_score": stats.get("mean_score"),
            "p50_score": stats.get("p50_score"),
            "p90_score": stats.get("p90_score"),
            "p99_score": stats.get("p99_score"),
            "holomisha_certainty": stats.get("holomisha_certainty"),
            "precision_proof_hash": stats.get("precision_proof_hash"),
            "audit_hash": stats.get("audit_hash"),
            "rejection_log": json.dumps(stats["rejection_log"]) if stats.get("rejection_log") is not None else None,
            "eu_ai_act_certificate": json.dumps(stats["eu_ai_act_certificate"]) if stats.get("eu_ai_act_certificate") is not None else None,
            "precognition_applied": stats.get("precognition_applied", False),
            "precognition_original_total": stats.get("precognition_original_total"),
            "pareto_optimal_count": stats.get("pareto_optimal_count"),
            "stage_times_ms": json.dumps(stats["stage_times_ms"]) if stats.get("stage_times_ms") is not None else None,
            # K-399 (23.09.2026): score_and_enrich_compounds() (shared with
            # the standalone Discovery Pipeline) always computes these --
            # this pipeline previously discarded them after Stage 5-8,
            # so a unified-pipeline caller never got the same honest
            # "amplitude term doesn't discriminate between compounds"
            # disclosure api/routes/pharma_discovery.py's own callers do.
            "amplitude": stats.get("amplitude"),
            "amplitude_saturated": stats.get("amplitude_saturated"),
            "amplitude_note": stats.get("amplitude_note"),
        })
        await session.commit()


async def mark_failed(job_id: str, error: str) -> None:
    async with AsyncSessionLocal() as session:
        await session.execute(text("""
            UPDATE unified_pipeline_jobs SET status = 'failed', error = :error, completed_at = NOW()
            WHERE id = :id
        """), {"id": job_id, "error": error[:2000]})
        await session.commit()


async def get_job(job_id: str, results_limit: int = 200, results_offset: int = 0) -> Optional[dict]:
    """Not account-scoped in the query itself -- the route checks
    job['account_id'] against the caller, same IDOR discipline as
    api.utils.prefilter_jobs.get_job."""
    async with AsyncSessionLocal() as session:
        row = await session.execute(text("""
            SELECT id, account_id, status, source_filename, target, min_score, top_k,
                   pharmacophore_dim_n, qubits, total_input,
                   stage0_survivors, stage1_survivors, stage2_survivors, total_retained,
                   mean_score, p50_score, p90_score, p99_score,
                   holomisha_certainty, precision_proof_hash,
                   audit_hash, rejection_log, eu_ai_act_certificate,
                   precognition_applied, precognition_original_total,
                   pareto_optimal_count, stage_times_ms,
                   amplitude, amplitude_saturated, amplitude_note,
                   request_params, error, created_at, started_at, completed_at
            FROM unified_pipeline_jobs WHERE id = :id
        """), {"id": job_id})
        rec = row.fetchone()
        if not rec:
            return None

        results_rows = await session.execute(text("""
            SELECT compound_id, smiles, score, mw, logp, hbd, hba,
                   rotatable_bonds, tpsa, pains_alert, structural_filter_alert,
                   delta_g_kcal_mol, target_similarity, binding_affinity_kcal_mol,
                   ic50_nm, pic50, potency_class, herg_risk, cyp3a4_risk,
                   qed_score, sa_score, novelty_score, admet, is_pareto_optimal,
                   herg_risk_source, p_herg_blocker, hepatotoxicity_risk, p_dili,
                   bbb_class, p_bbb_plus
            FROM unified_pipeline_results
            WHERE job_id = :job_id
            ORDER BY score DESC, id ASC
            LIMIT :limit OFFSET :offset
        """), {"job_id": job_id, "limit": results_limit, "offset": results_offset})
        result_records = results_rows.fetchall()

    m = rec._mapping
    return {
        "job_id": m["id"], "account_id": m["account_id"], "status": m["status"],
        "source_filename": m["source_filename"], "target": m["target"],
        "min_score": m["min_score"], "top_k": m["top_k"],
        "pharmacophore_dim_n": m["pharmacophore_dim_n"], "qubits": m["qubits"],
        "total_input": m["total_input"],
        "stage0_survivors": m["stage0_survivors"], "stage1_survivors": m["stage1_survivors"],
        "stage2_survivors": m["stage2_survivors"], "total_retained": m["total_retained"],
        "mean_score": m["mean_score"], "p50_score": m["p50_score"],
        "p90_score": m["p90_score"], "p99_score": m["p99_score"],
        "holomisha_certainty": m["holomisha_certainty"],
        "precision_proof_hash": m["precision_proof_hash"],
        "audit_hash": m["audit_hash"], "rejection_log": m["rejection_log"],
        "eu_ai_act_certificate": m["eu_ai_act_certificate"],
        "precognition_applied": bool(m["precognition_applied"]) if m["precognition_applied"] is not None else False,
        "precognition_original_total": m["precognition_original_total"],
        "precognition_disclosure": _coverage_disclosure(m["total_input"], m["precognition_original_total"]),
        "pareto_optimal_count": m["pareto_optimal_count"],
        "stage_times_ms": m["stage_times_ms"],
        "amplitude": m["amplitude"],
        "amplitude_saturated": bool(m["amplitude_saturated"]) if m["amplitude_saturated"] is not None else None,
        "amplitude_note": m["amplitude_note"],
        "request_params": json.loads(m["request_params"]) if m["request_params"] else None,
        "error": m["error"],
        "created_at": _isoformat(m["created_at"]), "started_at": _isoformat(m["started_at"]),
        "completed_at": _isoformat(m["completed_at"]),
        "results": [
            {
                "compound_id": r._mapping["compound_id"], "smiles": r._mapping["smiles"],
                "score": r._mapping["score"], "mw": r._mapping["mw"], "logp": r._mapping["logp"],
                "hbd": r._mapping["hbd"], "hba": r._mapping["hba"],
                "rotatable_bonds": r._mapping["rotatable_bonds"], "tpsa": r._mapping["tpsa"],
                "pains_alert": r._mapping["pains_alert"],
                "structural_filter_alert": r._mapping["structural_filter_alert"],
                "delta_g_kcal_mol": r._mapping["delta_g_kcal_mol"],
                "target_similarity": r._mapping["target_similarity"],
                "binding_affinity_kcal_mol": r._mapping["binding_affinity_kcal_mol"],
                "ic50_nm": r._mapping["ic50_nm"], "pic50": r._mapping["pic50"],
                "potency_class": r._mapping["potency_class"],
                "herg_risk": r._mapping["herg_risk"], "cyp3a4_risk": r._mapping["cyp3a4_risk"],
                "qed_score": r._mapping["qed_score"], "sa_score": r._mapping["sa_score"],
                "novelty_score": r._mapping["novelty_score"],
                "admet": r._mapping["admet"], "is_pareto_optimal": r._mapping["is_pareto_optimal"],
                "herg_risk_source": r._mapping["herg_risk_source"],
                "p_herg_blocker": r._mapping["p_herg_blocker"],
                "hepatotoxicity_risk": r._mapping["hepatotoxicity_risk"],
                "p_dili": r._mapping["p_dili"],
                "bbb_class": r._mapping["bbb_class"],
                "p_bbb_plus": r._mapping["p_bbb_plus"],
            }
            for r in result_records
        ],
    }


async def list_jobs(account_id: str, limit: int = 20, offset: int = 0) -> list[dict]:
    async with AsyncSessionLocal() as session:
        rows = await session.execute(text("""
            SELECT id, status, source_filename, target, min_score, top_k,
                   total_input, stage0_survivors, stage1_survivors,
                   stage2_survivors, total_retained, mean_score,
                   created_at, started_at, completed_at, error
            FROM unified_pipeline_jobs
            WHERE account_id = :account_id
            ORDER BY created_at DESC
            LIMIT :limit OFFSET :offset
        """), {"account_id": account_id, "limit": limit, "offset": offset})
        records = rows.fetchall()

    return [
        {
            "job_id": r._mapping["id"], "status": r._mapping["status"],
            "source_filename": r._mapping["source_filename"], "target": r._mapping["target"],
            "min_score": r._mapping["min_score"], "top_k": r._mapping["top_k"],
            "total_input": r._mapping["total_input"],
            "stage0_survivors": r._mapping["stage0_survivors"],
            "stage1_survivors": r._mapping["stage1_survivors"],
            "stage2_survivors": r._mapping["stage2_survivors"],
            "total_retained": r._mapping["total_retained"],
            "mean_score": r._mapping["mean_score"],
            "created_at": _isoformat(r._mapping["created_at"]),
            "started_at": _isoformat(r._mapping["started_at"]),
            "completed_at": _isoformat(r._mapping["completed_at"]),
            "error": r._mapping["error"],
        }
        for r in records
    ]


# ─── Background execution ───────────────────────────────────────────────────

async def run_unified_pipeline_job(
    job_id: str,
    candidates: List[Tuple[str, str, float]],  # (compound_id, smiles, pharmacophore_dim_n)
    min_score: float,
    top_k: Optional[int],
    pharmacophore_dim_n: float,
    target_pocket_volume_angstrom3: float,
    curated_target: Optional[str],
    detailed_rejection_log: bool,
    structural_filter: str,
    gate_on_structural_filter: bool,
    cascade_depth: str,
    precognition_presample: bool,
    qubits: int,
    certify: bool,
    system_id: str,
    soft_margin_gating: bool = True,  # K-384 (22.09.2026): default flipped from False
    soft_margin_threshold: float = 0.15,
    pareto_select: bool = False,
    include_evidence_package: bool = False,
    include_ai_components: bool = False,
    include_gap_analysis: bool = False,
    include_declaration_template: bool = False,
    anchor_on_chain: bool = False,
) -> None:
    """Runs as a FastAPI BackgroundTasks callback. Never raises -- failures
    are recorded on the job row (same discipline as
    api.utils.prefilter_jobs.run_prefilter_job).

    Stage 0-2: api.utils.prefilter_jobs.run_cascade_stages(), called with
    curated_target=None/reference_active_smiles=None -- the standalone
    pre-filter's own per-chunk Target-Aware Tanimoto boost (its Stage 3) is
    DELIBERATELY not reused here. Running it would blend target similarity
    into score_p using the cascade's own 0.5/0.5-weighted formula, and then
    Stage 4 below would blend target similarity AGAIN using Discovery's own
    0.6/0.4-weighted formula on top of that -- double-counting the same
    signal through two different composite formulas. Instead, target-aware
    ranking happens exactly ONCE (Stage 4), on the already-narrowed Stage-2
    survivor set, using Discovery's own formula -- the one K-291 confirmed
    (via the corrected value-based AUC re-check) gives the better ranking
    quality of the two.

    Stage 3-4: O(1) amplitude oracle + a single batched target-aware
    Tanimoto call (core/target_reference_screening.py -- the same function
    both systems already shared) over the Stage-2 survivors.

    Stage 5-8: api.routes.pharma_discovery.score_and_enrich_compounds() --
    Discovery's own composite scoring / holomisha proof / ADMET / Pareto /
    EU AI Act cert, unmodified, called on the assembled survivor list.
    """
    await mark_running(job_id)

    try:
        t_total = time.perf_counter()
        stage_times: Dict[str, float] = {}

        # ── Stage 0-2: Batch Grover Pre-Filter cascade ──────────────────────
        t0 = time.perf_counter()
        final_results, prefilter_stats = await run_cascade_stages(
            candidates=candidates,
            min_score=min_score,
            top_k=top_k,
            pharmacophore_dim_n=pharmacophore_dim_n,
            target_pocket_volume_angstrom3=target_pocket_volume_angstrom3,
            reference_active_smiles=None,
            curated_target=None,
            detailed_rejection_log=detailed_rejection_log,
            structural_filter=structural_filter,
            gate_on_structural_filter=gate_on_structural_filter,
            cascade_depth=cascade_depth,
            precognition_presample=precognition_presample,
            soft_margin_gating=soft_margin_gating,
            soft_margin_threshold=soft_margin_threshold,
            log_label=f"Unified pipeline job {job_id}",
        )
        stage_times["prefilter_cascade_ms"] = round((time.perf_counter() - t0) * 1000, 3)

        if not final_results:
            await mark_completed(job_id, {
                "total_input": prefilter_stats["total_input"],
                "stage0_survivors": prefilter_stats["stage0_survivors"],
                "stage1_survivors": prefilter_stats["stage1_survivors"],
                "stage2_survivors": prefilter_stats["total_retained"],
                "total_retained": 0,
                "mean_score": prefilter_stats["mean_score"],
                "p50_score": prefilter_stats["p50_score"],
                "p90_score": prefilter_stats["p90_score"],
                "p99_score": prefilter_stats["p99_score"],
                "holomisha_certainty": None, "precision_proof_hash": None,
                "audit_hash": prefilter_stats["audit_hash"],
                "rejection_log": prefilter_stats["rejection_log"],
                "eu_ai_act_certificate": None,
                "precognition_applied": prefilter_stats["precognition_applied"],
                "precognition_original_total": prefilter_stats["precognition_original_total"],
                "pareto_optimal_count": None,
                "stage_times_ms": stage_times,
            }, [])
            return

        # ── Stage 3: O(1) oracle amplitude ──────────────────────────────────
        t0 = time.perf_counter()
        _prob, x, y, engine = _amplitude(qubits)
        amp = _dominant(x, y)
        amplitude_saturated = amp > 0.999
        stage_times["amplitude_ms"] = round((time.perf_counter() - t0) * 1000, 3)

        # Convert prefilter survivors into Discovery-shaped compound dicts.
        # TPSA is computed fresh (K-294: the pre-filter's own descriptor set
        # never included it -- see api/utils/cheminformatics.py::calculate_tpsa's
        # docstring) -- cheap here since final_results is already top_k-bounded.
        compounds: List[Dict[str, Any]] = []
        for r in final_results:
            tpsa = calculate_tpsa(r.get("smiles")) if r.get("smiles") else None
            compounds.append({
                "compound_id": r["compound_id"],
                "smiles": r.get("smiles"),
                "mw": r["mw"] if r.get("mw") is not None else 300.0,
                "logp": r["logp"] if r.get("logp") is not None else 2.5,
                "hbd": r["hbd"] if r.get("hbd") is not None else 0,
                "hba": r["hba"] if r.get("hba") is not None else 0,
                "rot_bonds": r["rotatable_bonds"] if r.get("rotatable_bonds") is not None else 0,
                "tpsa": tpsa if tpsa is not None else 60.0,
                "prefilter_score_p": r["score_p"],
                "prefilter_delta_g_kcal_mol": r.get("delta_g_kcal_mol"),
                "prefilter_pains_alert": r.get("pains_alert"),
                "prefilter_structural_filter_alert": r.get("structural_filter_alert"),
            })

        # ── Stage 4: Target-aware Tanimoto (once, on the bounded survivors) ─
        t0 = time.perf_counter()
        used_target_aware = False
        if curated_target and compounds:
            from core.target_reference_screening import target_similarity_scores_batch
            smiles_list = [c["smiles"] for c in compounds]
            sims = target_similarity_scores_batch(smiles_list, curated_target)
            paired = [(c, s) for c, s in zip(compounds, sims) if s is not None]
            if paired:
                new_compounds = []
                for c, s in paired:
                    c["target_similarity"] = s["similarity"]
                    c["target_chembl_id"] = s["chembl_target_id"]
                    # K-300: feeds score_and_enrich_compounds' dynamic
                    # Tanimoto-blend weight (same fix as the standalone
                    # Discovery path -- shared code, K-294).
                    c["n_reference_compounds"] = s.get("n_reference_compounds")
                    new_compounds.append(c)
                compounds = new_compounds
                used_target_aware = True
        stage_times["target_similarity_ms"] = round((time.perf_counter() - t0) * 1000, 3)

        precognition_method = (
            "target_aware_tanimoto_ranked" if used_target_aware
            else "prefilter_cascade_ranked"
        )

        total_input = prefilter_stats["total_input"]
        n_sample = len(compounds)
        savings_pct = round((1 - n_sample / total_input) * 100, 2) if total_input else 0.0

        # ── Stage 5-8: Discovery's scoring / holomisha / ADMET / Pareto / cert
        from api.routes.pharma_discovery import score_and_enrich_compounds

        discovery_result = await score_and_enrich_compounds(
            compounds=compounds,
            n_compounds=total_input,
            n_sample=n_sample,
            savings_pct=savings_pct,
            amp=amp,
            amplitude_saturated=amplitude_saturated,
            engine=engine,
            qubits=qubits,
            data_source="unified_prefilter_survivors",
            precognition_method=precognition_method,
            compound_anomaly_summary=None,
            pipeline_id=job_id,
            stage_times=stage_times,
            t_total=t_total,
            target=curated_target or "unspecified",
            certify=certify,
            system_id=system_id,
            top_k=None,  # already bounded by the pre-filter's own top_k
            anomaly_by_compound_id=None,
            pareto_select=pareto_select,
            include_evidence_package=include_evidence_package,
            include_ai_components=include_ai_components,
            include_gap_analysis=include_gap_analysis,
            include_declaration_template=include_declaration_template,
            anchor_on_chain=anchor_on_chain,
        )

        stats = {
            "total_input": total_input,
            "stage0_survivors": prefilter_stats["stage0_survivors"],
            "stage1_survivors": prefilter_stats["stage1_survivors"],
            "stage2_survivors": prefilter_stats["total_retained"],
            "total_retained": len(discovery_result.lead_compounds),
            "mean_score": prefilter_stats["mean_score"],
            "p50_score": prefilter_stats["p50_score"],
            "p90_score": prefilter_stats["p90_score"],
            "p99_score": prefilter_stats["p99_score"],
            "holomisha_certainty": discovery_result.holomisha_certainty,
            "precision_proof_hash": discovery_result.precision_proof.get("proof_hash"),
            "audit_hash": prefilter_stats["audit_hash"],
            "rejection_log": prefilter_stats["rejection_log"],
            "eu_ai_act_certificate": discovery_result.certificate,
            "precognition_applied": prefilter_stats["precognition_applied"],
            "precognition_original_total": prefilter_stats["precognition_original_total"],
            "pareto_optimal_count": discovery_result.pareto_optimal_count,
            "stage_times_ms": discovery_result.stage_times_ms,
            # K-399 (23.09.2026): discovery_result already computed these
            # (score_and_enrich_compounds is shared with the standalone
            # Discovery Pipeline) -- read them back instead of discarding.
            "amplitude": discovery_result.amplitude,
            "amplitude_saturated": discovery_result.amplitude_saturated,
            "amplitude_note": discovery_result.amplitude_note,
        }

        final_leads = [
            {
                "compound_id": lead["compound_id"],
                "smiles": lead.get("smiles"),
                "score": lead["score"],
                "mw": lead.get("mw"), "logp": lead.get("logp"),
                "hbd": lead.get("hbd"), "hba": lead.get("hba"),
                "rotatable_bonds": lead.get("rot_bonds"),
                "tpsa": lead.get("tpsa"),
                "pains_alert": lead.get("prefilter_pains_alert"),
                "structural_filter_alert": lead.get("prefilter_structural_filter_alert"),
                "delta_g_kcal_mol": lead.get("prefilter_delta_g_kcal_mol"),
                "target_similarity": lead.get("target_similarity"),
                "binding_affinity_kcal_mol": lead.get("binding_affinity_kcal_mol"),
                "ic50_nm": lead.get("ic50_nm"), "pic50": lead.get("pic50"),
                "potency_class": lead.get("potency_class"),
                "herg_risk": lead.get("herg_risk"), "cyp3a4_risk": lead.get("cyp3a4_risk"),
                "qed_score": lead.get("qed_score"), "sa_score": lead.get("sa_score"),
                "novelty_score": lead.get("novelty_score"),
                "admet": lead.get("admet"), "is_pareto_optimal": lead.get("is_pareto_optimal"),
                "herg_risk_source": lead.get("herg_risk_source"),
                "p_herg_blocker": lead.get("p_herg_blocker"),
                "hepatotoxicity_risk": lead.get("hepatotoxicity_risk"),
                "p_dili": lead.get("p_dili"),
                "bbb_class": lead.get("bbb_class"),
                "p_bbb_plus": lead.get("p_bbb_plus"),
            }
            for lead in discovery_result.lead_compounds
        ]

        await mark_completed(job_id, stats, final_leads)

    except Exception as exc:
        logger.error("Unified pipeline job %s failed: %s", job_id, exc, exc_info=True)
        await mark_failed(job_id, str(exc))
