"""
Async job queue for the Batch Grover Pre-Filter cascade
(api/routes/pharma_prefilter.py).

K-249/K-253 (11.09.2026, audit/findings/K.md): integrates a two-month-old
design spec (D:\\A.B.S.O.L.U.T.E\\13.04-20.04\\префільтер_фінал.md — never
physically implemented) as a real 3-stage cascade, each stage independently
implemented and benchmarked for real before being wired together here:

  Stage 0 (Zero-IO, K-250)       core/zero_io_prefilter.py
  Stage 1 (Hilbert-Tree, K-251)  core/hilbert_tree_prefilter.py
  Stage 2 (Entropic Tensor, K-252) core/entropic_tensor_prefilter.py

Reuses the REAL engine throughout, never reimplements it:
api.routes._engine_shared._amplitude()/_dominant() for the O(1) score,
api.utils.cheminformatics.parse_smiles()/compute_ring_descriptors() for
descriptors, api.routes.pharma._pains_alert for structural alerts,
api.routes.pharma_library._lipinski for Rule of Five.

Same BackgroundTasks job-queue shape as api/utils/vqe_jobs.py/screening_jobs.py
-- a batch of up to ~100k SMILES rows is not a sub-second operation, so this
never runs synchronously inside a request.

K-294 (15.09.2026, audit/findings/K.md): the chunked Stage 0-2(+3) cascade
loop that used to live directly inside run_prefilter_job() is extracted into
run_cascade_stages() below -- a pure function that returns (final_results,
stats) WITHOUT touching the database. run_prefilter_job() is now a thin
wrapper: run_cascade_stages() -> optional EU AI Act cert -> mark_completed().
This is a behavior-preserving extraction (tests/unit/test_pharma_prefilter.py
stays green unchanged) done so api/utils/unified_pipeline_jobs.py (the new
Discovery+Pre-Filter unified pipeline, partner: "об'єднати діскавері з
пре-фільтром... це один інструмент з єтапами") can reuse the EXACT same
cascade logic on an in-memory candidate list instead of duplicating it.
"""
from __future__ import annotations

import json
import logging
import uuid
from typing import Any, Dict, List, Optional, Tuple

from core.precognition_sampling import coverage_disclosure as _coverage_disclosure

from sqlalchemy import text

from api.db.database import AsyncSessionLocal

logger = logging.getLogger(__name__)


def _isoformat(dt) -> Optional[str]:
    return dt.isoformat() if dt else None


async def create_job(
    account_id: str,
    source_filename: Optional[str],
    min_score: float,
    top_k: Optional[int],
    pharmacophore_dim_n: float,
    request_params: Dict[str, Any],
) -> str:
    job_id = str(uuid.uuid4())
    async with AsyncSessionLocal() as session:
        await session.execute(text("""
            INSERT INTO prefilter_jobs
              (id, account_id, status, source_filename, min_score, top_k,
               pharmacophore_dim_n, request_params)
            VALUES
              (:id, :account_id, 'queued', :source_filename, :min_score, :top_k,
               :pharmacophore_dim_n, :params)
        """), {
            "id": job_id,
            "account_id": account_id,
            "source_filename": source_filename,
            "min_score": min_score,
            "top_k": top_k,
            "pharmacophore_dim_n": pharmacophore_dim_n,
            "params": json.dumps(request_params),
        })
        await session.commit()
    return job_id


async def mark_running(job_id: str) -> None:
    async with AsyncSessionLocal() as session:
        await session.execute(text("""
            UPDATE prefilter_jobs SET status = 'running', started_at = NOW()
            WHERE id = :id
        """), {"id": job_id})
        await session.commit()


async def mark_completed(
    job_id: str,
    stats: Dict[str, Any],
    results: List[Dict[str, Any]],
) -> None:
    """Persists the (already min_score/top_k-filtered) survivors and closes
    out the job row. Bulk insert, not one row at a time -- results is
    bounded by top_k (default 100), not the raw input size."""
    async with AsyncSessionLocal() as session:
        if results:
            await session.execute(text("""
                INSERT INTO prefilter_results
                  (job_id, compound_id, smiles, score_p, mw, logp, hbd, hba,
                   rotatable_bonds, pains_alert, pains_smarts_alert,
                   structural_filter_alert, delta_g_kcal_mol, target_similarity,
                   soft_margin_multiplier)
                VALUES
                  (:job_id, :compound_id, :smiles, :score_p, :mw, :logp, :hbd, :hba,
                   :rotatable_bonds, :pains_alert, :pains_smarts_alert,
                   :structural_filter_alert, :delta_g_kcal_mol, :target_similarity,
                   :soft_margin_multiplier)
            """), [
                {
                    "job_id": job_id,
                    "compound_id": r["compound_id"],
                    "smiles": r.get("smiles"),
                    "score_p": r["score_p"],
                    "mw": r.get("mw"),
                    "logp": r.get("logp"),
                    "hbd": r.get("hbd"),
                    "hba": r.get("hba"),
                    "rotatable_bonds": r.get("rotatable_bonds"),
                    "pains_alert": json.dumps(r.get("pains_alert")) if r.get("pains_alert") is not None else None,
                    "pains_smarts_alert": json.dumps(r.get("pains_smarts_alert")) if r.get("pains_smarts_alert") is not None else None,
                    "structural_filter_alert": json.dumps(r.get("structural_filter_alert")) if r.get("structural_filter_alert") is not None else None,
                    "delta_g_kcal_mol": r.get("delta_g_kcal_mol"),
                    "target_similarity": r.get("target_similarity"),
                    "soft_margin_multiplier": r.get("soft_margin_multiplier"),
                }
                for r in results
            ])

        await session.execute(text("""
            UPDATE prefilter_jobs
            SET status = 'completed', completed_at = NOW(),
                total_input = :total_input, total_retained = :total_retained,
                stage0_survivors = :stage0_survivors, stage1_survivors = :stage1_survivors,
                mean_score = :mean_score, p50_score = :p50_score,
                p90_score = :p90_score, p99_score = :p99_score,
                audit_hash = :audit_hash, rejection_log = :rejection_log,
                eu_ai_act_certificate = :eu_ai_act_certificate,
                precognition_applied = :precognition_applied,
                precognition_original_total = :precognition_original_total,
                integrity_receipt = :integrity_receipt
            WHERE id = :id
        """), {
            "id": job_id,
            "total_input": stats.get("total_input"),
            "total_retained": stats.get("total_retained"),
            "stage0_survivors": stats.get("stage0_survivors"),
            "stage1_survivors": stats.get("stage1_survivors"),
            "mean_score": stats.get("mean_score"),
            "p50_score": stats.get("p50_score"),
            "p90_score": stats.get("p90_score"),
            "p99_score": stats.get("p99_score"),
            "audit_hash": stats.get("audit_hash"),
            "rejection_log": json.dumps(stats["rejection_log"]) if stats.get("rejection_log") is not None else None,
            "eu_ai_act_certificate": json.dumps(stats["eu_ai_act_certificate"]) if stats.get("eu_ai_act_certificate") is not None else None,
            "precognition_applied": stats.get("precognition_applied", False),
            "precognition_original_total": stats.get("precognition_original_total"),
            # K-467: same json.dumps-or-None convention as eu_ai_act_certificate above.
            "integrity_receipt": json.dumps(stats["integrity_receipt"]) if stats.get("integrity_receipt") is not None else None,
        })
        await session.commit()


async def mark_failed(job_id: str, error: str) -> None:
    async with AsyncSessionLocal() as session:
        await session.execute(text("""
            UPDATE prefilter_jobs SET status = 'failed', error = :error, completed_at = NOW()
            WHERE id = :id
        """), {"id": job_id, "error": error[:2000]})
        await session.commit()


async def get_job(job_id: str, results_limit: int = 200, results_offset: int = 0) -> Optional[dict]:
    """Not account-scoped in the query itself -- the route checks
    job['account_id'] against the caller (same IDOR discipline as
    GET /pharma/vqe/universal/jobs/{id}/GET /pharma/library/screen/jobs/{id})."""
    async with AsyncSessionLocal() as session:
        row = await session.execute(text("""
            SELECT id, account_id, status, source_filename, min_score, top_k,
                   pharmacophore_dim_n, total_input, total_retained,
                   stage0_survivors, stage1_survivors,
                   mean_score, p50_score, p90_score, p99_score,
                   audit_hash, rejection_log, eu_ai_act_certificate,
                   precognition_applied, precognition_original_total,
                   integrity_receipt,
                   request_params, error, created_at, started_at, completed_at
            FROM prefilter_jobs WHERE id = :id
        """), {"id": job_id})
        rec = row.fetchone()
        if not rec:
            return None

        results_rows = await session.execute(text("""
            SELECT compound_id, smiles, score_p, mw, logp, hbd, hba,
                   rotatable_bonds, pains_alert, pains_smarts_alert,
                   structural_filter_alert, delta_g_kcal_mol, target_similarity,
                   soft_margin_multiplier
            FROM prefilter_results
            WHERE job_id = :job_id
            ORDER BY score_p DESC, id ASC
            LIMIT :limit OFFSET :offset
        """), {"job_id": job_id, "limit": results_limit, "offset": results_offset})
        result_records = results_rows.fetchall()

    m = rec._mapping
    return {
        "job_id": m["id"],
        "account_id": m["account_id"],
        "status": m["status"],
        "source_filename": m["source_filename"],
        "min_score": m["min_score"],
        "top_k": m["top_k"],
        "pharmacophore_dim_n": m["pharmacophore_dim_n"],
        "total_input": m["total_input"],
        "total_retained": m["total_retained"],
        "stage0_survivors": m["stage0_survivors"],
        "stage1_survivors": m["stage1_survivors"],
        "mean_score": m["mean_score"],
        "p50_score": m["p50_score"],
        "p90_score": m["p90_score"],
        "p99_score": m["p99_score"],
        "audit_hash": m["audit_hash"],
        # rejection_log is a `json`-typed column -- already a native
        # list/None on read, same auto-decode behavior noted below for
        # pains_alert/pains_smarts_alert.
        "rejection_log": m["rejection_log"],
        # K-276: same auto-decoded json-typed column behavior as
        # rejection_log above -- None unless certify=True was requested.
        "eu_ai_act_certificate": m["eu_ai_act_certificate"],
        # K-281: False/None on every job created before this migration
        # (column defaults to NULL, not False) -- honestly reflects "this
        # job predates the feature" rather than fabricating a False.
        "precognition_applied": bool(m["precognition_applied"]) if m["precognition_applied"] is not None else False,
        "precognition_original_total": m["precognition_original_total"],
        "precognition_disclosure": _coverage_disclosure(m["total_input"], m["precognition_original_total"]),
        # K-467: same auto-decoded json-typed column behavior as
        # eu_ai_act_certificate/rejection_log above -- None on every job
        # created before this migration, or when integrity_receipt=False
        # was requested.
        "integrity_receipt": m["integrity_receipt"],
        "request_params": json.loads(m["request_params"]) if m["request_params"] else None,
        "error": m["error"],
        "created_at": _isoformat(m["created_at"]),
        "started_at": _isoformat(m["started_at"]),
        "completed_at": _isoformat(m["completed_at"]),
        "results": [
            {
                "compound_id": r._mapping["compound_id"],
                "smiles": r._mapping["smiles"],
                "score_p": r._mapping["score_p"],
                "mw": r._mapping["mw"],
                "logp": r._mapping["logp"],
                "hbd": r._mapping["hbd"],
                "hba": r._mapping["hba"],
                "rotatable_bonds": r._mapping["rotatable_bonds"],
                # asyncpg/SQLAlchemy already decodes a `json`-typed column
                # into a native dict on read (unlike request_params/error,
                # which are plain TEXT columns storing a JSON-encoded
                # string) -- json.loads() here double-decoded and crashed
                # on any completed job with results, caught live via a real
                # upload (K-249 verification).
                "pains_alert": r._mapping["pains_alert"],
                "pains_smarts_alert": r._mapping["pains_smarts_alert"],
                "structural_filter_alert": r._mapping["structural_filter_alert"],
                "delta_g_kcal_mol": r._mapping["delta_g_kcal_mol"],
                "target_similarity": r._mapping["target_similarity"],
                "soft_margin_multiplier": r._mapping["soft_margin_multiplier"],
            }
            for r in result_records
        ],
    }


async def list_jobs(account_id: str, limit: int = 20, offset: int = 0) -> list[dict]:
    """Job history for one account, newest first -- excludes the results
    list (fine for a single-job GET via get_job(), wasteful for a list)."""
    async with AsyncSessionLocal() as session:
        rows = await session.execute(text("""
            SELECT id, status, source_filename, min_score, top_k,
                   pharmacophore_dim_n, total_input, total_retained,
                   stage0_survivors, stage1_survivors,
                   mean_score, created_at, started_at, completed_at, error
            FROM prefilter_jobs
            WHERE account_id = :account_id
            ORDER BY created_at DESC
            LIMIT :limit OFFSET :offset
        """), {"account_id": account_id, "limit": limit, "offset": offset})
        records = rows.fetchall()

    return [
        {
            "job_id": r._mapping["id"],
            "status": r._mapping["status"],
            "source_filename": r._mapping["source_filename"],
            "min_score": r._mapping["min_score"],
            "top_k": r._mapping["top_k"],
            "pharmacophore_dim_n": r._mapping["pharmacophore_dim_n"],
            "total_input": r._mapping["total_input"],
            "total_retained": r._mapping["total_retained"],
            "stage0_survivors": r._mapping["stage0_survivors"],
            "stage1_survivors": r._mapping["stage1_survivors"],
            "mean_score": r._mapping["mean_score"],
            "created_at": _isoformat(r._mapping["created_at"]),
            "started_at": _isoformat(r._mapping["started_at"]),
            "completed_at": _isoformat(r._mapping["completed_at"]),
            "error": r._mapping["error"],
        }
        for r in records
    ]


# ─── Cascade execution (pure -- no DB) ──────────────────────────────────────

def _percentile(sorted_scores: List[float], pct: float) -> float:
    if not sorted_scores:
        return 0.0
    idx = min(int(len(sorted_scores) * pct), len(sorted_scores) - 1)
    return sorted_scores[idx]


def _compute_audit_hash(
    min_score: float, top_k: Optional[int], pharmacophore_dim_n: float,
    target_pocket_volume_angstrom3: float, curated_target: Optional[str],
    total_input: int, total_retained: int, final_results: List[Dict[str, Any]],
) -> str:
    """K-261 (12.09.2026, audit/findings/K.md): a reproducibility hash for
    this run -- adapted from 13.04-20.04/filter/ЖУРНАЛ АУДИТУ.md §3
    (відсів-салоєд.md::prefilter_engine_v2.py::_generate_run_id).
    Deliberately excludes job_id (a random UUID per submission) -- the
    point of a reproducibility hash is that two DIFFERENT job submissions
    of the SAME input library with the SAME cascade parameters produce the
    SAME hash, so a researcher (or auditor) can verify a re-run matches a
    prior one. This is a reproducibility fingerprint, NOT a certificate and
    NOT a regulatory-compliance claim -- callers must not present it as
    either."""
    import hashlib

    top = [
        {"compound_id": r["compound_id"], "score_p": round(float(r["score_p"]), 6)}
        for r in sorted(final_results, key=lambda c: c["score_p"], reverse=True)[:50]
    ]
    payload = {
        "params": {
            "min_score": min_score, "top_k": top_k,
            "pharmacophore_dim_n": pharmacophore_dim_n,
            "target_pocket_volume_angstrom3": target_pocket_volume_angstrom3,
            "curated_target": curated_target,
        },
        "total_input": total_input, "total_retained": total_retained,
        "top": top,
    }
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


_REJECTION_LOG_CAP = 500

# K-264 (12.09.2026, audit/findings/K.md): fixed-size chunking so peak
# memory (numpy arrays + descriptor_cache, the dominant cost per K-256's
# dissertation) scales with CHUNK_SIZE, not with the full input -- a
# researcher can upload a library of realistically any size (the API-
# layer byte/row ceiling is now a generous, not a memory-driven, cap; see
# api/routes/pharma_prefilter.py). Survivors across chunks are merged via
# a bounded min-heap of size effective_top_k, matching the map-reduce
# top-k pattern from 13.04-20.04/filter/ЖУРНАЛ АУДИТУ.md §4/§5
# (streaming_prefilter/merge_hpc_results) -- adapted to this cascade's
# own real stages, not a port of that prototype code.
#
# Honest, documented trade-off: per-chunk Hilbert-Tree branch-and-bound
# (Stage 1) prunes against min_score/target_n WITHIN each chunk, not one
# global tree over every Stage-0 survivor -- a candidate in a chunk with
# many strong competitors can be locally excluded from that chunk's own
# top-k merge step the same way it would from a single global ranking
# once top_k is applied at the end, so overall recall for the same top_k
# is equivalent; only the tree's internal pruning statistics are computed
# per chunk, not the accept/reject decision against min_score itself.
_CHUNK_SIZE = 50_000
_UNBOUNDED_TOP_K_MEMORY_CAP = 100_000  # bound memory even when top_k is None


async def run_cascade_stages(
    candidates: List[Tuple[str, str, float]],  # (compound_id, smiles, pharmacophore_dim_n)
    min_score: float,
    top_k: Optional[int],
    pharmacophore_dim_n: float,
    target_pocket_volume_angstrom3: float,
    reference_active_smiles: Optional[List[str]] = None,
    target_similarity_weight: float = 0.5,
    curated_target: Optional[str] = None,
    detailed_rejection_log: bool = False,
    structural_filter: str = "PAINS",
    gate_on_structural_filter: bool = False,
    cascade_depth: str = "full",
    precognition_presample: bool = False,
    soft_margin_gating: bool = True,  # K-384 (22.09.2026): default flipped from False, see run_cascade_stages docstring
    soft_margin_threshold: float = 0.15,
    log_label: str = "prefilter cascade",
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """The real Stage 0(Zero-IO)->1(Hilbert-Tree)->2(Entropic Tensor)[->3
    (Target-Aware Tanimoto)] cascade, extracted (K-294, 15.09.2026) from
    run_prefilter_job() so it can be reused verbatim by BOTH the standalone
    /pharma/prefilter/upload job AND api/utils/unified_pipeline_jobs.py's
    combined Discovery+Pre-Filter pipeline, instead of two copies of the
    same logic drifting apart over time.

    Pure function -- no database access, never marks a job failed/completed
    itself (the caller does that with the returned (final_results, stats)).
    Behavior is byte-identical to the pre-extraction inline version; see
    api/routes/pharma_prefilter.py::run_prefilter_job's original module
    docstring for the full per-stage rationale (Stage -1 cheap MW
    pre-screen, K-264 chunking, K-278 deferred SMARTS, etc.) -- all of it
    still applies here unchanged, just relocated.

    Returns (final_results, stats) where stats has every key
    mark_completed() expects EXCEPT eu_ai_act_certificate (a job-level
    concern -- system_id=job_id -- left to the caller to attach).

    soft_margin_gating (K-298, 18.09.2026; default flipped to True in
    K-384, 22.09.2026, audit/findings/K.md): pass False to reproduce the
    old hard-Lipinski-cutoff behavior. K-290/291 measured the real cost of
    that hard cutoff: ~27% of true actives get dropped by Stage 0's binary
    bit1 check before they ever reach target-aware scoring, purely for
    sitting a few Da/LogP units past a fixed line. K-298 live-verified
    +358 real compounds (+6.2%) rescued on the real 7831-compound Tox21
    library with no measured downside -- K-384 made this the default for
    every caller instead of requiring an explicit opt-in. When enabled,
    bit1 is set from a continuous penalty (core/zero_io_prefilter.py::
    soft_margin_multiplier) instead of a pass/fail check -- a compound
    survives Stage 0 if its multiplier >= soft_margin_threshold, and that
    real multiplier is carried forward and applied to its Stage 1/2 score
    (never silently dropped, never a free pass) so it still has to compete
    honestly against fully-compliant compounds for the final top_k. This
    necessarily weakens Stage 0 as a standalone gate -- the real filtering
    work shifts to the (already-existing) min_score comparison on the
    penalized score, a disclosed trade-off, not a defect. Stage -1's cheap
    MW pre-screen (below) is also bypassed when this is on, since it
    assumes the hard-cutoff semantics this feature replaces.
    """
    import asyncio
    import heapq

    import numpy as np

    from api.routes.pharma import _pains_alert
    from api.routes.pharma_library import _LIPINSKI_MW, _lipinski
    from api.utils.cheminformatics import (
        compute_filter_catalog_alert,
        compute_ring_descriptors,
        parse_smiles_batch,
    )
    from core.cheap_smiles_proxy import provably_exceeds_lipinski_mw, smiles_syntax_error
    from core.entropic_tensor_prefilter import calculate_3d_score, delta_g_kcal_mol
    from core.hilbert_tree_prefilter import build_tree, search_tree
    from core.zero_io_prefilter import (
        GATE_STRUCTURAL_FILTER_BIT,
        REQUIRED_MASK,
        is_valid_mask,
        pack_records,
        soft_margin_multiplier as _soft_margin_multiplier,
        unpack_records,
    )

    precognition_applied = False
    precognition_original_total: Optional[int] = None
    if precognition_presample:
        from core.precognition_sampling import (
            phi_equidistant_indices,
            precognition_sample_size,
        )
        original_total = len(candidates)
        if original_total > 0:
            k = precognition_sample_size(original_total)
            if k < original_total:
                sample_idx = phi_equidistant_indices(original_total, k)
                candidates = [candidates[i] for i in sample_idx]
                precognition_applied = True
                precognition_original_total = original_total

    total_input = len(candidates)
    required_mask = REQUIRED_MASK | (GATE_STRUCTURAL_FILTER_BIT if gate_on_structural_filter else 0)
    effective_top_k = top_k if top_k is not None else _UNBOUNDED_TOP_K_MEMORY_CAP

    rejection_log: List[Dict[str, Any]] = [] if detailed_rejection_log else None  # type: ignore[assignment]
    stage0_survivors_total = 0
    stage1_survivors_total = 0
    stage_minus1_skipped_total = 0
    result_heap: List[Tuple[float, int, Dict[str, Any]]] = []  # min-heap by score_p
    seq_counter = 0

    valid_refs = [s for s in (reference_active_smiles or []) if s and s.strip()]
    run_stage3 = bool(valid_refs or curated_target)
    weight = max(0.0, min(1.0, target_similarity_weight))
    if run_stage3:
        if curated_target:
            from core.target_reference_screening import target_similarity_scores_batch
        else:
            from core.target_reference_screening import custom_reference_similarity_scores_batch

    for chunk_start in range(0, total_input, _CHUNK_SIZE):
        chunk = candidates[chunk_start:chunk_start + _CHUNK_SIZE]
        chunk_len = len(chunk)

        # ── Descriptor pre-computation + Stage 0 bitmask construction ────
        id_lookup: List[str] = []
        smiles_lookup: List[str] = []
        descriptor_cache: Dict[int, Dict[str, Any]] = {}
        positional_ids = np.arange(chunk_len, dtype=np.uint64)
        dims = np.zeros(chunk_len, dtype=np.float32)
        flags = np.zeros(chunk_len, dtype=np.uint32)

        def _log_rejection(idx: int, stage: str, reason: str) -> None:
            if rejection_log is not None and len(rejection_log) < _REJECTION_LOG_CAP:
                rejection_log.append({
                    "compound_id": id_lookup[idx], "smiles": smiles_lookup[idx],
                    "stage": stage, "reason": reason,
                })

        pending_indices: List[int] = []
        pending_smiles: List[str] = []

        for i, (compound_id, smiles, dim_n) in enumerate(chunk):
            id_lookup.append(compound_id)
            smiles_lookup.append(smiles)
            dims[i] = dim_n

            # K-262: cheap, RDKit-free syntax classification -- purely a
            # legible REASON for the rejection log, never an accept/
            # reject decision on its own (a syntactically broken SMILES
            # fails parse_smiles_batch() below regardless of this check).
            if detailed_rejection_log:
                syntax_err = smiles_syntax_error(smiles)
                if syntax_err:
                    _log_rejection(i, "syntax", syntax_err)

            # Stage -1 (K-258): a real, provable lower bound on molecular
            # weight computed from the raw SMILES string ALONE (no RDKit/
            # native-engine call at all) -- if this bound already exceeds
            # the real Lipinski MW cutoff, the true MW (which only gets
            # heavier once hydrogens are added) is guaranteed to exceed
            # it too, so bit1 below would end up 0 regardless. Skipping
            # descriptor computation for such candidates reproduces the
            # exact same Stage 0 outcome (flags[i] stays 0 -> excluded by
            # required_mask) without paying that cost.
            if not soft_margin_gating and provably_exceeds_lipinski_mw(smiles, _LIPINSKI_MW):
                stage_minus1_skipped_total += 1
                _log_rejection(i, "stage_-1", "Доведена нижня межа маси (лише важкі атоми з "
                                               f"сирого SMILES) перевищує ліміт Lipinski MW={_LIPINSKI_MW}")
                continue  # flags[i] stays 0 -- same fate as a real Lipinski-MW failure

            pending_indices.append(i)
            pending_smiles.append(smiles)

        # K-272 (13.09.2026): ONE batched descriptor call for every
        # Stage-(-1) survivor in this chunk (Rust native, one FFI call,
        # Rayon-parallel internally -- ~31-39x measured vs the previous
        # per-compound parse_smiles() loop, audit/findings/K.md K-272),
        # instead of calling parse_smiles() once per compound inline.
        batch_desc = parse_smiles_batch(pending_smiles) if pending_smiles else []

        for i, smiles, desc in zip(pending_indices, pending_smiles, batch_desc):
            if desc.get("error"):
                _log_rejection(i, "stage_0", f"Не вдалось розпарсити SMILES: {desc.get('error')}")
                continue  # flags[i] stays 0 -- fails Stage 0 bitmask entirely

            bit_flags = 0b0001  # bit0: valid parse
            mw, logp = desc.get("mw"), desc.get("logp")
            hbd, hba = desc.get("hbd"), desc.get("hba")
            rot_bonds = desc.get("rot_bonds")

            if soft_margin_gating:
                # K-298: continuous multiplier replaces the hard pass/fail --
                # a compound survives bit1 if its penalty isn't too severe,
                # and the real multiplier (never 1.0-faked) is carried to
                # Stage 1/2 scoring below instead of granting a free pass.
                soft_mult = _soft_margin_multiplier(mw, logp, hbd, hba)
                if soft_mult >= soft_margin_threshold:
                    bit_flags |= 0b0010  # bit1: passes (softly)
            else:
                lipinski_pass = _lipinski(mw, logp, hbd, hba)
                if lipinski_pass is not False:
                    bit_flags |= 0b0010  # bit1: Lipinski pass (None=unknown treated permissively)
                soft_mult = 1.0  # neutral -- soft gating off, no score adjustment

            pains = (
                _pains_alert(mw, logp, hbd, hba, rot_bonds)
                if None not in (mw, logp, hbd, hba, rot_bonds)
                else {"type": "NONE", "count": 0, "details": []}
            )
            if pains.get("type") == "NONE":
                bit_flags |= 0b0100  # bit2: no PAINS alert

            # K-275 (14.09.2026, audit/findings/K.md): ring descriptors
            # come FREE out of the same batched Rust call above (the
            # engine already builds the ring-bond set to compute rot_
            # bonds) -- reuse them instead of a second, separate per-
            # compound RDKit round-trip. Measured as ~39% of full E2E
            # production time post-K-272 (Dissertation §10.6), the
            # largest remaining per-compound RDKit cost in this loop.
            # Falls back to the old per-compound call only when the
            # batch didn't come from the native engine (RDKit/pure-
            # Python fallback paths, which never had these 3 fields).
            if desc.get("ring_heavy_atoms") is not None:
                ring_desc = {
                    "ring_heavy_atoms": desc["ring_heavy_atoms"],
                    "total_heavy_atoms": desc["total_heavy_atoms"],
                    "molecular_volume_angstrom3": desc["molecular_volume_angstrom3"],
                    "engine": desc.get("engine"), "error": None,
                }
            else:
                ring_desc = compute_ring_descriptors(smiles)
            if not ring_desc.get("error"):
                bit_flags |= 0b1000  # bit3: 3D descriptors available

            # K-265/K-272 (13.09.2026, audit/findings/K.md -- cheap-then-
            # expensive cascade, same pattern as Stage -1's MW pre-screen):
            # RDKit's FilterCatalog SMARTS engine measured only ~667
            # compounds/sec (vs Rust's ~80-95k/sec for the descriptors
            # above) -- at full-library scale with gate_on_structural_
            # filter=True this was the single most expensive per-compound
            # call left in the hot loop. required_mask demands bit1
            # (Lipinski) AND bit2 (property-PAINS) AND bit3 (ring) AND
            # bit4 (this gate) all together -- so a candidate that has
            # ALREADY failed any of bits 1-3 can never survive Stage 0
            # regardless of what this check would say, and paying for
            # RDKit's SMARTS match on it is pure waste. Skipping it here
            # changes NOTHING about the final Stage 0 survivor set (only
            # already-doomed candidates are skipped), verified by
            # tests/unit/test_pharma_prefilter.py's existing structural-
            # filter suite staying green.
            structural_alert = None
            _CHEAP_GATES_PASSED = 0b1110  # bit1 | bit2 | bit3
            if gate_on_structural_filter and (bit_flags & _CHEAP_GATES_PASSED) == _CHEAP_GATES_PASSED:
                structural_alert = compute_filter_catalog_alert(smiles, structural_filter)
                if structural_alert.get("type") == "NONE":
                    bit_flags |= GATE_STRUCTURAL_FILTER_BIT  # bit4: clean per chosen catalog

            flags[i] = bit_flags
            descriptor_cache[i] = {
                "mw": mw, "logp": logp, "hbd": hbd, "hba": hba, "rot_bonds": rot_bonds,
                "pains": pains, "ring_desc": ring_desc, "structural_alert": structural_alert,
                "soft_margin_multiplier": soft_mult,
            }

            if detailed_rejection_log and (bit_flags & required_mask) != required_mask:
                failed_checks = []
                if not (bit_flags & 0b0010):
                    failed_checks.append("не пройшов Lipinski Rule-of-Five")
                if not (bit_flags & 0b0100):
                    failed_checks.append(f"PAINS-збіг (властивості): {pains.get('type')}")
                if not (bit_flags & 0b1000):
                    failed_checks.append(f"не вдалось обчислити кільцеві дескриптори: {ring_desc.get('error')}")
                if (gate_on_structural_filter and structural_alert is not None
                        and not (bit_flags & GATE_STRUCTURAL_FILTER_BIT)):
                    # structural_alert stays None (never evaluated -- see
                    # the cheap-then-expensive cascade above) when a
                    # cheaper mandatory check already failed; the reasons
                    # already appended above (Lipinski/PAINS-властивості/
                    # кільцеві дескриптори) fully explain the rejection
                    # in that case, so no fabricated "not run" entry here.
                    failed_checks.append(f"{structural_filter}-збіг: "
                                          f"{structural_alert.get('description')}")
                _log_rejection(i, "stage_0", "; ".join(failed_checks))

        # ── Stage 0: Zero-IO structural gate (this chunk) ─────────────────
        buffer = pack_records(positional_ids, dims, flags)
        records = unpack_records(buffer)
        stage0_mask = is_valid_mask(records["topo_flags"], required_mask)
        stage0_indices = np.where(stage0_mask)[0]
        stage0_survivors_total += int(len(stage0_indices))

        if len(stage0_indices) == 0:
            await asyncio.sleep(0)
            continue

        if cascade_depth == "stage0_only":
            # Stage 0 is a binary structural gate -- it has no numeric
            # score of its own. score_p=1.0 is an honest sentinel
            # ("passed the structural gate"), not a fabricated ranking;
            # disclosed in the docstring above and the UI.
            for idx in stage0_indices.tolist():
                d = descriptor_cache[idx]
                seq_counter += 1
                result = {
                    "compound_id": id_lookup[idx], "smiles": smiles_lookup[idx], "score_p": 1.0,
                    "mw": d["mw"], "logp": d["logp"], "hbd": d["hbd"], "hba": d["hba"],
                    "rotatable_bonds": d["rot_bonds"], "pains_alert": d["pains"],
                    "pains_smarts_alert": None, "structural_filter_alert": d["structural_alert"],
                    "delta_g_kcal_mol": None, "target_similarity": None,
                    # Not applied to the sentinel score_p (there is no real
                    # ranking at this depth to adjust) -- exposed for
                    # transparency only, same as the other two depths.
                    "soft_margin_multiplier": d["soft_margin_multiplier"],
                }
                if len(result_heap) < effective_top_k:
                    heapq.heappush(result_heap, (result["score_p"], seq_counter, result))
                elif result["score_p"] > result_heap[0][0]:
                    heapq.heapreplace(result_heap, (result["score_p"], seq_counter, result))
            await asyncio.sleep(0)
            continue

        # ── Stage 1: Hilbert-Tree O(log N) score-bound pruning (chunk) ────
        s0_ids = positional_ids[stage0_indices]
        s0_dims = dims[stage0_indices]
        s0_flags = flags[stage0_indices]

        tree = build_tree(s0_ids, s0_dims, s0_flags, leaf_size=1024)
        hilbert_hits, _hilbert_stats = search_tree(tree, min_score=min_score, target_n=pharmacophore_dim_n)
        stage1_survivors_total += int(len(hilbert_hits))

        if detailed_rejection_log:
            hilbert_survivor_ids = {int(numeric_id) for numeric_id, _ in hilbert_hits}
            for idx in s0_ids.tolist():
                if idx not in hilbert_survivor_ids:
                    _log_rejection(idx, "stage_1", "Amplitude score (Hilbert-Tree) нижче min_score "
                                                    f"для pharmacophore_dim_n={pharmacophore_dim_n}")

        if len(hilbert_hits) == 0:
            await asyncio.sleep(0)
            continue

        if cascade_depth == "stage0_1":
            for numeric_id, hilbert_score in hilbert_hits:
                idx = int(numeric_id)
                d = descriptor_cache[idx]
                seq_counter += 1
                result = {
                    "compound_id": id_lookup[idx], "smiles": smiles_lookup[idx],
                    "score_p": float(hilbert_score) * d["soft_margin_multiplier"],
                    "mw": d["mw"], "logp": d["logp"], "hbd": d["hbd"], "hba": d["hba"],
                    "rotatable_bonds": d["rot_bonds"], "pains_alert": d["pains"],
                    "pains_smarts_alert": None, "structural_filter_alert": d["structural_alert"],
                    "delta_g_kcal_mol": None, "target_similarity": None,
                    "soft_margin_multiplier": d["soft_margin_multiplier"],
                }
                if len(result_heap) < effective_top_k:
                    heapq.heappush(result_heap, (result["score_p"], seq_counter, result))
                elif result["score_p"] > result_heap[0][0]:
                    heapq.heapreplace(result_heap, (result["score_p"], seq_counter, result))
            await asyncio.sleep(0)
            continue

        # ── Stage 2: 3D Entropic Tensor refinement (chunk, batched K-279) ─
        # K-279: calculate_3d_score()/delta_g_kcal_mol() are pure NumPy
        # functions (accept arrays, §2.4) but were previously invoked once
        # PER CANDIDATE in this Python loop -- a real, measured constant-
        # factor overhead (Python function-call + scalar-to-array wrapping
        # per candidate), not an asymptotic-complexity issue (docs/papers/
        # CANDIDATE_DISSERTATION_PREFILTER_2026.md §2.4/§5.3). Batched here:
        # one array built per chunk, one call to each function for the
        # whole chunk, instead of len(hilbert_hits) calls to each.
        hit_indices = [int(numeric_id) for numeric_id, _ in hilbert_hits]
        hit_scores = [float(s) for _, s in hilbert_hits]
        # Defensive fallback only -- Stage 0's bit3 already excludes this
        # case in practice, kept in case that invariant ever changes, per
        # fail-open (use the Stage-1 score, don't drop a candidate that
        # already survived two real gates).
        valid_mask = [
            not (descriptor_cache[idx]["ring_desc"].get("error")
                 or descriptor_cache[idx]["ring_desc"].get("ring_heavy_atoms") is None)
            for idx in hit_indices
        ]

        score_3d_all: List[float] = list(hit_scores)
        dg_all: List[Optional[float]] = [None] * len(hit_indices)

        valid_local = [i for i, v in enumerate(valid_mask) if v]
        if valid_local:
            rings = [descriptor_cache[hit_indices[i]]["ring_desc"] for i in valid_local]
            base_p_arr = np.array([hit_scores[i] for i in valid_local], dtype=np.float64)
            rot_bonds_arr = np.array(
                [descriptor_cache[hit_indices[i]]["rot_bonds"] or 0 for i in valid_local],
                dtype=np.float64,
            )
            ring_heavy_arr = np.array([r["ring_heavy_atoms"] for r in rings], dtype=np.float64)
            total_heavy_arr = np.array([r["total_heavy_atoms"] for r in rings], dtype=np.float64)
            mol_vol_arr = np.array([r["molecular_volume_angstrom3"] for r in rings], dtype=np.float64)

            score_3d_arr = calculate_3d_score(
                base_p=base_p_arr,
                rotatable_bonds=rot_bonds_arr,
                ring_heavy_atoms=ring_heavy_arr,
                total_heavy_atoms=total_heavy_arr,
                molecular_volume_angstrom3=mol_vol_arr,
                target_pocket_volume_angstrom3=target_pocket_volume_angstrom3,
            )
            dg_arr = delta_g_kcal_mol(score_3d_arr)

            for j, i in enumerate(valid_local):
                score_3d_all[i] = float(score_3d_arr[j])
                dg_all[i] = float(dg_arr[j])

        chunk_final_results: List[Dict[str, Any]] = []
        for i, idx in enumerate(hit_indices):
            d = descriptor_cache[idx]
            # K-298: real multiplier (1.0 when soft_margin_gating is off --
            # no behavior change) applied here, before the min_score check
            # below -- a borderline compound competes on its true, penalized
            # score instead of getting a free pass or a silent Stage-0 drop.
            score_3d = score_3d_all[i] * d["soft_margin_multiplier"]
            dg = dg_all[i]

            if score_3d < min_score:
                _log_rejection(idx, "stage_2", f"3D score {score_3d:.4f} < min_score {min_score} "
                                                "після стеричного/ентропійного штрафу")
                continue

            smiles_i = smiles_lookup[idx]
            # K-278: pains_smarts_alert/structural_filter_alert (RDKit
            # FilterCatalog SMARTS search, K-259/K-265) are informational
            # only -- nothing downstream (Stage 3 boosting, the global
            # top_k heap merge below, or _compute_audit_hash) reads them.
            # Computing them here, per chunk, for every Stage-2 candidate
            # that clears min_score wastes work on candidates that later
            # lose the GLOBAL top_k competition to other chunks (measured
            # 54.0-58.2% of total runtime, docs/papers/
            # CANDIDATE_DISSERTATION_PREFILTER_2026.md §4.5-4.6) --
            # deferred to a single pass over the true final_results,
            # after the heap merge, at the bottom of this function.
            # Reuse the Stage 0 verdict for free when gating already
            # computed it; otherwise leave a None placeholder for now.
            structural_alert = d["structural_alert"]

            chunk_final_results.append({
                "compound_id": id_lookup[idx],
                "smiles": smiles_i,
                "score_p": score_3d,
                "mw": d["mw"], "logp": d["logp"], "hbd": d["hbd"], "hba": d["hba"],
                "rotatable_bonds": d["rot_bonds"], "pains_alert": d["pains"],
                "pains_smarts_alert": None,
                "structural_filter_alert": structural_alert,
                "delta_g_kcal_mol": dg,
                "target_similarity": None,
                "soft_margin_multiplier": d["soft_margin_multiplier"],
            })

        # ── Stage 3 (optional): Target-Aware Tanimoto boost (chunk) ──────
        # K-260: curated_target (a real, already-curated ChEMBL target) is
        # an alternative to a researcher-supplied reference_active_smiles
        # list -- mutually exclusive at the API layer (pharma_prefilter.py
        # rejects both being set), so at most one branch ever runs.
        if run_stage3 and chunk_final_results:
            query_smiles = [r["smiles"] for r in chunk_final_results]
            if curated_target:
                similarities = [
                    (m or {}).get("similarity") if isinstance(m, dict) else m
                    for m in target_similarity_scores_batch(query_smiles, curated_target)
                ]
            else:
                similarities = custom_reference_similarity_scores_batch(query_smiles, valid_refs)

            boosted: List[Dict[str, Any]] = []
            for r, sim in zip(chunk_final_results, similarities):
                if sim is None:
                    # Unparseable query SMILES for fingerprinting (already
                    # passed Stage 0's real parse_smiles() gate in
                    # practice) -- fail-open: keep the pre-boost score
                    # rather than drop a candidate that survived three
                    # real gates already.
                    boosted.append(r)
                    continue
                blended = weight * sim + (1.0 - weight) * r["score_p"]
                if blended < min_score:
                    if rejection_log is not None and len(rejection_log) < _REJECTION_LOG_CAP:
                        rejection_log.append({
                            "compound_id": r["compound_id"], "smiles": r["smiles"],
                            "stage": "stage_3",
                            "reason": f"Змішаний score {blended:.4f} < min_score {min_score} "
                                      "після Target-Aware Tanimoto",
                        })
                    continue
                r = dict(r)
                r["score_p"] = blended
                r["target_similarity"] = round(float(sim), 4)
                boosted.append(r)
            chunk_final_results = boosted

        for r in chunk_final_results:
            seq_counter += 1
            if len(result_heap) < effective_top_k:
                heapq.heappush(result_heap, (r["score_p"], seq_counter, r))
            elif r["score_p"] > result_heap[0][0]:
                heapq.heapreplace(result_heap, (r["score_p"], seq_counter, r))

        await asyncio.sleep(0)  # yield control between chunks

    if stage_minus1_skipped_total:
        logger.info(
            "%s: Stage -1 cheap MW pre-screen skipped RDKit "
            "for %d/%d candidates (provably over the Lipinski MW cutoff "
            "from the raw SMILES alone)", log_label, stage_minus1_skipped_total, total_input,
        )

    # Stable score-descending sort (ties broken by insertion order via seq).
    final_results = [item[2] for item in sorted(result_heap, key=lambda x: (-x[0], x[1]))]

    # K-278: pains_smarts_alert/structural_filter_alert deferred from the
    # per-chunk Stage-2 loop above -- compute now, once, only for the
    # candidates that actually won the GLOBAL top_k competition (bounded
    # by len(final_results) <= top_k), not every per-chunk Stage-2
    # survivor. Only the "full" cascade ever populates these fields
    # (stage0_only/stage0_1 intentionally leave them None -- an explicit
    # speed/depth trade-off predating this fix, K-265).
    if cascade_depth == "full":
        for r in final_results:
            structural_alert = r["structural_filter_alert"]
            if structural_alert is None:
                structural_alert = compute_filter_catalog_alert(r["smiles"], structural_filter)
            pains_smarts = (
                structural_alert if structural_filter == "PAINS"
                else compute_filter_catalog_alert(r["smiles"], "PAINS")
            )
            if pains_smarts.get("type") == "PAINS_MATCH":
                pains_smarts = {**pains_smarts, "type": "PAINS_SMARTS_MATCH"}
            r["structural_filter_alert"] = structural_alert
            r["pains_smarts_alert"] = pains_smarts

    scores = sorted(c["score_p"] for c in final_results)
    audit_hash = _compute_audit_hash(
        min_score, top_k, pharmacophore_dim_n,
        target_pocket_volume_angstrom3, curated_target,
        total_input, len(final_results), final_results,
    )
    stats = {
        "total_input": total_input,
        "total_retained": len(final_results),
        "stage0_survivors": stage0_survivors_total,
        "stage1_survivors": stage1_survivors_total,
        "mean_score": (sum(scores) / len(scores)) if scores else 0.0,
        "p50_score": _percentile(scores, 0.50),
        "p90_score": _percentile(scores, 0.90),
        "p99_score": _percentile(scores, 0.99),
        "audit_hash": audit_hash,
        "rejection_log": rejection_log,
        "precognition_applied": precognition_applied,
        "precognition_original_total": precognition_original_total,
        # ISS-040: what a sampled run can and cannot claim
        "precognition_disclosure": _coverage_disclosure(total_input, precognition_original_total),
    }
    return final_results, stats


async def run_prefilter_job(
    job_id: str,
    candidates: List[Tuple[str, str, float]],  # (compound_id, smiles, pharmacophore_dim_n)
    min_score: float,
    top_k: Optional[int],
    pharmacophore_dim_n: float,
    target_pocket_volume_angstrom3: float,
    reference_active_smiles: Optional[List[str]] = None,
    target_similarity_weight: float = 0.5,
    curated_target: Optional[str] = None,
    detailed_rejection_log: bool = False,
    structural_filter: str = "PAINS",
    gate_on_structural_filter: bool = False,
    cascade_depth: str = "full",
    certify: bool = False,
    precognition_presample: bool = False,
    soft_margin_gating: bool = True,  # K-384 (22.09.2026): default flipped from False
    soft_margin_threshold: float = 0.15,
    integrity_receipt: bool = True,
    anchor_integrity_receipt: bool = False,
) -> None:
    """Runs as a FastAPI BackgroundTasks callback, after the 202 response was
    already sent. Never raises -- failures are recorded on the job row.

    K-294 (15.09.2026): now a thin wrapper -- the actual 3(+1)-stage cascade
    (Zero-IO -> Hilbert-Tree -> Entropic Tensor -> optional Target-Aware
    Tanimoto) lives in run_cascade_stages() above (see its own docstring for
    the full per-stage rationale); this function's job is DB lifecycle
    (mark_running -> run the cascade -> optional EU AI Act cert ->
    mark_completed/mark_failed) plus this job's own job_id-scoped
    certificate, which is NOT part of the reusable cascade (a different
    system_id semantics than the unified pipeline's own certification
    stage uses).

    K-264 (chunked/streaming): candidates are processed in fixed-size
    chunks (_CHUNK_SIZE) with survivors merged into a bounded top-k
    min-heap across chunks, so peak memory no longer scales with the full
    input size -- see run_cascade_stages' own chunking for the honest
    per-chunk-pruning trade-off this implies.

    Every stage calls the same real, already-routed engine -- none of this
    reimplements core/CORE_FREEZE_CERTIFICATE.md's frozen formula."""
    # K-467 (08.10.2026, audit/findings/K.md): snapshot the amplitude
    # unitarity canary (K-465) BEFORE this job's own compute starts, so
    # the integrity_receipt built below can report a per-job DELTA --
    # never the worker-lifetime cumulative counters, which would
    # falsely attribute another job's (or another request's) violations
    # to this one.
    _canary_before = None
    if integrity_receipt:
        try:
            from core.amplitude_unitarity_canary import canary_status
            _canary_before = canary_status()
        except Exception as exc:
            logger.warning("Prefilter job %s: canary snapshot (before) failed: %s", job_id, exc)

    await mark_running(job_id)

    try:
        final_results, stats = await run_cascade_stages(
            candidates=candidates,
            min_score=min_score,
            top_k=top_k,
            pharmacophore_dim_n=pharmacophore_dim_n,
            target_pocket_volume_angstrom3=target_pocket_volume_angstrom3,
            reference_active_smiles=reference_active_smiles,
            target_similarity_weight=target_similarity_weight,
            curated_target=curated_target,
            detailed_rejection_log=detailed_rejection_log,
            structural_filter=structural_filter,
            gate_on_structural_filter=gate_on_structural_filter,
            cascade_depth=cascade_depth,
            precognition_presample=precognition_presample,
            soft_margin_gating=soft_margin_gating,
            soft_margin_threshold=soft_margin_threshold,
            log_label=f"Prefilter job {job_id}",
        )

        # K-276 (14.09.2026, audit/findings/K.md, Dissertation
        # Recommendation §9.4): opt-in EU AI Act Article 9 assessment,
        # same infrastructure/pattern already used by pharma.py/pharma_
        # cascade.py/pharma_chem.py/pharma_discovery.py/universal_
        # cascade.py (api/utils/eu_ai_act.py) -- never blocks or changes
        # the cascade's own accept/reject behavior, purely additive. The
        # real, already-computed audit_hash (K-261, this job's own
        # reproducibility fingerprint) is attached as supporting evidence
        # alongside the standard assessment, not passed AS the O(1)
        # amplitude_proof field (a different, specific meaning -- this
        # cascade's score isn't the frozen amplitude formula's own proof).
        eu_ai_act_certificate = None
        if certify:
            try:
                from api.utils.eu_ai_act import assess_article9, issue_certificate
                assessment = assess_article9(system_id=job_id, domain="pharma")
                if assessment.compliant:
                    cert = issue_certificate(assessment, job_id, 1.0)
                    eu_ai_act_certificate = {
                        "certificate_id": cert.certificate_id,
                        "issued_at": cert.issued_at,
                        "domain": cert.domain,
                        "risk_level": cert.risk_level,
                        "overall_score": cert.overall_score,
                        "immutable_hash": cert.immutable_hash,
                        "audit_hash": stats["audit_hash"],
                    }
                else:
                    eu_ai_act_certificate = {
                        "compliant": False,
                        "overall_score": assessment.overall_score,
                        "risk_level": assessment.risk_level.value,
                        "failed_checks": [c.requirement_id for c in assessment.checks if not c.passed],
                    }
            except Exception as exc:
                logger.warning("Prefilter job %s: EU AI Act assessment failed, "
                                "continuing without certificate: %s", job_id, exc)
        stats["eu_ai_act_certificate"] = eu_ai_act_certificate

        # K-467 (08.10.2026, audit/findings/K.md): Computation Integrity
        # Receipt -- combines the already-real, already-tested
        # core/reproducibility_receipt.py (SHA-256 of this job's own
        # inputs/outputs, no new math) with core/amplitude_unitarity_
        # canary.py's (K-465) hardware/numerical integrity signal,
        # captured as a DELTA across exactly this job's run (not the
        # worker-lifetime cumulative counters -- see the "before"
        # snapshot taken above mark_running). On by default: unlike
        # certify/anchor_on_chain, this costs no real compute (a hash of
        # already-computed stats) and no real money -- never blocks or
        # changes the cascade's own accept/reject behavior, purely
        # additive, never raises.
        receipt = None
        if integrity_receipt:
            try:
                from core.reproducibility_receipt import compute_receipt
                from core.amplitude_unitarity_canary import canary_status
                canary_after = canary_status()
                before = _canary_before or {"total_checks": 0, "total_violations": 0, "persistent_events": []}
                new_persistent = [
                    e for e in canary_after["persistent_events"]
                    if e not in before["persistent_events"]
                ]
                canary_delta = {
                    "checks": canary_after["total_checks"] - before["total_checks"],
                    "violations": canary_after["total_violations"] - before["total_violations"],
                    "persistent_events_during_job": new_persistent,
                }
                receipt = compute_receipt(
                    method="pharma_prefilter_cascade",
                    inputs={
                        "job_id": job_id,
                        "min_score": min_score,
                        "top_k": top_k,
                        "pharmacophore_dim_n": pharmacophore_dim_n,
                        "target_pocket_volume_angstrom3": target_pocket_volume_angstrom3,
                        "structural_filter": structural_filter,
                        "cascade_depth": cascade_depth,
                        "curated_target": curated_target,
                        "candidate_count": len(candidates),
                    },
                    output={
                        "stats_audit_hash": stats.get("audit_hash"),
                        "total_retained": stats.get("total_retained"),
                        "canary_delta": canary_delta,
                    },
                )
                receipt = {**receipt, "canary_delta": canary_delta}

                if anchor_integrity_receipt:
                    try:
                        # Reuse pharma_discovery.py's already-live anchoring
                        # helper verbatim (same singleton Web3 registry,
                        # same disclosed-never-raises contract) instead of
                        # re-deriving the registry access here.
                        from api.routes.pharma_discovery import _try_anchor_receipt
                        receipt["blockchain_anchor"] = await _try_anchor_receipt(receipt)
                    except Exception as exc:
                        logger.warning("Prefilter job %s: on-chain anchor failed: %s", job_id, exc)
                        receipt["blockchain_anchor"] = {"anchored": False, "reason": str(exc)}
            except Exception as exc:
                logger.warning("Prefilter job %s: integrity receipt failed, "
                                "continuing without it: %s", job_id, exc)
        stats["integrity_receipt"] = receipt

        await mark_completed(job_id, stats, final_results)

    except Exception as exc:
        logger.error("Prefilter job %s failed: %s", job_id, exc, exc_info=True)
        await mark_failed(job_id, str(exc))
