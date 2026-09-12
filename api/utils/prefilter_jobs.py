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
"""
from __future__ import annotations

import json
import logging
import uuid
from typing import Any, Dict, List, Optional, Tuple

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
                   delta_g_kcal_mol, target_similarity)
                VALUES
                  (:job_id, :compound_id, :smiles, :score_p, :mw, :logp, :hbd, :hba,
                   :rotatable_bonds, :pains_alert, :pains_smarts_alert,
                   :delta_g_kcal_mol, :target_similarity)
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
                    "delta_g_kcal_mol": r.get("delta_g_kcal_mol"),
                    "target_similarity": r.get("target_similarity"),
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
                audit_hash = :audit_hash, rejection_log = :rejection_log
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
                   audit_hash, rejection_log,
                   request_params, error, created_at, started_at, completed_at
            FROM prefilter_jobs WHERE id = :id
        """), {"id": job_id})
        rec = row.fetchone()
        if not rec:
            return None

        results_rows = await session.execute(text("""
            SELECT compound_id, smiles, score_p, mw, logp, hbd, hba,
                   rotatable_bonds, pains_alert, pains_smarts_alert,
                   delta_g_kcal_mol, target_similarity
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
                "delta_g_kcal_mol": r._mapping["delta_g_kcal_mol"],
                "target_similarity": r._mapping["target_similarity"],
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


# ─── Background execution ───────────────────────────────────────────────────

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
) -> None:
    """Runs as a FastAPI BackgroundTasks callback, after the 202 response was
    already sent. Never raises -- failures are recorded on the job row.

    The real 3-stage cascade (K-253, replacing K-249's single-stage version),
    plus an OPTIONAL 4th stage (K-257, "Target-Aware Tanimoto"):

      Stage 0 (Zero-IO): real descriptors computed once per candidate
      (parse_smiles + compute_ring_descriptors + _lipinski + _pains_alert),
      packed into a topo_flags bitmask (bit0=valid parse, bit1=Lipinski
      pass, bit2=no PAINS alert, bit3=3D descriptors available), filtered
      via core/zero_io_prefilter.py's vectorized bitmask scan.

      Stage 1 (Hilbert-Tree): a tree built over the Stage-0 survivors'
      OWN pharmacophore_dim_n (per-row 'n' CSV column if present, else the
      request default), branch-and-bound pruned against target_n=
      pharmacophore_dim_n and min_score via core/hilbert_tree_prefilter.py
      -- this is where most of the funnel narrowing happens.

      Stage 2 (Entropic Tensor): the Stage-1 survivors' Hilbert scores are
      refined by real conformational-entropy/rigidity/steric penalties
      (core/entropic_tensor_prefilter.py) using each candidate's own
      ring/heavy-atom/volume descriptors -- a candidate that barely passed
      Stage 1 can still be rejected here if min_score is not met again
      after the 3D penalty, same progressive-narrowing pattern as
      api/routes/pharma_cascade.py's own multi-stage design. Each Stage-2
      survivor also gets a real SMARTS-substructure PAINS check (K-259,
      api/utils/cheminformatics.py::compute_smarts_pains_alert -- RDKit's
      480-pattern FilterCatalog), stored as pains_smarts_alert ALONGSIDE
      the existing property-based pains_alert -- an additional disclosure
      signal, never used to filter or re-rank (a candidate is never
      rejected here for a SMARTS match the researcher hasn't asked to
      gate on).

      Stage 3 (Target-Aware Tanimoto, OPTIONAL, off by default): only runs
      when the researcher explicitly supplies reference_active_smiles --
      real, known active compounds for THEIR target (not one of the 8
      curated targets in core/target_reference_screening.py's joblib
      database, which is a separate, complementary path). Stage-2
      survivors' real Morgan fingerprints (RDKit) are compared via max
      2D Tanimoto similarity against the supplied references
      (core/target_reference_screening.py::custom_reference_similarity_scores_batch)
      and blended into the final score:
      `final = target_similarity_weight * similarity + (1 - weight) * score_3d`.
      The researcher's decision alone turns this on and sets its weight --
      the platform never infers or guesses reference actives. A candidate
      can still fail min_score after this blend and be dropped, same
      progressive-narrowing rule as every other stage; it is never used to
      resurrect a Stage-0/1/2 rejection.

    curated_target (K-260, alternative to reference_active_smiles): picks
    one of core/target_reference_screening.py's 137 already-curated real
    ChEMBL-active targets instead of requiring the researcher to source
    their own reference SMILES -- routes Stage 3 through
    target_similarity_scores_batch() instead of
    custom_reference_similarity_scores_batch(), same blending formula.

    detailed_rejection_log (K-262, off by default): when true, records a
    bounded (500-entry) {compound_id, smiles, stage, reason} list of WHY
    each excluded candidate was dropped -- including a real, RDKit-free
    SMILES syntax check (core/cheap_smiles_proxy.py::smiles_syntax_error,
    balanced brackets + ring-closure-digit parity) for a specific reason
    instead of a generic "invalid SMILES". Adds no behavior change to
    accept/reject decisions, only a legible reason when a researcher wants
    to debug why their whole library got filtered out.

    Every stage calls the same real, already-routed engine -- none of this
    reimplements core/CORE_FREEZE_CERTIFICATE.md's frozen formula."""
    await mark_running(job_id)

    try:
        import numpy as np

        from api.routes.pharma import _pains_alert
        from api.routes.pharma_library import _LIPINSKI_MW, _lipinski
        from api.utils.cheminformatics import (
            compute_ring_descriptors,
            compute_smarts_pains_alert,
            parse_smiles,
        )
        from core.cheap_smiles_proxy import provably_exceeds_lipinski_mw, smiles_syntax_error
        from core.entropic_tensor_prefilter import calculate_3d_score, delta_g_kcal_mol
        from core.hilbert_tree_prefilter import build_tree, search_tree
        from core.zero_io_prefilter import is_valid_mask, pack_records, unpack_records

        total_input = len(candidates)

        # ── Descriptor pre-computation + Stage 0 bitmask construction ────────
        id_lookup: List[str] = []
        smiles_lookup: List[str] = []
        descriptor_cache: Dict[int, Dict[str, Any]] = {}
        positional_ids = np.arange(total_input, dtype=np.uint64)
        dims = np.zeros(total_input, dtype=np.float32)
        flags = np.zeros(total_input, dtype=np.uint32)

        rejection_log: List[Dict[str, Any]] = [] if detailed_rejection_log else None  # type: ignore[assignment]

        def _log_rejection(idx: int, stage: str, reason: str) -> None:
            if rejection_log is not None and len(rejection_log) < _REJECTION_LOG_CAP:
                rejection_log.append({
                    "compound_id": id_lookup[idx], "smiles": smiles_lookup[idx],
                    "stage": stage, "reason": reason,
                })

        stage_minus1_skipped = 0
        for i, (compound_id, smiles, dim_n) in enumerate(candidates):
            id_lookup.append(compound_id)
            smiles_lookup.append(smiles)
            dims[i] = dim_n

            # K-262: cheap, RDKit-free syntax classification -- purely a
            # legible REASON for the rejection log, never an accept/reject
            # decision on its own (a syntactically broken SMILES fails
            # parse_smiles() below regardless of this check).
            if detailed_rejection_log:
                syntax_err = smiles_syntax_error(smiles)
                if syntax_err:
                    _log_rejection(i, "syntax", syntax_err)

            # Stage -1 (K-258): a real, provable lower bound on molecular
            # weight computed from the raw SMILES string ALONE (no RDKit
            # call at all) -- if this bound already exceeds the real
            # Lipinski MW cutoff, the true MW (which only gets heavier
            # once hydrogens are added) is guaranteed to exceed it too, so
            # bit1 below would end up 0 regardless. Skipping parse_smiles()/
            # compute_ring_descriptors() for such candidates reproduces the
            # exact same Stage 0 outcome (flags[i] stays 0 -> excluded by
            # REQUIRED_MASK) without paying RDKit's cost, which K-256's
            # dissertation measured as >99% of this job's wall-clock time.
            if provably_exceeds_lipinski_mw(smiles, _LIPINSKI_MW):
                stage_minus1_skipped += 1
                _log_rejection(i, "stage_-1", "Доведена нижня межа маси (лише важкі атоми з "
                                               f"сирого SMILES) перевищує ліміт Lipinski MW={_LIPINSKI_MW}")
                continue  # flags[i] stays 0 -- same fate as a real Lipinski-MW failure

            desc = parse_smiles(smiles)
            if desc.get("error"):
                _log_rejection(i, "stage_0", f"RDKit не зміг розпарсити SMILES: {desc.get('error')}")
                continue  # flags[i] stays 0 -- fails Stage 0 bitmask entirely

            bit_flags = 0b0001  # bit0: valid parse
            mw, logp = desc.get("mw"), desc.get("logp")
            hbd, hba = desc.get("hbd"), desc.get("hba")
            rot_bonds = desc.get("rot_bonds")

            lipinski_pass = _lipinski(mw, logp, hbd, hba)
            if lipinski_pass is not False:
                bit_flags |= 0b0010  # bit1: Lipinski pass (None=unknown treated permissively)

            pains = (
                _pains_alert(mw, logp, hbd, hba, rot_bonds)
                if None not in (mw, logp, hbd, hba, rot_bonds)
                else {"type": "NONE", "count": 0, "details": []}
            )
            if pains.get("type") == "NONE":
                bit_flags |= 0b0100  # bit2: no PAINS alert

            ring_desc = compute_ring_descriptors(smiles)
            if not ring_desc.get("error"):
                bit_flags |= 0b1000  # bit3: 3D descriptors available

            flags[i] = bit_flags
            descriptor_cache[i] = {
                "mw": mw, "logp": logp, "hbd": hbd, "hba": hba, "rot_bonds": rot_bonds,
                "pains": pains, "ring_desc": ring_desc,
            }

            if detailed_rejection_log and bit_flags != 0b1111:
                failed_checks = []
                if not (bit_flags & 0b0010):
                    failed_checks.append("не пройшов Lipinski Rule-of-Five")
                if not (bit_flags & 0b0100):
                    failed_checks.append(f"PAINS-збіг (властивості): {pains.get('type')}")
                if not (bit_flags & 0b1000):
                    failed_checks.append(f"не вдалось обчислити кільцеві дескриптори: {ring_desc.get('error')}")
                _log_rejection(i, "stage_0", "; ".join(failed_checks))

        if stage_minus1_skipped:
            logger.info(
                "Prefilter job %s: Stage -1 cheap MW pre-screen skipped RDKit "
                "for %d/%d candidates (provably over the Lipinski MW cutoff "
                "from the raw SMILES alone)", job_id, stage_minus1_skipped, total_input,
            )

        # ── Stage 0: Zero-IO structural gate ──────────────────────────────────
        buffer = pack_records(positional_ids, dims, flags)
        records = unpack_records(buffer)
        stage0_mask = is_valid_mask(records["topo_flags"])
        stage0_indices = np.where(stage0_mask)[0]
        stage0_survivors = int(len(stage0_indices))

        if stage0_survivors == 0:
            audit_hash = _compute_audit_hash(
                min_score, top_k, pharmacophore_dim_n,
                target_pocket_volume_angstrom3, curated_target, total_input, 0, [],
            )
            await mark_completed(job_id, {
                "total_input": total_input, "total_retained": 0,
                "stage0_survivors": 0, "stage1_survivors": 0,
                "mean_score": 0.0, "p50_score": 0.0, "p90_score": 0.0, "p99_score": 0.0,
                "audit_hash": audit_hash, "rejection_log": rejection_log,
            }, [])
            return

        # ── Stage 1: Hilbert-Tree O(log N) score-bound pruning ────────────────
        s0_ids = positional_ids[stage0_indices]
        s0_dims = dims[stage0_indices]
        s0_flags = flags[stage0_indices]

        tree = build_tree(s0_ids, s0_dims, s0_flags, leaf_size=1024)
        hilbert_hits, _hilbert_stats = search_tree(tree, min_score=min_score, target_n=pharmacophore_dim_n)
        stage1_survivors = int(len(hilbert_hits))

        if detailed_rejection_log:
            hilbert_survivor_ids = {int(numeric_id) for numeric_id, _ in hilbert_hits}
            for idx in s0_ids.tolist():
                if idx not in hilbert_survivor_ids:
                    _log_rejection(idx, "stage_1", "Amplitude score (Hilbert-Tree) нижче min_score "
                                                    f"для pharmacophore_dim_n={pharmacophore_dim_n}")

        if stage1_survivors == 0:
            audit_hash = _compute_audit_hash(
                min_score, top_k, pharmacophore_dim_n,
                target_pocket_volume_angstrom3, curated_target, total_input, 0, [],
            )
            await mark_completed(job_id, {
                "total_input": total_input, "total_retained": 0,
                "stage0_survivors": stage0_survivors, "stage1_survivors": 0,
                "mean_score": 0.0, "p50_score": 0.0, "p90_score": 0.0, "p99_score": 0.0,
                "audit_hash": audit_hash, "rejection_log": rejection_log,
            }, [])
            return

        # ── Stage 2: 3D Entropic Tensor refinement ─────────────────────────────
        final_results: List[Dict[str, Any]] = []
        for numeric_id, hilbert_score in hilbert_hits:
            i = int(numeric_id)
            d = descriptor_cache[i]
            ring = d["ring_desc"]

            if ring.get("error") or ring.get("ring_heavy_atoms") is None:
                # Defensive fallback only -- Stage 0's bit3 already excludes
                # this case in practice, kept in case that invariant ever
                # changes, per fail-open (use the Stage-1 score, don't drop
                # a candidate that already survived two real gates).
                score_3d = float(hilbert_score)
                dg = None
            else:
                score_3d = float(calculate_3d_score(
                    base_p=hilbert_score,
                    rotatable_bonds=d["rot_bonds"] or 0,
                    ring_heavy_atoms=ring["ring_heavy_atoms"],
                    total_heavy_atoms=ring["total_heavy_atoms"],
                    molecular_volume_angstrom3=ring["molecular_volume_angstrom3"],
                    target_pocket_volume_angstrom3=target_pocket_volume_angstrom3,
                ))
                dg = float(delta_g_kcal_mol(score_3d))

            if score_3d < min_score:
                _log_rejection(i, "stage_2", f"3D score {score_3d:.4f} < min_score {min_score} "
                                              "після стеричного/ентропійного штрафу")
                continue

            final_results.append({
                "compound_id": id_lookup[i],
                "smiles": smiles_lookup[i],
                "score_p": score_3d,
                "mw": d["mw"], "logp": d["logp"], "hbd": d["hbd"], "hba": d["hba"],
                "rotatable_bonds": d["rot_bonds"], "pains_alert": d["pains"],
                # K-259: real RDKit FilterCatalog SMARTS PAINS check, an
                # ADDITIONAL signal alongside the property-based pains_alert
                # above -- computed only for Stage-2 survivors (bounded by
                # top_k), not the raw input batch, since 480-pattern
                # substructure matching is real RDKit work, unlike the cheap
                # property bands used for the Stage 0 gate.
                "pains_smarts_alert": compute_smarts_pains_alert(smiles_lookup[i]),
                "delta_g_kcal_mol": dg,
                "target_similarity": None,
            })

        # ── Stage 3 (optional): Target-Aware Tanimoto boost ────────────────────
        # K-260: curated_target (a real, already-curated ChEMBL target) is an
        # alternative to a researcher-supplied reference_active_smiles list --
        # mutually exclusive at the API layer (pharma_prefilter.py rejects
        # both being set), so at most one of these branches ever runs.
        valid_refs = [s for s in (reference_active_smiles or []) if s and s.strip()]
        run_stage3 = (valid_refs or curated_target) and final_results
        if run_stage3:
            weight = max(0.0, min(1.0, target_similarity_weight))
            query_smiles = [r["smiles"] for r in final_results]

            if curated_target:
                from core.target_reference_screening import target_similarity_scores_batch
                similarities = [
                    (m or {}).get("similarity") if isinstance(m, dict) else m
                    for m in target_similarity_scores_batch(query_smiles, curated_target)
                ]
            else:
                from core.target_reference_screening import custom_reference_similarity_scores_batch
                similarities = custom_reference_similarity_scores_batch(query_smiles, valid_refs)

            boosted: List[Dict[str, Any]] = []
            for r, sim in zip(final_results, similarities):
                if sim is None:
                    # Unparseable query SMILES for fingerprinting (already
                    # passed Stage 0's real parse_smiles() gate in practice) --
                    # fail-open: keep the pre-boost score rather than drop a
                    # candidate that survived three real gates already.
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
            final_results = boosted

        # Stable score-descending sort (ties broken by input order).
        final_results.sort(key=lambda c: c["score_p"], reverse=True)
        if top_k is not None:
            final_results = final_results[:top_k]

        scores = sorted(c["score_p"] for c in final_results)
        audit_hash = _compute_audit_hash(
            min_score, top_k, pharmacophore_dim_n,
            target_pocket_volume_angstrom3, curated_target,
            total_input, len(final_results), final_results,
        )
        stats = {
            "total_input": total_input,
            "total_retained": len(final_results),
            "stage0_survivors": stage0_survivors,
            "stage1_survivors": stage1_survivors,
            "mean_score": (sum(scores) / len(scores)) if scores else 0.0,
            "p50_score": _percentile(scores, 0.50),
            "p90_score": _percentile(scores, 0.90),
            "p99_score": _percentile(scores, 0.99),
            "audit_hash": audit_hash,
            "rejection_log": rejection_log,
        }

        await mark_completed(job_id, stats, final_results)

    except Exception as exc:
        logger.error("Prefilter job %s failed: %s", job_id, exc, exc_info=True)
        await mark_failed(job_id, str(exc))
